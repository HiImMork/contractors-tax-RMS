from db_conn import fetch, init
import calendar
from io import BytesIO
from flask import Flask as fsk, render_template, request, redirect, abort, url_for, jsonify, send_file
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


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

# ---------------------------------------------------------------------------
# Reports Generation
# Every report is a list of the matching records with a total row. The on-screen preview
# (JSON) and the Excel file are both built from buildReport(), so they can't disagree.
# ---------------------------------------------------------------------------

# Report types shown in the selector. "filters" lists the inputs each report needs.
REPORTS = {
    "year":    {"label": "Per Year",    "filters": ["year"]},
    "quarter": {"label": "Per Quarter", "filters": ["year", "quarter"]},
    "month":   {"label": "Per Month",   "filters": ["year", "month"]},
    "all":     {"label": "All Records", "filters": []},
}
MONTH_NAMES = calendar.month_name[1:]  # January ... December

# Columns of every report: (key, header, type)
REPORT_COLUMNS = (
    ("taxpayer", "Taxpayer's Name",      "text"),
    ("date",     "Date Assessed",        "date"),
    ("taxType",  "Type of Tax",          "text"),
    ("inTmc",    "In TMC",               "text"),
    ("actual",   "Actual Gross Sales",   "money"),
    ("adjusted", "Adjusted Gross Sales", "money"),
    ("tax",      "Tax Amount",           "money"),
)
MONEY_KEYS = [key for key, _, kind in REPORT_COLUMNS if kind == "money"]

# SQL for the date filters. These are constants, never user input; the values are bound as parameters.
# Dates are stored as YYYY-MM-DD (older rows may also carry a time); strftime reads both.
YEAR_EXPR = "strftime('%Y', DateAssessed)"
QUARTER_EXPR = "(CAST(strftime('%m', DateAssessed) AS INTEGER) + 2) / 3"
MONTH_EXPR = "CAST(strftime('%m', DateAssessed) AS INTEGER)"


def fetchRecords(conn, year=None, quarter=None, month=None):
    """The records for the given period, oldest first. With no filters this is every record."""
    conditions, params = [], []
    if year is not None:
        conditions.append(f"{YEAR_EXPR} = ?")
        params.append(f"{year:04d}")
    if quarter is not None:
        conditions.append(f"{QUARTER_EXPR} = ?")
        params.append(quarter)
    if month is not None:
        conditions.append(f"{MONTH_EXPR} = ?")
        params.append(month)
    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    return conn.execute(f"""
        SELECT TaxpayerName, DateAssessed, TypeofTax, InTMC,
               ActGrossSales, AdjGrossSales, TaxAmount
        FROM TaxRecord
        {where}
        ORDER BY DateAssessed, ID
    """, params).fetchall()


def buildReport(conn, report_type, year=None, quarter=None, month=None):
    """Builds one report as a plain dict (title, scope, columns, rows, totals)."""
    records = fetchRecords(conn, year, quarter, month)

    rows = [{
        "taxpayer": rec["TaxpayerName"],
        "date": str(rec["DateAssessed"])[:10],
        "taxType": rec["TypeofTax"],
        "inTmc": "Yes" if rec["InTMC"] else "No",
        "actual": round(float(rec["ActGrossSales"]), 2),
        "adjusted": round(float(rec["AdjGrossSales"]), 2),
        "tax": round(float(rec["TaxAmount"]), 2),
    } for rec in records]

    # Decimal, so cents never drift when many rows are added up
    totals = {key: float(sum((Decimal(str(row[key])) for row in rows), Decimal("0")))
              for key in MONEY_KEYS}

    if report_type == "year":
        scope, file_tag = f"Year {year}", f"{year}"
    elif report_type == "quarter":
        scope, file_tag = f"Q{quarter} {year}", f"{year}-Q{quarter}"
    elif report_type == "month":
        scope, file_tag = f"{MONTH_NAMES[month - 1]} {year}", f"{year}-{month:02d}"
    else:
        scope, file_tag = "All records", "all"

    return {
        "type": report_type,
        "title": REPORTS[report_type]["label"],
        "scope": scope,
        "fileTag": file_tag,
        "count": len(rows),
        "columns": [{"key": k, "header": h, "type": t} for k, h, t in REPORT_COLUMNS],
        "rows": rows,
        "totals": totals,
    }


def intParam(name, low, high):
    """Reads a whole number from the query string, or stops with a 400 if it is missing or out of range."""
    raw = request.args.get(name, "").strip()
    if not (raw.isascii() and raw.isdecimal() and low <= int(raw) <= high):
        abort(400, f"Invalid {name}")
    return int(raw)


def loadReport():
    """Reads the report type and period from the query string, validates them and
    returns the report. Shared by the preview and the Excel download."""
    report_type = request.args.get("type", "")
    if report_type not in REPORTS:
        abort(400, "Unknown report type")

    filters = REPORTS[report_type]["filters"]
    year = intParam("year", 1900, 9999) if "year" in filters else None
    quarter = intParam("quarter", 1, 4) if "quarter" in filters else None
    month = intParam("month", 1, 12) if "month" in filters else None

    conn = fetch()
    try:
        return buildReport(conn, report_type, year, quarter, month)
    finally:
        conn.close()


