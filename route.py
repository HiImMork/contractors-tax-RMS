from db_conn import fetch, init
import calendar
from io import BytesIO
from flask import Flask as fsk, render_template, request, redirect, abort, url_for, jsonify, send_file
from datetime import date
from decimal import  Decimal, InvalidOperation, ROUND_HALF_UP
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

APP = fsk(__name__)
init()

EXCESS_THRESHOLD = float(2000000) # Threshold for those exceeding the max upper end of the tax bracket
BASE_EXCESS_TAX = float("22960") # Base excess tax for 
EXCESS_RATE = float("0.9075") * float("0.01")
OUTSIDE_TMC_FACTOR = float(0.75) # This is required for contractors/taxpayers who are based outside of Trece Martires City and has business permit from another city/municipality.
TAX_TYPES = ("Contractor's Tax", "Building Tax")

# Tax brackets for those taxpayers who have less than 2,000,000 (actual) gross sales.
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

# For the printable order of payment.
PRINT_TAX_LABELS = {
    "Contractor's Tax": "Contractor's Business Tax",
    "Building Tax": "Contractor's Business Tax (for building)",
}

def reformatFloat(value):
    return value.quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
    
# Actual tax computation. If lower than threshold, refer to tax bracket.
def computeTax(gross_sales) -> float:
    gs = float(str(gross_sales))
    if gs < 0:
        raise ValueError("Gross sales cannot be negative")
    if gs >= EXCESS_THRESHOLD:
        tax = BASE_EXCESS_TAX + (gs - EXCESS_THRESHOLD) * EXCESS_RATE
        # return tax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return reformatFloat(tax)
    for lower, upper, tax in TAX_BRACKET:
        if lower <= gs < upper:
            return float(tax)


def taxConfig():
    return {
        "brackets": [[lower, upper, tax] for lower, upper, tax in TAX_BRACKET],
        "threshold": float(EXCESS_THRESHOLD),
        "base": float(BASE_EXCESS_TAX),
        "rate": float(EXCESS_RATE),
        "outsideNumerator": OUTSIDE_TMC_FACTOR.as_integer_ratio()[0],
        "outsideDenominator": OUTSIDE_TMC_FACTOR.as_integer_ratio()[1],
    }

# Add comma(,) group digits in numbers stored as money
def parseMoney(raw, field):
    try:
        value = Decimal((raw or "").replace(",", "").strip())
    except InvalidOperation :
        abort(400, f"Invalid amount for {field}")
    if not value.is_finite() or value < 0:
        abort(400, f"Invalid amount for {field}")
    return reformatFloat(value)

# Gets value from the database and insert it in the fields
def parseRecordForm():
    taxpayer = request.form.get("TaxpayerName", "").strip()
    tax_type = request.form.get("TypeofTax", "").strip()
    project_description = request.form.get("ProjectDescription", "").strip()
    if not taxpayer:
        abort(400, "Please enter the name of taxpayer.")
    if tax_type not in TAX_TYPES:
        abort(400, "Invalid type of tax")

    try:
        date_assessed = date.fromisoformat(request.form.get("DateAssessed", ""))
    except ValueError:
        abort(400, "Please enter a valid date. No time travellers allowed here.")

    in_tmc = 1 if request.form.get("InTMC") else 0
    actual = parseMoney(request.form.get("ActGrossSales"), "Actual Gross Sales")
    if in_tmc:
        adjusted = actual
    else:
        adjusted = reformatFloat(actual * OUTSIDE_TMC_FACTOR)
    tax = computeTax(adjusted)

    return (
        taxpayer,
        date_assessed.isoformat(),
        tax_type,
        in_tmc,
        # Store valeus below as float so it's parsable by sqlite3
        float(actual), 
        float(adjusted),
        float(tax),
        project_description
    )

# Displays Tax Record page. 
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
        "taxRecord.html",
        TaxRecord=TaxRecord,
        pageTitle="Tax Records",
        RecordCount=len(TaxRecord),
        tax_config=taxConfig(),
        tax_types=TAX_TYPES,
    )

