# Handles DB connection and table initialization (only if the table does not exists in the database already).

import sqlite3

# Database name is arbitrary. Change the value (only) as needed.
DB_NAME = "main.db"

# Fetches data from the database
def fetch():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

# Initializes the tables if it doesn't exists already.
def init():
    conn = fetch()

    # Query to create TaxRecord table.
    # TaxRecord table contains all active records and is displayed in taxRecord.html
    conn.execute("""
        CREATE TABLE IF NOT EXISTS "TaxRecord" (
        "id"	INTEGER NOT NULL UNIQUE,
        "DateAssessed"	DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        "TaxpayerName"  TEXT NOT NULL,
        "TypeofTax"	    TEXT NOT NULL,
        "InTMC"         INTEGER NOT NULL DEFAULT 0,
        "ActGrossSales"	INTEGER NOT NULL DEFAULT 0,
        "AdjGrossSales"	INTEGER NOT NULL DEFAULT 0,
        "TaxAmount"	    INTEGER NOT NULL DEFAULT 0,
        "ProjectDescription" TEXT,
        PRIMARY KEY("id" AUTOINCREMENT)
    );
    """)

    # Query for creating ArchivedRecords.
    # ArchivedRecords table contains "deleted" records.
    conn.execute("""
        CREATE TABLE IF NOT EXISTS "ArchivedRecords" (
        "ArchiveID"     INTEGER NOT NULL UNIQUE,
        "TaxRecordId"    INTEGER NOT NULL,
        "DateAssessed"  DATETIME NOT NULL,
        "TaxpayerName"  TEXT NOT NULL,
        "TypeofTax"     TEXT NOT NULL,
        "InTMC"         INTEGER NOT NULL DEFAULT 0,
        "ActGrossSales" INTEGER NOT NULL DEFAULT 0,
        "AdjGrossSales" INTEGER NOT NULL DEFAULT 0,
        "TaxAmount"     INTEGER NOT NULL DEFAULT 0,
        "DeleteReason"  TEXT NOT NULL,
        "DateDeleted"     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        "ProjectDescription" TEXT,
        PRIMARY KEY("ArchiveID" AUTOINCREMENT)
    );
    """)

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init()
    print("Database loaded!")