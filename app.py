"""TaskSmart local, single-user task manager and recommender API."""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from ranking import INITIAL_WEIGHTS, rank, score, explanation, learn

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("TASKSMART_DB", ROOT / "data" / "tasks.db"))
app = FastAPI(title="TaskSmart", version="1.0.0")


@contextmanager
def db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
            priority INTEGER NOT NULL CHECK(priority BETWEEN 1 AND 3),
            due_date TEXT, minutes INTEGER NOT NULL CHECK(minutes BETWEEN 5 AND 480),
            completed INTEGER NOT NULL DEFAULT 0 CHECK(completed IN (0,1)),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            completed_at TEXT
        );
        CREATE TABLE IF NOT EXISTS model (
            id INTEGER PRIMARY KEY CHECK(id=1), weights TEXT NOT NULL,
            feedback_count INTEGER NOT NULL DEFAULT 0
        );
        """)
        conn.execute("INSERT OR IGNORE INTO model(id,weights) VALUES(1,?)",
                     (json.dumps(INITIAL_WEIGHTS),))
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


class TaskInput(BaseModel):
    title: str = Field(min_length=1,max_length=160)
    notes: str = Field(default="",max_length=1000)
    priority: Literal[1,2,3] = 2
    due_date: date | None = None
    minutes: int = Field(default=30,ge=5,le=480)

    @field_validator("title")
    @classmethod
    def clean_title(cls,v):
        if not v.strip():
            raise ValueError("Enter a task name")
        return v.strip()


class Completion(BaseModel):
    completed: bool


class Feedback(BaseModel):
    chosen_id: int
    alternative_id: int


def get_task(conn, task_id):
    row=conn.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404,detail="Task not found")
    return dict(row)


@app.get("/")
def home():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/api/dashboard")
def dashboard():
    with db() as conn:
        tasks=[dict(r) for r in conn.execute("SELECT * FROM tasks ORDER BY id DESC")]
        model=conn.execute("SELECT * FROM model WHERE id=1").fetchone()
        weights=json.loads(model["weights"])
    ordered=rank(tasks,weights)
    for task in ordered:
        task["score"]=round(score(task,weights),2)
        task["reason"]=explanation(task,weights)
    completed=sum(t["completed"] for t in tasks)
    return {"tasks":ordered+[t for t in tasks if t["completed"]],
            "recommended":ordered[0] if ordered else None,
            "alternative":ordered[1] if len(ordered)>1 else None,
            "progress":{"total":len(tasks),"completed":completed,
                        "remaining":len(tasks)-completed,
                        "percent":round(100*completed/len(tasks)) if tasks else 0},
            "feedback_count":model["feedback_count"]}


@app.post("/api/tasks",status_code=201)
def create_task(task:TaskInput):
    with db() as conn:
        cur=conn.execute("INSERT INTO tasks(title,notes,priority,due_date,minutes) VALUES(?,?,?,?,?)",
                         (task.title,task.notes,task.priority,task.due_date.isoformat() if task.due_date else None,task.minutes))
        return get_task(conn,cur.lastrowid)


@app.put("/api/tasks/{task_id}")
def edit_task(task_id:int,task:TaskInput):
    with db() as conn:
        get_task(conn,task_id)
        conn.execute("UPDATE tasks SET title=?,notes=?,priority=?,due_date=?,minutes=? WHERE id=?",
                     (task.title,task.notes,task.priority,task.due_date.isoformat() if task.due_date else None,task.minutes,task_id))
        return get_task(conn,task_id)


@app.patch("/api/tasks/{task_id}")
def complete_task(task_id:int,change:Completion):
    with db() as conn:
        get_task(conn,task_id)
        conn.execute("UPDATE tasks SET completed=?, completed_at=CASE WHEN ? THEN COALESCE(completed_at,CURRENT_TIMESTAMP) ELSE NULL END WHERE id=?",
                     (int(change.completed),int(change.completed),task_id))
        return get_task(conn,task_id)


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id:int):
    with db() as conn:
        get_task(conn,task_id)
        conn.execute("DELETE FROM tasks WHERE id=?",(task_id,))
    return {"ok":True}


@app.post("/api/feedback")
def feedback(data:Feedback):
    if data.chosen_id==data.alternative_id:
        raise HTTPException(400,"Choose two different tasks")
    with db() as conn:
        chosen=get_task(conn,data.chosen_id)
        alternative=get_task(conn,data.alternative_id)
        if chosen["completed"] or alternative["completed"]:
            raise HTTPException(400,"Only incomplete tasks can be compared")
        model=conn.execute("SELECT * FROM model WHERE id=1").fetchone()
        weights=learn(json.loads(model["weights"]),chosen,alternative)
        conn.execute("UPDATE model SET weights=?, feedback_count=feedback_count+1 WHERE id=1",
                     (json.dumps(weights),))
    return {"ok":True}


app.mount("/static",StaticFiles(directory=ROOT/"static"),name="static")
