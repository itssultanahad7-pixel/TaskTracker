"""Personal Task Tracker - Modern Role-Based Tkinter Desktop GUI.

Supports two roles from a clean Role Login Screen on launch:
  1. Employee        - logs in with their Employee Code to view and manage
                       only their own tasks.
  2. Admin           - logs in with a password (default: admin123) to view
                       summaries, manage all employees & tasks, reassign tasks,
                       and open Employee Info (department, role, shift days).

Data storage (reuses the existing terminal app modules):
  - employees.db  (SQLite via employee_db.py; created automatically if missing)
  - tasks.json    (JSON via task_store.py; created automatically if missing)

How to run:
    python app_gui.py

No extra packages are needed: Tkinter, sqlite3, json, and os are built into Python.
"""

from datetime import date
import os
from pathlib import Path
import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox, ttk

# Reuse the existing database, task storage, and helper functions so the
# terminal app and the GUI stay 100% compatible with the same data files.
from common import employee_name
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

# Path to the SQLite employee database stored right next to this script.
EMPLOYEES_DB = Path(__file__).with_name("employees.db")

# Default Admin password (can be changed here or via env var).
MANAGER_PASSWORD = os.environ.get("TASKTRACKER_MANAGER_PASSWORD", "admin123")

# ---------------------------------------------------------------------------
# Color Palette & Design Constants
# ---------------------------------------------------------------------------
COLORS = {
    "bg": "#F4F6F9",           # Soft light-gray app background
    "surface": "#FFFFFF",      # White cards, tables, and detail panels
    "surface_alt": "#F8FAFC",  # Subtle alternating table row / input tint
    "border": "#E2E8F0",       # Thin, crisp divider line
    "sidebar": "#1E293B",      # Dark slate-navy left navigation bar
    "sidebar_hover": "#334155",
    "sidebar_active": "#2563EB",
    "sidebar_text": "#CBD5E1",
    "sidebar_text_active": "#FFFFFF",
    "text": "#0F172A",         # Dark charcoal main text
    "muted": "#64748B",        # Secondary labels and hints
    "primary": "#2563EB",      # Royal blue primary action buttons
    "primary_hover": "#1D4ED8",
    "success": "#059669",      # Emerald green ("Mark Complete")
    "success_hover": "#047857",
    "success_soft": "#ECFDF5",
    "warning": "#D97706",      # Amber ("Pending" / "In progress")
    "warning_soft": "#FFFBEB",
    "danger": "#DC2626",       # Crimson ("Delete" / overdue / errors)
    "danger_hover": "#B91C1C",
    "danger_soft": "#FEF2F2",
    "purple": "#7C3AED",       # Accent for employee count cards
    "accent_soft": "#EFF6FF",  # Soft blue tint for selected highlights
}


# ---------------------------------------------------------------------------
# Small Shared Helpers
# ---------------------------------------------------------------------------
def enable_high_dpi():
    """Make text crisp on high-DPI Windows screens (safe no-op elsewhere)."""
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def pick_ui_font(root):
    """Choose a clean sans-serif font available on the user's computer."""
    available = set(tkfont.families(root))
    for candidate in ("Segoe UI", "SF Pro Display", "Helvetica Neue", "DejaVu Sans", "Arial"):
        if candidate in available:
            return candidate
    return "TkDefaultFont"


def is_valid_email(email):
    """Match the simple email check used in employee_menu.py."""
    return "@" in email and "." in email.split("@")[-1]


def parse_optional_date(raw_text):
    """Validate a YYYY-MM-DD date string. Returns (normalized_date, error_msg)."""
    cleaned = raw_text.strip()
    if not cleaned:
        return "", None
    try:
        return date.fromisoformat(cleaned).isoformat(), None
    except ValueError:
        return None, f"'{cleaned}' is not a valid date. Please use YYYY-MM-DD (for example 2026-12-31)."


def format_employee_option(employee):
    """Format an employee dict for dropdown lists, e.g. 'JD4821 — John Doe'."""
    return f'{employee["emp_id"]} — {employee_name(employee)}'


def is_completed(task):
    """Return True if a task's status is 'Complete'."""
    return task["status"] == "Complete"


def initialize_storage(db_path=EMPLOYEES_DB, tasks_path=TASKS_FILE):
    """Ensure employees.db and tasks.json exist and are ready to use.

    - employees.db (SQLite via employee_db.py): creates the file and the
      required tables (`employees` and `retired_emp_ids`) if missing, or
      upgrades older schemas in place.
    - tasks.json (JSON via task_store.py): task_store.py uses a JSON file
      instead of a SQLite table. If missing, this creates a fresh empty file
      matching `{"tasks": [], "retired_ids": []}`.

    Returns (db, tasks, created_files).
    """
    db_path = Path(db_path)
    tasks_path = Path(tasks_path)
    created_files = []

    db_path.parent.mkdir(parents=True, exist_ok=True)
    tasks_path.parent.mkdir(parents=True, exist_ok=True)

    if not db_path.exists():
        created_files.append(db_path.name)
    db = EmployeeDB(str(db_path))

    if not tasks_path.exists():
        if save_tasks([], tasks_path):
            created_files.append(tasks_path.name)
    tasks = load_tasks(tasks_path)

    return db, tasks, created_files


# ---------------------------------------------------------------------------
# Modal Dialogs (Add/Edit Task, Reassign Task, Add/Edit Employee)
# ---------------------------------------------------------------------------
class BaseFormDialog(tk.Toplevel):
    """Shared base class for clean, centered modal popup forms."""

    def __init__(self, parent, title, width=500):
        super().__init__(parent)
        self.title(title)
        self.configure(bg=COLORS["surface"])
        self.resizable(False, False)
        self.result = None

        self.transient(parent)
        self.grab_set()
        self.bind("<Escape>", lambda _event: self.cancel())
        self.protocol("WM_DELETE_WINDOW", self.cancel)

        self._dialog_width = width
        self.body = tk.Frame(self, bg=COLORS["surface"], padx=24, pady=20)
        self.body.grid(row=0, column=0, sticky="nsew")
        self.body.columnconfigure(1, weight=1)

    def add_field_row(self, row, label_text, widget, hint=None):
        """Place a label in column 0 and its input widget in column 1."""
        lbl = ttk.Label(self.body, text=label_text, style="FormLabel.TLabel")
        lbl.grid(row=row, column=0, sticky="nw", padx=(0, 14), pady=(6, 6))
        widget.grid(row=row, column=1, sticky="ew", pady=(4, 4))
        if hint:
            hint_lbl = ttk.Label(self.body, text=hint, style="Hint.TLabel")
            hint_lbl.grid(row=row + 1, column=1, sticky="w", pady=(0, 6))
            return row + 2
        return row + 1

    def add_button_bar(self, row, save_text="Save"):
        """Add Cancel and Save buttons at the bottom-right of the form."""
        ttk.Separator(self.body, orient="horizontal").grid(
            row=row, column=0, columnspan=2, sticky="ew", pady=(14, 14)
        )
        bar = tk.Frame(self.body, bg=COLORS["surface"])
        bar.grid(row=row + 1, column=0, columnspan=2, sticky="e")
        ttk.Button(bar, text="Cancel", style="Secondary.TButton", command=self.cancel).pack(side="left", padx=(0, 8))
        ttk.Button(bar, text=save_text, style="Primary.TButton", command=self.on_save).pack(side="left")

    def center_over_parent(self, parent):
        """Center the popup window neatly over the main application window."""
        self.update_idletasks()
        req_w = max(self._dialog_width, self.winfo_reqwidth())
        req_h = self.winfo_reqheight()
        x = parent.winfo_rootx() + (parent.winfo_width() - req_w) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - req_h) // 2
        self.geometry(f"{req_w}x{req_h}+{max(0, x)}+{max(0, y)}")

    def on_save(self):
        raise NotImplementedError

    def cancel(self):
        self.result = None
        self.destroy()


