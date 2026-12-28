"""Google Sheets tools. Changing or deleting data needs the user's approval."""

import json
import re

from .. import config
from ..safety import wrap_untrusted
from .base import Tool

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

CELL_PATTERN = re.compile(r"^[A-Za-z]{1,3}[1-9][0-9]*$")
MAX_ROWS_SHOWN = 50

_sheet = None


def get_sheet():
    """Log in once, the first time a sheet tool is used."""
    global _sheet

    if _sheet is None:
        import gspread
        from google.oauth2.service_account import Credentials

        creds = Credentials.from_service_account_file(
            str(config.SERVICE_ACCOUNT_FILE), scopes=SCOPES
        )
        _sheet = gspread.authorize(creds).open(config.SHEET_NAME).sheet1

    return _sheet


def find_matching_rows(records, query):
    """Return the sheet row numbers whose text contains the query.

    Row 1 is the header, so the first data record is sheet row 2.
    """
    wanted = str(query).strip().lower()

    if not wanted:
        return []

    return [
        row_number
        for row_number, record in enumerate(records, start=2)
        if wanted in " ".join(str(value) for value in record.values()).lower()
    ]


def sheet_add_row(name, age, email):
    name = str(name).strip()
    email = str(email).strip()

    if not name:
        return "Error: a name is required."

    if "@" not in email:
        return "Error: that does not look like an email address."

    get_sheet().append_row([name, age, email])
    return f"Added {name} to the sheet."


def sheet_read():
    records = get_sheet().get_all_records()

    if not records:
        return "The sheet has no data rows."

    shown = records[:MAX_ROWS_SHOWN]
    text = json.dumps(shown, ensure_ascii=False)

    if len(records) > MAX_ROWS_SHOWN:
        text += f"\n(Showing the first {MAX_ROWS_SHOWN} of {len(records)} rows.)"

    return wrap_untrusted(text, "GOOGLE SHEET")


def sheet_search(query):
    records = get_sheet().get_all_records()
    rows = find_matching_rows(records, query)

    if not rows:
        return "No matching record found."

    lines = [f"Row {row}: {records[row - 2]}" for row in rows[:10]]
    return wrap_untrusted("\n".join(lines), "GOOGLE SHEET")


def sheet_update_cell(cell, value):
    cell = str(cell).strip().upper()

    if not CELL_PATTERN.match(cell):
        return "Error: the cell must look like B3."

    if cell[len(cell.rstrip("0123456789")):] == "1":
        return "Error: row 1 holds the column headers and cannot be changed."

    get_sheet().update(range_name=cell, values=[[value]])
    return f"Updated cell {cell}."


def sheet_delete_row(query):
    sheet = get_sheet()
    records = sheet.get_all_records()
    rows = find_matching_rows(records, query)

    if not rows:
        return "No matching row found."

    if len(rows) > 1:
        return (
            f"{len(rows)} rows match '{query}', so nothing was deleted. "
            "Ask the user for a more specific search (for example the full email)."
        )

    sheet.delete_rows(rows[0])
    return f"Deleted row {rows[0]}."


def _string(description):
    return {"type": "string", "description": description}


TOOLS = [
    Tool(
        name="google_sheet_add_row",
        description="Add a new person (name, age, email) to the Google Sheet.",
        func=sheet_add_row,
        parameters={
            "type": "object",
            "properties": {
                "name": _string("The person's name."),
                "age": {"type": "integer", "description": "The person's age."},
                "email": _string("The person's email address."),
            },
            "required": ["name", "age", "email"],
        },
        risky=True,
        describe=lambda name, age, email: (
            f"Add a row to the Google Sheet: {name}, {age}, {email}"
        ),
    ),
    Tool(
        name="google_sheet_read",
        description="Read all data from the Google Sheet.",
        func=sheet_read,
    ),
    Tool(
        name="google_sheet_search",
        description="Search the Google Sheet by name, email or another value.",
        func=sheet_search,
        parameters={
            "type": "object",
            "properties": {"query": _string("Text to look for.")},
            "required": ["query"],
        },
    ),
    Tool(
        name="google_sheet_update_cell",
        description="Change one cell in the Google Sheet, for example B3.",
        func=sheet_update_cell,
        parameters={
            "type": "object",
            "properties": {
                "cell": _string("The cell address, like B3."),
                "value": _string("The new value."),
            },
            "required": ["cell", "value"],
        },
        risky=True,
        describe=lambda cell, value: (
            f"Change cell {cell} in the Google Sheet to '{value}'"
        ),
    ),
    Tool(
        name="google_sheet_delete_row",
        description=(
            "Delete the one row that matches the search text. If several rows "
            "match, nothing is deleted."
        ),
        func=sheet_delete_row,
        parameters={
            "type": "object",
            "properties": {"query": _string("Text that identifies the row.")},
            "required": ["query"],
        },
        risky=True,
        describe=lambda query: (
            f"DELETE the Google Sheet row that matches '{query}' (cannot be undone)"
        ),
    ),
]
