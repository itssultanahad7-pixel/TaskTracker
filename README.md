# Personal Task Tracker

A menu-driven Python application for tracking personal tasks and the employees
they are assigned to. Tasks are stored in JSON, employees in SQLite, and every
task and employee gets a permanent code that is never reused.

## Features

### Tasks

- **Add a task** - title, description, priority, category, status, created
  date, due date and an optional assignee
- **View tasks** - compact table of every task
- **View task details** - every field of one task, including the assignee's
  name looked up from the employee database
- **Change status** - move a task between To do, In progress and Complete
- **Edit a task** - change one field at a time while keeping the same ID
- **Delete a task** - with confirmation; the task's ID is retired forever
- **Filter by employee** - show only the tasks assigned to one employee

### Employees

- **Add an employee** - first name, optional third name, second/last name,
  email, phone, department, job title, hire date, address, on days and off days
- **List employees** - paginated, 15 per page, with no practical limit
- **Search employees** - by code, name or email
- **Edit an employee** - change any field; the employee code never changes
- **Delete an employee** - with confirmation; their tasks become unassigned
  and their code is retired forever

## Requirements

- Python 3.7 or higher
- No external dependencies (uses the built-in `tkinter`, `sqlite3`, and `json` modules)

## How to Run

### Desktop GUI

From the project directory:

```bash
python app_gui.py
```

The desktop app uses the exact same `tasks.json` and `employees.db` files as
the terminal version, and includes:

- **Role Login Screen** - sign in as **Employee** (Employee Code) or **Admin** (default password: `admin123`)
- **Employee Dashboard** - view and manage only your own tasks, filter All / Pending / Completed, mark tasks complete or pending
- **Admin Dashboard** - summary cards, overall completion bar, all employees & tasks, reassign tasks, and **Employee Info** (department, role, shift days, off days)

### Web App (Local + GitHub Pages)

Run the web app locally backed by your real `employees.db` and `tasks.json`:

```bash
python app_web.py
```

Or deploy the static web app in [`docs/`](docs/) directly to **GitHub Pages**:

1. Push this repository to GitHub (`git push -u origin main`).
2. In your GitHub repository, go to **Settings -> Pages**.
3. Under **Build and deployment -> Source**, select **Deploy from a branch**, choose **`main`** and folder **`/docs`**, then click **Save**.
4. Your live site will be available at `https://<your-username>.github.io/<repo-name>/` (running in Browser Storage mode with JSON export/import).

### Terminal Version

From the project directory:

```bash
python task_tracker.py
```

Follow the numbered menu to manage tasks and employees.

## Project Layout

| File | Responsibility |
|---|---|
| `app_gui.py` | Role-based Tkinter desktop GUI |
| `app_web.py` | Local Python web server serving `docs/` with `employees.db` + `tasks.json` sync |
| `docs/` | Static web app (`index.html`, `styles.css`, `app.js`) ready for GitHub Pages |
| `task_tracker.py` | Terminal entry point and main menu |
| `common.py` | Shared validation, date, ID and formatting helpers |
| `task_store.py` | Task model, permanent task IDs, `tasks.json` storage |
| `task_menu.py` | Terminal task screens |
| `employee_db.py` | Employee SQLite storage and legacy standalone CLI |
| `employee_menu.py` | Terminal employee screens |
| `tests/` | Pytest suite for storage, IDs and migrations |

## Data Storage

- `tasks.json` is created automatically next to the program on first save.
  It holds the task list and the IDs of deleted tasks (`retired_ids`).
  Saves are atomic: data is written to a temporary file and then swapped into
  place, so a crash cannot leave a half-written file.
- `employees.db` is a SQLite database created automatically on first run.
  It contains the `employees` table and a `retired_emp_ids` table.

Old data files are migrated automatically when loaded:

- The old task format (plain list with `id`, `name`, `done`) is converted to
  the current format with real task codes, statuses and the extra fields.
- Old employee databases gain the `middle_name`, `on_days`, `off_days`
  columns and the `retired_emp_ids` table in place.

## Codes

Task and employee codes look like `AB1234`: two capital letters followed by
four different digits.

- Task codes are generated once, never change, and are never reused.
- Employee codes are built from the first and last initials (for example
  `JD4821` for John Doe) and are never reused, even after deletion.

## Tests

Run the test suite from the project directory:

```bash
python -m pytest
```

The suite covers task storage, ID generation and retirement, old-format
migration, employee CRUD, search, schema upgrades and atomic saving. Tests use
temporary paths, so the real `tasks.json` and `employees.db` are never touched.

## Usage Tips

- Blank input usually cancels an action or keeps the current value, as shown
  in each prompt.
- Dates use `YYYY-MM-DD`.
- A task's assignee must be an existing employee code; use `-` to unassign.
- Deleting an employee unassigns their tasks automatically.
- There is no limit on the number of employees.

## License

This project is open source and available for personal and educational use.