class TaskDialog(BaseFormDialog):
    """Popup form for adding or editing a task.

    When `locked_assignee` is set (Employee role), the task is automatically
    assigned to that employee and cannot be reassigned to someone else.
    """

    def __init__(self, parent, employees, task=None, locked_assignee=None):
        is_edit = task is not None
        title = f'Edit Task — {task["id"]}' if is_edit else "Add New Task"
        super().__init__(parent, title, width=520)

        self.task = task
        self.locked_assignee = locked_assignee

        self.assignee_map = {"Unassigned": ""}
        for emp in employees:
            self.assignee_map[format_employee_option(emp)] = emp["emp_id"]

        current_assignee = locked_assignee if locked_assignee is not None else (task["assignee"] if is_edit else "")
        current_assignee_label = "Unassigned"
        if current_assignee:
            matched_label = next(
                (label for label, code in self.assignee_map.items() if code == current_assignee),
                None,
            )
            if matched_label is None:
                matched_label = f"{current_assignee} — (not in database)"
                self.assignee_map[matched_label] = current_assignee
            current_assignee_label = matched_label

        ttk.Label(
            self.body,
            text=f'Editing {task["id"]}' if is_edit else "Create a New Task",
            style="DialogTitle.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 2))
        ttk.Label(
            self.body,
            text="Task IDs are permanent and cannot be changed." if is_edit else "Fill in the details below. Title is required.",
            style="Hint.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 14))

        self.title_var = tk.StringVar(value=task["title"] if is_edit else "")
        self.priority_var = tk.StringVar(value=task["priority"] if is_edit else DEFAULT_PRIORITY)
        self.category_var = tk.StringVar(value=task["category"] if is_edit else DEFAULT_CATEGORY)
        self.status_var = tk.StringVar(value=task["status"] if is_edit else "To do")
        self.created_var = tk.StringVar(value=task["created"] if is_edit else date.today().isoformat())
        self.due_var = tk.StringVar(value=task["due"] if is_edit else "")
        self.assignee_var = tk.StringVar(value=current_assignee_label)

        row = 2
        self.title_entry = ttk.Entry(self.body, textvariable=self.title_var)
        row = self.add_field_row(row, "Title *", self.title_entry)

        self.desc_text = tk.Text(
            self.body,
            height=4,
            wrap="word",
            relief="solid",
            bd=1,
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["primary"],
            font=(parent.ui_font, 10),
            padx=8,
            pady=6,
            bg=COLORS["surface_alt"],
            fg=COLORS["text"],
        )
        if is_edit and task["description"]:
            self.desc_text.insert("1.0", task["description"])
        row = self.add_field_row(row, "Description", self.desc_text)

        row = self.add_field_row(
            row, "Priority",
            ttk.Combobox(self.body, textvariable=self.priority_var, values=PRIORITIES, state="readonly"),
        )
        row = self.add_field_row(
            row, "Category",
            ttk.Entry(self.body, textvariable=self.category_var),
            hint=f"Defaults to {DEFAULT_CATEGORY}",
        )
        row = self.add_field_row(
            row, "Status",
            ttk.Combobox(self.body, textvariable=self.status_var, values=STATUSES, state="readonly"),
        )
        row = self.add_field_row(
            row, "Created date",
            ttk.Entry(self.body, textvariable=self.created_var),
            hint="Format: YYYY-MM-DD",
        )
        row = self.add_field_row(
            row, "Due date",
            ttk.Entry(self.body, textvariable=self.due_var),
            hint="Optional, format: YYYY-MM-DD",
        )

        if locked_assignee is not None:
            row = self.add_field_row(
                row, "Assigned to",
                ttk.Label(self.body, text=current_assignee_label, style="FieldVal.TLabel"),
                hint="Assigned automatically to your employee account.",
            )
        else:
            row = self.add_field_row(
                row, "Assigned to",
                ttk.Combobox(
                    self.body,
                    textvariable=self.assignee_var,
                    values=list(self.assignee_map.keys()),
                    state="readonly",
                ),
            )

        self.add_button_bar(row, save_text="Save Changes" if is_edit else "Add Task")
        self.center_over_parent(parent)
        self.title_entry.focus_set()

    def on_save(self):
        title = self.title_var.get().strip()
        if not title:
            messagebox.showwarning("Missing Title", "Please enter a title for the task.", parent=self)
            self.title_entry.focus_set()
            return

        created, created_err = parse_optional_date(self.created_var.get())
        if created_err:
            messagebox.showwarning("Invalid Created Date", created_err, parent=self)
            return
        if not created:
            created = date.today().isoformat()

        due, due_err = parse_optional_date(self.due_var.get())
        if due_err:
            messagebox.showwarning("Invalid Due Date", due_err, parent=self)
            return

        assignee = (
            self.locked_assignee
            if self.locked_assignee is not None
            else self.assignee_map.get(self.assignee_var.get(), "")
        )
        self.result = {
            "title": title,
            "description": self.desc_text.get("1.0", "end-1c").strip(),
            "priority": self.priority_var.get() or DEFAULT_PRIORITY,
            "category": self.category_var.get().strip() or DEFAULT_CATEGORY,
            "status": self.status_var.get() or "To do",
            "created": created,
            "due": due,
            "assignee": assignee,
        }
        self.destroy()


class ReassignDialog(BaseFormDialog):
    """Simple popup allowing the Admin to reassign any task."""

    def __init__(self, parent, task, employees):
        super().__init__(parent, f'Reassign Task — {task["id"]}', width=440)
        self.assignee_map = {"Unassigned": ""}
        for emp in employees:
            self.assignee_map[format_employee_option(emp)] = emp["emp_id"]

        current_code = task["assignee"]
        current_label = "Unassigned"
        if current_code:
            matched = next((lbl for lbl, code in self.assignee_map.items() if code == current_code), None)
            if matched is None:
                matched = f"{current_code} — (not in database)"
                self.assignee_map[matched] = current_code
            current_label = matched

        ttk.Label(self.body, text="Reassign Task", style="DialogTitle.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 2)
        )
        ttk.Label(
            self.body,
            text=f'{task["id"]}: {task["title"]}',
            style="Hint.TLabel",
            wraplength=380,
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 14))

        self.assignee_var = tk.StringVar(value=current_label)
        cb = ttk.Combobox(
            self.body,
            textvariable=self.assignee_var,
            values=list(self.assignee_map.keys()),
            state="readonly",
        )
        row = self.add_field_row(2, "Assign to", cb)
        self.add_button_bar(row, save_text="Save Assignment")
        self.center_over_parent(parent)
        cb.focus_set()

    def on_save(self):
        self.result = self.assignee_map.get(self.assignee_var.get(), "")
        self.destroy()


class EmployeeDialog(BaseFormDialog):
    """Popup form for adding a new employee (personal fields only) or editing one.

    When creating a new employee, Department, Job title, On days, and Off days
    are intentionally omitted from this popup and saved automatically with
    safe defaults. Admins can update them later on the Employee Info screen.
    """

    def __init__(self, parent, employee=None):
        is_edit = employee is not None
        title = f'Edit Employee — {employee["emp_id"]}' if is_edit else "Add New Employee"
        super().__init__(parent, title, width=540)

        self.employee = employee

        ttk.Label(
            self.body,
            text=f'Editing {employee["emp_id"]}' if is_edit else "Add a New Employee",
            style="DialogTitle.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 2))
        ttk.Label(
            self.body,
            text=(
                "The employee code is permanent and never changes."
                if is_edit
                else "An employee code (e.g. JD4821) will be generated automatically."
            ),
            style="Hint.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 14))

        def val(key, default=""):
            return (employee.get(key) or default) if is_edit else default

        self.first_var = tk.StringVar(value=val("first_name"))
        self.middle_var = tk.StringVar(value=val("middle_name"))
        self.last_var = tk.StringVar(value=val("last_name"))
        self.email_var = tk.StringVar(value=val("email"))
        self.phone_var = tk.StringVar(value=val("phone"))
        self.dept_var = tk.StringVar(value=val("department", "Unassigned"))
        self.title_var = tk.StringVar(value=val("job_title", "Unassigned"))
        self.hire_var = tk.StringVar(value=val("hire_date"))
        self.address_var = tk.StringVar(value=val("address"))
        self.on_days_var = tk.StringVar(value=val("on_days", "Mon-Fri"))
        self.off_days_var = tk.StringVar(value=val("off_days", "Sat-Sun"))

        row = 2
        self.first_entry = ttk.Entry(self.body, textvariable=self.first_var)
        row = self.add_field_row(row, "First name *", self.first_entry)
        row = self.add_field_row(row, "Third / middle name", ttk.Entry(self.body, textvariable=self.middle_var))
        row = self.add_field_row(row, "Last name *", ttk.Entry(self.body, textvariable=self.last_var))
        row = self.add_field_row(row, "Email *", ttk.Entry(self.body, textvariable=self.email_var))
        row = self.add_field_row(row, "Phone", ttk.Entry(self.body, textvariable=self.phone_var))
        if is_edit:
            row = self.add_field_row(row, "Department", ttk.Entry(self.body, textvariable=self.dept_var))
            row = self.add_field_row(row, "Job title", ttk.Entry(self.body, textvariable=self.title_var))
        row = self.add_field_row(
            row, "Hire date",
            ttk.Entry(self.body, textvariable=self.hire_var),
            hint="Optional, format: YYYY-MM-DD",
        )
        row = self.add_field_row(row, "Address", ttk.Entry(self.body, textvariable=self.address_var))
        if is_edit:
            row = self.add_field_row(row, "On days", ttk.Entry(self.body, textvariable=self.on_days_var), hint="Example: Mon-Fri")
            row = self.add_field_row(row, "Off days", ttk.Entry(self.body, textvariable=self.off_days_var), hint="Example: Sat-Sun")

        self.add_button_bar(row, save_text="Save Changes" if is_edit else "Add Employee")
        self.center_over_parent(parent)
        self.first_entry.focus_set()

    def on_save(self):
        first_name = self.first_var.get().strip()
        last_name = self.last_var.get().strip()
        email = self.email_var.get().strip().lower()

        if not first_name:
            messagebox.showwarning("Missing First Name", "First name is required.", parent=self)
            self.first_entry.focus_set()
            return
        if not last_name:
            messagebox.showwarning("Missing Last Name", "Second / last name is required.", parent=self)
            return
        if not email:
            messagebox.showwarning("Missing Email", "An email address is required.", parent=self)
            return
        if not is_valid_email(email):
            messagebox.showwarning("Invalid Email", "That does not look like a valid email address.", parent=self)
            return

        hire_date, hire_err = parse_optional_date(self.hire_var.get())
        if hire_err:
            messagebox.showwarning("Invalid Hire Date", hire_err, parent=self)
            return

        self.result = {
            "first_name": first_name,
            "middle_name": self.middle_var.get().strip(),
            "last_name": last_name,
            "email": email,
            "phone": self.phone_var.get().strip() or None,
            "department": self.dept_var.get().strip() or "Unassigned",
            "job_title": self.title_var.get().strip() or "Unassigned",
            "hire_date": hire_date or None,
            "address": self.address_var.get().strip() or None,
            "on_days": self.on_days_var.get().strip() or "Mon-Fri",
            "off_days": self.off_days_var.get().strip() or "Sat-Sun",
        }
        self.destroy()


# ---------------------------------------------------------------------------
# Main Application Window
# ---------------------------------------------------------------------------
class TaskTrackerApp(tk.Tk):
    """Role-based desktop GUI starting with a Login Screen.

    - Employee role        -> My Tasks dashboard (only their own tasks)
    - Admin role    -> Admin Dashboard, All Tasks, Employees, Employee Info
    """

    def __init__(self, db_path=EMPLOYEES_DB, tasks_path=TASKS_FILE, manager_password=MANAGER_PASSWORD):
        super().__init__()

        self.ui_font = pick_ui_font(self)
        self.db_path = Path(db_path)
        self.tasks_path = Path(tasks_path)
        self.manager_password = manager_password

        # Automatically create employees.db and tasks.json if they do not exist.
        self.db, self.tasks, self.created_files = initialize_storage(self.db_path, self.tasks_path)
        self.employees = []

        # Active session state (None until the user logs in)
        self.current_role = None          # "employee", "manager", or None
        self.current_employee = None      # Employee dict when role == "employee"
        self.active_page = None

        # Table sort state & filter mappings
        self.task_sort_col = "id"
        self.task_sort_desc = False
        self.emp_sort_col = "emp_id"
        self.emp_sort_desc = False
        self.emp_task_filter = "All"      # "All" | "Pending" | "Completed"
        self.mgr_dash_status_filter = tk.StringVar(value="All")
        self.mgr_dash_emp_filter = tk.StringVar(value="All employees")
        self.filter_assignee_map = {"All employees": "__ALL__"}

        self.title("TaskTracker — Role-Based Task & Employee Manager")
        self.geometry("1220x740")
        self.minsize(980, 620)
        self.configure(bg=COLORS["bg"])

        # Top-level container switches cleanly between Login screen and App shell.
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self._configure_styles()
        self.login_frame = self._build_login_screen()
        self.shell_frame = self._build_app_shell()
        self._bind_shortcuts()

        # Start on the Role Login Screen every time the app launches.
        self.refresh_all()
        self.show_login_screen()

    # ------------------------------------------------------------------
    # Styling (ttk theme)
    # ------------------------------------------------------------------
    def _configure_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        f = self.ui_font

        style.configure("App.TFrame", background=COLORS["bg"])
        style.configure("Heading.TLabel", background=COLORS["bg"], foreground=COLORS["text"], font=(f, 20, "bold"))
        style.configure("Subheading.TLabel", background=COLORS["bg"], foreground=COLORS["muted"], font=(f, 10))
        style.configure("CardTitle.TLabel", background=COLORS["surface"], foreground=COLORS["text"], font=(f, 12, "bold"))
        style.configure("DialogTitle.TLabel", background=COLORS["surface"], foreground=COLORS["text"], font=(f, 14, "bold"))
        style.configure("FormLabel.TLabel", background=COLORS["surface"], foreground=COLORS["text"], font=(f, 10, "bold"))
        style.configure("FieldKey.TLabel", background=COLORS["surface"], foreground=COLORS["muted"], font=(f, 9, "bold"))
        style.configure("FieldVal.TLabel", background=COLORS["surface"], foreground=COLORS["text"], font=(f, 10))
        style.configure("Hint.TLabel", background=COLORS["surface"], foreground=COLORS["muted"], font=(f, 8))
        style.configure("FilterLabel.TLabel", background=COLORS["surface"], foreground=COLORS["muted"], font=(f, 9, "bold"))
        style.configure("StatusBar.TLabel", background=COLORS["surface"], foreground=COLORS["muted"], font=(f, 9), padding=(14, 6))

        style.configure("TEntry", padding=(8, 6), fieldbackground=COLORS["surface_alt"], bordercolor=COLORS["border"])
        style.configure("TCombobox", padding=(8, 5), fieldbackground=COLORS["surface_alt"], bordercolor=COLORS["border"])
        style.map("TCombobox", fieldbackground=[("readonly", COLORS["surface_alt"])])

        style.configure("Primary.TButton", background=COLORS["primary"], foreground="#FFFFFF", font=(f, 9, "bold"), padding=(13, 7), borderwidth=0)
        style.map("Primary.TButton", background=[("active", COLORS["primary_hover"]), ("disabled", "#94A3B8")])

        style.configure("Success.TButton", background=COLORS["success"], foreground="#FFFFFF", font=(f, 9, "bold"), padding=(12, 7), borderwidth=0)
        style.map("Success.TButton", background=[("active", COLORS["success_hover"]), ("disabled", "#94A3B8")])

        style.configure("Warning.TButton", background=COLORS["warning"], foreground="#FFFFFF", font=(f, 9, "bold"), padding=(12, 7), borderwidth=0)
        style.map("Warning.TButton", background=[("active", "#B45309"), ("disabled", "#94A3B8")])

        style.configure("Danger.TButton", background=COLORS["danger"], foreground="#FFFFFF", font=(f, 9, "bold"), padding=(12, 7), borderwidth=0)
        style.map("Danger.TButton", background=[("active", COLORS["danger_hover"]), ("disabled", "#94A3B8")])

        style.configure("Secondary.TButton", background="#E2E8F0", foreground=COLORS["text"], font=(f, 9, "bold"), padding=(12, 7), borderwidth=0)
        style.map("Secondary.TButton", background=[("active", "#CBD5E1"), ("disabled", "#F1F5F9")])

        style.configure("Dark.TButton", background=COLORS["sidebar"], foreground="#FFFFFF", font=(f, 9, "bold"), padding=(13, 7), borderwidth=0)
        style.map("Dark.TButton", background=[("active", COLORS["sidebar_hover"])])

        style.configure("Modern.Treeview", background=COLORS["surface"], fieldbackground=COLORS["surface"], foreground=COLORS["text"], rowheight=32, font=(f, 9), borderwidth=0)
        style.configure("Modern.Treeview.Heading", background="#F1F5F9", foreground=COLORS["muted"], font=(f, 9, "bold"), padding=(8, 8), relief="flat")
        style.map("Modern.Treeview", background=[("selected", COLORS["accent_soft"])], foreground=[("selected", COLORS["primary"])])
        style.map("Modern.Treeview.Heading", background=[("active", "#E2E8F0")])

        style.configure("Completion.Horizontal.TProgressbar", troughcolor="#E2E8F0", background=COLORS["success"], thickness=14, borderwidth=0)

    # ------------------------------------------------------------------
    # Common Widget Builders
    # ------------------------------------------------------------------
    def _make_card(self, parent):
        """Create a crisp white card with a subtle 1px border."""
        return tk.Frame(
            parent,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            bd=0,
        )

    def _build_empty_state(self, parent, icon, title_var, subtitle_var, btn_var, on_click):
        """Create a centered friendly message shown when a table has no rows."""
        frame = tk.Frame(parent, bg=COLORS["surface"], padx=24, pady=20)
        tk.Label(frame, text=icon, bg=COLORS["surface"], fg=COLORS["muted"], font=(self.ui_font, 26)).pack(pady=(0, 6))
        tk.Label(frame, textvariable=title_var, bg=COLORS["surface"], fg=COLORS["text"], font=(self.ui_font, 12, "bold")).pack()
        tk.Label(frame, textvariable=subtitle_var, bg=COLORS["surface"], fg=COLORS["muted"], font=(self.ui_font, 9), justify="center").pack(pady=(4, 12))
        ttk.Button(frame, textvariable=btn_var, style="Primary.TButton", command=on_click).pack()
        return frame

    def _show_empty_state(self, state_widget, show):
        if show:
            state_widget.place(relx=0.5, rely=0.56, anchor="center")
            state_widget.lift()
        else:
            state_widget.place_forget()

    def _configure_task_row_tags(self, tree):
        tree.tag_configure("complete", foreground="#64748B", background=COLORS["success_soft"])
        tree.tag_configure("in_progress", background=COLORS["warning_soft"])
        tree.tag_configure("overdue", foreground=COLORS["danger"], background=COLORS["danger_soft"])
        tree.tag_configure("high", foreground="#B91C1C")
        tree.tag_configure("alt", background=COLORS["surface_alt"])

    def _task_row_tag(self, task, index):
        today_iso = date.today().isoformat()
        if is_completed(task):
            return "complete"
        if task["due"] and task["due"] < today_iso:
            return "overdue"
        if task["status"] == "In progress":
            return "in_progress"
        if task["priority"] == "High":
            return "high"
        return "alt" if index % 2 == 1 else ""

    def _make_kpi_card(self, parent, col_index, label, accent, total_cols=4):
        """Create one colored-top KPI metric card and return its StringVar."""
        parent.columnconfigure(col_index, weight=1, uniform="kpi")
        card = self._make_card(parent)
        padx = (0, 12) if col_index < total_cols - 1 else (0, 0)
        card.grid(row=0, column=col_index, sticky="ew", padx=padx)
        tk.Frame(card, bg=accent, height=4).pack(fill="x")
        inner = tk.Frame(card, bg=COLORS["surface"], padx=18, pady=14)
        inner.pack(fill="x")
        tk.Label(inner, text=label, bg=COLORS["surface"], fg=COLORS["muted"], font=(self.ui_font, 9, "bold"), anchor="w").pack(fill="x")
        var = tk.StringVar(value="0")
        tk.Label(inner, textvariable=var, bg=COLORS["surface"], fg=COLORS["text"], font=(self.ui_font, 24, "bold"), anchor="w").pack(fill="x", pady=(4, 0))
        return var

    # ------------------------------------------------------------------
    # Role Login Screen (shown on launch & after Logout)
    # ------------------------------------------------------------------
    def _build_login_screen(self):
        screen = tk.Frame(self, bg=COLORS["bg"])
        screen.columnconfigure(0, weight=1)
        screen.rowconfigure(0, weight=1)

        center = tk.Frame(screen, bg=COLORS["bg"])
        center.grid(row=0, column=0)

        # Branding header
        tk.Label(
            center, text="✓ TaskTracker", bg=COLORS["bg"], fg=COLORS["text"],
            font=(self.ui_font, 28, "bold"),
        ).pack()
        tk.Label(
            center,
            text="Choose your role to continue to your workspace",
            bg=COLORS["bg"], fg=COLORS["muted"], font=(self.ui_font, 11),
        ).pack(pady=(4, 24))

        # Single centered login card
        card = self._make_card(center)
        card.pack()

        # Accent bar changes color subtly when switching between Employee and Admin.
        self.login_accent_bar = tk.Frame(card, bg=COLORS["primary"], height=5)
        self.login_accent_bar.pack(fill="x")

        body = tk.Frame(card, bg=COLORS["surface"], padx=32, pady=28, width=400)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)

        # Role selector (segmented radio buttons at the top of the card)
        ttk.Label(body, text="SELECT ROLE", style="FieldKey.TLabel").pack(anchor="w", pady=(0, 6))
        self.login_role_var = tk.StringVar(value="employee")
        role_row = tk.Frame(body, bg=COLORS["surface_alt"], padx=3, pady=3, highlightbackground=COLORS["border"], highlightthickness=1)
        role_row.pack(fill="x", pady=(0, 18))
        role_row.columnconfigure(0, weight=1, uniform="role_tab")
        role_row.columnconfigure(1, weight=1, uniform="role_tab")

        self.login_role_emp_rb = tk.Radiobutton(
            role_row,
            text="👤  Employee",
            variable=self.login_role_var,
            value="employee",
            command=self._update_login_role_ui,
            indicatoron=0,
            font=(self.ui_font, 10, "bold"),
            bd=0,
            relief="flat",
            pady=8,
            cursor="hand2",
            highlightthickness=0,
        )
        self.login_role_emp_rb.grid(row=0, column=0, sticky="ew")

        self.login_role_admin_rb = tk.Radiobutton(
            role_row,
            text="🔐  Admin",
            variable=self.login_role_var,
            value="admin",
            command=self._update_login_role_ui,
            indicatoron=0,
            font=(self.ui_font, 10, "bold"),
            bd=0,
            relief="flat",
            pady=8,
            cursor="hand2",
            highlightthickness=0,
        )
        self.login_role_admin_rb.grid(row=0, column=1, sticky="ew")

        # Short role description
        self.login_role_desc_var = tk.StringVar(value="")
        tk.Label(
            body, textvariable=self.login_role_desc_var,
            bg=COLORS["surface"], fg=COLORS["muted"], font=(self.ui_font, 9),
            wraplength=330, justify="left", anchor="w",
        ).pack(fill="x", pady=(0, 16))

        # Container holding whichever input group matches the selected role
        self.login_fields_wrap = tk.Frame(body, bg=COLORS["surface"])
        self.login_fields_wrap.pack(fill="x")

        # --- Employee Code field group ---
        self.login_emp_fields = tk.Frame(self.login_fields_wrap, bg=COLORS["surface"])
        ttk.Label(self.login_emp_fields, text="Employee Code", style="FormLabel.TLabel").pack(anchor="w")
        self.login_emp_code_var = tk.StringVar()
        self.login_emp_entry = ttk.Entry(self.login_emp_fields, textvariable=self.login_emp_code_var, width=34)
        self.login_emp_entry.pack(fill="x", pady=(4, 4))
        self.login_emp_entry.bind("<Return>", lambda _e: self.login_as_employee())
        ttk.Label(self.login_emp_fields, text="Example: JD4821", style="Hint.TLabel").pack(anchor="w")

        # --- Admin Password field group ---
        self.login_mgr_fields = tk.Frame(self.login_fields_wrap, bg=COLORS["surface"])
        ttk.Label(self.login_mgr_fields, text="Password", style="FormLabel.TLabel").pack(anchor="w")
        self.login_mgr_pw_var = tk.StringVar()
        self.login_mgr_entry = ttk.Entry(self.login_mgr_fields, textvariable=self.login_mgr_pw_var, show="•", width=34)
        self.login_mgr_entry.pack(fill="x", pady=(4, 4))
        self.login_mgr_entry.bind("<Return>", lambda _e: self.login_as_manager())
        ttk.Label(self.login_mgr_fields, text="Default password: admin123", style="Hint.TLabel").pack(anchor="w")

        # Inline error message shared by both roles
        self.login_emp_error_var = tk.StringVar(value="")
        self.login_mgr_error_var = tk.StringVar(value="")
        self.login_error_var = tk.StringVar(value="")
        tk.Label(
            body, textvariable=self.login_error_var,
            bg=COLORS["surface"], fg=COLORS["danger"], font=(self.ui_font, 8, "bold"),
            wraplength=330, justify="left", anchor="w",
        ).pack(fill="x", pady=(10, 12))

        # Single Sign In button (updates text, style, and action by selected role)
        self.login_submit_btn = ttk.Button(
            body, text="Sign In as Employee", style="Primary.TButton",
            command=self._submit_login,
        )
        self.login_submit_btn.pack(fill="x")

        # Subtle database readiness notice under the card
        self.login_note_var = tk.StringVar(value="")
        tk.Label(
            center, textvariable=self.login_note_var,
            bg=COLORS["bg"], fg=COLORS["muted"], font=(self.ui_font, 9),
        ).pack(pady=(20, 0))

        self._update_login_role_ui()
        return screen

    def _update_login_role_ui(self):
        """Show only the input field and button for the currently selected role."""
        role = self.login_role_var.get()
        self.login_error_var.set("")
        self.login_emp_error_var.set("")
        self.login_mgr_error_var.set("")

        if role == "admin":
            self.login_emp_fields.pack_forget()
            self.login_mgr_fields.pack(fill="x")
            self.login_accent_bar.configure(bg=COLORS["sidebar"])
            self.login_role_desc_var.set("Sign in to manage all employees, tasks, schedules, and Employee Info.")
            self.login_submit_btn.configure(text="Sign In as Admin", style="Dark.TButton")
            self.login_role_emp_rb.configure(bg=COLORS["surface_alt"], fg=COLORS["muted"], selectcolor=COLORS["surface_alt"])
            self.login_role_admin_rb.configure(bg=COLORS["sidebar"], fg="#FFFFFF", selectcolor=COLORS["sidebar"])
            self.login_mgr_entry.focus_set()
        else:
            self.login_mgr_fields.pack_forget()
            self.login_emp_fields.pack(fill="x")
            self.login_accent_bar.configure(bg=COLORS["primary"])
            self.login_role_desc_var.set("Enter your Employee Code to open your personal task dashboard.")
            self.login_submit_btn.configure(text="Sign In as Employee", style="Primary.TButton")
            self.login_role_emp_rb.configure(bg=COLORS["primary"], fg="#FFFFFF", selectcolor=COLORS["primary"])
            self.login_role_admin_rb.configure(bg=COLORS["surface_alt"], fg=COLORS["muted"], selectcolor=COLORS["surface_alt"])
            self.login_emp_entry.focus_set()

    def _submit_login(self):
        """Route the single Sign In button to Employee or Admin login."""
        if self.login_role_var.get() == "admin":
            self.login_as_manager()
        else:
            self.login_as_employee()

    def show_login_screen(self):
        """Log out any active session and display the Role Login Screen."""
        self.current_role = None
        self.current_employee = None
        self.active_page = None
        self.login_mgr_pw_var.set("")

        if self.created_files:
            names = " and ".join(self.created_files)
            self.login_note_var.set(f"Fresh storage created automatically: {names}.")
        elif self.db.count_employees() == 0:
            self.login_note_var.set("No employees found yet. Sign in as Admin to add your first employee.")
        else:
            count = self.db.count_employees()
            self.login_note_var.set(f"Database ready · {count} employee(s) · {len(self.tasks)} task(s).")

        self.shell_frame.grid_remove()
        self.login_frame.grid(row=0, column=0, sticky="nsew")
        self._update_login_role_ui()

    def login_as_employee(self):
        """Validate Employee Code and open the Employee Dashboard."""
        self.login_emp_error_var.set("")
        self.login_error_var.set("")
        code = self.login_emp_code_var.get().strip().upper()
        if not code:
            msg = "Please enter your Employee Code."
            self.login_emp_error_var.set(msg)
            self.login_error_var.set(msg)
            self.login_emp_entry.focus_set()
            return

        if self.db.count_employees() == 0:
            msg = "No employees found. Ask your Admin to add your account first."
            self.login_emp_error_var.set(msg)
            self.login_error_var.set(msg)
            return

        emp = self.db.get_employee(code)
        if emp is None:
            msg = f'No employee found with code "{code}".'
            self.login_emp_error_var.set(msg)
            self.login_error_var.set(msg)
            self.login_emp_entry.focus_set()
            return

        self.current_role = "employee"
        self.current_employee = emp
        self.created_files = []  # Only show first-run notice once
        self._enter_app_shell()

    def login_as_manager(self):
        """Validate Admin password and open the Admin Dashboard."""
        self.login_mgr_error_var.set("")
        self.login_error_var.set("")
        password = self.login_mgr_pw_var.get()
        if password != self.manager_password:
            msg = "Incorrect password. Please try again."
            self.login_mgr_error_var.set(msg)
            self.login_error_var.set(msg)
            self.login_mgr_entry.focus_set()
            return

        self.current_role = "manager"
        self.current_employee = None
        self.created_files = []
        self._enter_app_shell()

    # ------------------------------------------------------------------
    # Authenticated App Shell (Sidebar + Swappable Pages + Status Bar)
    # ------------------------------------------------------------------
    def _build_app_shell(self):
        shell = tk.Frame(self, bg=COLORS["bg"])
        shell.columnconfigure(1, weight=1)
        shell.rowconfigure(0, weight=1)

        # Left navigation sidebar
        sidebar = tk.Frame(shell, bg=COLORS["sidebar"], width=230)
        sidebar.grid(row=0, column=0, rowspan=2, sticky="ns")
        sidebar.grid_propagate(False)

        brand = tk.Frame(sidebar, bg=COLORS["sidebar"], padx=20, pady=22)
        brand.pack(fill="x")
        tk.Label(brand, text="✓ TaskTracker", bg=COLORS["sidebar"], fg="#FFFFFF", font=(self.ui_font, 15, "bold"), anchor="w").pack(fill="x")
        self.sidebar_role_var = tk.StringVar(value="")
        tk.Label(brand, textvariable=self.sidebar_role_var, bg=COLORS["sidebar"], fg="#93C5FD", font=(self.ui_font, 9, "bold"), anchor="w").pack(fill="x", pady=(4, 0))
        self.sidebar_user_var = tk.StringVar(value="")
        tk.Label(brand, textvariable=self.sidebar_user_var, bg=COLORS["sidebar"], fg=COLORS["sidebar_text"], font=(self.ui_font, 8), anchor="w", justify="left", wraplength=190).pack(fill="x", pady=(2, 0))

        tk.Frame(sidebar, bg="#334155", height=1).pack(fill="x", padx=16, pady=(0, 12))

        # Container where role-specific nav buttons are packed
        self.nav_container = tk.Frame(sidebar, bg=COLORS["sidebar"])
        self.nav_container.pack(fill="x")
        self.nav_buttons = {}

        # Bottom controls (Switch Role / Logout + Shortcuts)
        sidebar_footer = tk.Frame(sidebar, bg=COLORS["sidebar"], padx=14, pady=16)
        sidebar_footer.pack(side="bottom", fill="x")
        tk.Button(
            sidebar_footer,
            text="⇄  Switch Role / Log Out",
            command=self.show_login_screen,
            bg="#334155",
            fg="#FFFFFF",
            activebackground="#475569",
            activeforeground="#FFFFFF",
            font=(self.ui_font, 9, "bold"),
            relief="flat",
            bd=0,
            pady=9,
            cursor="hand2",
        ).pack(fill="x", pady=(0, 12))
        tk.Label(
            sidebar_footer,
            text="Shortcuts\nCtrl+N  Add new\nDel       Delete selected\nF5        Refresh",
            bg=COLORS["sidebar"],
            fg="#94A3B8",
            font=(self.ui_font, 8),
            justify="left",
            anchor="w",
        ).pack(fill="x", padx=4)

        # Swappable main content pages
        self.content = tk.Frame(shell, bg=COLORS["bg"])
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.columnconfigure(0, weight=1)
        self.content.rowconfigure(0, weight=1)

        # Bottom status bar
        tk.Frame(shell, bg=COLORS["border"], height=1).grid(row=1, column=1, sticky="new")
        self.status_var = tk.StringVar(value="Ready.")
        ttk.Label(shell, textvariable=self.status_var, style="StatusBar.TLabel", anchor="w").grid(
            row=1, column=1, sticky="ew", pady=(1, 0)
        )

        # Build all pages once and show only the ones allowed for the active role.
        self.pages = {
            "employee_dashboard": self._build_employee_dashboard_page(),
            "manager_dashboard": self._build_manager_dashboard_page(),
            "tasks": self._build_tasks_page(),
            "employees": self._build_employees_page(),
            "employee_info": self._build_employee_info_page(),
        }
        for page in self.pages.values():
            page.grid(row=0, column=0, sticky="nsew", padx=24, pady=20)

        return shell

    def _enter_app_shell(self):
        """Configure sidebar navigation for the logged-in role and show the shell."""
        for widget in self.nav_container.winfo_children():
            widget.destroy()
        self.nav_buttons = {}

        if self.current_role == "employee":
            emp = self.current_employee
            self.sidebar_role_var.set("EMPLOYEE PORTAL")
            self.sidebar_user_var.set(f'{employee_name(emp)} ({emp["emp_id"]})')
            nav_items = [("employee_dashboard", "  ☑   My Tasks")]
            start_page = "employee_dashboard"
        else:
            self.sidebar_role_var.set("ADMIN")
            self.sidebar_user_var.set("Full administrative access")
            nav_items = [
                ("manager_dashboard", "  ▦   Dashboard"),
                ("tasks", "  ☑   All Tasks"),
                ("employees", "  👥   Employees"),
                ("employee_info", "  ▤   Employee Info"),
            ]
            start_page = "manager_dashboard"

        for key, label in nav_items:
            btn = tk.Button(
                self.nav_container,
                text=label,
                command=lambda k=key: self.show_page(k),
                bg=COLORS["sidebar"],
                fg=COLORS["sidebar_text"],
                activebackground=COLORS["sidebar_hover"],
                activeforeground="#FFFFFF",
                font=(self.ui_font, 10, "bold"),
                anchor="w",
                padx=20,
                pady=11,
                bd=0,
                relief="flat",
                cursor="hand2",
            )
            btn.pack(fill="x", padx=10, pady=3)
            self.nav_buttons[key] = btn

        self.login_frame.grid_remove()
        self.shell_frame.grid(row=0, column=0, sticky="nsew")
        self.refresh_all()
        self.show_page(start_page)

        if self.current_role == "employee":
            self.set_status(f'Signed in as {employee_name(self.current_employee)} ({self.current_employee["emp_id"]}).')
        elif not self.employees and not self.tasks:
            self.set_status("Welcome! No employees or tasks yet — add your first employee or task.")
        else:
            self.set_status("Signed in as Admin.")

    def _bind_shortcuts(self):
        self.bind("<Control-n>", lambda _e: self._shortcut_add())
        self.bind("<Control-N>", lambda _e: self._shortcut_add())
        self.bind("<F5>", lambda _e: self.refresh_all(announce=True))
        self.bind("<Delete>", lambda _e: self._shortcut_delete())

    def _shortcut_add(self):
        if self.current_role is None:
            return
        if self.active_page in ("employees", "employee_info"):
            self.open_add_employee()
        else:
            self.open_add_task()

    def _shortcut_delete(self):
        if self.current_role is None:
            return
        if isinstance(self.focus_get(), (tk.Entry, ttk.Entry, tk.Text)):
            return
        if self.active_page == "employee_dashboard":
            self.delete_selected_task(self.emp_dash_tree)
        elif self.active_page == "manager_dashboard":
            self.delete_selected_task(self.mgr_task_tree)
        elif self.active_page == "tasks":
            self.delete_selected_task(self.task_tree)
        elif self.active_page == "employees":
            self.delete_selected_employee()

    def set_status(self, message):
        self.status_var.set(message)

    def show_page(self, page_key):
        # Guard against employees opening manager-only screens.
        if self.current_role == "employee" and page_key != "employee_dashboard":
            return
        self.active_page = page_key
        self.pages[page_key].tkraise()
        for key, btn in self.nav_buttons.items():
            btn.configure(
                bg=COLORS["sidebar_active"] if key == page_key else COLORS["sidebar"],
                fg=COLORS["sidebar_text_active"] if key == page_key else COLORS["sidebar_text"],
            )

    # ------------------------------------------------------------------
    # Employee Dashboard (only the logged-in employee's own tasks)
    # ------------------------------------------------------------------
    def _build_employee_dashboard_page(self):
        page = ttk.Frame(self.content, style="App.TFrame")
        page.columnconfigure(0, weight=1)
        page.rowconfigure(3, weight=1)

        header = ttk.Frame(page, style="App.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        header.columnconfigure(0, weight=1)

        self.emp_dash_heading_var = tk.StringVar(value="My Tasks")
        self.emp_dash_sub_var = tk.StringVar(value="")
        ttk.Label(header, textvariable=self.emp_dash_heading_var, style="Heading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(header, textvariable=self.emp_dash_sub_var, style="Subheading.TLabel").grid(row=1, column=0, sticky="w", pady=(2, 0))

        toolbar = ttk.Frame(header, style="App.TFrame")
        toolbar.grid(row=0, column=1, rowspan=2, sticky="e")
        ttk.Button(toolbar, text="+ Add Task", style="Primary.TButton", command=self.open_add_task).pack(side="left", padx=(0, 6))
        ttk.Button(toolbar, text="✓ Complete", style="Success.TButton", command=lambda: self.set_selected_task_status("Complete", self.emp_dash_tree)).pack(side="left", padx=(0, 6))
        ttk.Button(toolbar, text="↺ Pending", style="Warning.TButton", command=lambda: self.set_selected_task_status("To do", self.emp_dash_tree)).pack(side="left", padx=(0, 6))
        ttk.Button(toolbar, text="Edit", style="Secondary.TButton", command=lambda: self.open_edit_task(self.emp_dash_tree)).pack(side="left", padx=(0, 6))
        ttk.Button(toolbar, text="Delete", style="Danger.TButton", command=lambda: self.delete_selected_task(self.emp_dash_tree)).pack(side="left")

        # Summary KPI row (My Tasks, Pending, Completed)
        kpi_row = ttk.Frame(page, style="App.TFrame")
        kpi_row.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        self.emp_kpi_vars = {
            "total": self._make_kpi_card(kpi_row, 0, "My Total Tasks", COLORS["primary"], total_cols=3),
            "pending": self._make_kpi_card(kpi_row, 1, "Pending Tasks", COLORS["warning"], total_cols=3),
            "completed": self._make_kpi_card(kpi_row, 2, "Completed Tasks", COLORS["success"], total_cols=3),
        }

        # Filter bar (Search + All / Pending / Completed toggle buttons)
        filter_card = self._make_card(page)
        filter_card.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        filter_inner = tk.Frame(filter_card, bg=COLORS["surface"], padx=16, pady=12)
        filter_inner.pack(fill="x")
        filter_inner.columnconfigure(1, weight=1)

        self.emp_dash_search_var = tk.StringVar()
        self.emp_dash_search_var.trace_add("write", lambda *_: self.refresh_employee_dashboard())
        ttk.Label(filter_inner, text="Search", style="FilterLabel.TLabel").grid(row=0, column=0, padx=(0, 8))
        ttk.Entry(filter_inner, textvariable=self.emp_dash_search_var).grid(row=0, column=1, sticky="ew", padx=(0, 14))

        ttk.Label(filter_inner, text="Filter", style="FilterLabel.TLabel").grid(row=0, column=2, padx=(0, 8))
        btn_group = tk.Frame(filter_inner, bg=COLORS["surface"])
        btn_group.grid(row=0, column=3)
        self.emp_filter_btns = {}
        for mode in ("All", "Pending", "Completed"):
            b = ttk.Button(
                btn_group,
                text=mode,
                style="Primary.TButton" if mode == "All" else "Secondary.TButton",
                command=lambda m=mode: self.set_employee_task_filter(m),
            )
            b.pack(side="left", padx=(0, 6) if mode != "Completed" else (0, 0))
            self.emp_filter_btns[mode] = b

        # Split table + task details
        split = ttk.Frame(page, style="App.TFrame")
        split.grid(row=3, column=0, sticky="nsew")
        split.columnconfigure(0, weight=3)
        split.columnconfigure(1, weight=1)
        split.rowconfigure(0, weight=1)

        table_card = self._make_card(split)
        table_card.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        table_card.columnconfigure(0, weight=1)
        table_card.rowconfigure(0, weight=1)

        cols = ("id", "title", "priority", "category", "status", "due")
        self.emp_dash_tree = ttk.Treeview(table_card, columns=cols, show="headings", style="Modern.Treeview", selectmode="browse")
        for col, heading, width, anchor in (
            ("id", "ID", 80, "w"),
            ("title", "Title", 260, "w"),
            ("priority", "Priority", 85, "center"),
            ("category", "Category", 110, "w"),
            ("status", "Status", 110, "center"),
            ("due", "Due Date", 105, "center"),
        ):
            self.emp_dash_tree.heading(col, text=heading)
            self.emp_dash_tree.column(col, width=width, minwidth=65, anchor=anchor)

        self._configure_task_row_tags(self.emp_dash_tree)
        scroll = ttk.Scrollbar(table_card, orient="vertical", command=self.emp_dash_tree.yview)
        self.emp_dash_tree.configure(yscrollcommand=scroll.set)
        self.emp_dash_tree.grid(row=0, column=0, sticky="nsew", padx=(1, 0), pady=1)
        scroll.grid(row=0, column=1, sticky="ns", pady=1)
        self.emp_dash_tree.bind("<<TreeviewSelect>>", lambda _e: self.update_emp_dash_details())
        self.emp_dash_tree.bind("<Double-1>", lambda _e: self.open_edit_task(self.emp_dash_tree, show_hint=False))

        self.emp_dash_empty_title = tk.StringVar()
        self.emp_dash_empty_sub = tk.StringVar()
        self.emp_dash_empty_btn = tk.StringVar()
        self.emp_dash_empty_action = self.open_add_task
        self.emp_dash_empty = self._build_empty_state(
            table_card, "☑", self.emp_dash_empty_title, self.emp_dash_empty_sub,
            self.emp_dash_empty_btn, lambda: self.emp_dash_empty_action(),
        )

        # Details card
        detail_card = self._make_card(split)
        detail_card.grid(row=0, column=1, sticky="nsew")
        detail_inner = tk.Frame(detail_card, bg=COLORS["surface"], padx=18, pady=16)
        detail_inner.pack(fill="both", expand=True)
        ttk.Label(detail_inner, text="Task Details", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Separator(detail_inner, orient="horizontal").pack(fill="x", pady=(8, 12))

        self.emp_dash_detail_vars = {}
        for key, label in (
            ("id", "Task ID"), ("title", "Title"), ("description", "Description"),
            ("priority", "Priority"), ("category", "Category"), ("status", "Status"),
            ("created", "Created"), ("due", "Due Date"),
        ):
            ttk.Label(detail_inner, text=label.upper(), style="FieldKey.TLabel").pack(anchor="w", pady=(6, 0))
            var = tk.StringVar(value="—")
            self.emp_dash_detail_vars[key] = var
            ttk.Label(detail_inner, textvariable=var, style="FieldVal.TLabel", wraplength=240, justify="left").pack(anchor="w", pady=(1, 2))

        ttk.Separator(detail_inner, orient="horizontal").pack(fill="x", pady=(14, 10))
        ttk.Label(detail_inner, text="QUICK STATUS", style="FieldKey.TLabel").pack(anchor="w", pady=(0, 6))
        ttk.Button(detail_inner, text="✓ Mark Complete", style="Success.TButton", command=lambda: self.set_selected_task_status("Complete", self.emp_dash_tree)).pack(fill="x", pady=2)
        ttk.Button(detail_inner, text="In progress", style="Secondary.TButton", command=lambda: self.set_selected_task_status("In progress", self.emp_dash_tree)).pack(fill="x", pady=2)
        ttk.Button(detail_inner, text="↺ Mark Pending (To do)", style="Secondary.TButton", command=lambda: self.set_selected_task_status("To do", self.emp_dash_tree)).pack(fill="x", pady=2)

        return page

    def set_employee_task_filter(self, mode):
        self.emp_task_filter = mode
        for name, btn in self.emp_filter_btns.items():
            btn.configure(style="Primary.TButton" if name == mode else "Secondary.TButton")
        self.refresh_employee_dashboard()

    # ------------------------------------------------------------------
    # Admin Dashboard
    # ------------------------------------------------------------------
    def _build_manager_dashboard_page(self):
        page = ttk.Frame(self.content, style="App.TFrame")
        page.columnconfigure(0, weight=1)
        page.rowconfigure(3, weight=1)

        header = ttk.Frame(page, style="App.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="Admin Dashboard", style="Heading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            header,
            text="Overview of all employees, task progress, assignments, and work details.",
            style="Subheading.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        actions = ttk.Frame(header, style="App.TFrame")
        actions.grid(row=0, column=1, rowspan=2, sticky="e")
        ttk.Button(actions, text="+ Add Task", style="Primary.TButton", command=self.open_add_task).pack(side="left", padx=(0, 6))
        ttk.Button(actions, text="+ Add Employee", style="Secondary.TButton", command=self.open_add_employee).pack(side="left", padx=(0, 6))
        ttk.Button(actions, text="▤ Employee Info", style="Dark.TButton", command=lambda: self.show_page("employee_info")).pack(side="left")

        # 4 Summary KPI cards
        kpi_row = ttk.Frame(page, style="App.TFrame")
        kpi_row.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        self.kpi_vars = {
            "employees": self._make_kpi_card(kpi_row, 0, "Total Employees", COLORS["purple"]),
            "total": self._make_kpi_card(kpi_row, 1, "Total Tasks", COLORS["primary"]),
            "pending": self._make_kpi_card(kpi_row, 2, "Pending Tasks", COLORS["warning"]),
            "completed": self._make_kpi_card(kpi_row, 3, "Completed Tasks", COLORS["success"]),
        }

        # Completion progress bar card
        prog_card = self._make_card(page)
        prog_card.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        prog_inner = tk.Frame(prog_card, bg=COLORS["surface"], padx=20, pady=12)
        prog_inner.pack(fill="x")
        top = tk.Frame(prog_inner, bg=COLORS["surface"])
        top.pack(fill="x", pady=(0, 6))
        ttk.Label(top, text="Overall Task Completion", style="CardTitle.TLabel").pack(side="left")
        self.progress_text_var = tk.StringVar(value="0% complete (0 of 0 tasks)")
        tk.Label(top, textvariable=self.progress_text_var, bg=COLORS["surface"], fg=COLORS["muted"], font=(self.ui_font, 9, "bold")).pack(side="right")
        self.progress_bar = ttk.Progressbar(prog_inner, style="Completion.Horizontal.TProgressbar", orient="horizontal", mode="determinate", maximum=100)
        self.progress_bar.pack(fill="x")

        # Split bottom: All Tasks (with filters & quick actions) + All Employees
        split = ttk.Frame(page, style="App.TFrame")
        split.grid(row=3, column=0, sticky="nsew")
        split.columnconfigure(0, weight=3)
        split.columnconfigure(1, weight=2)
        split.rowconfigure(0, weight=1)

        # --- Left Card: All Tasks ---
        task_card = self._make_card(split)
        task_card.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        task_card.columnconfigure(0, weight=1)
        task_card.rowconfigure(2, weight=1)

        t_head = tk.Frame(task_card, bg=COLORS["surface"], padx=16, pady=12)
        t_head.grid(row=0, column=0, sticky="ew")
        ttk.Label(t_head, text="All Tasks", style="CardTitle.TLabel").pack(side="left")
        t_btns = tk.Frame(t_head, bg=COLORS["surface"])
        t_btns.pack(side="right")
        ttk.Button(t_btns, text="✓ Complete", style="Success.TButton", command=lambda: self.set_selected_task_status("Complete", self.mgr_task_tree)).pack(side="left", padx=(0, 4))
        ttk.Button(t_btns, text="↺ Pending", style="Warning.TButton", command=lambda: self.set_selected_task_status("To do", self.mgr_task_tree)).pack(side="left", padx=(0, 4))
        ttk.Button(t_btns, text="Reassign", style="Secondary.TButton", command=lambda: self.open_reassign_task(self.mgr_task_tree)).pack(side="left", padx=(0, 4))
        ttk.Button(t_btns, text="Delete", style="Danger.TButton", command=lambda: self.delete_selected_task(self.mgr_task_tree)).pack(side="left")

        t_filter = tk.Frame(task_card, bg=COLORS["surface"], padx=16, pady=0)
        t_filter.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        ttk.Label(t_filter, text="Employee", style="FilterLabel.TLabel").pack(side="left", padx=(0, 6))
        self.mgr_emp_filter_cb = ttk.Combobox(t_filter, textvariable=self.mgr_dash_emp_filter, values=("All employees",), state="readonly", width=20)
        self.mgr_emp_filter_cb.pack(side="left", padx=(0, 12))
        self.mgr_emp_filter_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh_manager_dashboard())

        ttk.Label(t_filter, text="Status", style="FilterLabel.TLabel").pack(side="left", padx=(0, 6))
        mgr_st_cb = ttk.Combobox(t_filter, textvariable=self.mgr_dash_status_filter, values=("All", "Pending", "Completed"), state="readonly", width=12)
        mgr_st_cb.pack(side="left", padx=(0, 10))
        mgr_st_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh_manager_dashboard())

        t_wrap = tk.Frame(task_card, bg=COLORS["surface"], padx=14, pady=0)
        t_wrap.grid(row=2, column=0, sticky="nsew", pady=(0, 14))
        t_wrap.columnconfigure(0, weight=1)
        t_wrap.rowconfigure(0, weight=1)

        self.mgr_task_tree = ttk.Treeview(
            t_wrap, columns=("id", "title", "status", "priority", "assignee"),
            show="headings", style="Modern.Treeview", selectmode="browse",
        )
        for col, heading, width, anchor in (
            ("id", "ID", 72, "w"),
            ("title", "Title", 190, "w"),
            ("status", "Status", 95, "center"),
            ("priority", "Priority", 75, "center"),
            ("assignee", "Assigned To", 110, "w"),
        ):
            self.mgr_task_tree.heading(col, text=heading)
            self.mgr_task_tree.column(col, width=width, minwidth=60, anchor=anchor)
        self._configure_task_row_tags(self.mgr_task_tree)
        mt_scroll = ttk.Scrollbar(t_wrap, orient="vertical", command=self.mgr_task_tree.yview)
        self.mgr_task_tree.configure(yscrollcommand=mt_scroll.set)
        self.mgr_task_tree.grid(row=0, column=0, sticky="nsew")
        mt_scroll.grid(row=0, column=1, sticky="ns")
        self.mgr_task_tree.bind("<Double-1>", lambda _e: self.open_edit_task(self.mgr_task_tree, show_hint=False))

        self.mgr_task_empty_title = tk.StringVar()
        self.mgr_task_empty_sub = tk.StringVar()
        self.mgr_task_empty_btn = tk.StringVar()
        self.mgr_task_empty_action = self.open_add_task
        self.mgr_task_empty = self._build_empty_state(
            t_wrap, "☑", self.mgr_task_empty_title, self.mgr_task_empty_sub,
            self.mgr_task_empty_btn, lambda: self.mgr_task_empty_action(),
        )

        # --- Right Card: All Employees ---
        emp_card = self._make_card(split)
        emp_card.grid(row=0, column=1, sticky="nsew")
        emp_card.columnconfigure(0, weight=1)
        emp_card.rowconfigure(1, weight=1)

        e_head = tk.Frame(emp_card, bg=COLORS["surface"], padx=16, pady=12)
        e_head.grid(row=0, column=0, sticky="ew")
        ttk.Label(e_head, text="All Employees", style="CardTitle.TLabel").pack(side="left")
        ttk.Button(e_head, text="Work Info →", style="Secondary.TButton", command=self._mgr_dash_open_emp_info).pack(side="right")

        e_wrap = tk.Frame(emp_card, bg=COLORS["surface"], padx=14, pady=0)
        e_wrap.grid(row=1, column=0, sticky="nsew", pady=(0, 14))
        e_wrap.columnconfigure(0, weight=1)
        e_wrap.rowconfigure(0, weight=1)

        self.mgr_emp_tree = ttk.Treeview(
            e_wrap, columns=("emp_id", "name", "department", "tasks"),
            show="headings", style="Modern.Treeview", selectmode="browse",
        )
        for col, heading, width, anchor in (
            ("emp_id", "Code", 74, "w"),
            ("name", "Name", 135, "w"),
            ("department", "Department", 100, "w"),
            ("tasks", "Tasks", 55, "center"),
        ):
            self.mgr_emp_tree.heading(col, text=heading)
            self.mgr_emp_tree.column(col, width=width, minwidth=50, anchor=anchor)
        self.mgr_emp_tree.tag_configure("alt", background=COLORS["surface_alt"])
        me_scroll = ttk.Scrollbar(e_wrap, orient="vertical", command=self.mgr_emp_tree.yview)
        self.mgr_emp_tree.configure(yscrollcommand=me_scroll.set)
        self.mgr_emp_tree.grid(row=0, column=0, sticky="nsew")
        me_scroll.grid(row=0, column=1, sticky="ns")
        self.mgr_emp_tree.bind("<Double-1>", lambda _e: self._mgr_dash_open_emp_info(show_hint=False))

        self.mgr_emp_empty_title = tk.StringVar()
        self.mgr_emp_empty_sub = tk.StringVar()
        self.mgr_emp_empty_btn = tk.StringVar()
        self.mgr_emp_empty = self._build_empty_state(
            e_wrap, "👥", self.mgr_emp_empty_title, self.mgr_emp_empty_sub,
            self.mgr_emp_empty_btn, self.open_add_employee,
        )

        return page

    # ------------------------------------------------------------------
    # Admin Page: All Tasks
    # ------------------------------------------------------------------
    def _build_tasks_page(self):
        page = ttk.Frame(self.content, style="App.TFrame")
        page.columnconfigure(0, weight=1)
        page.rowconfigure(2, weight=1)

        header = ttk.Frame(page, style="App.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="All Tasks", style="Heading.TLabel").grid(row=0, column=0, sticky="w")
        self.task_count_var = tk.StringVar(value="0 tasks")
        ttk.Label(header, textvariable=self.task_count_var, style="Subheading.TLabel").grid(row=1, column=0, sticky="w", pady=(2, 0))

        toolbar = ttk.Frame(header, style="App.TFrame")
        toolbar.grid(row=0, column=1, rowspan=2, sticky="e")
        ttk.Button(toolbar, text="+ Add Task", style="Primary.TButton", command=self.open_add_task).pack(side="left", padx=(0, 6))
        ttk.Button(toolbar, text="✓ Complete", style="Success.TButton", command=lambda: self.set_selected_task_status("Complete", self.task_tree)).pack(side="left", padx=(0, 6))
        ttk.Button(toolbar, text="↺ Pending", style="Warning.TButton", command=lambda: self.set_selected_task_status("To do", self.task_tree)).pack(side="left", padx=(0, 6))
        ttk.Button(toolbar, text="Reassign", style="Secondary.TButton", command=lambda: self.open_reassign_task(self.task_tree)).pack(side="left", padx=(0, 6))
        ttk.Button(toolbar, text="Edit", style="Secondary.TButton", command=lambda: self.open_edit_task(self.task_tree)).pack(side="left", padx=(0, 6))
        ttk.Button(toolbar, text="Delete", style="Danger.TButton", command=lambda: self.delete_selected_task(self.task_tree)).pack(side="left")

        filter_card = self._make_card(page)
        filter_card.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        filter_inner = tk.Frame(filter_card, bg=COLORS["surface"], padx=16, pady=12)
        filter_inner.pack(fill="x")
        filter_inner.columnconfigure(1, weight=1)

        self.task_search_var = tk.StringVar()
        self.task_status_filter = tk.StringVar(value="All")
        self.task_priority_filter = tk.StringVar(value="All")
        self.task_assignee_filter = tk.StringVar(value="All employees")
        self.task_search_var.trace_add("write", lambda *_: self.refresh_task_table())

        ttk.Label(filter_inner, text="Search", style="FilterLabel.TLabel").grid(row=0, column=0, padx=(0, 6))
        ttk.Entry(filter_inner, textvariable=self.task_search_var).grid(row=0, column=1, sticky="ew", padx=(0, 14))

        ttk.Label(filter_inner, text="Status", style="FilterLabel.TLabel").grid(row=0, column=2, padx=(0, 6))
        status_cb = ttk.Combobox(filter_inner, textvariable=self.task_status_filter, values=("All", "Pending", "Completed") + STATUSES, state="readonly", width=13)
        status_cb.grid(row=0, column=3, padx=(0, 14))
        status_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh_task_table())

        ttk.Label(filter_inner, text="Priority", style="FilterLabel.TLabel").grid(row=0, column=4, padx=(0, 6))
        priority_cb = ttk.Combobox(filter_inner, textvariable=self.task_priority_filter, values=("All",) + PRIORITIES, state="readonly", width=10)
        priority_cb.grid(row=0, column=5, padx=(0, 14))
        priority_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh_task_table())

        ttk.Label(filter_inner, text="Employee", style="FilterLabel.TLabel").grid(row=0, column=6, padx=(0, 6))
        self.task_assignee_cb = ttk.Combobox(filter_inner, textvariable=self.task_assignee_filter, values=("All employees",), state="readonly", width=22)
        self.task_assignee_cb.grid(row=0, column=7, padx=(0, 10))
        self.task_assignee_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh_task_table())

        ttk.Button(filter_inner, text="Clear", style="Secondary.TButton", command=self.clear_task_filters).grid(row=0, column=8)

        split = ttk.Frame(page, style="App.TFrame")
        split.grid(row=2, column=0, sticky="nsew")
        split.columnconfigure(0, weight=3)
        split.columnconfigure(1, weight=1)
        split.rowconfigure(0, weight=1)

        table_card = self._make_card(split)
        table_card.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        table_card.columnconfigure(0, weight=1)
        table_card.rowconfigure(0, weight=1)

        self.task_tree = ttk.Treeview(
            table_card, columns=("id", "title", "priority", "category", "status", "due", "assignee"),
            show="headings", style="Modern.Treeview", selectmode="browse",
        )
        for col, heading, width, anchor in (
            ("id", "ID", 78, "w"), ("title", "Title", 220, "w"), ("priority", "Priority", 82, "center"),
            ("category", "Category", 100, "w"), ("status", "Status", 105, "center"),
            ("due", "Due Date", 98, "center"), ("assignee", "Assignee", 95, "center"),
        ):
            self.task_tree.heading(col, text=heading, command=lambda c=col: self.sort_tasks_by(c))
            self.task_tree.column(col, width=width, minwidth=65, anchor=anchor)

        self._configure_task_row_tags(self.task_tree)
        task_scroll = ttk.Scrollbar(table_card, orient="vertical", command=self.task_tree.yview)
        self.task_tree.configure(yscrollcommand=task_scroll.set)
        self.task_tree.grid(row=0, column=0, sticky="nsew", padx=(1, 0), pady=1)
        task_scroll.grid(row=0, column=1, sticky="ns", pady=1)
        self.task_tree.bind("<<TreeviewSelect>>", lambda _e: self.update_task_details_panel())
        self.task_tree.bind("<Double-1>", lambda _e: self.open_edit_task(self.task_tree, show_hint=False))

        self.task_empty_title = tk.StringVar()
        self.task_empty_sub = tk.StringVar()
        self.task_empty_btn = tk.StringVar()
        self.task_empty_action = self.open_add_task
        self.task_empty = self._build_empty_state(
            table_card, "☑", self.task_empty_title, self.task_empty_sub,
            self.task_empty_btn, lambda: self.task_empty_action(),
        )

        detail_card = self._make_card(split)
        detail_card.grid(row=0, column=1, sticky="nsew")
        detail_inner = tk.Frame(detail_card, bg=COLORS["surface"], padx=18, pady=16)
        detail_inner.pack(fill="both", expand=True)
        ttk.Label(detail_inner, text="Task Details", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Separator(detail_inner, orient="horizontal").pack(fill="x", pady=(8, 12))

        self.task_detail_vars = {}
        for key, label in (
            ("id", "Task ID"), ("title", "Title"), ("description", "Description"),
            ("priority", "Priority"), ("category", "Category"), ("status", "Status"),
            ("created", "Created"), ("due", "Due Date"), ("assignee", "Assigned To"),
        ):
            ttk.Label(detail_inner, text=label.upper(), style="FieldKey.TLabel").pack(anchor="w", pady=(6, 0))
            var = tk.StringVar(value="—")
            self.task_detail_vars[key] = var
            ttk.Label(detail_inner, textvariable=var, style="FieldVal.TLabel", wraplength=240, justify="left").pack(anchor="w", pady=(1, 2))

        ttk.Separator(detail_inner, orient="horizontal").pack(fill="x", pady=(14, 10))
        ttk.Label(detail_inner, text="CHANGE STATUS", style="FieldKey.TLabel").pack(anchor="w", pady=(0, 6))
        for st in STATUSES:
            ttk.Button(
                detail_inner,
                text=st,
                style="Success.TButton" if st == "Complete" else "Secondary.TButton",
                command=lambda s=st: self.set_selected_task_status(s, self.task_tree),
            ).pack(fill="x", pady=2)

        return page

    # ------------------------------------------------------------------
    # Admin Page: Employees
    # ------------------------------------------------------------------
    def _build_employees_page(self):
        page = ttk.Frame(self.content, style="App.TFrame")
        page.columnconfigure(0, weight=1)
        page.rowconfigure(2, weight=1)

        header = ttk.Frame(page, style="App.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="Employees", style="Heading.TLabel").grid(row=0, column=0, sticky="w")
        self.emp_count_var = tk.StringVar(value="0 employees")
        ttk.Label(header, textvariable=self.emp_count_var, style="Subheading.TLabel").grid(row=1, column=0, sticky="w", pady=(2, 0))

        toolbar = ttk.Frame(header, style="App.TFrame")
        toolbar.grid(row=0, column=1, rowspan=2, sticky="e")
        ttk.Button(toolbar, text="+ Add Employee", style="Primary.TButton", command=self.open_add_employee).pack(side="left", padx=(0, 6))
        ttk.Button(toolbar, text="Edit", style="Secondary.TButton", command=lambda: self.open_edit_employee()).pack(side="left", padx=(0, 6))
        ttk.Button(toolbar, text="Delete", style="Danger.TButton", command=self.delete_selected_employee).pack(side="left")

        search_card = self._make_card(page)
        search_card.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        search_inner = tk.Frame(search_card, bg=COLORS["surface"], padx=16, pady=12)
        search_inner.pack(fill="x")
        search_inner.columnconfigure(1, weight=1)

        self.emp_search_var = tk.StringVar()
        self.emp_search_var.trace_add("write", lambda *_: self.refresh_employee_table())
        ttk.Label(search_inner, text="Search by code, name, or email", style="FilterLabel.TLabel").grid(row=0, column=0, padx=(0, 10))
        ttk.Entry(search_inner, textvariable=self.emp_search_var).grid(row=0, column=1, sticky="ew", padx=(0, 10))
        ttk.Button(search_inner, text="Clear", style="Secondary.TButton", command=lambda: self.emp_search_var.set("")).grid(row=0, column=2)

        split = ttk.Frame(page, style="App.TFrame")
        split.grid(row=2, column=0, sticky="nsew")
        split.columnconfigure(0, weight=3)
        split.columnconfigure(1, weight=1)
        split.rowconfigure(0, weight=1)

        table_card = self._make_card(split)
        table_card.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        table_card.columnconfigure(0, weight=1)
        table_card.rowconfigure(0, weight=1)

        self.emp_tree = ttk.Treeview(
            table_card, columns=("emp_id", "name", "department", "job_title", "email", "on_days", "off_days"),
            show="headings", style="Modern.Treeview", selectmode="browse",
        )
        for col, heading, width, anchor in (
            ("emp_id", "Code", 82, "w"), ("name", "Full Name", 170, "w"), ("department", "Department", 110, "w"),
            ("job_title", "Job Title", 125, "w"), ("email", "Email", 175, "w"),
            ("on_days", "On Days", 85, "center"), ("off_days", "Off Days", 85, "center"),
        ):
            self.emp_tree.heading(col, text=heading, command=lambda c=col: self.sort_employees_by(c))
            self.emp_tree.column(col, width=width, minwidth=65, anchor=anchor)

        self.emp_tree.tag_configure("alt", background=COLORS["surface_alt"])
        emp_scroll = ttk.Scrollbar(table_card, orient="vertical", command=self.emp_tree.yview)
        self.emp_tree.configure(yscrollcommand=emp_scroll.set)
        self.emp_tree.grid(row=0, column=0, sticky="nsew", padx=(1, 0), pady=1)
        emp_scroll.grid(row=0, column=1, sticky="ns", pady=1)
        self.emp_tree.bind("<<TreeviewSelect>>", lambda _e: self.update_employee_details_panel())
        self.emp_tree.bind("<Double-1>", lambda _e: self.open_edit_employee(show_hint=False))

        self.emp_empty_title = tk.StringVar()
        self.emp_empty_sub = tk.StringVar()
        self.emp_empty_btn = tk.StringVar()
        self.emp_empty_action = self.open_add_employee
        self.emp_empty = self._build_empty_state(
            table_card, "👥", self.emp_empty_title, self.emp_empty_sub,
            self.emp_empty_btn, lambda: self.emp_empty_action(),
        )

        detail_card = self._make_card(split)
        detail_card.grid(row=0, column=1, sticky="nsew")
        detail_inner = tk.Frame(detail_card, bg=COLORS["surface"], padx=18, pady=16)
        detail_inner.pack(fill="both", expand=True)
        ttk.Label(detail_inner, text="Employee Details", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Separator(detail_inner, orient="horizontal").pack(fill="x", pady=(8, 12))

        self.emp_detail_vars = {}
        for key, label in (
            ("emp_id", "Employee Code"), ("name", "Full Name"), ("department", "Department"),
            ("job_title", "Job Title"), ("email", "Email"), ("phone", "Phone"),
            ("hire_date", "Hire Date"), ("schedule", "Work Schedule"), ("address", "Address"),
            ("task_count", "Assigned Tasks"),
        ):
            ttk.Label(detail_inner, text=label.upper(), style="FieldKey.TLabel").pack(anchor="w", pady=(5, 0))
            var = tk.StringVar(value="—")
            self.emp_detail_vars[key] = var
            ttk.Label(detail_inner, textvariable=var, style="FieldVal.TLabel", wraplength=240, justify="left").pack(anchor="w", pady=(1, 2))

        ttk.Separator(detail_inner, orient="horizontal").pack(fill="x", pady=(14, 10))
        ttk.Button(detail_inner, text="View Assigned Tasks →", style="Primary.TButton", command=self.view_selected_employee_tasks).pack(fill="x", pady=(0, 6))
        ttk.Button(detail_inner, text="Manage Work Info →", style="Secondary.TButton", command=self.open_selected_employee_info).pack(fill="x")

        return page

    # ------------------------------------------------------------------
    # Admin Page: Employee Info (Work Details)
    # ------------------------------------------------------------------
    def _build_employee_info_page(self):
        page = ttk.Frame(self.content, style="App.TFrame")
        page.columnconfigure(0, weight=1)
        page.rowconfigure(1, weight=1)

        header = ttk.Frame(page, style="App.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="Employee Info", style="Heading.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            header,
            text="Select an employee by code or name to update their department, role, and shift schedule.",
            style="Subheading.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))
        ttk.Button(header, text="+ Add Employee", style="Secondary.TButton", command=self.open_add_employee).grid(row=0, column=1, rowspan=2, sticky="e")

        split = ttk.Frame(page, style="App.TFrame")
        split.grid(row=1, column=0, sticky="nsew")
        split.columnconfigure(0, weight=1, uniform="info")
        split.columnconfigure(1, weight=1, uniform="info")
        split.rowconfigure(0, weight=1)

        form_card = self._make_card(split)
        form_card.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        form_inner = tk.Frame(form_card, bg=COLORS["surface"], padx=24, pady=20)
        form_inner.pack(fill="both", expand=True)
        form_inner.columnconfigure(1, weight=1)

        ttk.Label(form_inner, text="Work Details Form", style="CardTitle.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(form_inner, text="Enter an Employee Code manually or pick someone from the list on the right.", style="Hint.TLabel").grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 10))
        ttk.Separator(form_inner, orient="horizontal").grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 14))

        self.info_pick_map = {}
        self.info_pick_var = tk.StringVar(value="")
        self.info_code_var = tk.StringVar()
        self.info_dept_var = tk.StringVar()
        self.info_role_var = tk.StringVar()
        self.info_on_days_var = tk.StringVar()
        self.info_off_days_var = tk.StringVar()
        self.info_banner_var = tk.StringVar(value="No employee loaded yet. Enter a code or select one from the list.")
        self.info_loaded_code = None

        ttk.Label(form_inner, text="Select Employee", style="FormLabel.TLabel").grid(row=3, column=0, sticky="w", padx=(0, 14), pady=6)
        self.info_pick_cb = ttk.Combobox(form_inner, textvariable=self.info_pick_var, values=(), state="readonly")
        self.info_pick_cb.grid(row=3, column=1, sticky="ew", pady=4)
        self.info_pick_cb.bind("<<ComboboxSelected>>", lambda _e: self._on_info_dropdown_select())

        ttk.Label(form_inner, text="Employee Code *", style="FormLabel.TLabel").grid(row=4, column=0, sticky="w", padx=(0, 14), pady=6)
        code_row = tk.Frame(form_inner, bg=COLORS["surface"])
        code_row.grid(row=4, column=1, sticky="ew", pady=4)
        code_row.columnconfigure(0, weight=1)
        self.info_code_entry = ttk.Entry(code_row, textvariable=self.info_code_var)
        self.info_code_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.info_code_entry.bind("<Return>", lambda _e: self.load_employee_info())
        ttk.Button(code_row, text="Load", style="Secondary.TButton", command=self.load_employee_info).grid(row=0, column=1)

        self.info_banner = tk.Label(
            form_inner, textvariable=self.info_banner_var,
            bg=COLORS["surface_alt"], fg=COLORS["muted"], font=(self.ui_font, 9),
            anchor="w", justify="left", wraplength=360, padx=12, pady=9,
            highlightbackground=COLORS["border"], highlightthickness=1,
        )
        self.info_banner.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(10, 14))

        for row_idx, label, var, hint in (
            (6, "Department", self.info_dept_var, "Defaults to Unassigned if left blank."),
            (8, "Role / Job title", self.info_role_var, "Defaults to Unassigned if left blank."),
            (10, "Shift Days (On days)", self.info_on_days_var, "Example: Mon-Fri (defaults to Mon-Fri)."),
            (12, "Off Days", self.info_off_days_var, "Example: Sat-Sun (defaults to Sat-Sun)."),
        ):
            ttk.Label(form_inner, text=label, style="FormLabel.TLabel").grid(row=row_idx, column=0, sticky="w", padx=(0, 14), pady=(6, 2))
            ttk.Entry(form_inner, textvariable=var).grid(row=row_idx, column=1, sticky="ew", pady=(4, 2))
            ttk.Label(form_inner, text=hint, style="Hint.TLabel").grid(row=row_idx + 1, column=1, sticky="w", pady=(0, 8))

        ttk.Separator(form_inner, orient="horizontal").grid(row=14, column=0, columnspan=2, sticky="ew", pady=(14, 14))
        btn_row = tk.Frame(form_inner, bg=COLORS["surface"])
        btn_row.grid(row=15, column=0, columnspan=2, sticky="e")
        ttk.Button(btn_row, text="Clear Form", style="Secondary.TButton", command=self.clear_employee_info_form).pack(side="left", padx=(0, 8))
        ttk.Button(btn_row, text="Save Employee Info", style="Primary.TButton", command=self.save_employee_info).pack(side="left")

        list_card = self._make_card(split)
        list_card.grid(row=0, column=1, sticky="nsew")
        list_card.columnconfigure(0, weight=1)
        list_card.rowconfigure(2, weight=1)

        list_header = tk.Frame(list_card, bg=COLORS["surface"], padx=20, pady=14)
        list_header.grid(row=0, column=0, sticky="ew")
        ttk.Label(list_header, text="Choose an Employee", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(list_header, text="Click any row to load their code and current work details.", style="Hint.TLabel").pack(anchor="w", pady=(2, 0))

        search_row = tk.Frame(list_card, bg=COLORS["surface"], padx=20, pady=0)
        search_row.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        search_row.columnconfigure(0, weight=1)
        self.info_search_var = tk.StringVar()
        self.info_search_var.trace_add("write", lambda *_: self.refresh_employee_info_list())
        ttk.Entry(search_row, textvariable=self.info_search_var).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(search_row, text="Clear", style="Secondary.TButton", command=lambda: self.info_search_var.set("")).grid(row=0, column=1)

        table_wrap = tk.Frame(list_card, bg=COLORS["surface"], padx=16, pady=0)
        table_wrap.grid(row=2, column=0, sticky="nsew", pady=(0, 16))
        table_wrap.columnconfigure(0, weight=1)
        table_wrap.rowconfigure(0, weight=1)

        self.info_tree = ttk.Treeview(
            table_wrap, columns=("emp_id", "name", "department", "job_title"),
            show="headings", style="Modern.Treeview", selectmode="browse",
        )
        for col, heading, width, anchor in (
            ("emp_id", "Code", 78, "w"), ("name", "Full Name", 150, "w"),
            ("department", "Department", 105, "w"), ("job_title", "Role / Title", 115, "w"),
        ):
            self.info_tree.heading(col, text=heading)
            self.info_tree.column(col, width=width, minwidth=65, anchor=anchor)
        self.info_tree.tag_configure("alt", background=COLORS["surface_alt"])
        info_scroll = ttk.Scrollbar(table_wrap, orient="vertical", command=self.info_tree.yview)
        self.info_tree.configure(yscrollcommand=info_scroll.set)
        self.info_tree.grid(row=0, column=0, sticky="nsew")
        info_scroll.grid(row=0, column=1, sticky="ns")
        self.info_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_info_tree_select())

        self.info_empty_title = tk.StringVar()
        self.info_empty_sub = tk.StringVar()
        self.info_empty_btn = tk.StringVar()
        self.info_empty_action = self.open_add_employee
        self.info_empty = self._build_empty_state(
            table_wrap, "👥", self.info_empty_title, self.info_empty_sub,
            self.info_empty_btn, lambda: self.info_empty_action(),
        )

        return page

    # ------------------------------------------------------------------
    # Data Refresh Methods
    # ------------------------------------------------------------------
    def refresh_all(self, announce=False):
        """Reload employees and tasks across every view and filter dropdown."""
        self.employees = self.db.get_all_employees()
        if self.current_role == "employee" and self.current_employee:
            fresh = self.db.get_employee(self.current_employee["emp_id"])
            if fresh is None:
                self.show_login_screen()
                return
            self.current_employee = fresh

        self.refresh_assignee_filter()
        self.refresh_employee_dashboard()
        self.refresh_manager_dashboard()
        self.refresh_task_table()
        self.refresh_employee_table()
        self.refresh_employee_info_page()
        if announce:
            self.set_status("Refreshed tasks and employee directory.")

    def refresh_assignee_filter(self):
        self.filter_assignee_map = {"All employees": "__ALL__", "Unassigned only": ""}
        for emp in self.employees:
            self.filter_assignee_map[format_employee_option(emp)] = emp["emp_id"]

        options = list(self.filter_assignee_map.keys())
        for cb, var in (
            (self.task_assignee_cb, self.task_assignee_filter),
            (self.mgr_emp_filter_cb, self.mgr_dash_emp_filter),
        ):
            prev = var.get()
            cb.configure(values=options)
            var.set(prev if prev in self.filter_assignee_map else "All employees")

    def refresh_employee_dashboard(self):
        if self.current_role != "employee" or not self.current_employee:
            return
        emp = self.current_employee
        code = emp["emp_id"]

        self.emp_dash_heading_var.set(f"My Tasks — {employee_name(emp)}")
        dept = emp.get("department") or "Unassigned"
        role = emp.get("job_title") or "Unassigned"
        on_days = emp.get("on_days") or "Mon-Fri"
        self.emp_dash_sub_var.set(f"{code}  ·  {dept}  ·  {role}  ·  Shift: {on_days}")

        my_tasks = [t for t in self.tasks if t["assignee"] == code]
        total = len(my_tasks)
        completed = sum(1 for t in my_tasks if is_completed(t))
        pending = total - completed
        self.emp_kpi_vars["total"].set(str(total))
        self.emp_kpi_vars["pending"].set(str(pending))
        self.emp_kpi_vars["completed"].set(str(completed))

        query = self.emp_dash_search_var.get().strip().lower()
        filtered = []
        for t in my_tasks:
            if self.emp_task_filter == "Pending" and is_completed(t):
                continue
            if self.emp_task_filter == "Completed" and not is_completed(t):
                continue
            if query and query not in f'{t["id"]} {t["title"]} {t["description"]} {t["category"]}'.lower():
                continue
            filtered.append(t)

        selected = self.emp_dash_tree.selection()
        keep_id = selected[0] if selected else None
        self.emp_dash_tree.delete(*self.emp_dash_tree.get_children())
        for idx, t in enumerate(filtered):
            tag = self._task_row_tag(t, idx)
            self.emp_dash_tree.insert(
                "", "end", iid=t["id"],
                values=(t["id"], t["title"], t["priority"], t["category"], t["status"], t["due"] or "—"),
                tags=(tag,) if tag else (),
            )

        if not filtered:
            if total == 0:
                self.emp_dash_empty_title.set("No tasks assigned to you yet.")
                self.emp_dash_empty_sub.set("Click '+ Add Task' to create your first personal task!")
                self.emp_dash_empty_btn.set("+ Add Task")
                self.emp_dash_empty_action = self.open_add_task
            else:
                self.emp_dash_empty_title.set("No tasks match your filter.")
                self.emp_dash_empty_sub.set("Try switching between All, Pending, and Completed.")
                self.emp_dash_empty_btn.set("Show All")
                self.emp_dash_empty_action = lambda: (self.emp_dash_search_var.set(""), self.set_employee_task_filter("All"))
            self._show_empty_state(self.emp_dash_empty, True)
        else:
            self._show_empty_state(self.emp_dash_empty, False)

        if keep_id and self.emp_dash_tree.exists(keep_id):
            self.emp_dash_tree.selection_set(keep_id)
        self.update_emp_dash_details()

    def update_emp_dash_details(self):
        selected = self.emp_dash_tree.selection()
        task = find_task(self.tasks, selected[0]) if selected else None
        if task is None or (self.current_employee and task["assignee"] != self.current_employee["emp_id"]):
            for var in self.emp_dash_detail_vars.values():
                var.set("—")
            return
        for key in ("id", "title", "priority", "category", "status", "created"):
            self.emp_dash_detail_vars[key].set(task[key])
        self.emp_dash_detail_vars["description"].set(task["description"] or "(none)")
        self.emp_dash_detail_vars["due"].set(task["due"] or "(none)")

    def refresh_manager_dashboard(self):
        total = len(self.tasks)
        completed = sum(1 for t in self.tasks if is_completed(t))
        pending = total - completed
        self.kpi_vars["employees"].set(str(len(self.employees)))
        self.kpi_vars["total"].set(str(total))
        self.kpi_vars["pending"].set(str(pending))
        self.kpi_vars["completed"].set(str(completed))

        pct = int(round((completed / total) * 100)) if total else 0
        self.progress_bar["value"] = pct
        self.progress_text_var.set(f"{pct}% complete ({completed} of {total} tasks)")

        emp_filter = self.filter_assignee_map.get(self.mgr_dash_emp_filter.get(), "__ALL__")
        st_filter = self.mgr_dash_status_filter.get()
        rows = []
        for t in self.tasks:
            if emp_filter != "__ALL__" and t["assignee"] != emp_filter:
                continue
            if st_filter == "Pending" and is_completed(t):
                continue
            if st_filter == "Completed" and not is_completed(t):
                continue
            rows.append(t)

        emp_lookup = {e["emp_id"]: employee_name(e) for e in self.employees}
        selected = self.mgr_task_tree.selection()
        keep_id = selected[0] if selected else None
        self.mgr_task_tree.delete(*self.mgr_task_tree.get_children())
        for idx, t in enumerate(rows):
            code = t["assignee"]
            assigned = emp_lookup.get(code, code) if code else "Unassigned"
            tag = self._task_row_tag(t, idx)
            self.mgr_task_tree.insert(
                "", "end", iid=t["id"],
                values=(t["id"], t["title"], t["status"], t["priority"], assigned),
                tags=(tag,) if tag else (),
            )

        if not rows:
            if total == 0:
                self.mgr_task_empty_title.set("No tasks yet!")
                self.mgr_task_empty_sub.set("Add your first task to start tracking progress.")
                self.mgr_task_empty_btn.set("+ Add Task")
                self.mgr_task_empty_action = self.open_add_task
            else:
                self.mgr_task_empty_title.set("No tasks match these filters.")
                self.mgr_task_empty_sub.set("Try selecting All employees and All statuses.")
                self.mgr_task_empty_btn.set("Clear Filters")
                self.mgr_task_empty_action = lambda: (
                    self.mgr_dash_emp_filter.set("All employees"),
                    self.mgr_dash_status_filter.set("All"),
                    self.refresh_manager_dashboard(),
                )
            self._show_empty_state(self.mgr_task_empty, True)
        else:
            self._show_empty_state(self.mgr_task_empty, False)

        if keep_id and self.mgr_task_tree.exists(keep_id):
            self.mgr_task_tree.selection_set(keep_id)

        # Refresh All Employees quick list
        self.mgr_emp_tree.delete(*self.mgr_emp_tree.get_children())
        for idx, emp in enumerate(self.employees):
            t_count = sum(1 for t in self.tasks if t["assignee"] == emp["emp_id"])
            self.mgr_emp_tree.insert(
                "", "end", iid=emp["emp_id"],
                values=(emp["emp_id"], employee_name(emp), emp["department"], t_count),
                tags=("alt",) if idx % 2 == 1 else (),
            )

        if not self.employees:
            self.mgr_emp_empty_title.set("No employees found. Add your first employee!")
            self.mgr_emp_empty_sub.set("Employees are saved automatically in employees.db.")
            self.mgr_emp_empty_btn.set("+ Add Employee")
            self._show_empty_state(self.mgr_emp_empty, True)
        else:
            self._show_empty_state(self.mgr_emp_empty, False)

    def get_filtered_tasks(self):
        query = self.task_search_var.get().strip().lower()
        status_filter = self.task_status_filter.get()
        priority_filter = self.task_priority_filter.get()
        assignee_filter = self.filter_assignee_map.get(self.task_assignee_filter.get(), "__ALL__")

        results = []
        for task in self.tasks:
            if status_filter == "Pending" and is_completed(task):
                continue
            elif status_filter == "Completed" and not is_completed(task):
                continue
            elif status_filter not in ("All", "Pending", "Completed") and task["status"] != status_filter:
                continue
            if priority_filter != "All" and task["priority"] != priority_filter:
                continue
            if assignee_filter != "__ALL__" and task["assignee"] != assignee_filter:
                continue
            if query:
                haystack = f'{task["id"]} {task["title"]} {task["description"]} {task["category"]} {task["assignee"]}'.lower()
                if query not in haystack:
                    continue
            results.append(task)

        priority_order = {"Low": 0, "Medium": 1, "High": 2}
        status_order = {"To do": 0, "In progress": 1, "Complete": 2}

        def sort_key(t):
            if self.task_sort_col == "priority":
                return priority_order.get(t["priority"], -1)
            if self.task_sort_col == "status":
                return status_order.get(t["status"], -1)
            if self.task_sort_col == "due":
                return t["due"] or "9999-99-99"
            return str(t.get(self.task_sort_col, "")).lower()

        results.sort(key=sort_key, reverse=self.task_sort_desc)
        return results

    def refresh_task_table(self):
        selected = self.task_tree.selection()
        keep_id = selected[0] if selected else None
        filtered = self.get_filtered_tasks()
        total = len(self.tasks)
        self.task_count_var.set(f"Showing {len(filtered)} of {total} task(s)" if len(filtered) != total else f"{total} task(s)")

        self.task_tree.delete(*self.task_tree.get_children())
        for idx, task in enumerate(filtered):
            tag = self._task_row_tag(task, idx)
            self.task_tree.insert(
                "", "end", iid=task["id"],
                values=(task["id"], task["title"], task["priority"], task["category"], task["status"], task["due"] or "—", task["assignee"] or "—"),
                tags=(tag,) if tag else (),
            )

        if not filtered:
            if total == 0:
                self.task_empty_title.set("No tasks found. Add your first task!")
                self.task_empty_sub.set("Tasks are saved automatically in tasks.json.")
                self.task_empty_btn.set("+ Add Task")
                self.task_empty_action = self.open_add_task
            else:
                self.task_empty_title.set("No tasks match your current filters.")
                self.task_empty_sub.set("Try changing your search text or clearing filters.")
                self.task_empty_btn.set("Clear Filters")
                self.task_empty_action = self.clear_task_filters
            self._show_empty_state(self.task_empty, True)
        else:
            self._show_empty_state(self.task_empty, False)

        if keep_id and self.task_tree.exists(keep_id):
            self.task_tree.selection_set(keep_id)
        self.update_task_details_panel()

    def refresh_employee_table(self):
        selected = self.emp_tree.selection()
        keep_id = selected[0] if selected else None
        term = self.emp_search_var.get().strip()
        rows = self.db.search_employees(term) if term else self.db.get_all_employees()
        rows.sort(
            key=lambda emp: employee_name(emp).lower() if self.emp_sort_col == "name" else str(emp.get(self.emp_sort_col) or "").lower(),
            reverse=self.emp_sort_desc,
        )
        total = self.db.count_employees()
        self.emp_count_var.set(f"Showing {len(rows)} of {total} employee(s)" if term else f"{total} employee(s)")

        self.emp_tree.delete(*self.emp_tree.get_children())
        for idx, emp in enumerate(rows):
            self.emp_tree.insert(
                "", "end", iid=emp["emp_id"],
                values=(emp["emp_id"], employee_name(emp), emp["department"], emp["job_title"], emp["email"], emp["on_days"] or "—", emp["off_days"] or "—"),
                tags=("alt",) if idx % 2 == 1 else (),
            )

        if not rows:
            if total == 0:
                self.emp_empty_title.set("No employees found. Add your first employee!")
                self.emp_empty_sub.set("Employees are saved automatically in employees.db.")
                self.emp_empty_btn.set("+ Add Employee")
                self.emp_empty_action = self.open_add_employee
            else:
                self.emp_empty_title.set("No employees match your search.")
                self.emp_empty_sub.set("Try searching by another code, name, or email.")
                self.emp_empty_btn.set("Clear Search")
                self.emp_empty_action = lambda: self.emp_search_var.set("")
            self._show_empty_state(self.emp_empty, True)
        else:
            self._show_empty_state(self.emp_empty, False)

        if keep_id and self.emp_tree.exists(keep_id):
            self.emp_tree.selection_set(keep_id)
        self.update_employee_details_panel()

    def update_task_details_panel(self):
        selected = self.task_tree.selection()
        task = find_task(self.tasks, selected[0]) if selected else None
        if task is None:
            for var in self.task_detail_vars.values():
                var.set("—")
            return
        assignee_text = "Unassigned"
        if task["assignee"]:
            emp = self.db.get_employee(task["assignee"])
            assignee_text = f'{task["assignee"]} ({employee_name(emp)})' if emp else f'{task["assignee"]} (not in employee database)'
        for key in ("id", "title", "priority", "category", "status", "created"):
            self.task_detail_vars[key].set(task[key])
        self.task_detail_vars["description"].set(task["description"] or "(none)")
        self.task_detail_vars["due"].set(task["due"] or "(none)")
        self.task_detail_vars["assignee"].set(assignee_text)

    def update_employee_details_panel(self):
        selected = self.emp_tree.selection()
        emp = self.db.get_employee(selected[0]) if selected else None
        if emp is None:
            for var in self.emp_detail_vars.values():
                var.set("—")
            return
        assigned_count = sum(1 for t in self.tasks if t["assignee"] == emp["emp_id"])
        self.emp_detail_vars["emp_id"].set(emp["emp_id"])
        self.emp_detail_vars["name"].set(employee_name(emp))
        self.emp_detail_vars["department"].set(emp["department"])
        self.emp_detail_vars["job_title"].set(emp["job_title"])
        self.emp_detail_vars["email"].set(emp["email"])
        self.emp_detail_vars["phone"].set(emp.get("phone") or "—")
        self.emp_detail_vars["hire_date"].set(emp.get("hire_date") or "—")
        self.emp_detail_vars["schedule"].set(f'On: {emp.get("on_days") or "—"}  |  Off: {emp.get("off_days") or "—"}')
        self.emp_detail_vars["address"].set(emp.get("address") or "—")
        self.emp_detail_vars["task_count"].set(f"{assigned_count} task(s)")

    # ------------------------------------------------------------------
    # Sorting & Filtering Actions
    # ------------------------------------------------------------------
    def sort_tasks_by(self, column):
        if self.task_sort_col == column:
            self.task_sort_desc = not self.task_sort_desc
        else:
            self.task_sort_col = column
            self.task_sort_desc = False
        self.refresh_task_table()

    def sort_employees_by(self, column):
        if self.emp_sort_col == column:
            self.emp_sort_desc = not self.emp_sort_desc
        else:
            self.emp_sort_col = column
            self.emp_sort_desc = False
        self.refresh_employee_table()

    def clear_task_filters(self):
        self.task_search_var.set("")
        self.task_status_filter.set("All")
        self.task_priority_filter.set("All")
        self.task_assignee_filter.set("All employees")
        self.refresh_task_table()

    # ------------------------------------------------------------------
    # Task Actions (shared safely across Employee & Admin views)
    # ------------------------------------------------------------------
    def _save_tasks_or_warn(self):
        if not save_tasks(self.tasks, self.tasks_path):
            messagebox.showerror("Save Error", f"Could not save tasks to {self.tasks_path.name}.", parent=self)
            return False
        return True

    def _active_task_tree(self, tree=None):
        if tree is not None:
            return tree
        if self.current_role == "employee":
            return self.emp_dash_tree
        return self.mgr_task_tree if self.active_page == "manager_dashboard" else self.task_tree

    def _can_edit_task(self, task):
        if self.current_role == "manager":
            return True
        return self.current_employee is not None and task["assignee"] == self.current_employee["emp_id"]

    def open_add_task(self):
        locked = self.current_employee["emp_id"] if self.current_role == "employee" else None
        dialog = TaskDialog(self, self.db.get_all_employees(), locked_assignee=locked)
        self.wait_window(dialog)
        if dialog.result is None:
            return

        new_id = new_task_id(self.tasks)
        task = build_task(task_id=new_id, **dialog.result)
        self.tasks.append(task)
        if self._save_tasks_or_warn():
            self.refresh_all()
            target_tree = self._active_task_tree()
            if target_tree.exists(new_id):
                target_tree.selection_set(new_id)
            self.set_status(f'Added task {new_id}: "{task["title"]}".')

    def open_edit_task(self, tree=None, show_hint=True):
        tree = self._active_task_tree(tree)
        selected = tree.selection()
        if not selected:
            if show_hint:
                messagebox.showinfo("No Task Selected", "Please select a task to edit.", parent=self)
            return

        task = find_task(self.tasks, selected[0])
        if task is None or not self._can_edit_task(task):
            return

        locked = self.current_employee["emp_id"] if self.current_role == "employee" else None
        dialog = TaskDialog(self, self.db.get_all_employees(), task=task, locked_assignee=locked)
        self.wait_window(dialog)
        if dialog.result is None:
            return

        task.update(dialog.result)
        if self._save_tasks_or_warn():
            self.refresh_all()
            self.set_status(f'Updated task {task["id"]}: "{task["title"]}".')

    def set_selected_task_status(self, new_status, tree=None):
        tree = self._active_task_tree(tree)
        selected = tree.selection()
        if not selected:
            messagebox.showinfo("No Task Selected", "Please select a task first.", parent=self)
            return

        task = find_task(self.tasks, selected[0])
        if task is None or not self._can_edit_task(task):
            return

        if task["status"] == new_status:
            self.set_status(f'Task {task["id"]} is already "{new_status}".')
            return

        old_status = task["status"]
        task["status"] = new_status
        if self._save_tasks_or_warn():
            self.refresh_all()
            self.set_status(f'Task {task["id"]} changed from "{old_status}" to "{new_status}".')

    def open_reassign_task(self, tree=None):
        if self.current_role != "manager":
            return
        tree = self._active_task_tree(tree)
        selected = tree.selection()
        if not selected:
            messagebox.showinfo("No Task Selected", "Please select a task to reassign.", parent=self)
            return

        task = find_task(self.tasks, selected[0])
        if task is None:
            return

        dialog = ReassignDialog(self, task, self.db.get_all_employees())
        self.wait_window(dialog)
        if dialog.result is None:
            return

        task["assignee"] = dialog.result
        if self._save_tasks_or_warn():
            self.refresh_all()
            who = dialog.result or "Unassigned"
            self.set_status(f'Task {task["id"]} reassigned to {who}.')

    def delete_selected_task(self, tree=None):
        tree = self._active_task_tree(tree)
        selected = tree.selection()
        if not selected:
            messagebox.showinfo("No Task Selected", "Please select a task to delete.", parent=self)
            return

        task = find_task(self.tasks, selected[0])
        if task is None or not self._can_edit_task(task):
            return

        confirmed = messagebox.askyesno(
            "Delete Task",
            f'Delete task {task["id"]} ("{task["title"]}")?\n\n'
            f'Its ID ({task["id"]}) will be retired permanently and never reused.',
            icon="warning",
            parent=self,
        )
        if not confirmed:
            return

        self.tasks.remove(task)
        retire_task_id(task["id"])
        if self._save_tasks_or_warn():
            self.refresh_all()
            self.set_status(f'Deleted task {task["id"]}. Its ID is permanently retired.')

    # ------------------------------------------------------------------
    # Employee Actions (Admin only)
    # ------------------------------------------------------------------
    def open_add_employee(self):
        if self.current_role != "manager":
            return
        dialog = EmployeeDialog(self)
        self.wait_window(dialog)
        if dialog.result is None:
            return

        data = dialog.result
        emp_id = self.db.generate_emp_id(data["first_name"], data["last_name"])
        added = self.db.add_employee(
            emp_id=emp_id,
            first_name=data["first_name"],
            last_name=data["last_name"],
            email=data["email"],
            phone=data["phone"],
            department=data["department"],
            job_title=data["job_title"],
            salary=None,
            hire_date=data["hire_date"],
            address=data["address"],
            middle_name=data["middle_name"],
            on_days=data["on_days"],
            off_days=data["off_days"],
        )
        if not added:
            messagebox.showerror("Could Not Add Employee", "That email address may already belong to another employee.", parent=self)
            return

        self.refresh_all()
        if self.emp_tree.exists(emp_id):
            self.emp_tree.selection_set(emp_id)
            self.update_employee_details_panel()
        self.set_status(f'Added employee {data["first_name"]} {data["last_name"]} (Code: {emp_id}).')

    def open_edit_employee(self, show_hint=True):
        if self.current_role != "manager":
            return
        selected = self.emp_tree.selection()
        if not selected:
            if show_hint:
                messagebox.showinfo("No Employee Selected", "Please select an employee to edit.", parent=self)
            return

        emp = self.db.get_employee(selected[0])
        if emp is None:
            return

        dialog = EmployeeDialog(self, employee=emp)
        self.wait_window(dialog)
        if dialog.result is None:
            return

        if not self.db.update_employee_fields(emp["emp_id"], **dialog.result):
            messagebox.showerror("Update Failed", "Could not update employee. The email address may already belong to someone else.", parent=self)
            return

        self.refresh_all()
        self.set_status(f'Updated employee {emp["emp_id"]}.')

    def delete_selected_employee(self):
        if self.current_role != "manager":
            return
        selected = self.emp_tree.selection()
        if not selected:
            messagebox.showinfo("No Employee Selected", "Please select an employee to delete.", parent=self)
            return

        code = selected[0]
        emp = self.db.get_employee(code)
        if emp is None:
            return

        assigned_count = sum(1 for t in self.tasks if t["assignee"] == code)
        extra_note = f"\n\n{assigned_count} task(s) assigned to them will become unassigned." if assigned_count else ""
        if not messagebox.askyesno(
            "Delete Employee",
            f"Delete {employee_name(emp)} ({code})?\n\nTheir code ({code}) will be retired permanently.{extra_note}",
            icon="warning",
            parent=self,
        ):
            return

        if not self.db.delete_employee_by_id(code):
            messagebox.showerror("Delete Failed", "Could not delete the employee from the database.", parent=self)
            return

        self.db.retire_emp_id(code)
        unassigned = 0
        for task in self.tasks:
            if task["assignee"] == code:
                task["assignee"] = ""
                unassigned += 1
        if unassigned:
            self._save_tasks_or_warn()

        self.refresh_all()
        msg = f"Deleted employee {code}."
        if unassigned:
            msg += f" {unassigned} task(s) unassigned."
        self.set_status(msg)

    def view_selected_employee_tasks(self):
        selected = self.emp_tree.selection()
        if not selected:
            messagebox.showinfo("No Employee Selected", "Please select an employee first.", parent=self)
            return
        emp = self.db.get_employee(selected[0])
        if emp is None:
            return
        self.task_search_var.set("")
        self.task_status_filter.set("All")
        self.task_priority_filter.set("All")
        label = format_employee_option(emp)
        if label in self.filter_assignee_map:
            self.task_assignee_filter.set(label)
        self.refresh_task_table()
        self.show_page("tasks")
        self.set_status(f'Showing tasks assigned to {employee_name(emp)} ({emp["emp_id"]}).')

    def open_selected_employee_info(self):
        selected = self.emp_tree.selection()
        if not selected:
            messagebox.showinfo("No Employee Selected", "Please select an employee first.", parent=self)
            return
        self.show_page("employee_info")
        self.load_employee_info(selected[0])

    def _mgr_dash_open_emp_info(self, show_hint=True):
        selected = self.mgr_emp_tree.selection()
        self.show_page("employee_info")
        if selected:
            self.load_employee_info(selected[0])
        elif show_hint:
            self.set_status("Select an employee or enter an Employee Code to update work details.")

    # ------------------------------------------------------------------
    # Employee Info Actions (Admin only)
    # ------------------------------------------------------------------
    def _set_info_banner(self, text, tone="neutral"):
        palette = {
            "neutral": (COLORS["surface_alt"], COLORS["muted"], COLORS["border"]),
            "loaded": (COLORS["accent_soft"], COLORS["primary"], "#BFDBFE"),
            "success": (COLORS["success_soft"], COLORS["success"], "#A7F3D0"),
            "error": (COLORS["danger_soft"], COLORS["danger"], "#FECACA"),
        }
        bg, fg, border = palette.get(tone, palette["neutral"])
        self.info_banner_var.set(text)
        self.info_banner.configure(bg=bg, fg=fg, highlightbackground=border)

    def refresh_employee_info_page(self):
        self.info_pick_map = {format_employee_option(emp): emp["emp_id"] for emp in self.employees}
        self.info_pick_cb.configure(values=list(self.info_pick_map.keys()))

        if self.info_loaded_code:
            match_label = next((lbl for lbl, code in self.info_pick_map.items() if code == self.info_loaded_code), None)
            if match_label:
                self.info_pick_var.set(match_label)
            else:
                self.clear_employee_info_form()
        else:
            self.info_pick_var.set("")

        self.refresh_employee_info_list()

    def refresh_employee_info_list(self):
        selected = self.info_tree.selection()
        keep_id = selected[0] if selected else None
        term = self.info_search_var.get().strip()
        rows = self.db.search_employees(term) if term else self.db.get_all_employees()
        total = self.db.count_employees()

        self.info_tree.delete(*self.info_tree.get_children())
        for idx, emp in enumerate(rows):
            self.info_tree.insert(
                "", "end", iid=emp["emp_id"],
                values=(emp["emp_id"], employee_name(emp), emp["department"], emp["job_title"]),
                tags=("alt",) if idx % 2 == 1 else (),
            )

        if not rows:
            if total == 0:
                self.info_empty_title.set("No employees found. Add your first employee!")
                self.info_empty_sub.set("Once added, you can manage their work details here.")
                self.info_empty_btn.set("+ Add Employee")
                self.info_empty_action = self.open_add_employee
            else:
                self.info_empty_title.set("No employees match your search.")
                self.info_empty_sub.set("Try searching by another code, name, or email.")
                self.info_empty_btn.set("Clear Search")
                self.info_empty_action = lambda: self.info_search_var.set("")
            self._show_empty_state(self.info_empty, True)
        else:
            self._show_empty_state(self.info_empty, False)

        if keep_id and self.info_tree.exists(keep_id):
            self.info_tree.selection_set(keep_id)

    def _on_info_dropdown_select(self):
        code = self.info_pick_map.get(self.info_pick_var.get())
        if code:
            self.load_employee_info(code)

    def _on_info_tree_select(self):
        selected = self.info_tree.selection()
        if selected:
            self.load_employee_info(selected[0])

    def load_employee_info(self, code=None):
        lookup_code = (code if code is not None else self.info_code_var.get()).strip().upper()
        if not lookup_code:
            self._set_info_banner("Please enter an Employee Code or select one from the list.", tone="error")
            self.info_code_entry.focus_set()
            return

        emp = self.db.get_employee(lookup_code)
        if emp is None:
            self.info_loaded_code = None
            self.info_code_var.set(lookup_code)
            self._set_info_banner(f'No employee found with code "{lookup_code}".', tone="error")
            return

        self.info_loaded_code = emp["emp_id"]
        self.info_code_var.set(emp["emp_id"])
        self.info_dept_var.set(emp.get("department") or "Unassigned")
        self.info_role_var.set(emp.get("job_title") or "Unassigned")
        self.info_on_days_var.set(emp.get("on_days") or "Mon-Fri")
        self.info_off_days_var.set(emp.get("off_days") or "Sat-Sun")

        label = format_employee_option(emp)
        if label in self.info_pick_map:
            self.info_pick_var.set(label)
        if self.info_tree.exists(emp["emp_id"]) and self.info_tree.selection() != (emp["emp_id"],):
            self.info_tree.selection_set(emp["emp_id"])
            self.info_tree.see(emp["emp_id"])

        self._set_info_banner(f'Loaded: {emp["emp_id"]} — {employee_name(emp)} ({emp["email"]})', tone="loaded")

    def clear_employee_info_form(self):
        self.info_loaded_code = None
        self.info_pick_var.set("")
        self.info_code_var.set("")
        self.info_dept_var.set("")
        self.info_role_var.set("")
        self.info_on_days_var.set("")
        self.info_off_days_var.set("")
        if self.info_tree.selection():
            self.info_tree.selection_remove(*self.info_tree.selection())
        self._set_info_banner("No employee loaded yet. Enter a code or select one from the list.", tone="neutral")

    def save_employee_info(self):
        code = self.info_code_var.get().strip().upper()
        if not code:
            messagebox.showwarning("Missing Employee Code", "Please enter an Employee Code or select an employee first.", parent=self)
            self.info_code_entry.focus_set()
            return

        emp = self.db.get_employee(code)
        if emp is None:
            self._set_info_banner(f'No employee found with code "{code}". Nothing was saved.', tone="error")
            messagebox.showerror("Employee Not Found", f'There is no employee with code "{code}".', parent=self)
            return

        department = self.info_dept_var.get().strip() or "Unassigned"
        job_title = self.info_role_var.get().strip() or "Unassigned"
        on_days = self.info_on_days_var.get().strip() or "Mon-Fri"
        off_days = self.info_off_days_var.get().strip() or "Sat-Sun"

        if not self.db.update_employee_fields(code, department=department, job_title=job_title, on_days=on_days, off_days=off_days):
            self._set_info_banner("Could not save changes. Please try again.", tone="error")
            messagebox.showerror("Save Failed", "Could not update employee work details.", parent=self)
            return

        self.info_loaded_code = code
        self.info_code_var.set(code)
        self.info_dept_var.set(department)
        self.info_role_var.set(job_title)
        self.info_on_days_var.set(on_days)
        self.info_off_days_var.set(off_days)
        self.refresh_all()
        self._set_info_banner(f'Saved work details for {employee_name(emp)} ({code}).', tone="success")
        self.set_status(f'Updated Employee Info for {employee_name(emp)} ({code}).')


def main():
    enable_high_dpi()
    app = TaskTrackerApp()
    app.mainloop()


if __name__ == "__main__":
    main()
