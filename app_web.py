"""Personal Task Tracker - Local Web Server (Optional Python Backend).

Serves the static web app in `docs/` locally AND connects it to the real
`employees.db` (SQLite) and `tasks.json` files using the exact same logic
as the terminal and desktop apps.

Note: When you deploy `docs/` to GitHub Pages, the web app automatically
switches to Browser Storage mode (`localStorage`), so no Python server is
needed online.

How to run locally:
    python app_web.py
"""

import argparse
from datetime import date
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import threading
from urllib.parse import unquote, urlparse
import webbrowser

from common import clean_choice, clean_date, clean_text
from employee_db import EmployeeDB
from task_store import (
    DEFAULT_CATEGORY,
    DEFAULT_PRIORITY,
    PRIORITIES,
    STATUSES,
    TASKS_FILE,
    build_task,
    find_task,
    load_tasks,
    new_task_id,
    retire_task_id,
    save_tasks,
)

DOCS_DIR = Path(__file__).with_name("docs")
EMPLOYEES_DB = Path(__file__).with_name("employees.db")
ADMIN_PASSWORD = os.environ.get("TASKTRACKER_MANAGER_PASSWORD", "admin123")


def is_valid_email(email: str) -> bool:
    return "@" in email and "." in email.split("@")[-1]


class WebAppState:
    """Thread-safe wrapper around EmployeeDB and tasks.json."""

    def __init__(self, db_path=EMPLOYEES_DB, tasks_path=TASKS_FILE, admin_password=ADMIN_PASSWORD):
        self.lock = threading.Lock()
        self.db_path = Path(db_path)
        self.tasks_path = Path(tasks_path)
        self.admin_password = admin_password

        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.tasks_path.parent.mkdir(parents=True, exist_ok=True)

        # Auto-create employees.db tables and tasks.json if missing.
        self.db = EmployeeDB(str(self.db_path))
        if not self.tasks_path.exists():
            save_tasks([], self.tasks_path)
        self.tasks = load_tasks(self.tasks_path)


