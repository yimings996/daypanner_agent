# AI Day Planner Agent

An AI agent that connects to your Google Calendar, weather, and task list to intelligently plan your day through natural conversation. It reasons about your schedule, priorities, travel time, and weather to produce a realistic plan — and can create calendar events directly once you confirm.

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
| LLM | Anthropic Claude API |
| Backend | FastAPI + SQLAlchemy + SQLite |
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
# fill in your ANTHROPIC_API_KEY and Google OAuth credentials
```

To get Google OAuth credentials, create a project in [Google Cloud Console](https://console.cloud.google.com), enable the Google Calendar API, and create an OAuth 2.0 client ID with `http://localhost:8000/auth/callback` as a redirect URI.

**3. Install backend dependencies**
```bash
pip install -r requirements.txt
```

**4. Install frontend dependencies**
```bash
cd frontend && npm install
```

**5. Run**
```bash
./start.sh
```

Backend runs on `http://localhost:8000`, frontend on `http://localhost:3000`.

## Eval

Run the eval suite against mocked tools:
```bash
python -m eval.runner
```

Results are saved to `eval/results/`.

## How it works

The agent uses a ReAct loop — it keeps calling tools (calendar, weather, tasks, travel) until it has enough information to respond. It checks your calendar for free slots before proposing a plan, factors in weather for outdoor activities, adds travel buffers between locations, and always asks for confirmation before writing anything to your calendar.
