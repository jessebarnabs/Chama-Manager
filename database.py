"""MySQL persistence layer for Chama Manager (XAMPP/MariaDB compatible).

Connection settings use CHAMA_DB_HOST, CHAMA_DB_PORT, CHAMA_DB_USER,
CHAMA_DB_PASSWORD and CHAMA_DB_NAME environment variables.
"""
from __future__ import annotations
import os
import re
from typing import Any
import mysql.connector
from mysql.connector import Error

DB_HOST = os.getenv("CHAMA_DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("CHAMA_DB_PORT", "3306"))
DB_USER = os.getenv("CHAMA_DB_USER", "root")
DB_PASSWORD = os.getenv("CHAMA_DB_PASSWORD", "")
DB_NAME = os.getenv("CHAMA_DB_NAME", "chama_manager")

# Use InnoDB so foreign keys and transactions are supported by XAMPP MySQL/MariaDB.
TABLES = [
    """CREATE TABLE IF NOT EXISTS members (
        member_id VARCHAR(64) PRIMARY KEY,
        name VARCHAR(255) NOT NULL,
        phone VARCHAR(64) NOT NULL DEFAULT '',
        role ENUM('Member','Officer') NOT NULL,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS accounts (
        member_id VARCHAR(64) PRIMARY KEY,
        balance_cents BIGINT NOT NULL DEFAULT 0,
        CONSTRAINT fk_accounts_member FOREIGN KEY (member_id)
            REFERENCES members(member_id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS contributions (
        contribution_id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
        member_id VARCHAR(64) NOT NULL,
        amount_cents BIGINT NOT NULL,
        penalty_cents BIGINT NOT NULL DEFAULT 0,
        contributed_on DATE NOT NULL,
        note VARCHAR(255) NOT NULL DEFAULT '',
        INDEX idx_contributions_member (member_id),
        CONSTRAINT fk_contributions_member FOREIGN KEY (member_id)
            REFERENCES members(member_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS loans (
        loan_id VARCHAR(64) PRIMARY KEY,
        member_id VARCHAR(64) NOT NULL,
        loan_type ENUM('Normal','Emergency') NOT NULL,
        principal_cents BIGINT NOT NULL,
        rate_basis_points INT NOT NULL,
        interest_cents BIGINT NOT NULL,
        total_due_cents BIGINT NOT NULL,
        outstanding_cents BIGINT NOT NULL,
        due_date DATE NOT NULL,
        status ENUM('Active','Paid') NOT NULL,
        approved_by VARCHAR(64) NOT NULL,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_loans_member (member_id),
        CONSTRAINT fk_loans_member FOREIGN KEY (member_id)
            REFERENCES members(member_id),
        CONSTRAINT fk_loans_officer FOREIGN KEY (approved_by)
            REFERENCES members(member_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS repayments (
        repayment_id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
        loan_id VARCHAR(64) NOT NULL,
        member_id VARCHAR(64) NOT NULL,
        amount_cents BIGINT NOT NULL,
        paid_on DATE NOT NULL,
        note VARCHAR(255) NOT NULL DEFAULT '',
        INDEX idx_repayments_loan (loan_id),
        CONSTRAINT fk_repayments_loan FOREIGN KEY (loan_id)
            REFERENCES loans(loan_id),
        CONSTRAINT fk_repayments_member FOREIGN KEY (member_id)
            REFERENCES members(member_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
]


class TransactionConnection:
    """Small context wrapper that commits/rolls back and closes MySQL resources."""
    def __init__(self, raw_connection):
        self.raw = raw_connection
        self.cursors = []

    def __enter__(self):
        return self

    def execute(self, query: str, parameters: tuple[Any, ...] = ()):
        # mysql-connector uses %s placeholders (the application SQL uses them too).
        cursor = self.raw.cursor(dictionary=True)
        self.cursors.append(cursor)
        cursor.execute(query, parameters)
        return cursor

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            if exc_type is None:
                self.raw.commit()
            else:
                self.raw.rollback()
        finally:
            for cursor in self.cursors:
                cursor.close()
            self.raw.close()
        return False


class Database:
    """Small database gateway: connects, initializes schema, and runs queries."""
    def __init__(self, database_name: str | None = None):
        self.database_name = database_name or DB_NAME
        # Restrict identifiers used in CREATE DATABASE; values cannot be parameterized.
        if not re.fullmatch(r"[A-Za-z0-9_]+", self.database_name):
            raise ValueError("Database name may contain only letters, numbers and underscores.")
        self.initialize()

    def _raw_connection(self, include_database: bool = True):
        options = {
            "host": DB_HOST,
            "port": DB_PORT,
            "user": DB_USER,
            "password": DB_PASSWORD,
            "connection_timeout": 5,
            "autocommit": False,
        }
        if include_database:
            options["database"] = self.database_name
        return mysql.connector.connect(**options)

    def initialize(self) -> None:
        """Create the application database and tables on first run."""
        try:
            # If phpMyAdmin already created the schema, a restricted user only
            # needs privileges within it; no global CREATE DATABASE grant needed.
            probe = self._raw_connection(include_database=True)
            probe.close()
        except Error as error:
            if getattr(error, "errno", None) != 1049:  # 1049 = unknown database
                raise
            raw = self._raw_connection(include_database=False)
            cursor = raw.cursor()
            try:
                cursor.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{self.database_name}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
                raw.commit()
            finally:
                cursor.close()
                raw.close()
        with self.connect() as connection:
            for statement in TABLES:
                connection.execute(statement)

    def connect(self) -> TransactionConnection:
        """Open a transactional connection; query cursors return dict-like rows."""
        return TransactionConnection(self._raw_connection(include_database=True))

    def one(self, query: str, parameters: tuple[Any, ...] = ()):
        with self.connect() as connection:
            return connection.execute(query, parameters).fetchone()

    def all(self, query: str, parameters: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self.connect() as connection:
            return connection.execute(query, parameters).fetchall()

    def execute(self, query: str, parameters: tuple[Any, ...] = ()) -> int:
        """Run a write query and return the generated MySQL row ID."""
        with self.connect() as connection:
            cursor = connection.execute(query, parameters)
            return cursor.lastrowid or 0