def make_handler(state: WebAppState, docs_dir: Path = DOCS_DIR):
    """Build an HTTP request handler bound to the given WebAppState."""

    class TaskTrackerHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(docs_dir), **kwargs)

        def log_message(self, format, *args):
            # Keep terminal output tidy; uncomment for request logs if desired.
            pass

        def _send_json(self, payload, status=HTTPStatus.OK):
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self):
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                data = json.loads(raw.decode("utf-8"))
                return data if isinstance(data, dict) else {}
            except json.JSONDecodeError:
                return {}

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/api/health":
                self._send_json({"ok": True, "mode": "server"})
                return
            if path == "/api/bootstrap":
                with state.lock:
                    employees = state.db.get_all_employees()
                    tasks = list(state.tasks)
                self._send_json({"ok": True, "employees": employees, "tasks": tasks})
                return
            super().do_GET()

        def do_POST(self):
            path = urlparse(self.path).path
            data = self._read_json()

            if path == "/api/login/admin":
                if data.get("password") == state.admin_password:
                    self._send_json({"ok": True})
                else:
                    self._send_json({"ok": False, "error": "Incorrect password. Please try again."}, HTTPStatus.UNAUTHORIZED)
                return

            if path == "/api/login/employee":
                code = clean_text(data.get("code")).upper()
                if not code:
                    self._send_json({"ok": False, "error": "Please enter your Employee Code."}, HTTPStatus.BAD_REQUEST)
                    return
                with state.lock:
                    if state.db.count_employees() == 0:
                        self._send_json({"ok": False, "error": "No employees found. Ask your Admin to add your account first."}, HTTPStatus.NOT_FOUND)
                        return
                    emp = state.db.get_employee(code)
                if emp is None:
                    self._send_json({"ok": False, "error": f'No employee found with code "{code}".'}, HTTPStatus.NOT_FOUND)
                    return
                self._send_json({"ok": True, "employee": emp})
                return

            if path == "/api/employees":
                first_name = clean_text(data.get("first_name"))
                middle_name = clean_text(data.get("middle_name"))
                last_name = clean_text(data.get("last_name"))
                email = clean_text(data.get("email")).lower()
                if not first_name or not last_name or not email:
                    self._send_json({"ok": False, "error": "First name, Last name, and Email are required."}, HTTPStatus.BAD_REQUEST)
                    return
                if not is_valid_email(email):
                    self._send_json({"ok": False, "error": "That does not look like a valid email address."}, HTTPStatus.BAD_REQUEST)
                    return

                hire_date = clean_date(data.get("hire_date")) or None
                with state.lock:
                    emp_id = state.db.generate_emp_id(first_name, last_name)
                    added = state.db.add_employee(
                        emp_id=emp_id,
                        first_name=first_name,
                        last_name=last_name,
                        email=email,
                        phone=clean_text(data.get("phone")) or None,
                        department=clean_text(data.get("department")) or "Unassigned",
                        job_title=clean_text(data.get("job_title")) or "Unassigned",
                        salary=None,
                        hire_date=hire_date,
                        address=clean_text(data.get("address")) or None,
                        middle_name=middle_name,
                        on_days=clean_text(data.get("on_days")) or "Mon-Fri",
                        off_days=clean_text(data.get("off_days")) or "Sat-Sun",
                    )
                    emp = state.db.get_employee(emp_id) if added else None
                if not added:
                    self._send_json({"ok": False, "error": "That email address may already belong to another employee."}, HTTPStatus.CONFLICT)
                    return
                self._send_json({"ok": True, "employee": emp}, HTTPStatus.CREATED)
                return

            if path == "/api/tasks":
                title = clean_text(data.get("title"))
                if not title:
                    self._send_json({"ok": False, "error": "Task title is required."}, HTTPStatus.BAD_REQUEST)
                    return
                with state.lock:
                    task_id = new_task_id(state.tasks)
                    task = build_task(
                        task_id=task_id,
                        title=title,
                        description=clean_text(data.get("description")),
                        priority=clean_choice(data.get("priority"), PRIORITIES, DEFAULT_PRIORITY),
                        category=clean_text(data.get("category")) or DEFAULT_CATEGORY,
                        status=clean_choice(data.get("status"), STATUSES, "To do"),
                        created=clean_date(data.get("created")) or date.today().isoformat(),
                        due=clean_date(data.get("due")),
                        assignee=clean_text(data.get("assignee")).upper(),
                    )
                    state.tasks.append(task)
                    save_tasks(state.tasks, state.tasks_path)
                self._send_json({"ok": True, "task": task}, HTTPStatus.CREATED)
                return

            self._send_json({"ok": False, "error": "Not found"}, HTTPStatus.NOT_FOUND)

        def do_PATCH(self):
            path = urlparse(self.path).path
            data = self._read_json()

            if path.startswith("/api/employees/"):
                emp_id = unquote(path.split("/api/employees/", 1)[1]).strip().upper()
                allowed = {}
                for key in ("first_name", "middle_name", "last_name", "email", "phone", "department", "job_title", "hire_date", "address", "on_days", "off_days"):
                    if key in data:
                        val = data[key]
                        if key == "email" and val:
                            val = clean_text(val).lower()
                            if not is_valid_email(val):
                                self._send_json({"ok": False, "error": "Invalid email address."}, HTTPStatus.BAD_REQUEST)
                                return
                        elif key == "hire_date":
                            val = clean_date(val) or None
                        elif isinstance(val, str):
                            val = val.strip() or ("" if key == "middle_name" else None)
                        allowed[key] = val

                with state.lock:
                    if not state.db.get_employee(emp_id):
                        self._send_json({"ok": False, "error": "Employee not found."}, HTTPStatus.NOT_FOUND)
                        return
                    if not state.db.update_employee_fields(emp_id, **allowed):
                        self._send_json({"ok": False, "error": "Could not update employee (email may already exist)."}, HTTPStatus.CONFLICT)
                        return
                    emp = state.db.get_employee(emp_id)
                self._send_json({"ok": True, "employee": emp})
                return

            if path.startswith("/api/tasks/"):
                task_id = unquote(path.split("/api/tasks/", 1)[1]).strip().upper()
                with state.lock:
                    task = find_task(state.tasks, task_id)
                    if task is None:
                        self._send_json({"ok": False, "error": "Task not found."}, HTTPStatus.NOT_FOUND)
                        return
                    if "title" in data:
                        title = clean_text(data["title"])
                        if not title:
                            self._send_json({"ok": False, "error": "Title cannot be blank."}, HTTPStatus.BAD_REQUEST)
                            return
                        task["title"] = title
                    if "description" in data:
                        task["description"] = clean_text(data["description"])
                    if "priority" in data:
                        task["priority"] = clean_choice(data["priority"], PRIORITIES, task["priority"])
                    if "category" in data:
                        task["category"] = clean_text(data["category"]) or DEFAULT_CATEGORY
                    if "status" in data:
                        task["status"] = clean_choice(data["status"], STATUSES, task["status"])
                    if "created" in data:
                        task["created"] = clean_date(data["created"]) or task["created"]
                    if "due" in data:
                        task["due"] = clean_date(data["due"])
                    if "assignee" in data:
                        task["assignee"] = clean_text(data["assignee"]).upper()
                    save_tasks(state.tasks, state.tasks_path)
                    updated = dict(task)
                self._send_json({"ok": True, "task": updated})
                return

            self._send_json({"ok": False, "error": "Not found"}, HTTPStatus.NOT_FOUND)

        def do_DELETE(self):
            path = urlparse(self.path).path

            if path.startswith("/api/employees/"):
                emp_id = unquote(path.split("/api/employees/", 1)[1]).strip().upper()
                with state.lock:
                    if not state.db.delete_employee_by_id(emp_id):
                        self._send_json({"ok": False, "error": "Employee not found."}, HTTPStatus.NOT_FOUND)
                        return
                    state.db.retire_emp_id(emp_id)
                    unassigned = 0
                    for task in state.tasks:
                        if task["assignee"] == emp_id:
                            task["assignee"] = ""
                            unassigned += 1
                    if unassigned:
                        save_tasks(state.tasks, state.tasks_path)
                self._send_json({"ok": True, "unassigned": unassigned})
                return

            if path.startswith("/api/tasks/"):
                task_id = unquote(path.split("/api/tasks/", 1)[1]).strip().upper()
                with state.lock:
                    task = find_task(state.tasks, task_id)
                    if task is None:
                        self._send_json({"ok": False, "error": "Task not found."}, HTTPStatus.NOT_FOUND)
                        return
                    state.tasks.remove(task)
                    retire_task_id(task_id)
                    save_tasks(state.tasks, state.tasks_path)
                self._send_json({"ok": True})
                return

            self._send_json({"ok": False, "error": "Not found"}, HTTPStatus.NOT_FOUND)

    return TaskTrackerHandler


def main():
    parser = argparse.ArgumentParser(description="Run TaskTracker Web App locally.")
    parser.add_argument("--port", type=int, default=8000, help="Port to listen on (default: 8000)")
    parser.add_argument("--no-browser", action="store_true", help="Do not open a browser tab automatically")
    args = parser.parse_args()

    state = WebAppState()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(state))
    url = f"http://127.0.0.1:{args.port}"
    print(f"TaskTracker Web App running at {url}")
    print("Press Ctrl+C to stop.")

    if not args.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down TaskTracker Web App.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
