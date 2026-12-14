# Chama Manager — MySQL/XAMPP version

A commented, object-oriented Python console application for savings-group membership, savings contributions, loans, repayments, statements and summaries. The persistence layer now uses MySQL/MariaDB through `mysql-connector-python` and is compatible with XAMPP.

## Windows setup with XAMPP

1. Extract the complete project ZIP so `main.py`, `database.py`, `services.py`, `models.py`, `requirements.txt` and `xampp_setup.sql` are together in one `chama_manager` folder.
2. Install XAMPP and start **MySQL** in the XAMPP Control Panel. Apache is not required to run the Python console app; start Apache only if you want to access phpMyAdmin through its web page.
3. Install the Python MySQL connector in PowerShell from the project folder:

   ```powershell
   py -3 -m pip install -r requirements.txt
   ```

4. The defaults are host `127.0.0.1`, port `3306`, user `root`, no password, database `chama_manager`. This matches a common local XAMPP setup. If your MySQL root account has a password or another port, set the environment variables below.
5. Start the program:

   ```powershell
   py -3 main.py
   ```

   Or double-click `run_windows.bat`.

On first run, the application connects to the XAMPP MySQL server, creates the `chama_manager` database and creates its tables. The MySQL user needs permission to create databases. If it cannot, first create/import the schema using phpMyAdmin and `xampp_setup.sql`; the app can then use the already-created database with privileges scoped to it.

## Database settings

Set these environment variables in PowerShell before starting the app if your XAMPP settings differ from the defaults:

```powershell
$env:CHAMA_DB_HOST = "127.0.0.1"
$env:CHAMA_DB_PORT = "3306"
$env:CHAMA_DB_USER = "root"
$env:CHAMA_DB_PASSWORD = "your-local-password"
$env:CHAMA_DB_NAME = "chama_manager"
py -3 main.py
```

Do not put a real database password in the Python source or share it in screenshots. These variables last for the current PowerShell window. To browse records, start Apache as well as MySQL, open `http://localhost/phpmyadmin`, select `chama_manager`, and inspect `members`, `accounts`, `contributions`, `loans` and `repayments`.

## Optional: migrate old SQLite records

If the earlier program already created a SQLite file, preserve it as a backup and make sure MySQL is running and the connector is installed. From PowerShell in the project folder, run the migration script with the actual path to that file:

```powershell
py -3 migrate_sqlite_to_mysql.py "C:\path\to\chama_manager.db"
```

The importer writes to the database selected by `CHAMA_DB_*` settings. It imports members, accounts, contributions, loans and repayments in dependency order within one transaction. The destination tables should be empty; duplicate keys make the import roll back. Compare record counts and totals in phpMyAdmin before deleting the SQLite backup.

## Project files

- `main.py` — console menu and user interaction.
- `models.py` — abstract `Person`/`Loan`, `Member`, `Officer`, encapsulated `Account` and loan calculations.
- `services.py` — business rules and MySQL queries.
- `database.py` — connection settings, schema creation, transactions and query access.
- `xampp_setup.sql` — schema for manual phpMyAdmin import.
- `requirements.txt` — MySQL Connector/Python dependency.
- `migrate_sqlite_to_mysql.py` — optional import utility for earlier SQLite data.
- `test_system.py` — model tests and opt-in MySQL integration tests.

## Features

1. Register members and officers using unique IDs.
2. Record contributions and savings balances.
3. Issue normal/emergency loans subject to a savings limit and officer-ID check.
4. Record repayments, reject overpayments, and mark completed loans paid.
5. Print member statements, loan register and group summary.
6. Persist data in MySQL tables managed by XAMPP/phpMyAdmin.

## OOP concepts

- **Encapsulation:** `Account` keeps the savings balance private and validates deposits.
- **Abstraction:** `Person` and `Loan` are abstract base classes with required methods.
- **Inheritance:** `Member(Person)`, `Officer(Member)`, and concrete loan types inheriting from `Loan`.
- **Polymorphism and overriding:** `NormalLoan` and `EmergencyLoan` implement distinct `calculate_interest_cents()` methods.
- **Composition/collaboration:** `GroupService` coordinates records and business operations.

## Example rules to confirm before academic submission

The original concept note does not specify rates or penalties. Current sample settings are: loan principal at most 3 times savings; one-time simple interest; emergency-loan rate half the entered rate; and a late penalty of 50.00 units recorded as a note but not charged. Confirm or replace these assumptions with your lecturer's requirements. The currency symbol is unspecified.

## Tests

Model tests run without MySQL:

```powershell
py -3 -m unittest -v
```

For MySQL integration tests, use an explicitly disposable database name ending in `_test` (the tests delete rows in that test schema):

```powershell
$env:CHAMA_TEST_DB_NAME = "chama_manager_test"
py -3 -m unittest -v
```

## Scope and safety

This coursework console prototype does not implement secure login; entering an officer ID is not authentication. It is not production financial software. Real-money use requires verified financial rules, authentication, authorization, backups and audit controls.
