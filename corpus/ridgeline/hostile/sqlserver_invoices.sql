-- SQL Server export with bracketed identifiers and GO batch separators.
-- InvoiceHeader: The billing header from the legacy SQL Server system.
CREATE TABLE [dbo].[InvoiceHeader] (
    [InvoiceID]      INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    [CustomerID]     INT NULL,
    [CustomerName]   NVARCHAR(200) NULL,
    [InvoiceDate]    DATETIME2(0) NULL,
    [TotalAmount]    DECIMAL(18,2) NULL,
    [Status]         NVARCHAR(20) NULL
);
GO

-- InvoiceLine: The detail lines for a legacy invoice.
CREATE TABLE [dbo].[InvoiceLine] (
    [InvoiceLineID]  INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    [InvoiceID]      INT NOT NULL,
    [ProductCode]    NVARCHAR(30) NULL,
    [Quantity]       DECIMAL(14,2) NULL,
    [UnitPrice]      DECIMAL(12,4) NULL,
    [ExtendedAmount] DECIMAL(18,2) NULL,
    CONSTRAINT [FK_InvoiceLine_Header] FOREIGN KEY ([InvoiceID]) REFERENCES [dbo].[InvoiceHeader] ([InvoiceID])
);
GO
