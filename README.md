# AI Day Planner Agent

[Try the interactive demo](https://yimings996.github.io/daypanner_agent/) · [Deployment workflow](https://github.com/yimings996/daypanner_agent/actions/workflows/demo.yml)

The public demo runs entirely in the browser. On each push to main, GitHub Actions generates all 31 sample states using the Python validator and publishes the React build to GitHub Pages. No EC2 connection, login or API key is needed. The private EC2 installation runs the validator on each request.


An AI agent that connects to your Google Calendar, weather, and task list to intelligently plan your day through natural conversation. It reasons about your schedule, priorities, travel time, and weather to produce a realistic plan — and can create calendar events directly once you confirm.

The backend calls the OpenAI Responses API with six function tools. A rejected booking returns the failed constraint to the model for another proposal. Only a separate user confirmation can write to Google Calendar. Set OPENAI_API_KEY in the backend environment for live chat. OPENAI_MODEL defaults to gpt-4.1-mini. Leave the key blank for the sample day.

## Features

- chat with an AI agent to plan your day
- reads and writes to Google Calendar via OAuth
- checks weather before scheduling outdoor activities (Open-Meteo, free)
- estimates travel time between locations (OSRM, free)
- manages a personal task list with priorities, categories, and deadlines
- asks for confirmation before creating any calendar events

## Tech Stack

| Layer | Technology |
|---|---|
| LLM | OpenAI Responses API |
| Backend | FastAPI + SQLAlchemy + PostgreSQL or SQLite |
| Frontend | React + Tailwind CSS + Vite |
| Calendar | Google Calendar API (OAuth 2) |
| Weather | Open-Meteo API |
| Travel | OSRM + OpenStreetMap Nominatim |

## Project Structure

```
ai-planner-agent/
├── backend/
│   ├── main.py              # FastAPI app and routes
│   ├── config.py            # env vars and constants
│   ├── agent/
│   │   ├── orchestrator.py  # ReAct agent loop
│   │   ├── prompts.py       # system prompt
│   │   └── tools/           # calendar, weather, tasks, travel
│   ├── db/                  # SQLAlchemy models and setup
│   └── models/              # Pydantic schemas
├── frontend/
│   └── src/
│       ├── App.jsx
│       └── components/      # Chat, TaskList, CalendarSidebar
├── eval/
│   ├── scenarios.json       # 15 test scenarios
│   └── runner.py            # eval script with mocked tools
├── .env.example
├── requirements.txt
└── start.sh
```

## Setup

**1. Clone the repo**
```bash
git clone https://github.com/yimings996/daypanner_agent.git
cd daypanner_agent
```

**2. Set up environment variables**
```bash
cp .env.example .env
# fill in your OPENAI_API_KEY and Google OAuth credentials
```

To get Google OAuth credentials, create a project in [Google Cloud Console](https://console.cloud.google.com), enable the Google Calendar API, and create an OAuth 2.0 client ID with `http://localhost:8000/auth/callback` as a redirect URI.

**3. Install backend dependencies**
```bash
pip install -r requirements.txt
```

**4. Install frontend dependencies**
```bash
(cd frontend && npm ci)
```

**5. Run**
```bash
bash start.sh
```

Backend runs on `http://localhost:8000`, frontend on `http://localhost:3000`.

## Eval

The original 15 scenarios mock external tools but call OpenAI. Export OPENAI_API_KEY before running (API charges may apply).
```bash
python -m eval.runner
```

Results are saved to `eval/results/`.

## Calendar validation

The model proposes calendar operations. The backend checks each proposed creation against busy events and pending slots, then returns any violations to the model for replanning. The chat displays a separate confirmation button per change. Sending another request replaces the pending list. On confirmation the server consumes the proposal once, checks the current calendar and linked task again, and uses the proposal ID as Google's insert ID. Reads retry transient failures up to twice. A failed read blocks creation. Calendar reads and writes are separate calls, so external edits can still race a write.

- Default availability is 08:00–22:00 America/New_York. Set PLANNER_TZ, AVAILABLE_FROM and AVAILABLE_UNTIL to change it. Ambiguous or nonexistent local times require an explicit offset.
- The minimum gap on both sides is 15 minutes, increased by the proposed travel_minutes when longer. The validator does not independently calculate routes.
- Deadlines apply to linked task IDs. A date-only deadline includes that day. Free-form suggestions and unlinked events have no inferred task deadline.

### Offline checks

Use Python 3.12 with the dependencies above. No API keys are needed.

```bash
pip install pytest
python -m pytest -q
python -m eval.constraints
# Optional second run against a disposable PostgreSQL database
TEST_DATABASE_URL=postgresql://localhost/planner_test python -m pytest -q
```

On the 20 labeled candidates in eval/constraints.py, the validator accepted all 7 valid slots and rejected all 13 invalid slots, including 5 overlaps. The benchmark reports median validation time locally. These are fixed regression cases, not a measured change in live model performance.

## Docker Compose

Copy .env.example to .env, fill in the provider credentials and set POSTGRES_PASSWORD to a random hex string. Register http://localhost:8000/api/auth/callback in Google Cloud for this mode. Run `docker compose up --build` and visit http://localhost:8000. The frontend and API share one origin. PostgreSQL persists in a named volume. Existing SQLite data is not imported.

## Private ECS deployment

Use a private, single-user environment. Task and preference data are shared by the installation. Calendar credentials and pending approvals are browser-session scoped in memory and disappear on restart. Use one worker and one replica. Restrict access to the owner before exposing any route.

1. Provision an ECR repository, a private ECS service with a container named planner on port 8000, and PostgreSQL. Use an HTTPS endpoint with /healthz for health checks. Configure DATABASE_URL, OPENAI_API_KEY, GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET through ECS secrets. Set FRONTEND_URL to the HTTPS origin and GOOGLE_REDIRECT_URI to that origin plus /api/auth/callback. Register that exact callback with Google.
2. Configure a GitHub OIDC role restricted to this repository's production environment, with ECR push, ECS deployment and permission to pass the task roles. Set repository variables AWS_ROLE_ARN, AWS_REGION, ECR_REPOSITORY, ECS_CLUSTER and ECS_SERVICE. Restrict production deployments to main.
3. Run **Test and deploy** manually on main to publish and deploy. Pushes and pull requests only run tests and image smoke checks.

## Private EC2 deployment

Tested on a single Ubuntu 24.04 x86_64 EC2 instance with Docker Compose and PostgreSQL. This path is independent of the optional ECS workflow.

1. Restrict inbound SSH to your current public IP. Keep application and database ports closed. Install Docker Engine and Compose v2 on the host (`sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2` on Ubuntu). Verify the SSH host key before connecting.
2. From the repository root, run `scripts/deploy-ec2.sh ubuntu@HOST /path/to/key.pem`. The script extracts the committed tree into ~/planner, generates a database password on first use and checks the API. Keep the remote .env and database volume together across updates. Back up the database before replacing the instance.
3. Run `ssh -N -L 127.0.0.1:8000:127.0.0.1:8000 -i /path/to/key.pem ubuntu@HOST` and open http://localhost:8000 while connected. Task CRUD works without provider keys. For live chat and Calendar, set the provider variables in ~/planner/.env on the host and rerun the script. Use the Compose callback above.

Both services restart after reboot unless manually stopped. Stop the instance when idle to conserve AWS credits. Retained storage may still consume credits.

## Mock demo

Open http://localhost:8000/?demo=1 through the SSH tunnel. Without an OpenAI key the sample day opens by default for signed-out visitors. Use **My workspace** to return to your real tasks.

Try the calendar conflict, travel buffer and deadline examples in any order. The sample forecast and events are fictional. The backend recomputes each proposed time with the scheduling validator. Confirmations live in the page and reset on refresh. The demo endpoint never calls an LLM, writes to Google Calendar or accesses task data. Keep the server private because the regular workspace API remains available.

### EC2 release automation

The optional systemd timer in `deploy/` checks main every five minutes and waits for a successful push run of ci.yml for that exact commit. It builds the private app and an isolated sample app from the same revision. The sample container has no database network, provider credentials or private API routes. It listens on host loopback port 8081. Keep port 8000 private. Only forward HTTPS traffic to the sample container.

The updater expects an Ubuntu host with Docker Compose, the original ~/planner/compose.yaml and .env, and copies of deploy/compose.ec2.yaml and deploy/update.sh in ~/planner. Install the two unit files under /etc/systemd/system and enable planner-update.timer only on a trusted deployment host. Protect main and review changes before merging. The updater never installs new unit or Compose files from a release.

After container startup, the updater checks private task access, a sample conflict, and denial of the private route on the showcase. If activation fails after a previous successful automated release, it restores that release's images. This does not roll back database changes. Inspect logs with `journalctl -u planner-update.service`. Stop the timer before switching back to manual deployments.
