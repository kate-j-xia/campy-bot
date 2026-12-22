import time
from urllib.parse import urlencode

import pytest
from fastapi.testclient import TestClient
from slack.signature import SignatureVerifier

import app as campy
import config


@pytest.fixture
def client(monkeypatch):
    """The app with the Slack client swapped for one that records messages."""
    monkeypatch.setattr(campy.slackAPI, "get_slack_client", lambda: FakeSlack())
    return TestClient(campy.app)


class FakeSlack:
    def chat_postMessage(self, **kwargs):
        return {"ok": True}

    def users_list(self):
        return type("Response", (), {"data": {"ok": True, "members": []}})()


def signed_post(client, text, secret=None, timestamp=None):
    body = urlencode({"command": "/campy", "text": text, "response_url": "https://example.com/reply"})
    timestamp = str(int(timestamp or time.time()))
    signature = SignatureVerifier(secret or config.SLACK_SIGNING_SECRET).generate_signature(
        timestamp=timestamp, body=body)
    return client.post("/productions", content=body, headers={
        "Content-Type": "application/x-www-form-urlencoded",
        "X-Slack-Request-Timestamp": timestamp,
        "X-Slack-Signature": signature,
    })


def test_signed_request_is_accepted(client):
    assert signed_post(client, "").status_code == 200


def test_unsigned_request_is_rejected(client):
    assert client.post("/productions", data={"command": "/campy"}).status_code == 401


def test_wrong_secret_is_rejected(client):
    assert signed_post(client, "", secret="wrong").status_code == 401


def test_old_request_is_rejected(client):
    assert signed_post(client, "", timestamp=time.time() - 600).status_code == 401


def test_malformed_timestamp_is_rejected(client):
    response = client.post("/productions", data={"command": "/campy"}, headers={
        "X-Slack-Request-Timestamp": "soon", "X-Slack-Signature": "v0=abc"})
    assert response.status_code == 401
