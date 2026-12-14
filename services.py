"""Business rules for Chama Manager. The menu calls these services."""
from __future__ import annotations
from datetime import date
from decimal import Decimal, InvalidOperation
from uuid import uuid4
from mysql.connector import IntegrityError
from database import Database
from models import (Account, EmergencyLoan, Loan, Member, NormalLoan, Officer,
                    cents_to_money, to_cents)


class GroupService:
    """Coordinates domain objects and MySQL operations for the savings group."""
    def __init__(self, database: Database, loan_multiplier: Decimal = Decimal("3"),
                 late_penalty: str = "50.00"):
        self.db = database
        self.loan_multiplier = loan_multiplier
        self.late_penalty_cents = int(Decimal(late_penalty) * 100)

    def register_member(self, member: Member) -> None:
        """Insert a member and empty savings account atomically."""
        try:
            with self.db.connect() as connection:
                connection.execute(
                    "INSERT INTO members(member_id,name,phone,role) VALUES(%s,%s,%s,%s)",
                    (member.person_id, member.name, member.phone, member.role_name()))
                connection.execute("INSERT INTO accounts(member_id) VALUES(%s)",
                                   (member.person_id,))
        except IntegrityError as error:
            if getattr(error, "errno", None) == 1062:
                raise ValueError("That member ID is already registered.") from None
            raise ValueError(f"Could not register member: {error}") from error

    def list_members(self):
        return self.db.all("""SELECT m.member_id,m.name,m.phone,m.role,a.balance_cents
                             FROM members m JOIN accounts a USING(member_id)
                             ORDER BY m.name""")

    def get_member(self, member_id: str):
        member = self.db.one("""SELECT m.member_id,m.name,m.phone,m.role,a.balance_cents
                                FROM members m JOIN accounts a USING(member_id)
                                WHERE m.member_id=%s""", (member_id.strip(),))
        if member is None:
            raise ValueError("Member ID was not found.")
        return member

    def record_contribution(self, member_id: str, amount: str, late: bool = False) -> tuple[int, int]:
        """Record contribution, update savings, and optionally note a late penalty."""
        cents = to_cents(amount)
        penalty = self.late_penalty_cents if late else 0
        # Use the Account model to validate and encapsulate balance updates.
        with self.db.connect() as connection:
            row = connection.execute(
                "SELECT balance_cents FROM accounts WHERE member_id=%s FOR UPDATE",
                (member_id,)).fetchone()
            if row is None:
                raise ValueError("Member ID was not found.")
            account = Account(member_id, row["balance_cents"])
            account.deposit(cents)
            connection.execute("UPDATE accounts SET balance_cents=%s WHERE member_id=%s",
                               (account.balance_cents, member_id))
            connection.execute("""INSERT INTO contributions
                (member_id,amount_cents,penalty_cents,contributed_on,note)
                VALUES(%s,%s,%s,%s,%s)""",
                (member_id, cents, penalty, date.today().isoformat(),
                 "Late contribution" if late else "Regular contribution"))
        return cents, penalty

    def issue_loan(self, member_id: str, loan_type: str, principal: str,
                   rate: str, due_date: str, officer_id: str) -> tuple[str, int, int]:
        """Check savings limit and officer role, then create an active loan."""
        principal_cents = to_cents(principal)
        try:
            interest_rate = Decimal(rate)
        except (InvalidOperation, ValueError):
            raise ValueError("Enter a valid numeric interest rate, for example 10 or 7.5.") from None
        if not interest_rate.is_finite() or interest_rate < 0 or interest_rate > 100:
            raise ValueError("Enter an interest rate from 0 to 100 percent.")
        if interest_rate.as_tuple().exponent < -2:
            raise ValueError("Interest rate can have at most two decimal places.")
        try:
            date.fromisoformat(due_date)
        except ValueError:
            raise ValueError("Due date must use YYYY-MM-DD format.") from None

        borrower = self.get_member(member_id)
        officer = self.get_member(officer_id)
        if officer["role"] != "Officer":
            raise ValueError("Only a registered officer can approve a loan.")
        limit_cents = int(Decimal(borrower["balance_cents"]) * self.loan_multiplier)
        if principal_cents > limit_cents:
            raise ValueError(f"Loan exceeds the savings-based limit of {cents_to_money(limit_cents)}.")
        loan_class = EmergencyLoan if loan_type.lower() == "emergency" else NormalLoan
        if loan_type.lower() not in ("normal", "emergency"):
            raise ValueError("Loan type must be Normal or Emergency.")
        loan: Loan = loan_class(principal_cents, interest_rate)
        interest_cents = loan.calculate_interest_cents()
        total_cents = principal_cents + interest_cents
        # Random IDs avoid collisions when two loans are issued close together.
        loan_id = f"LN-{uuid4().hex[:10].upper()}"
        try:
            with self.db.connect() as connection:
                # Lock savings during approval to avoid simultaneous limit bypass.
                connection.execute("SELECT member_id FROM accounts WHERE member_id=%s FOR UPDATE",
                                   (member_id,)).fetchone()
                connection.execute("""INSERT INTO loans
                    (loan_id,member_id,loan_type,principal_cents,rate_basis_points,
                     interest_cents,total_due_cents,outstanding_cents,due_date,status,approved_by)
                    VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,'Active',%s)""",
                    (loan_id, member_id, loan.loan_type, principal_cents,
                     int(interest_rate * 100), interest_cents, total_cents,
                     total_cents, due_date, officer_id))
        except IntegrityError as error:
            raise ValueError(f"Could not issue loan: {error}") from error
        return loan_id, interest_cents, total_cents

    def record_repayment(self, member_id: str, loan_id: str, amount: str) -> tuple[int, int]:
        """Record repayment atomically; reject overpayment and close paid loans."""
        cents = to_cents(amount)
        with self.db.connect() as connection:
            loan = connection.execute(
                "SELECT * FROM loans WHERE loan_id=%s AND member_id=%s FOR UPDATE",
                (loan_id, member_id)).fetchone()
            if loan is None:
                raise ValueError("Loan was not found for this member.")
            if loan["status"] != "Active":
                raise ValueError("This loan is not active.")
            if cents > loan["outstanding_cents"]:
                raise ValueError(f"Repayment exceeds outstanding balance of {cents_to_money(loan['outstanding_cents'])}.")
            remaining = loan["outstanding_cents"] - cents
            status = "Paid" if remaining == 0 else "Active"
            connection.execute("""INSERT INTO repayments
                (loan_id,member_id,amount_cents,paid_on) VALUES(%s,%s,%s,%s)""",
                (loan_id, member_id, cents, date.today().isoformat()))
            connection.execute("UPDATE loans SET outstanding_cents=%s,status=%s WHERE loan_id=%s",
                               (remaining, status, loan_id))
        return cents, remaining

    def member_statement(self, member_id: str) -> str:
        member = self.get_member(member_id)
        contributions = self.db.all("SELECT * FROM contributions WHERE member_id=%s ORDER BY contribution_id",
                                    (member_id,))
        loans = self.db.all("SELECT * FROM loans WHERE member_id=%s ORDER BY created_at,loan_id",
                            (member_id,))
        repayments = self.db.all("SELECT * FROM repayments WHERE member_id=%s ORDER BY repayment_id",
                                 (member_id,))
        lines = [f"STATEMENT — {member['name']} ({member_id})",
                 f"Role: {member['role']}",
                 f"Savings balance: {cents_to_money(member['balance_cents'])}", "", "CONTRIBUTIONS"]
        lines += [f"  {r['contributed_on']}  {cents_to_money(r['amount_cents'])}  {r['note']}"
                  for r in contributions] or ["  None"]
        lines.append("LOANS")
        lines += [f"  {r['loan_id']} {r['loan_type']}: principal {cents_to_money(r['principal_cents'])}, "
                  f"interest {cents_to_money(r['interest_cents'])}, outstanding "
                  f"{cents_to_money(r['outstanding_cents'])}, due {r['due_date']} [{r['status']}]"
                  for r in loans] or ["  None"]
        lines.append("REPAYMENTS")
        lines += [f"  {r['paid_on']}  {r['loan_id']}  {cents_to_money(r['amount_cents'])}"
                  for r in repayments] or ["  None"]
        return "\n".join(lines)

    def group_summary(self) -> str:
        row = self.db.one("""SELECT COUNT(*) AS members,
             COALESCE((SELECT SUM(balance_cents) FROM accounts),0) AS savings
             FROM members""")
        loans = self.db.one("""SELECT COALESCE(SUM(outstanding_cents),0) AS outstanding,
             SUM(CASE WHEN status='Active' THEN 1 ELSE 0 END) AS active
             FROM loans""")
        return ("GROUP SUMMARY\n"
                f"Members: {row['members']}\n"
                f"Total savings: {cents_to_money(row['savings'])}\n"
                f"Loans outstanding: {cents_to_money(loans['outstanding'])}\n"
                f"Active loans: {loans['active'] or 0}")

    def loan_register(self):
        return self.db.all("""SELECT l.*,m.name borrower FROM loans l
                             JOIN members m USING(member_id)
                             ORDER BY l.created_at DESC,l.loan_id""")
