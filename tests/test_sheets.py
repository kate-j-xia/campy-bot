from googlesheets import utils


class FakeSheet:
    def __init__(self, rows):
        self.rows = rows

    def values(self):
        return self

    def get(self, **kwargs):
        return self

    def execute(self):
        return {"values": self.rows}


def test_blank_and_missing_cells_become_none(monkeypatch):
    monkeypatch.setattr(utils, "get_sheet", lambda: FakeSheet([["Alex", "Done", "x"], ["Sam", ""], ["Lee"]]))
    assert utils.get_sheet_values("id", "A1:C") == [["Alex", "Done", "x"], ["Sam", None, None], ["Lee", None, None]]
