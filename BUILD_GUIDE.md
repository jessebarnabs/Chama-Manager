# Chama Manager: MySQL/XAMPP implementation guide

This guide matches the current code, which connects to MySQL/MariaDB from Python. XAMPP supplies the local MySQL service and phpMyAdmin interface. Apache is not needed by this console program. The actual records are in the MySQL server database `chama_manager`, not a local `.db` file.

## 1. Prepare the Windows computer

1. Extract the complete source ZIP into one folder. Keep `main.py`, `database.py`, `services.py`, `models.py`, `requirements.txt`, and the SQL/setup files together.
2. Install and open XAMPP. Start **MySQL** in the XAMPP Control Panel.
3. Open PowerShell in the extracted project folder and install the connector:

   ```powershell
   py -3 -m pip install -r requirements.txt
   ```

4. Start the app:

   ```powershell
   py -3 main.py
   ```

   You may instead double-click `run_windows.bat`.
5. On startup, `database.py` creates the database and tables if absent. The default connection is `127.0.0.1:3306`, user `root`, blank password, database `chama_manager`. This is a common XAMPP default, not guaranteed on every machine.
6. Open `http://localhost/phpmyadmin`, select `chama_manager`, then browse the `members`, `accounts`, `contributions`, `loans` and `repayments` tables.

If your database account needs a password or another port, define `CHAMA_DB_HOST`, `CHAMA_DB_PORT`, `CHAMA_DB_USER`, `CHAMA_DB_PASSWORD` and `CHAMA_DB_NAME` in PowerShell before starting `main.py`. Keep passwords out of source files and screenshots.

## 2. Understand the code layout

- `models.py`: domain classes and money helpers.
- `database.py`: connection configuration, schema and connection lifecycle.
- `services.py`: business logic and SQL queries.
- `main.py`: input prompts, menu and output.
- `xampp_setup.sql`: schema for manual phpMyAdmin import.
- `migrate_sqlite_to_mysql.py`: optional migration from earlier prototype data.
- `test_system.py`: model tests and optional live-MySQL integration tests.

This separation means the user interface does not contain SQL. Models express OOP/domain behavior, services enforce business rules, and the database layer manages persistence and transactions.

## 3. How the database code works

`database.py` reads connection values from environment variables with local XAMPP defaults. At startup it connects to MySQL without selecting a schema, creates the named database if needed, reconnects to that database and runs `CREATE TABLE IF NOT EXISTS` statements. The tables use the InnoDB engine so foreign keys and transactions are supported.

`TransactionConnection` commits a group of operations if they succeed, rolls back if an exception occurs, and closes cursors/connections afterward. MySQL Connector/Python uses `%s` parameter placeholders; for example, the service uses `WHERE member_id=%s` with the value supplied separately. Parameterization keeps typed data separate from SQL syntax.

The schema stores members, accounts, contributions, loans and repayments. Foreign keys link each transaction to its owner or loan. Amounts are integer cents (minor currency units), not binary floating-point numbers.

## 4. OOP used in the application

| Concept | Implementation | How to explain it |
|---|---|---|
| Encapsulation | `Account.__balance_cents` and `deposit()` | Balance updates pass through a method that validates the amount. |
| Abstraction | Abstract `Person` and `Loan` classes | The base class describes shared structure and required methods, not a complete object. |
| Inheritance | `Member(Person)`, `Officer(Member)`, `NormalLoan(Loan)`, `EmergencyLoan(Loan)` | Specialized classes reuse the parent type and add a role/calculation. |
| Method overriding | Concrete loan classes implement `calculate_interest_cents()` | Child classes supply different implementations of the same method. |
| Polymorphism | Service invokes the interest method on a loan object | The actual loan type determines which calculation runs. |
| Composition/collaboration | `GroupService` coordinates members, accounts and loan records | Objects work together; this is not inheritance. |
| Validation | Models/services reject bad inputs and ineligible transactions | Checks protect application state and database consistency. |

## 5. Current feature workflow

1. Register a member or officer. Registration inserts the member and an empty savings account in one transaction.
2. Record a contribution. The code validates the amount, locks the account row, updates its balance and inserts the contribution record atomically.
3. Issue a loan. The service checks the borrower, officer, savings limit, loan type, amount, interest rate and due date; it calculates interest through the concrete loan class and records the result.
4. Record a repayment. The service locks the loan row, checks for overpayment, inserts a repayment and updates the outstanding balance/status together.
5. View a member statement, all loans or a summary. These are SELECT queries against the MySQL tables.

## 6. Migrate earlier SQLite records (optional)

The newer program uses MySQL. If the earlier version already created a SQLite file, preserve it as a backup and use the bundled migration utility to copy its records:

```powershell
py -3 migrate_sqlite_to_mysql.py "C:\path\to\chama_manager.db"
```

The MySQL connector must be installed and the XAMPP MySQL service running. The utility imports parent tables before transaction tables and preserves existing IDs and amounts. Use an empty destination; duplicate IDs cause the import to roll back. Verify record counts and group totals in phpMyAdmin before removing or archiving the SQLite backup.

## 7. Testing

Three model tests run without a database:

```powershell
py -3 -m unittest -v
```

The four integration tests require MySQL. To keep them away from your real group database, set an explicitly disposable database name ending in `_test`:

```powershell
$env:CHAMA_TEST_DB_NAME = "chama_manager_test"
py -3 -m unittest -v
```

The test class clears rows from that test schema before each test. Do not point `CHAMA_TEST_DB_NAME` at your real `chama_manager` database.

## 8. Sample rules and limitations

The concept note did not define exact financial policies. The current example uses a principal limit of 3 × savings, one-time simple interest, half the entered percentage for emergency loans, and a 50.00-unit late penalty that is noted but not collected. Confirm these rules with the lecturer and replace them if needed. The officer ID prompt is not a login or secure authentication. The project is a coursework prototype, not production financial software.
