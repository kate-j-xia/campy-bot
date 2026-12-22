# from flask import Flask
from fastapi import FastAPI, Request, Response, BackgroundTasks, HTTPException, status
# from fastapi.responses import JSONResponse
import uvicorn
import time

from slack import WebClient
import requests
import json

# from slackeventsapi import SlackEventAdapter

from googlesheets.theeds import do_grading
from googlesheets.notification import get_incompleted
import slacks.api as slackAPI
import config

SUB_COMMAND_NOTIFY = "notify"
SUB_COMMAND_GRADE = "grade"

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

def send_reminder(client: WebClient, assignments: dict, users: dict) -> str:
    """
        Messages each writer about their own assignments.
        Returns a summary that names anyone who was not reached.
    """
    if not assignments:
        return "There are no incomplete assignments."

    sent = 0
    skipped = []
    for writer, tasks in assignments.items():
        user_ids = users.get(writer.strip(), [])
        if not user_ids:
            skipped.append(f"{writer} (not found in Slack)")
        elif len(user_ids) > 1:
            skipped.append(f"{writer} (more than one Slack user has this name)")
        else:
            mesg = f"Hey <@{user_ids[0]}>, reminder that your {''.join(tasks)}. \n" \
                "This is past due, so please notify your Seed as soon as you complete this assignment."
            if slackAPI.send_dm(client, user_ids[0], mesg):
                sent += 1
            else:
                skipped.append(f"{writer} (Slack could not deliver it)")

    summary = f"Sent {sent} reminder{'' if sent == 1 else 's'}."
    if skipped:
        summary += " Not reminded: " + ", ".join(skipped) + "."
    return summary

def notify(client: WebClient, users, commands):
    incompletes = get_incompleted(commands)
    if incompletes is None:
        header = "Hi there, please select a correct option. \nUsage: \n"
        display_help(client, header)
        return
    # print(f'notify(): send following reminders - {incompletes}')
    send_reminder(client, incompletes, users)

def display_help(slack_client: WebClient, header=None):
    if header is None or header == "":
        header = "Hi! Campybot is a tool to help manage the production cycle. \n"
    help_text =  header + \
            "`/campy notify <number>`: Notifies writers of incomplete assignemnts where <number> is:\n" \
            "           0 or empty = all incompleted assignments \n" \
            "           1 = story ideas \n" \
            "           2 = sources \n" \
            "           3 = outlines \n" \
            "           4 = first draft \n" \
            "           5 = final draft \n" \
            "          eg. `/campy notify 2` will notify all incompleted *sources*\n" \
            "`/campy grade`: Transfers grading from Seed spreadsheet\n" + \
            "`/campy`: Displays help text"
    slack_client.chat_postMessage(channel=config.SLACK_CHANNEL_ID, 
                                  text=f'{help_text}')

def process_commands(slack_client: WebClient, text: str) -> list:
    if text is None or text == "":
        # print("process_commands(): no sub_command, show Help")
        display_help(slack_client)
        return 
    
    sub_commands = text.lower().split()
    print(f'process_commands(): {sub_commands}')
    return sub_commands

@app.post("/productions")
async def production_status(request: Request, background_tasks: BackgroundTasks):
    if not slackAPI.is_from_slack(await request.body(), request.headers):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Slack signature")

    try:
        slack_client = slackAPI.get_slack_client()
        print("production_status(): Got a campy request... ")
        
        users = slackAPI.get_users(slack_client)
        
        # headers = request.headers
        # print(f'production_status(): headers = {headers}')
        data = await request.form()
        
        print(f'production_status(): formData = {data}')
        if data is not None and data.get('command') == config.SLACK_COMMAND:        
            text = data.get('text')
            response_url = data.get('response_url')
            # user_id = data.get('user_id')
            channel_id = data.get('channel_id')
            print(f'production_status(): command = {text} in channel {channel_id}')
            sub_commands = process_commands(slack_client, text)
            if sub_commands is None or len(sub_commands) == 0:
                return
            if sub_commands[0] == SUB_COMMAND_NOTIFY:
                print(f'production_status(): notify... {sub_commands}')
                notify(slack_client, users, sub_commands)
            elif sub_commands[0] == SUB_COMMAND_GRADE:
                print(f'production_status(): grading...')
                grade(response_url, background_tasks)
        # return with an empty body to prevent `null`
        # return JSONResponse(content={})  
        response = {            
            "response_type": "ephemeral",  # This ensures the response is visible only to the user
            "text": "Notification sent."  # An empty string prevents `null` from showing
        }
        return Response(json.dumps(response), media_type="application/json")
        
    except HTTPException as exc:
        print(f'production_status(): HTTPException - {exc.status_code} {exc.detail}')
        # slack_client.chat_postMessage(channel=CHANNEL_ID_CAMPY, 
        #                              text=f'Something wrong happened on Slack, please contact admin.')
        raise exc
    except Exception as e:        
        print(f"production_status(): ERROR - {e}")
        slack_client.chat_postMessage(channel=config.SLACK_CHANNEL_ID, 
                                      text=f'*_There is some problem on the server, please retry later._*')
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
                            detail="Internal Server Error")
        

@app.get("/")
@app.get("/index")
@app.get("/echo")
@app.get("/healthz")
async def root():
    return {"message": "Hello from Campy Bot"}

# @app.route('/')
# @app.route('/index')
# def index():   
#     return 'Hello from Campy Bot'

if __name__ == "__main__":
    # app.run(debug=True)
    uvicorn.run(app, host="0.0.0.0", port=6888)