# Insert values into TaxRecords table as new record
@APP.route("/records/add", methods=["POST"])
def AddRecord():
    values = parseRecordForm()
    conn = fetch()
    try:
        with conn:
            conn.execute(
                """INSERT INTO TaxRecord
                   (TaxpayerName, DateAssessed, TypeofTax, InTMC,
                    ActGrossSales, AdjGrossSales, TaxAmount, ProjectDescription)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                values,
            )
    finally:
        conn.close()
    return redirect(url_for("DisplayTaxRecord"))

# Insert values into existing record in TaxRecords table overwriting old values.
@APP.route("/records/<int:RecordID>/edit", methods=["POST"])
def EditRecord(RecordID):
    values = parseRecordForm()
    conn = fetch()
    try:
        with conn:
            cur = conn.execute(
                """UPDATE TaxRecord
                   SET TaxpayerName = ?, DateAssessed = ?, TypeofTax = ?, InTMC = ?,
                       ActGrossSales = ?, AdjGrossSales = ?, TaxAmount = ?, ProjectDescription = ?
                   WHERE ID = ?""",
                values + (RecordID,),
            )
            if cur.rowcount == 0:
                abort(404, "No record found.")
    finally:
        conn.close()

    return redirect(url_for("DisplayTaxRecord"))

# Delete Record
@APP.route("/records/<int:RecordID>/delete", methods=["POST"])
def DeleteRecord(RecordID):
    reason = request.form.get("DeleteReason", "").strip()
    if not reason:
        abort(400, "Cannot delete record. Please provide a reason for deletion.")
    conn = fetch()
    try:
        with conn:
            cur = conn.execute(
                """INSERT INTO ArchivedRecords
                   (TaxRecordID, TaxpayerName, DateAssessed, TypeofTax, InTMC,
                    ActGrossSales, AdjGrossSales, TaxAmount, DeleteReason, ProjectDescription)
                   SELECT ID, TaxpayerName, DateAssessed, TypeofTax, InTMC,
                          ActGrossSales, AdjGrossSales, TaxAmount, ProjectDescription, ?
                   FROM TaxRecord
                   WHERE ID = ?""",
                (reason, RecordID),
            )
            if cur.rowcount == 0:
                abort(404, "Cannot delete record. Record not found")
            conn.execute("DELETE FROM TaxRecord WHERE ID = ?", (RecordID,))
    finally:
        conn.close()

    return redirect(url_for("DisplayTaxRecord"))

# Formats tax amount to Philippine Peso (₱) for printing
def peso(value):
    amount = reformatFloat(Decimal(str(value)))
    return f"₱\u00a0{amount:,.2f}"

# Reformats date value to MMMM DD, YYY or the standard date format used in the Philippines.
def longDate(text):
    try:
        d = date.fromisoformat(str(text)[:10])
    except ValueError:
        return str(text)
    return f"{calendar.month_name[d.month]} {d.day}, {d.year}"

# Changes the label displayed in the order of payment
def printTaxLabel(stored):
    return PRINT_TAX_LABELS.get(stored, stored)

# Route for the printable order of payment.
# This must be printed on an A5 piece of paper. HINT: A5 is roughly half of an A4 paper cross-wise or 148mm.
@APP.route("/records/<int:RecordID>/order-of-payment")
def OrderOfPayment(RecordID):
    conn = fetch()
    try:
        record = conn.execute(
            """SELECT TaxpayerName, DateAssessed, TypeofTax,
                      ActGrossSales, AdjGrossSales, TaxAmount
               FROM TaxRecord
               WHERE ID = ?""",
            (RecordID,),
        ).fetchone()
    finally:
        conn.close()

    if record is None:
        abort(404, "No record found in the database. Please make sure that the record exists. \n\n\n Please do not manually enter the ID in the address bar.")

    return render_template(
        "orderOfPayment.html",
        pageTitle="Order of Payment",
        taxpayer=record["TaxpayerName"],
        date_assessed=longDate(record["DateAssessed"]),
        tax_type=printTaxLabel(record["TypeofTax"]),
        actual=peso(record["ActGrossSales"]),
        adjusted=peso(record["AdjGrossSales"]),
        tax_amount=peso(record["TaxAmount"]),
    )

# Report types
REPORTS = {
    "year":    {"label": "Per Year",    "filters": ["year"]},
    "quarter": {"label": "Per Quarter", "filters": ["year", "quarter"]},
    "month":   {"label": "Per Month",   "filters": ["year", "month"]},
    "all":     {"label": "All Records", "filters": []},
}
MONTH_NAMES = calendar.month_name[1:]
REPORT_COLUMNS = (
    ("taxpayer", "Taxpayer's Name",      "text"),
    ("date",     "Date Assessed",        "date"),
    ("TypeofTax",  "Type of Tax",          "text"),
    ("inTmc",    "In TMC",               "text"),
    ("actual",   "Actual Gross Sales",   "money"),
    ("adjusted", "Adjusted Gross Sales", "money"),
    ("tax",      "Tax Amount",           "money"),
)
MONEY_KEYS = [key for key, _, kind in REPORT_COLUMNS if kind == "money"]
YEAR_EXPR = "strftime('%Y', DateAssessed)"
QUARTER_EXPR = "(CAST(strftime('%m', DateAssessed) AS INTEGER) + 2) / 3"
MONTH_EXPR = "CAST(strftime('%m', DateAssessed) AS INTEGER)"


def fetchRecords(conn, year=None, quarter=None, month=None):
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
               ActGrossSales, AdjGrossSales, TaxAmount, ProjectDescription
        FROM TaxRecord
        {where}
        ORDER BY DateAssessed, ID
    """, params).fetchall()


