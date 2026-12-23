from fastapi import FastAPI, Request, BackgroundTasks, HTTPException, status
import uvicorn
import time

from slack import WebClient
import requests

from googlesheets.delegation import assign_stories
from googlesheets.theeds import do_grading
from googlesheets.notification import get_incompleted
import slacks.api as slackAPI
import config

SUB_COMMAND_NOTIFY = "notify"
SUB_COMMAND_GRADE = "grade"
SUB_COMMAND_ASSIGN = "assign"

HELP_TEXT = (
    "`/campy notify <number>`: Notifies writers of incomplete assignments where <number> is:\n"
    "           0 or empty = all incomplete assignments \n"
    "           1 = story ideas \n"
    "           2 = sources \n"
    "           3 = outlines \n"
    "           4 = first draft \n"
    "           5 = final draft \n"
    "          eg. `/campy notify 2` will notify all incomplete *sources*\n"
    "`/campy grade`: Transfers grading from Seed spreadsheet\n"
    "`/campy assign`: Gives each story without a writer to whoever has the fewest unfinished stories\n"
    "`/campy`: Displays help text"
)

app = FastAPI()

def send_response(response_url: str, text: str):
    resp = requests.post(response_url, json={"text": text}, timeout=10)
    print(f'send_response(): slack replied {resp.status_code}')

def gen_results(response_url: str):
    """
        Runs grading in the background, then tells the user what really happened
    """
    start_time = time.time()
    try:
        count = do_grading()
        text = f"Grading done: updated {count} writers."
    except Exception as e:
        print(f'gen_results(): grading failed - {e!r}')
        text = "Grading failed. Some grades may not be updated, so please check the grade sheet and try again."
    print(f'gen_results(): finished in {time.time() - start_time:.1f} sec')
    send_response(response_url, text)

def grade(response_url: str, background_tasks: BackgroundTasks) -> str:
    # Slack needs a reply within 3 seconds, so grading runs after we respond
    background_tasks.add_task(gen_results, response_url)
    return "Grading started. You will get a message here when it finishes."

def send_dms(client: WebClient, messages: dict, users: dict) -> tuple:
    """
        Messages each writer. Returns how many were reached and a list of who was not.
    """
    sent = 0
    skipped = []
    for writer, mesg in messages.items():
        user_ids = users.get(writer.strip(), [])
        if not user_ids:
            skipped.append(f"{writer} (not found in Slack)")
        elif len(user_ids) > 1:
            skipped.append(f"{writer} (more than one Slack user has this name)")
        elif slackAPI.send_dm(client, user_ids[0], f"Hey <@{user_ids[0]}>, {mesg}"):
            sent += 1
        else:
            skipped.append(f"{writer} (Slack could not deliver it)")
    return sent, skipped

def send_reminder(client: WebClient, assignments: dict, users: dict) -> str:
    """
        Messages each writer about their own assignments.
        Returns a summary that names anyone who was not reached.
    """
    if not assignments:
        return "There are no incomplete assignments."

    messages = {
        writer: f"reminder that your {''.join(tasks)}. \n"
                "This is past due, so please notify your Seed as soon as you complete this assignment."
        for writer, tasks in assignments.items()
    }
    sent, skipped = send_dms(client, messages, users)
    summary = f"Sent {sent} reminder{'' if sent == 1 else 's'}."
    if skipped:
        summary += " Not reminded: " + ", ".join(skipped) + "."
    return summary

def gen_assignments(client: WebClient, response_url: str):
    """
        Assigns stories in the background, then tells each writer and the editor
    """
    try:
        users = slackAPI.get_users(client)
        assigned = assign_stories()
    except Exception as e:
        print(f'gen_assignments(): assigning failed - {e!r}')
        send_response(response_url, "Assigning failed. Please check the Seed sheet and try again.")
        return

    if not assigned:
        send_response(response_url, "Every story already has a writer.")
        return

    messages = {writer: f"you have been assigned: {', '.join(stories)}." for writer, stories in assigned.items()}
    _, skipped = send_dms(client, messages, users)
    count = sum(len(stories) for stories in assigned.values())
    text = f"Assigned {count} {'story' if count == 1 else 'stories'}:\n"
    text += "\n".join(f"{writer}: {', '.join(stories)}" for writer, stories in assigned.items())
    if skipped:
        text += "\nNot messaged: " + ", ".join(skipped) + "."
    send_response(response_url, text)

def assign(client: WebClient, response_url: str, background_tasks: BackgroundTasks) -> str:
    background_tasks.add_task(gen_assignments, client, response_url)
    return "Assigning stories. You will get a message here when it finishes."

def notify(client: WebClient, users: dict, commands: list) -> str:
    incompletes = get_incompleted(commands)
    if incompletes is None:
        return "Hi there, please select a correct option. \nUsage: \n" + HELP_TEXT
    return send_reminder(client, incompletes, users)

@app.post("/productions")
async def production_status(request: Request, background_tasks: BackgroundTasks):
    if not slackAPI.is_from_slack(await request.body(), request.headers):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Slack signature")

    data = await request.form()
    commands = (data.get('text') or '').lower().split()
    print(f'production_status(): command = {commands}')
    slack_client = slackAPI.get_slack_client()

    try:
        if commands and commands[0] == SUB_COMMAND_NOTIFY:
            text = notify(slack_client, slackAPI.get_users(slack_client), commands)
        elif commands and commands[0] == SUB_COMMAND_GRADE:
            text = grade(data.get('response_url'), background_tasks)
        elif commands and commands[0] == SUB_COMMAND_ASSIGN:
            text = assign(slack_client, data.get('response_url'), background_tasks)
        else:
            text = "Hi! Campybot is a tool to help manage the production cycle. \n" + HELP_TEXT
    except Exception as e:
        print(f"production_status(): ERROR - {e!r}")
        slack_client.chat_postMessage(channel=config.SLACK_CHANNEL_ID,
                                      text='*_There is some problem on the server, please retry later._*')
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            detail="Internal Server Error")

    # "ephemeral" means only the person who typed the command sees the reply
    return {"response_type": "ephemeral", "text": text}

@app.get("/")
@app.get("/index")
@app.get("/echo")
@app.get("/healthz")
async def root():
    return {"message": "Hello from Campy Bot"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=6888)

