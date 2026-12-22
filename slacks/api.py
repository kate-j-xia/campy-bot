from slack import WebClient
from slack.signature import SignatureVerifier
import config

# Slack Bot User OAuth Token
SLACK_CLIENT_TOKEN = config.SLACK_CLIENT_TOKEN

def get_slack_client():
    return WebClient(token=SLACK_CLIENT_TOKEN)

def is_from_slack(body: bytes, headers) -> bool:
    """
        Checks that a request was signed by Slack within the last 5 minutes
    """
    try:
        return SignatureVerifier(config.SLACK_SIGNING_SECRET).is_valid_request(body, dict(headers))
    except ValueError:  # malformed timestamp or body
        return False

def get_users(client: WebClient) -> dict:
    """
        Maps each lowercase first name and full name to the ids of everyone who has it
    """
    users = {}
    for user in client.users_list().data.get('members') or []:
        if user.get('deleted') or user.get('is_bot'):
            continue
        profile = user.get('profile', {})
        names = {(profile.get(key) or '').strip().lower() for key in ('first_name', 'real_name')}
        for name in names - {''}:
            users.setdefault(name, []).append(user['id'])
    return users

def send_dm(client: WebClient, user_id: str, message: str) -> bool:
    """
        Sends a direct message to a slack user. Returns whether it was delivered.
    """    
    try:
        response = client.conversations_open(users=user_id)
        channel_id = response['channel']['id']

        client.chat_postMessage(channel=channel_id, text=message)
        print(f'send_dm(): user_id = {user_id}, channel_id = {channel_id} DM sent.')
        return True
    except Exception as e:
        print(f'send_dm(): Error sending DM - {e}')
        return False
