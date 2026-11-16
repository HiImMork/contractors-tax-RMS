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
        PRIMARY KEY("id" AUTOINCREMENT)
    );
    """)

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init()
    print("Database was successfully initialized!")