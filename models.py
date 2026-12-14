"""Domain models for Chama Manager: people, savings accounts, and loans."""
from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def to_cents(value: str | int | float | Decimal) -> int:
    """Convert money to integer minor units (cents) to avoid float rounding errors."""
    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        raise ValueError("Enter a valid numeric amount, for example 1250.50.") from None
    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")
    return int(amount * 100)


def cents_to_money(cents: int) -> str:
    """Format integer cents as a two-decimal amount, without assuming currency."""
    return f"{Decimal(cents) / 100:,.2f}"


@dataclass
class Person(ABC):
    """Abstract base class for people registered in the group."""
    person_id: str
    name: str
    phone: str = ""

    def __post_init__(self) -> None:
        self.person_id = self.person_id.strip()
        self.name = self.name.strip()
        self.phone = self.phone.strip()
        if not self.person_id or not self.name:
            raise ValueError("Member ID and name are required.")

    @abstractmethod
    def role_name(self) -> str:
        """Concrete person types must identify their role."""
        raise NotImplementedError


@dataclass
class Member(Person):
    """Ordinary group member; member records are managed by GroupService."""
    def role_name(self) -> str:
        return "Member"


@dataclass
class Officer(Member):
    """An officer is also a member and may approve loans in the service layer."""
    def role_name(self) -> str:
        return "Officer"


class Account:
    """Encapsulated savings balance, represented internally as integer cents."""
    def __init__(self, owner_id: str, balance_cents: int = 0):
        self.owner_id = owner_id
        self.__balance_cents = balance_cents

    @property
    def balance_cents(self) -> int:
        """Read-only balance access; callers cannot assign an arbitrary balance."""
        return self.__balance_cents

    def deposit(self, amount_cents: int) -> None:
        """Increase savings only by a positive amount."""
        if amount_cents <= 0:
            raise ValueError("Contribution must be greater than zero.")
        self.__balance_cents += amount_cents


class Loan(ABC):
    """Abstract loan shared rules; subclasses supply the interest calculation."""
    def __init__(self, principal_cents: int, annual_rate_percent: Decimal):
        if principal_cents <= 0:
            raise ValueError("Loan amount must be greater than zero.")
        if annual_rate_percent < 0:
            raise ValueError("Interest rate cannot be negative.")
        self.principal_cents = principal_cents
        self.annual_rate_percent = annual_rate_percent

    @property
    @abstractmethod
    def loan_type(self) -> str:
        """The concrete type supplies its label."""
        raise NotImplementedError

    @abstractmethod
    def calculate_interest_cents(self) -> int:
        """Concrete loan types override this strategy."""
        raise NotImplementedError


class NormalLoan(Loan):
    @property
    def loan_type(self) -> str:
        return "Normal"

    def calculate_interest_cents(self) -> int:
        # Simple one-time rate for this demonstration; confirm the actual policy.
        raw = Decimal(self.principal_cents) * self.annual_rate_percent / Decimal(100)
        return int(raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


class EmergencyLoan(Loan):
    @property
    def loan_type(self) -> str:
        return "Emergency"

    def calculate_interest_cents(self) -> int:
        # Example policy only: emergency loans use half the entered rate.
        raw = Decimal(self.principal_cents) * self.annual_rate_percent / Decimal(200)
        return int(raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
