"""Task model, permanent IDs and JSON storage.

This module is the only place that reads or writes tasks.json. The screens
(task_menu.py) and the entry point (task_tracker.py) call these functions
instead of touching the file themselves.

The file holds both the tasks and the IDs of deleted tasks (retired_ids).
A retired ID is never issued again, so a code always points to the same
task it was first given to.
"""

import json
import os
import random
import string
from datetime import date
from pathlib import Path

from common import clean_choice, clean_date, clean_id, clean_text

TASKS_FILE = Path(__file__).with_name("tasks.json")

STATUSES = ("To do", "In progress", "Complete")
PRIORITIES = ("Low", "Medium", "High")
DEFAULT_PRIORITY = "Medium"
DEFAULT_CATEGORY = "General"

# IDs of deleted tasks, carried in memory between load_tasks() and
# save_tasks(). Only the storage functions below may change it.
RETIRED_TASK_IDS = set()


def generate_task_id(used_ids):
    """Make a new ID: 2 random letters + 4 different digits, not already used."""
    while True:
        letters = "".join(random.choice(string.ascii_uppercase) for _ in range(2))
        digits = "".join(random.sample(string.digits, 4))
        candidate = letters + digits
        if candidate not in used_ids:
            return candidate


def build_task(task_id, title, description="", priority=DEFAULT_PRIORITY,
               category=DEFAULT_CATEGORY, status="To do", created=None, due="",
               assignee=""):
    """Create a task dict with every field filled in."""
    return {
        "id": task_id,
        "title": title,
        "description": description,
        "priority": priority,
        "category": category,
        "status": status,
        "created": created or date.today().isoformat(),
        "due": due,
        "assignee": assignee,
    }


def load_tasks(path=TASKS_FILE):
    """Read tasks from the JSON file. Returns [] if it is missing or broken.

    Understands both the old format (a plain list of tasks) and the new one
    ({"tasks": [...], "retired_ids": [...]}). Also fills RETIRED_TASK_IDS
    from the file as part of reading.
    """
    RETIRED_TASK_IDS.clear()

    if not path.exists():
        return []

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        print(f"Warning: could not read {path.name}. Starting with an empty list.")
        return []

    if isinstance(data, dict):
        # New format: tasks and the IDs of deleted tasks travel together.
        for raw_id in data.get("retired_ids", []):
            task_id = clean_id(raw_id)
            if task_id:
                RETIRED_TASK_IDS.add(task_id)
        data = data.get("tasks", [])

    if not isinstance(data, list):
        print(f"Warning: {path.name} has an unexpected format. Starting fresh.")
        return []

    tasks = []
    used_ids = set()
    for item in data:
        if not isinstance(item, dict):
            continue

        # Newer files use "title"; older files used "name".
        title = clean_text(item.get("title")) or clean_text(item.get("name"))
        if not title:
            continue

        task_id = clean_id(item.get("id"))
        if task_id is None or task_id in used_ids or task_id in RETIRED_TASK_IDS:
            # Old numeric IDs, missing IDs, duplicates or retired codes
            # get a fresh code.
            task_id = generate_task_id(used_ids | RETIRED_TASK_IDS)
        used_ids.add(task_id)

        # Newer files use "status"; older files used "done".
        status = clean_choice(item.get("status"), STATUSES, None)
        if status is None:
            status = "Complete" if item.get("done") else "To do"

        tasks.append(build_task(
            task_id=task_id,
            title=title,
            description=clean_text(item.get("description")),
            priority=clean_choice(item.get("priority"), PRIORITIES, DEFAULT_PRIORITY),
            category=clean_text(item.get("category")) or DEFAULT_CATEGORY,
            status=status,
            created=clean_date(item.get("created")) or date.today().isoformat(),
            due=clean_date(item.get("due")),
            assignee=clean_id(item.get("assignee")) or "",
        ))

    return tasks


def save_tasks(tasks, path=TASKS_FILE):
    """Write the tasks and the retired IDs to the JSON file (new format).

    The data is first written to a temporary file, and only then swapped
    into place with one atomic step (os.replace). If the program is killed
    halfway through saving, the reader either sees the complete old file or
    the complete new file - never a half-written one.
    """
    data = {
        "tasks": tasks,
        "retired_ids": sorted(RETIRED_TASK_IDS),
    }
    payload = json.dumps(data, indent=2) + "\n"
    temp = path.with_name(path.name + ".tmp")
    try:
        temp.write_text(payload, encoding="utf-8")
        os.replace(temp, path)
        return True
    except OSError as error:
        print(f"Warning: could not save tasks ({error}).")
        # Remove the half-written temporary file so it is never mistaken
        # for real data.
        try:
            temp.unlink()
        except OSError:
            pass
        return False


def retire_task_id(task_id):
    """Remember a deleted task's ID so no new task can ever receive it."""
    task_id = clean_id(task_id)
    if task_id:
        RETIRED_TASK_IDS.add(task_id)


def new_task_id(tasks):
    """Return a brand-new ID no current or previously deleted task is using."""
    return generate_task_id({task["id"] for task in tasks} | RETIRED_TASK_IDS)


def find_task(tasks, task_id):
    """Return the task with this ID, or None if there is no such task."""
    for task in tasks:
        if task["id"] == task_id:
            return task
    return None
