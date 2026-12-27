"""Actions the AI may take during a chat: tasks and timetable.

The AI never runs these itself. It only asks for one by name, and run_tool()
checks the request, runs it, and returns the result for the AI to read.
"""

import json
from datetime import date

from core import database

TASK_TYPES = ["Assignment", "Exam", "Other"]
PRIORITIES = ["High", "Medium", "Low"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MAX_TASKS_LISTED = 30  # keeps the result small enough for Groq's token limit


class ToolError(Exception):
    """A problem with the AI's request. The message is sent back so it can fix it."""


# ---------- The actions ----------
# Each one returns (result for the AI, note to show the student or None)
def add_task(title="", due_date="", subject="", type="Assignment", priority="Medium"):
    title = str(title or "").strip()
    subject = str(subject or "").strip()
    type = type or "Assignment"
    priority = priority or "Medium"

    if not title:
        raise ToolError("The title is missing. Ask the student what the task is.")
    if type not in TASK_TYPES:
        raise ToolError(f"type must be one of {TASK_TYPES}.")
    if priority not in PRIORITIES:
        raise ToolError(f"priority must be one of {PRIORITIES}.")
    try:
        due = date.fromisoformat(due_date)
    except (TypeError, ValueError):
        raise ToolError("due_date must be a real date written as YYYY-MM-DD. "
                        "If the student gave no date, ask for it.") from None
    if due < date.today():
        raise ToolError(f"{due} is in the past. Today is {date.today()}.")

    task_id = database.add_task(title, subject, type, due.isoformat(), priority)
    result = {"added": True, "task_id": task_id, "title": title, "due": f"{due:%A %d %B %Y}"}
    return result, f"✅ Task added: {title}, due {due:%d %b %Y}"


def list_tasks(status="pending"):
    status = status or "pending"
    if status not in ("pending", "done", "all"):
        raise ToolError("status must be pending, done or all.")

    tasks = database.list_tasks(None if status == "all" else status)
    for task in tasks:
        # The weekday helps the AI answer "what is due on Friday?"
        task["due_day"] = f"{date.fromisoformat(task['due_date']):%A}"
    return {"total": len(tasks), "tasks": tasks[:MAX_TASKS_LISTED]}, None


def complete_task(task_id=None):
    task = next((t for t in database.list_tasks() if t["id"] == task_id), None)
    if task is None:
        raise ToolError(f"There is no task with id {task_id}. Use list_tasks to find the right id.")
    if task["status"] == "done":
        return {"already_done": True, "title": task["title"]}, None

    database.set_task_status(task_id, "done")
    return {"completed": True, "title": task["title"]}, f"✅ Marked as done: {task['title']}"


def get_timetable(day=None):
    if day and day not in DAYS:
        raise ToolError(f"day must be one of {DAYS}.")

    classes = database.get_timetable(day or None)
    classes.sort(key=lambda c: (DAYS.index(c["day"]), c["start_time"]))
    return {"day": day or "whole week", "classes": classes}, None


# ---------- What the AI is told about them ----------
def describe(name: str, description: str, properties: dict, required: list[str]) -> dict:
    """Describe one action in the format Groq expects."""
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required},
        },
    }


TOOLS = [
    describe(
        "add_task",
        "Save a new assignment, exam or deadline. Use it only when the student asks to add "
        "or remember one. If they gave no due date, ask for it instead of guessing.",
        {
            "title": {"type": "string", "description": "Short name, e.g. DBMS assignment 3"},
            "due_date": {"type": "string", "description": "Due date as YYYY-MM-DD"},
            "subject": {"type": "string", "description": "Subject, e.g. DBMS. Leave out if unknown."},
            "type": {"type": "string", "enum": TASK_TYPES},
            "priority": {"type": "string", "enum": PRIORITIES,
                         "description": "Medium unless the student says otherwise"},
        },
        ["title", "due_date"],
    ),
    describe(
        "list_tasks",
        "Get the student's saved tasks with their ids, nearest due date first.",
        {"status": {"type": "string", "enum": ["pending", "done", "all"],
                    "description": "pending by default"}},
        [],
    ),
    describe(
        "complete_task",
        "Mark one task as done. Call list_tasks first to get its id. "
        "If more than one task could match, ask the student which one.",
        {"task_id": {"type": "integer", "description": "The id from list_tasks"}},
        ["task_id"],
    ),
    describe(
        "get_timetable",
        "Get the student's saved classes for one day, or for the whole week if day is left out.",
        {"day": {"type": "string", "enum": DAYS}},
        [],
    ),
]

# Only the functions listed here can be run, whatever name the AI sends
FUNCTIONS = {
    "add_task": add_task,
    "list_tasks": list_tasks,
    "complete_task": complete_task,
    "get_timetable": get_timetable,
}


# The actions that only look things up. While files are attached, only these are
# allowed, because text hidden in a file could trick the AI into changing tasks.
READ_ONLY = {"list_tasks", "get_timetable"}
READ_ONLY_TOOLS = [tool for tool in TOOLS if tool["function"]["name"] in READ_ONLY]


# ---------- Running a request ----------
def run_tool(name: str, arguments: str, allow_changes: bool = True) -> tuple[str, str | None]:
    """Run one action the AI asked for.

    `arguments` is JSON text written by the AI, e.g. '{"day": "Monday"}'.
    Returns (JSON text for the AI, note to show the student or None).
    """
    try:
        if name not in FUNCTIONS:
            raise ToolError(f"There is no tool called {name}.")
        if not allow_changes and name not in READ_ONLY:
            raise ToolError("Tasks can't be changed while files are attached. "
                            "Ask the student to remove the attached files first.")
        try:
            inputs = json.loads(arguments or "{}") or {}
            result, note = FUNCTIONS[name](**inputs)
        except (json.JSONDecodeError, TypeError):
            raise ToolError(f"The inputs for {name} are not valid. Check its description.") from None
    except ToolError as error:
        result, note = {"error": str(error)}, None
    return json.dumps(result, ensure_ascii=False), note
