# campy bot

Slack bot for newspaper production cycle. Section editors use specialized commands in Slack to automate communication and progress tracking. Slack bot reads the production spreadsheets, grading status, calendar, and streamlines communication within staff.

## Basic Section Commands

| Command | What it does |
|---|---|
| `/campy` | Shows help |
| `/campy notify` | Messages every writer who has incomplete assignments |
| `/campy notify 1` to `5` | For each stage: 1 story ideas, 2 sources, 3 outline, 4 first draft, 5 final draft |
| `/campy grade` | Calculates grades from the production sheets and writes them to the grade sheet |
| `/campy assign` | Gives each story without a writer to whoever has the fewest unfinished stories |

1. Slack sends the command to a FastAPI server, which checks that the request was really signed by Slack.
2. The bot reads the production sheets through the Google Sheets API.
3. For `notify`, it matches each writer to a Slack account, messages them, and tells the editor who it could not reach.
4. For `grade`, it replies right away and grades in the background, because Slack expects an answer within 3 seconds. It sends a second message when grading finishes or fails.
5. For `assign`, it gives each story without a writer to whoever has the fewest unfinished stories. Ties are settled with a token ring, based on how Cassandra spreads data across servers.

| File | Role |
|---|---|
| `app.py` | Server and commands |
| `slacks/api.py` | Slack requests, users and messages |
| `googlesheets/notification.py` | Finds incomplete assignments |
| `googlesheets/delegation.py` | Picks writers for unassigned stories |
| `googlesheets/theeds.py` | Calculates and saves grades |
| `googlesheets/utils.py` | Reads and writes sheets |

## Setup

Needs Python 3.12.

```
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp config.example.py config.py
```

Fill in `config.py`, and save a Google service account key as `key.json`. Both files are ignored by git. The signing secret is in your Slack app's settings under Basic Information.

Run the server with `python app.py`, then point the Slack slash command to `https://<your server>/productions`.

## Tests

The tests use made-up data and do not need Slack or Google accounts.

```
pip install -r requirements-dev.txt
python -m pytest
```
