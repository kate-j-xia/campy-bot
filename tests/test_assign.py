import pytest
from fastapi.testclient import TestClient

import app as campy
from tests.test_reminders import FakeSlack, member
from tests.test_requests import signed_post


@pytest.fixture
def assign(monkeypatch):
    """Sends /campy assign and returns the first reply, the later reply and the messages sent."""
    def run(assign_stories):
        slack, replies = FakeSlack([member("U1", "Alex")]), []
        monkeypatch.setattr(campy.slackAPI, "get_slack_client", lambda: slack)
        monkeypatch.setattr(campy, "assign_stories", assign_stories)
        monkeypatch.setattr(campy, "send_response", lambda url, text: replies.append(text))
        first = signed_post(TestClient(campy.app), "assign").json()["text"]
        assert len(replies) == 1
        return first, replies[0], slack.sent
    return run


def test_writers_are_messaged_and_the_editor_gets_a_summary(assign):
    first, reply, sent = assign(lambda: {"alex": ["News story _a_", "Arts story _b_"], "sam": ["News story _c_"]})
    assert first.startswith("Assigning stories")
    assert sent == {"U1": "Hey <@U1>, you have been assigned: News story _a_, Arts story _b_."}
    assert reply.startswith("Assigned 3 stories:")
    assert "sam: News story _c_" in reply
    assert "Not messaged: sam (not found in Slack)." in reply


def test_nothing_to_assign(assign):
    _, reply, sent = assign(lambda: {})
    assert reply == "Every story already has a writer." and sent == {}


def test_failure_is_reported_and_nobody_is_messaged(assign):
    def fail():
        raise RuntimeError("sheet is down")
    _, reply, sent = assign(fail)
    assert reply.startswith("Assigning failed") and sent == {}
