# TaskSmart

**Don't just manage tasks. Know what to do next.**

TaskSmart is an intelligent, local-first task management web application that helps people decide which task to work on next. It combines an uncluttered dashboard, persistent task storage, progress monitoring and an adaptive recommendation model.

This repository contains a reconstructed implementation based on the TaskSmart project description; it is not a copy of the original VS Code source.

## Problem statement

Traditional to-do lists store tasks but leave users with the difficult decision of which task deserves their attention first. TaskSmart aims to reduce that decision burden by ranking unfinished tasks using their importance, deadline urgency and estimated duration, then learning from explicit user preferences.

## Main features

- Add, edit, delete, complete and reopen tasks.
- Set a priority level, an optional due date, a time estimate and notes.
- Get an explainable next-task recommendation and provide feedback.
- Track task totals, completion percentage and remaining workload.
- Search tasks and filter pending or completed work.
- Save tasks and preference weights across application restarts with SQLite.
- Run locally in VS Code or in a Docker container with persistent storage.

## Technology stack

| Layer | Technology |
| --- | --- |
| Development environment | VS Code or any compatible editor |
| Backend | Python, FastAPI, Uvicorn |
| Frontend | HTML, CSS, vanilla JavaScript |
| Database | SQLite |
| AI | Online pairwise logistic preference learning with a weighted baseline |
| Containerization | Docker and Docker Compose |
| Testing | Python unittest and FastAPI TestClient |

## How the AI works

Each unfinished task is represented by three normalized features: importance (low to high), deadline urgency (due within seven days or overdue), and short duration (estimated minutes, capped at 120 for scoring). Initial weights are 2.0, 2.3 and 0.45, respectively.

For task feature vector x and weights w, the score is the dot product w · x. The pending task with the highest score is recommended; ties are broken by oldest task ID. The recommendation explains the strongest feature contributions.

The dashboard compares the best-ranked task with an alternative. When the user prefers one task, the model takes one stochastic-gradient step on a pairwise logistic loss, increasing the relative score of the preferred task. Weights are bounded and regularized toward their initial values. Feedback counts and updated weights persist in SQLite. This is lightweight online machine learning, not a pretrained large language model. It does not require API keys, an external service, or training data downloads.

The initial ranking is heuristic. Personalization is based only on explicit comparisons and has not been evaluated on a real-world dataset. There is no guarantee that the suggested task is the best choice.

## System architecture

```mermaid
flowchart LR
    UI[Web dashboard] <--> API[FastAPI REST API]
    API <--> DB[(SQLite tasks and model weights)]
    API --> R[Recommendation engine]
    R --> API
    F[User preference feedback] --> API
```

## Run in VS Code

1. Open the project folder in VS Code.
2. Install Python 3.12 or a compatible Python version.
3. Open the integrated terminal:

```bash
python -m venv .venv
```

Activate it (Windows PowerShell):

```powershell
.venv\Scripts\Activate.ps1
```

On macOS/Linux:

```bash
source .venv/bin/activate
```

Install dependencies and run:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open http://localhost:8000 in your browser. The SQLite database is created automatically in the ignored `data/` directory.

## Run with Docker

Install Docker Desktop or Docker Engine with Compose, then execute:

```bash
docker compose up --build
```

Open http://localhost:8000. A named Docker volume stores the database; ordinary container restarts do not remove it. To stop, run `docker compose down`. Avoid using the `-v` flag unless you intentionally want to erase stored data.

## Demonstration

1. Create tasks such as “Prepare presentation,” “Review lecture notes” and “Reply to email.”
2. Assign different priorities, due dates and estimated durations.
3. Observe the smart recommendation and its explanation.
4. Compare the recommendation to the alternative; record your preference.
5. Complete a task and see your progress update immediately.
6. Restart the app and confirm that your tasks and model preferences remain saved.

## API

Interactive documentation is available locally at http://localhost:8000/docs.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /api/dashboard | Ranked tasks, recommendation and progress |
| POST | /api/tasks | Create a task |
| PUT | /api/tasks/{id} | Update task details |
| PATCH | /api/tasks/{id} | Change completion status |
| DELETE | /api/tasks/{id} | Delete task |
| POST | /api/feedback | Learn from a task preference |

## Test

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

Tests verify CRUD operations, completion and reopening, persistent storage, input validation, ranking, preference learning, and static UI delivery.

## Scope and future improvements

This is a single-user academic/portfolio prototype intended to run locally. It has no login, authorization or multi-user isolation. Do not expose its API publicly without authentication, CSRF protections, appropriate transport security and deployment hardening. Future improvements could include user accounts, calendar integrations, notifications and an empirical evaluation of the ranking model.

## Project files

```
TaskSmart/
├── app.py
├── ranking.py
├── static/
│   ├── index.html
│   ├── style.css
│   └── app.js
├── tests/
│   └── test_app.py
├── requirements.txt
├── requirements-dev.txt
├── Dockerfile
├── compose.yaml
├── .gitignore
├── .dockerignore
└── README.md
```
