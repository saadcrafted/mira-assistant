import pytest

from helpers import FakeSheet
from mira.tools import sheets

RECORDS = [
    {"Name": "Ali", "Age": 30, "Email": "ali@example.com"},
    {"Name": "Sara", "Age": 25, "Email": "sara@example.com"},
    {"Name": "Ali Khan", "Age": 41, "Email": "alik@example.com"},
]


@pytest.fixture
def sheet(monkeypatch):
    fake = FakeSheet([dict(r) for r in RECORDS])
    monkeypatch.setattr(sheets, "get_sheet", lambda: fake)
    return fake


def test_find_rows_starts_at_row_two():
    assert sheets.find_matching_rows(RECORDS, "sara") == [3]


def test_find_rows_ignores_case_and_matches_all():
    assert sheets.find_matching_rows(RECORDS, "ALI") == [2, 4]


def test_find_rows_empty_query_matches_nothing():
    assert sheets.find_matching_rows(RECORDS, "  ") == []


def test_add_row(sheet):
    assert "Added" in sheets.sheet_add_row("Zed", 20, "zed@example.com")
    assert sheet.appended == [["Zed", 20, "zed@example.com"]]


def test_add_row_rejects_bad_email(sheet):
    assert sheets.sheet_add_row("Zed", 20, "not-an-email").startswith("Error")
    assert sheet.appended == []


def test_add_row_rejects_empty_name(sheet):
    assert sheets.sheet_add_row("  ", 20, "a@b.com").startswith("Error")


def test_read_is_marked_untrusted(sheet):
    assert sheets.sheet_read().startswith("<<<UNTRUSTED GOOGLE SHEET START>>>")


def test_read_empty_sheet(monkeypatch):
    monkeypatch.setattr(sheets, "get_sheet", lambda: FakeSheet([]))
    assert "no data" in sheets.sheet_read()


def test_search_reports_row_numbers(sheet):
    result = sheets.sheet_search("sara")
    assert "Row 3" in result


def test_search_no_match(sheet):
    assert sheets.sheet_search("nobody") == "No matching record found."


def test_update_cell(sheet):
    assert "Updated" in sheets.sheet_update_cell("b3", "99")
    assert sheet.updated == [("B3", [["99"]])]


@pytest.mark.parametrize("cell", ["", "3B", "B", "B0", "A1:B2", "hello world"])
def test_update_rejects_bad_cells(sheet, cell):
    assert sheets.sheet_update_cell(cell, "x").startswith("Error")
    assert sheet.updated == []


def test_update_refuses_header_row(sheet):
    assert "header" in sheets.sheet_update_cell("A1", "oops")
    assert sheet.updated == []


def test_delete_unique_match(sheet):
    assert "Deleted row 3" in sheets.sheet_delete_row("sara")
    assert sheet.deleted == [3]


def test_delete_refuses_when_several_rows_match(sheet):
    result = sheets.sheet_delete_row("ali")
    assert "nothing was deleted" in result
    assert sheet.deleted == []


def test_delete_no_match(sheet):
    assert sheets.sheet_delete_row("nobody") == "No matching row found."
    assert sheet.deleted == []