def buildReport(conn, report_type, year=None, quarter=None, month=None):
    records = fetchRecords(conn, year, quarter, month)
    rows = [{
        "taxpayer": rec["TaxpayerName"],
        "date": str(rec["DateAssessed"])[:10],
        "TypeofTax": rec["TypeofTax"],
        "inTmc": "Yes" if rec["InTMC"] else "No",
        "actual": round(float(rec["ActGrossSales"]), 2),
        "adjusted": round(float(rec["AdjGrossSales"]), 2),
        "tax": round(float(rec["TaxAmount"]), 2),
        "desc": rec["ProjectDescription"],
    } for rec in records]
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
    raw = request.args.get(name, "").strip()
    if not (raw.isascii() and raw.isdecimal() and low <= int(raw) <= high):
        abort(400, f"Invalid {name}")
    return int(raw)

def loadReport():
    report_type = request.args.get("type", "")
    if report_type not in REPORTS:
        abort(400, "Selected report type does not exist.")
    filters = REPORTS[report_type]["filters"]
    year = intParam("year", 1900, 9999) if "year" in filters else None
    quarter = intParam("quarter", 1, 4) if "quarter" in filters else None
    month = intParam("month", 1, 12) if "month" in filters else None

    conn = fetch()
    try:
        return buildReport(conn, report_type, year, quarter, month)
    finally:
        conn.close()

# Convert datevalue to text 
def toExcelDate(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        return text


def buildWorkbook(report):
    FONT = "Arial"
    MONEY_FORMAT = '"₱"#,##0.00;("₱"#,##0.00);"-"'
    WIDTHS = {"taxpayer": 30, "date": 16, "TypeofTax": 16, "inTmc": 10,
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
    wb.calculation.fullCalcOnLoad = True
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer

# Display report generation page
@APP.route("/reportsGeneration")
def generateReport():
    return render_template(
        "reportsGeneration.html",
        pageTitle="Reports Generation",
        reports=REPORTS,
        months=MONTH_NAMES,
    )

# Fetch data from db as JSON
@APP.route("/reportsGeneration/data")
def reportData():
    return jsonify(loadReport())

# Export report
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

@APP.route("/about")
def about():
    print("Welcome to the about page.")
    return render_template("about.html", pageTitle = "About")

# FOR DEVELOPMENT AND TESTING PURPOSES ONLY.
if __name__ == "__main__":
    APP.run(host="0.0.0.0", port=5500, debug=True)