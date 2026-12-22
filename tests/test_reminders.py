import pytest

import app as campy
import slacks.api as slack_api


def member(id, first, real=None, **extra):
    return {"id": id, "profile": {"first_name": first, "real_name": real or first}, **extra}


class FakeSlack:
    def __init__(self, members, fail_for=()):
        self.members, self.fail_for, self.sent = members, fail_for, {}

    def users_list(self):
        return type("Response", (), {"data": {"ok": True, "members": self.members}})()

    def conversations_open(self, users):
        if users in self.fail_for:
            raise RuntimeError("cannot open conversation")
        return {"channel": {"id": users}}

    def chat_postMessage(self, channel, text):
        self.sent[channel] = text


def remind(slack, assignments):
    return campy.send_reminder(slack, assignments, slack_api.get_users(slack))


def test_each_writer_only_sees_their_own_reminder():
    slack = FakeSlack([member("U1", "Alex"), member("U2", "Sam")])
    remind(slack, {"alex": ["outline is incomplete"], "sam": ["final draft is incomplete"]})
    assert "outline" in slack.sent["U1"] and "final draft" not in slack.sent["U1"]
    assert "final draft" in slack.sent["U2"] and "outline" not in slack.sent["U2"]


def test_shared_first_name_is_flagged_and_nobody_is_messaged():
    slack = FakeSlack([member("U1", "Alex", "Alex Kim"), member("U2", "Alex", "Alex Lee")])
    result = remind(slack, {"alex": ["outline is incomplete"]})
    assert slack.sent == {}
    assert "alex (more than one Slack user has this name)" in result


def test_full_name_settles_a_shared_first_name():
    slack = FakeSlack([member("U1", "Alex", "Alex Kim"), member("U2", "Alex", "Alex Lee")])
    remind(slack, {"alex lee": ["outline is incomplete"]})
    assert list(slack.sent) == ["U2"]


def test_unknown_writer_is_flagged():
    result = remind(FakeSlack([member("U1", "Alex")]), {"sam": ["outline is incomplete"]})
    assert "sam (not found in Slack)" in result


def test_failed_message_is_flagged():
    result = remind(FakeSlack([member("U1", "Alex")], fail_for=["U1"]), {"alex": ["outline is incomplete"]})
    assert "Sent 0 reminders" in result and "alex (Slack could not deliver it)" in result


def test_bots_and_deactivated_accounts_are_ignored():
    slack = FakeSlack([
        member("U1", "Alex"), member("U2", "Alex", deleted=True), member("B1", "Alex", is_bot=True),
        {"id": "U3", "profile": {}},
    ])
    assert remind(slack, {"alex": ["outline is incomplete"]}) == "Sent 1 reminder."


def test_nothing_to_send():
    assert remind(FakeSlack([]), {}) == "There are no incomplete assignments."
