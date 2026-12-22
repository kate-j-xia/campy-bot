import pytest
from fastapi.testclient import TestClient
from googleapiclient.errors import HttpError

import app as campy
from googlesheets import theeds, utils

ROSTER = [["Kim", "Alex", "Alex"], ["Lee", "Sam", "Sam"]]
COMPLETIONS = [["Alex", "Seed", "Complete", "Complete", "Complete", "Complete", "Complete"]]


class FakeSheets:
    """Stands in for the Google Sheets service: ranges in, saved values out."""

    def __init__(self, ranges, fail_on=None):
        self.ranges, self.fail_on, self.saved = ranges, fail_on, {}

    def values(self):
        return self

    def get(self, spreadsheetId, range):
        return self._request("read", {"values": self.ranges.get(range, [])})

    def update(self, spreadsheetId, range, valueInputOption, body):
        return self._request("write", {"updatedCells": 2}, lambda: self.saved.update({range: body["values"]}))

    def _request(self, kind, result, action=lambda: None):
        def execute():
            if self.fail_on == kind:
                raise HttpError(type("Response", (), {"status": 403, "reason": "Forbidden"})(), b"{}")
            action()
            return result
        return type("Request", (), {"execute": staticmethod(execute)})()


@pytest.fixture
def grade(monkeypatch):
    """Runs a grading task and returns (message sent to the user, sheets)."""
    def run(roster=ROSTER, fail_on=None):
        sheets = FakeSheets({
            theeds.GRADES_RANGE_NAME: roster,
            theeds.COMPLETION_RANGE_NAME: COMPLETIONS,
        }, fail_on)
        replies = []
        monkeypatch.setattr(utils, "get_sheet", lambda: sheets)
        monkeypatch.setattr(campy, "send_response", lambda url, text: replies.append(text))
        campy.gen_results("https://example.com/reply")
        assert len(replies) == 1
        return replies[0], sheets
    return run


def test_success_reports_how_many_were_graded(grade):
    message, sheets = grade()
    assert message == "Grading done: updated 2 writers."
    assert sheets.saved == {"E4:F4": [[70 / 160 * 100, 70]], "E5:F5": [[0, 0]]}


@pytest.mark.parametrize("fail_on", ["read", "write"])
def test_google_error_is_reported_as_failure(grade, fail_on):
    message, _ = grade(fail_on=fail_on)
    assert message.startswith("Grading failed")


def test_empty_grade_sheet_is_reported_as_failure(grade):
    message, _ = grade(roster=[])
    assert message.startswith("Grading failed")


def test_status_page_no_longer_claims_grading_is_done():
    assert TestClient(campy.app).get("/productions").status_code == 405


def test_grading_reads_the_sheets_named_in_config(monkeypatch):
    import config
    read = []
    monkeypatch.setattr(utils, "get_sheet_values", lambda sheet_id, name: read.append(sheet_id) or [["Writer", "", ""]])
    theeds.do_grading()
    assert read == [config.GRADES_SHEET_ID, config.COMPLETION_SHEET_ID, config.UPLOADS_SHEET_ID]
