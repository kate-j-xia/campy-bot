import ssl

import slacks.api as slack_api


def test_slack_client_checks_certificates():
    context = slack_api.get_slack_client().ssl
    assert context is None or context.verify_mode == ssl.CERT_REQUIRED
