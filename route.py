from db_conn import fetch, init
from flask import Flask as fsk, render_template, request, redirect, abort, url_for
import calendar as calen
from datetime import date
from decimal import Decimal

APP = fsk(__name__)
DATE_TIME_FORMAT = ""
# TODO: Date time format
""" Currently still an empty string but the format to be displayed as "YYYY-MM-DD" in the index.html using Jinja. """

""" TODO: Handler for Gross Sales of more than 2,000,000.
Basically, the tax rate is 22960 + (Gross Sales - 2,000,000 * (1% of 90.75%)) if I'm not mistaken(?). It says here 22960 plus 90.75% of one percent in excess of 2,000,000. Remove this comment after fixing the formula. """
EXCESS_THRESHOLD = Decimal("2000000")
BASE_EXCESS_TAX = Decimal("22960")
EXCESS_RATE = Decimal("0.9075") * Decimal("0.01")
# Tax Bracket
# Only use this if Adj. Gross Sales is <= 2,000,000.00
TAX_BRACKET = [
    (0,         5_000,     55),
    (5_000,     10_000,    123),
    (10_000,    15_000,    209),
    (15_000,    20_000,    329),
    (20_000,    30_000,    549),
    (30_000,    40_000,    769),
    (40_000,    50_000,    1098),
    (50_000,    75_000,    1757),
    (75_000,    100_000,   2636),
    (100_000,   150_000,   3953),
    (150_000,   200_000,   5270),
    (200_000,   250_000,   7247),
    (250_000,   300_000,   9224),
    (300_000,   400_000,   12298),
    (400_000,   500_000,   16471),
    (500_000,   750_000,   18468),
    (750_000,   1_000_000, 20464),
    (1_000_000, 2_000_000, 22960),
]

""" Function to compute for tax """
def computeTax(gross_sales) -> Decimal:
    gs = Decimal(str(gross_sales))
    if gs < 0:
        raise ("We'll pay you instead!")
    if gross_sales > EXCESS_THRESHOLD:
        return BASE_EXCESS_TAX + (gs - EXCESS_THRESHOLD) * EXCESS_RATE
    for lower, upper, tax in TAX_BRACKET:
        if lower <= gs < upper:
            return Decimal(tax)

@APP.route("/")
def TaxEntryForm():
    conn = fetch()
    TaxRecord = conn.execute("""
        SELECT *
        FROM TaxRecord
    """).fetchall()

    RecordCount = len(TaxRecord)
    
    
    

    return render_template("index.html", TaxRecord = TaxRecord, pageTitle = "Tax Records", RecordCount = RecordCount)

# FOR DEVELOPMENT AND TESTING PURPOSES ONLY.
# Configuration for local server
if __name__ == "__main__":
    APP.run(host = "0.0.0.0", port = 5500, debug = False, )