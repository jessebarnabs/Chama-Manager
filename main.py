"""Chama Manager console application. Start it with: py -3 main.py"""
from decimal import Decimal
from mysql.connector import Error as MySQLError
from database import DB_HOST, DB_PORT, DB_NAME, Database
from models import Member, Officer, cents_to_money
from services import GroupService


def prompt_required(label: str) -> str:
    """Read a non-empty answer from the user."""
    while True:
        value = input(label).strip()
        if value:
            return value
        print("This field is required.")


def prompt_yes_no(label: str) -> bool:
    """Return True for yes and False for no, and repeat on invalid input."""
    while True:
        value = input(label).strip().lower()
        if value in ("y", "yes"):
            return True
        if value in ("n", "no"):
            return False
        print("Please enter y or n.")


def show_members(service: GroupService) -> None:
    members = service.list_members()
    if not members:
        print("No members registered yet.")
        return
    print("\nID        NAME                         ROLE       SAVINGS")
    print("-" * 70)
    for row in members:
        print(f"{row['member_id']:<9} {row['name']:<28} {row['role']:<10} "
              f"{cents_to_money(row['balance_cents']):>12}")


def register(service: GroupService) -> None:
    member_id = prompt_required("Member ID: ")
    name = prompt_required("Full name: ")
    phone = input("Phone (optional): ").strip()
    is_officer = prompt_yes_no("Register as an officer? (y/n): ")
    # Officer specializes Member; either role can make contributions.
    person = Officer(member_id, name, phone) if is_officer else Member(member_id, name, phone)
    service.register_member(person)
    print(f"Registered {person.name} as {person.role_name()}.")


def contribution(service: GroupService) -> None:
    member_id = prompt_required("Member ID: ")
    amount = prompt_required("Contribution amount: ")
    late = prompt_yes_no("Was the contribution late? (y/n): ")
    paid, penalty = service.record_contribution(member_id, amount, late)
    print(f"Contribution recorded: {cents_to_money(paid)}.")
    if penalty:
        print(f"Late penalty noted: {cents_to_money(penalty)}. This example records it; it does not collect it.")


def issue_loan(service: GroupService) -> None:
    borrower_id = prompt_required("Borrower's member ID: ")
    kind = prompt_required("Loan type (normal/emergency): ").lower()
    principal = prompt_required("Principal amount: ")
    rate = prompt_required("One-time interest rate percent (example 10): ")
    due_date = prompt_required("Due date (YYYY-MM-DD): ")
    officer_id = prompt_required("Approving officer's member ID: ")
    loan_id, interest, total = service.issue_loan(
        borrower_id, kind, principal, rate, due_date, officer_id)
    print(f"Loan {loan_id} approved. Interest: {cents_to_money(interest)}; "
          f"total due: {cents_to_money(total)}.")


def repayment(service: GroupService) -> None:
    member_id = prompt_required("Member ID: ")
    loan_id = prompt_required("Loan ID: ")
    amount = prompt_required("Repayment amount: ")
    paid, remaining = service.record_repayment(member_id, loan_id, amount)
    print(f"Repayment recorded: {cents_to_money(paid)}; remaining: {cents_to_money(remaining)}.")


def print_loan_register(service: GroupService) -> None:
    loans = service.loan_register()
    if not loans:
        print("No loans have been issued.")
        return
    for loan in loans:
        print(f"{loan['loan_id']} | {loan['borrower']} | {loan['loan_type']} | "
              f"principal {cents_to_money(loan['principal_cents'])} | "
              f"outstanding {cents_to_money(loan['outstanding_cents'])} | "
              f"due {loan['due_date']} | {loan['status']}")


def main() -> None:
    # Database creates the schema and tables when XAMPP MySQL is reachable.
    try:
        database = Database()
    except MySQLError as error:
        print("Could not connect to MySQL. Start MySQL in XAMPP and check the "
              "CHAMA_DB_* settings in your environment.")
        print(f"Database error: {error}")
        return
    service = GroupService(database, loan_multiplier=Decimal("3"), late_penalty="50.00")
    print("=" * 54)
    print("CHAMA MANAGER — Savings Group Records")
    print(f"Database: MySQL at {DB_HOST}:{DB_PORT}/{DB_NAME}")
    print("=" * 54)
    actions = {
        "1": ("Register member/officer", lambda: register(service)),
        "2": ("List members", lambda: show_members(service)),
        "3": ("Record contribution", lambda: contribution(service)),
        "4": ("Approve and issue loan", lambda: issue_loan(service)),
        "5": ("Record loan repayment", lambda: repayment(service)),
        "6": ("Print member statement", lambda: print(service.member_statement(
            prompt_required("Member ID: ")))),
        "7": ("Group summary", lambda: print(service.group_summary())),
        "8": ("List all loans", lambda: print_loan_register(service)),
    }
    while True:
        print("\nMENU")
        for number, (label, _) in actions.items():
            print(f"{number}. {label}")
        print("0. Exit")
        choice = input("Choose an option: ").strip()
        if choice == "0":
            print("Your data is saved in MySQL. Goodbye.")
            break
        action = actions.get(choice)
        if action is None:
            print("Choose one of the listed options.")
            continue
        try:
            action[1]()
        except (ValueError, MySQLError) as error:
            print(f"Error: {error}")


if __name__ == "__main__":
    main()