def toExcelDate(text):
    """A real date for Excel (so it can sort and filter), or the original text if it isn't one."""
    try:
        return date.fromisoformat(text)
    except ValueError:
        return text


def buildWorkbook(report):
    """Turns a report into an .xlsx workbook (openpyxl). Totals are SUM formulas, so the
    sheet stays correct if someone edits a row. Excel calculates them when it opens the file."""
    FONT = "Arial"
    MONEY_FORMAT = '"₱"#,##0.00;("₱"#,##0.00);"-"'
    WIDTHS = {"taxpayer": 30, "date": 16, "taxType": 16, "inTmc": 10,
              "actual": 22, "adjusted": 22, "tax": 18}

    wb = Workbook()
    ws = wb.active
    ws.title = report["title"]
    columns = report["columns"]

    ws["A1"] = f"Tax Report: {report['title']}"
    ws["A1"].font = Font(name=FONT, size=14, bold=True)
    ws["A2"] = f"{report['scope']}, {report['count']} record{'s' if report['count'] != 1 else ''}"
    ws["A3"] = f"Generated {date.today().isoformat()}"
    for ref in ("A2", "A3"):
        ws[ref].font = Font(name=FONT, size=10)

    header_row = 5
    thin = Side(style="thin")
    header_fill = PatternFill("solid", fgColor="D9E1F2")
    for i, col in enumerate(columns, start=1):
        cell = ws.cell(row=header_row, column=i, value=col["header"])
        cell.font = Font(name=FONT, size=10, bold=True)
        cell.fill = header_fill
        cell.border = Border(bottom=thin)
        cell.alignment = Alignment(horizontal="right" if col["type"] == "money" else "left",
                                   vertical="center", wrap_text=True)

    first = header_row + 1
    for r, row in enumerate(report["rows"], start=first):
        for i, col in enumerate(columns, start=1):
            value = row[col["key"]]
            if col["type"] == "date":
                value = toExcelDate(value)
            cell = ws.cell(row=r, column=i, value=value)
            cell.font = Font(name=FONT, size=10)
            if col["type"] == "money":
                cell.number_format = MONEY_FORMAT
            else:
                cell.alignment = Alignment(horizontal="left")
            if col["type"] == "date" and not isinstance(value, str):
                cell.number_format = "yyyy-mm-dd"

    if report["rows"]:
        last = first + len(report["rows"]) - 1
        total_row = last + 1
        for i, col in enumerate(columns, start=1):
            cell = ws.cell(row=total_row, column=i)
            if i == 1:
                cell.value = "Total"
            elif col["type"] == "money":
                letter = get_column_letter(i)
                cell.value = f"=SUM({letter}{first}:{letter}{last})"
                cell.number_format = MONEY_FORMAT
                cell.alignment = Alignment(horizontal="right")
            cell.font = Font(name=FONT, size=10, bold=True)
            cell.border = Border(top=thin)
        next_row = total_row + 1
    else:
        ws.cell(row=first, column=1, value="No records found.").font = Font(name=FONT, size=10, italic=True)
        next_row = first + 1

    # Notes: where the numbers come from and the rule behind the adjusted amount
    factor = f"{OUTSIDE_TMC_FACTOR * 100:f}".rstrip("0").rstrip(".")
    notes = [
        "Source: Tax Records (TaxRecord table). Records are listed oldest first by date assessed.",
        f"Adjusted gross sales equal the actual gross sales for records inside TMC, "
        f"and {factor}% of the actual gross sales for records outside TMC.",
    ]
    for offset, text in enumerate(notes, start=1):
        ws.cell(row=next_row + offset, column=1, value=text).font = Font(name=FONT, size=9, italic=True)

    for i, col in enumerate(columns, start=1):
        ws.column_dimensions[get_column_letter(i)].width = WIDTHS[col["key"]]
    ws.freeze_panes = ws.cell(row=first, column=1)
    wb.calculation.fullCalcOnLoad = True  # make sure Excel calculates the totals when opening

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


# Page with the report selector and the preview. Nothing is generated until the user asks.
@APP.route("/reportsGeneration")
def generateReport():
    return render_template(
        "reportsGeneration.html",
        pageTitle="Reports Generation",
        reports=REPORTS,
        months=MONTH_NAMES,
    )


# Report data for the on-screen preview
@APP.route("/reportsGeneration/data")
def reportData():
    return jsonify(loadReport())


# The same report, downloaded as an .xlsx file
@APP.route("/reportsGeneration/export")
def reportExport():
    report = loadReport()
    filename = f"tax_report_{report['type']}_{report['fileTag']}_{date.today().isoformat()}.xlsx"
    return send_file(
        buildWorkbook(report),
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

# FOR DEVELOPMENT AND TESTING PURPOSES ONLY.
if __name__ == "__main__":
    APP.run(host="0.0.0.0", port=5500, debug=True)