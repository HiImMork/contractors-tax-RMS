import sqlite3

# Database name is arbitrary. Change the value (only) as needed.
DB_NAME = "main.db"

def fetch():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

# Initializes tables if not already.
def init():
    conn = fetch()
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

    # Holds copies of deleted TaxRecord rows, together with the reason for deletion.
    # OriginalID is deliberately not a foreign key: the original row no longer exists.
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
    print("Database was successfully initialized!")