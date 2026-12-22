# campy bot

A Slack bot that helps a student newsroom keep track of its production cycle. Editors type a command in Slack, and the bot reads the production spreadsheets, reminds writers about unfinished work and fills in grades.

## Commands

| Command | What it does |
|---|---|
| `/campy` | Shows help |
| `/campy notify` | Messages every writer who has incomplete assignments |
| `/campy notify 1` to `5` | Same, for one stage: 1 story ideas, 2 sources, 3 outline, 4 first draft, 5 final draft |
| `/campy grade` | Calculates grades from the production sheets and writes them to the grade sheet |
| `/campy assign` | Gives each story without a writer to whoever has the fewest unfinished stories |

## How it works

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

## Revisiting this project in 2026

I built the first version in 2024 (tagged `original-2024`). Coming back to it, these were the main problems:

- **Reminders leaked between writers.** The message was built up inside a loop, so each writer also got the reminders for everyone before them.
- **Names were matched by first name only.** Two people with the same first name could get each other's reminders, and unmatched writers were skipped silently. The bot now messages nobody when it is unsure, and tells the editor.
- **The bot said grading was done even when it failed.** Errors were printed and dropped. Now they reach the person who ran the command.
- **Perfect work could not score 100%.** The total was set too high, and the upload check skipped a column, so upload points could never be earned. Grades are now out of 90: 70 for assignments and 20 for uploads.
- **Requests were not verified.** Anyone with the server address could run commands. Requests now need a valid Slack signature, and SSL checks are back on.
- **The tests could not run.** They are replaced with tests that cover each problem above.

## Limits

- Writers are matched by name. Storing Slack ids in the sheet would be more reliable.
- Grades are saved one row at a time, so a failure partway through can leave some rows updated and others not.
- Reminders are sent before the bot replies, so a large staff could pass Slack's 3 second limit.
- Column positions are fixed, so changing the sheet layout can break the bot.
