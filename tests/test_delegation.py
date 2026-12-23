import pytest

import config
from googlesheets import delegation, utils

DONE = ["Complete"] * 5


def story(name, writer=None, statuses=(None,) * 5):
    return ["News", name, writer, None, *statuses]


@pytest.fixture
def assign(monkeypatch):
    """Runs assign_stories on made-up sheets and returns the result and the saved cells."""
    def run(writers, stories):
        sheets = {
            config.GRADES_SHEET_ID: [["Writer", None, "Name"]] + [["x", None, name] for name in writers],
            config.SEED_SHEET_ID: stories,
        }
        saved = {}
        monkeypatch.setattr(utils, "get_sheet_values", lambda sheet_id, range_name: sheets[sheet_id])
        monkeypatch.setattr(utils, "update_cells", lambda sheet_id, cells: saved.update(cells))
        return delegation.assign_stories(), saved
    return run


def test_same_story_always_gets_the_same_writer():
    loads = {"alex": 0, "sam": 0, "lee": 0}
    picks = {delegation.pick_writer(delegation.build_ring(order), "News Budget", loads)
             for order in (["alex", "sam", "lee"], ["lee", "sam", "alex"])}
    assert len(picks) == 1


def test_ring_wraps_around(monkeypatch):
    monkeypatch.setattr(delegation, "get_token", lambda key: 99)
    assert delegation.pick_writer([(1, "alex"), (2, "sam")], "News Budget", {"alex": 0, "sam": 0}) == "alex"


def test_ties_do_not_always_go_to_the_same_writer():
    ring, loads = delegation.build_ring(["alex", "sam", "lee"]), {"alex": 0, "sam": 0, "lee": 0}
    assert {delegation.pick_writer(ring, f"story {i}", loads) for i in range(50)} == set(loads)


def test_stories_are_shared_evenly(assign):
    assigned, _ = assign(["Alex", "Sam", "Lee"], [story(f"story {i}") for i in range(9)])
    assert [len(stories) for stories in assigned.values()] == [3, 3, 3]


def test_busy_writers_are_skipped_but_finished_stories_do_not_count(assign):
    assigned, saved = assign(["Alex", "Sam"], [story("a", "alex "), story("b", "Sam", DONE), story("c")])
    assert assigned == {"sam": ["News story _c_"]}
    assert saved == {"C4": "Sam"}


def test_only_stories_without_a_writer_are_changed(assign):
    _, saved = assign(["Alex"], [
        ["Category", "Story", "Writer", None, *DONE], [], story(None), story("a", "Guest"), story("b")])
    assert saved == {"C6": "Alex"}


def test_tab_name_is_kept(assign, monkeypatch):
    monkeypatch.setattr(config, "SEED_RANGE_NAME", "Issue 1!A2:I")
    assert assign(["Alex"], [story("a")])[1] == {"Issue 1!C2": "Alex"}


def test_nothing_to_assign_saves_nothing(assign):
    assert assign(["Alex"], [story("a", "Alex")]) == ({}, {})


def test_no_writers_is_an_error(assign):
    with pytest.raises(ValueError):
        assign([], [story("a")])
