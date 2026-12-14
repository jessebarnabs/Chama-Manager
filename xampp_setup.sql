-- Chama Manager schema for Microsoft SQL Server.
IF DB_ID(N'chama_manager') IS NULL
    CREATE DATABASE chama_manager;
GO
USE chama_manager;
GO

IF OBJECT_ID(N'dbo.members', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.members (
        member_id VARCHAR(64) NOT NULL PRIMARY KEY,
        name VARCHAR(255) NOT NULL,
        phone VARCHAR(64) NOT NULL CONSTRAINT df_members_phone DEFAULT '',
        role VARCHAR(16) NOT NULL,
        created_at DATETIME2 NOT NULL CONSTRAINT df_members_created_at DEFAULT SYSDATETIME(),
        CONSTRAINT ck_members_role CHECK (role IN ('Member', 'Officer'))
    );
END;
GO

IF OBJECT_ID(N'dbo.accounts', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.accounts (
        member_id VARCHAR(64) NOT NULL PRIMARY KEY,
        balance_cents BIGINT NOT NULL CONSTRAINT df_accounts_balance DEFAULT 0,
        CONSTRAINT fk_accounts_member FOREIGN KEY (member_id)
            REFERENCES dbo.members(member_id) ON DELETE CASCADE
    );
END;
GO

IF OBJECT_ID(N'dbo.contributions', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.contributions (
        contribution_id BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        member_id VARCHAR(64) NOT NULL,
        amount_cents BIGINT NOT NULL,
        penalty_cents BIGINT NOT NULL CONSTRAINT df_contributions_penalty DEFAULT 0,
        contributed_on DATE NOT NULL,
        note VARCHAR(255) NOT NULL CONSTRAINT df_contributions_note DEFAULT '',
        CONSTRAINT fk_contributions_member FOREIGN KEY (member_id)
            REFERENCES dbo.members(member_id)
    );
    CREATE INDEX idx_contributions_member ON dbo.contributions(member_id);
END;
GO

IF OBJECT_ID(N'dbo.loans', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.loans (
        loan_id VARCHAR(64) NOT NULL PRIMARY KEY,
        member_id VARCHAR(64) NOT NULL,
        loan_type VARCHAR(16) NOT NULL,
        principal_cents BIGINT NOT NULL,
        rate_basis_points INT NOT NULL,
        interest_cents BIGINT NOT NULL,
        total_due_cents BIGINT NOT NULL,
        outstanding_cents BIGINT NOT NULL,
        due_date DATE NOT NULL,
        status VARCHAR(16) NOT NULL,
        approved_by VARCHAR(64) NOT NULL,
        created_at DATETIME2 NOT NULL CONSTRAINT df_loans_created_at DEFAULT SYSDATETIME(),
        CONSTRAINT ck_loans_type CHECK (loan_type IN ('Normal', 'Emergency')),
        CONSTRAINT ck_loans_status CHECK (status IN ('Active', 'Paid')),
        CONSTRAINT fk_loans_member FOREIGN KEY (member_id)
            REFERENCES dbo.members(member_id),
        CONSTRAINT fk_loans_officer FOREIGN KEY (approved_by)
            REFERENCES dbo.members(member_id)
    );
    CREATE INDEX idx_loans_member ON dbo.loans(member_id);
END;
GO

IF OBJECT_ID(N'dbo.repayments', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.repayments (
        repayment_id BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        loan_id VARCHAR(64) NOT NULL,
        member_id VARCHAR(64) NOT NULL,
        amount_cents BIGINT NOT NULL,
        paid_on DATE NOT NULL,
        note VARCHAR(255) NOT NULL CONSTRAINT df_repayments_note DEFAULT '',
        CONSTRAINT fk_repayments_loan FOREIGN KEY (loan_id)
            REFERENCES dbo.loans(loan_id),
        CONSTRAINT fk_repayments_member FOREIGN KEY (member_id)
            REFERENCES dbo.members(member_id)
    );
    CREATE INDEX idx_repayments_loan ON dbo.repayments(loan_id);
END;
GO
