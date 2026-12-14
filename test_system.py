"""Tests for Chama Manager.

Run model-only tests with: py -3 -m unittest -v
For MySQL integration tests, first start XAMPP MySQL and set CHAMA_TEST_DB_NAME
to a disposable name ending in _test (e.g. chama_manager_test).
"""
import os
import unittest
from decimal import Decimal
from models import EmergencyLoan, Loan, NormalLoan, to_cents


class ModelTests(unittest.TestCase):
    """These tests need no running database."""
    def test_money_uses_integer_cents(self):
        self.assertEqual(to_cents("12.34"), 1234)

    def test_invalid_money_is_rejected(self):
        with self.assertRaises(ValueError):
            to_cents("not-money")
        with self.assertRaises(ValueError):
            to_cents("0")

    def test_abstract_loan_and_polymorphic_interest(self):
        with self.assertRaises(TypeError):
            Loan(10000, Decimal("10"))
        self.assertEqual(NormalLoan(10000, Decimal("10")).calculate_interest_cents(), 1000)
        self.assertEqual(EmergencyLoan(10000, Decimal("10")).calculate_interest_cents(), 500)


TEST_DB_NAME = os.getenv("CHAMA_TEST_DB_NAME", "")


@unittest.skipUnless(TEST_DB_NAME.endswith("_test"),
                     "Set CHAMA_TEST_DB_NAME to a disposable database ending in _test to run MySQL integration tests.")
class MySQLIntegrationTests(unittest.TestCase):
    """Integration tests use only the explicitly-named disposable test database."""
    @classmethod
    def setUpClass(cls):
        from database import Database
        from services import GroupService
        cls.db = Database(database_name=TEST_DB_NAME)
        cls.service_class = GroupService

    def setUp(self):
        from models import Member, Officer
        # Clear only the explicitly configured *_test schema before each test.
        with self.db.connect() as connection:
            for table in ("repayments", "loans", "contributions", "accounts", "members"):
                connection.execute(f"DELETE FROM {table}")
        self.service = self.service_class(self.db, loan_multiplier=Decimal("3"))
        self.service.register_member(Officer("O1", "Test Officer", "111"))
        self.service.register_member(Member("M1", "Test Member", "222"))

    def test_savings_limit_and_polymorphic_interest(self):
        self.service.record_contribution("M1", "1000")
        with self.assertRaisesRegex(ValueError, "exceeds"):
            self.service.issue_loan("M1", "normal", "3000.01", "10", "2026-12-31", "O1")
        _, normal_interest, normal_total = self.service.issue_loan(
            "M1", "normal", "1000", "10", "2026-12-31", "O1")
        _, emergency_interest, emergency_total = self.service.issue_loan(
            "M1", "emergency", "1000", "10", "2026-12-31", "O1")
        self.assertEqual((normal_interest, normal_total), (10000, 110000))
        self.assertEqual((emergency_interest, emergency_total), (5000, 105000))

    def test_loan_requires_officer(self):
        self.service.record_contribution("M1", "1000")
        with self.assertRaisesRegex(ValueError, "Only a registered officer"):
            self.service.issue_loan("M1", "normal", "100", "1", "2026-12-31", "M1")

    def test_repayment_and_paid_status(self):
        self.service.record_contribution("M1", "1000")
        loan_id, _, _ = self.service.issue_loan(
            "M1", "normal", "100", "10", "2026-12-31", "O1")
        with self.assertRaisesRegex(ValueError, "exceeds outstanding"):
            self.service.record_repayment("M1", loan_id, "111")
        _, remaining = self.service.record_repayment("M1", loan_id, "110")
        self.assertEqual(remaining, 0)
        self.assertIn("[Paid]", self.service.member_statement("M1"))

    def test_summary_sums_equal_balances(self):
        self.service.record_contribution("M1", "100")
        self.service.record_contribution("O1", "100")
        summary = self.service.group_summary()
        self.assertIn("Members: 2", summary)
        self.assertIn("Total savings: 200.00", summary)


if __name__ == "__main__":
    unittest.main(verbosity=2)
