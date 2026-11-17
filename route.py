from db_conn import fetch, init
from flask import Flask as fsk, render_template, request, redirect, abort, url_for
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

APP = fsk(__name__)

# TODO: confirm the excess formula against the official schedule.
# 22,960 + 90.75% of 1% of the amount in excess of 2,000,000.
EXCESS_THRESHOLD = Decimal("2000000")
BASE_EXCESS_TAX = Decimal("22960")
EXCESS_RATE = Decimal("0.9075") * Decimal("0.01")

# Adjusted gross sales = actual gross sales when the taxpayer is inside TMC,
# otherwise actual gross sales multiplied by this factor.
OUTSIDE_TMC_FACTOR = Decimal("0.7")

# Allowed values for Type of Tax. The first one is the default in the record modal.
TAX_TYPES = ("Contractor", "Building")

# Tax bracket: lower bound inclusive, upper bound exclusive, tax amount.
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


def computeTax(gross_sales) -> Decimal:
    """Returns the tax for the given (adjusted) gross sales."""
    gs = Decimal(str(gross_sales))
    if gs < 0:
        raise ValueError("Gross sales cannot be negative")
    if gs >= EXCESS_THRESHOLD:
        tax = BASE_EXCESS_TAX + (gs - EXCESS_THRESHOLD) * EXCESS_RATE
        return tax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    for lower, upper, tax in TAX_BRACKET:
        if lower <= gs < upper:
            return Decimal(tax)


def taxConfig():
    """The tax rules as plain numbers, for the modals' live tax preview.
    Built from the constants above so the browser and the server can never disagree."""
    return {
        "brackets": [[lower, upper, tax] for lower, upper, tax in TAX_BRACKET],
        "threshold": float(EXCESS_THRESHOLD),
        "base": float(BASE_EXCESS_TAX),
        "rate": float(EXCESS_RATE),
        # The outside-TMC factor as a whole-number ratio (0.7 -> 7/10), so the browser
        # can round to the centavo exactly as the server does.
        "outsideNumerator": OUTSIDE_TMC_FACTOR.as_integer_ratio()[0],
        "outsideDenominator": OUTSIDE_TMC_FACTOR.as_integer_ratio()[1],
    }


def parseMoney(raw, field):
    """Turns form input like '1,250,000.5' into a non-negative Decimal with 2 places."""
    try:
        value = Decimal((raw or "").replace(",", "").strip())
    except InvalidOperation:
        abort(400, f"Invalid amount for {field}")
    if not value.is_finite() or value < 0:
        abort(400, f"Invalid amount for {field}")
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def parseRecordForm():
    """Validates the add/edit form and returns the values ready for the database.
    TaxAmount is always computed here, never taken from the client."""
    taxpayer = request.form.get("TaxpayerName", "").strip()
    tax_type = request.form.get("TypeofTax", "").strip()
    if not taxpayer:
        abort(400, "Taxpayer name is required")
    if tax_type not in TAX_TYPES:
        abort(400, "Invalid type of tax")

    # Stored as text, so make sure it is a real YYYY-MM-DD date
    try:
        date_assessed = date.fromisoformat(request.form.get("DateAssessed", ""))
    except ValueError:
        abort(400, "Invalid date")

    in_tmc = 1 if request.form.get("InTMC") else 0
    actual = parseMoney(request.form.get("ActGrossSales"), "Actual Gross Sales")
    # Adjusted gross sales are never taken from the form: inside TMC they equal the
    # actual gross sales, outside TMC they are the actual gross sales times the factor.
    if in_tmc:
        adjusted = actual
    else:
        adjusted = (actual * OUTSIDE_TMC_FACTOR).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    tax = computeTax(adjusted)

    # sqlite3 can't bind Decimal, so amounts are stored as floats
    return (
        taxpayer,
        date_assessed.isoformat(),
        tax_type,
        in_tmc,
        float(actual),
        float(adjusted),
        float(tax),
    )


@APP.route("/")
def DisplayTaxRecord():
    conn = fetch()
    try:
        TaxRecord = conn.execute("""
            SELECT *
            FROM TaxRecord
            ORDER BY DateAssessed DESC, ID DESC
        """).fetchall()
    finally:
        conn.close()

    return render_template(
        "index.html",
        TaxRecord=TaxRecord,
        pageTitle="Tax Records",
        RecordCount=len(TaxRecord),
        tax_config=taxConfig(),
        tax_types=TAX_TYPES,
    )


# Adds a new record
@APP.route("/records/add", methods=["POST"])
def AddRecord():
    values = parseRecordForm()

    conn = fetch()
    try:
        with conn:  # commits on success, rolls back on error
            conn.execute(
                """INSERT INTO TaxRecord
                   (TaxpayerName, DateAssessed, TypeofTax, InTMC,
                    ActGrossSales, AdjGrossSales, TaxAmount)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                values,
            )
    finally:
        conn.close()

    return redirect(url_for("DisplayTaxRecord"))


# Edits an existing record
@APP.route("/records/<int:RecordID>/edit", methods=["POST"])
def EditRecord(RecordID):
    values = parseRecordForm()

    conn = fetch()
    try:
        with conn:
            cur = conn.execute(
                """UPDATE TaxRecord
                   SET TaxpayerName = ?, DateAssessed = ?, TypeofTax = ?, InTMC = ?,
                       ActGrossSales = ?, AdjGrossSales = ?, TaxAmount = ?
                   WHERE ID = ?""",
                values + (RecordID,),
            )
            if cur.rowcount == 0:
                abort(404)
    finally:
        conn.close()

    return redirect(url_for("DisplayTaxRecord"))


# Deletes a record by copying it to RecordArchive first, together with the reason
@APP.route("/records/<int:RecordID>/delete", methods=["POST"])
def DeleteRecord(RecordID):
    reason = request.form.get("DeleteReason", "").strip()
    if not reason:
        abort(400, "A reason for deletion is required")

    conn = fetch()
    try:
        # Archive and delete happen in one transaction: both succeed or neither does
        with conn:
            cur = conn.execute(
                """INSERT INTO RecordArchive
                   (OriginalID, TaxpayerName, DateAssessed, TypeofTax, InTMC,
                    ActGrossSales, AdjGrossSales, TaxAmount, DeleteReason)
                   SELECT ID, TaxpayerName, DateAssessed, TypeofTax, InTMC,
                          ActGrossSales, AdjGrossSales, TaxAmount, ?
                   FROM TaxRecord
                   WHERE ID = ?""",
                (reason, RecordID),
            )
            if cur.rowcount == 0:
                abort(404)
            conn.execute("DELETE FROM TaxRecord WHERE ID = ?", (RecordID,))
    finally:
        conn.close()

    return redirect(url_for("DisplayTaxRecord"))


# FOR DEVELOPMENT AND TESTING PURPOSES ONLY.
if __name__ == "__main__":
    APP.run(host="0.0.0.0", port=5500, debug=True)