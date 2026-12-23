"""Personal Task Tracker - entry point.

Tasks: ID, title, description, priority, category, status, created date,
due date, assignee. The user fills in the fields; the program starts with no
tasks.

Employees live in employees.db (SQLite, through employee_db.py) and have:
first name, optional third name, second/last name, auto-generated emp_id
(first + last initials + 4 digits, e.g. JD4821), email, phone, department,
job title, hire date, address, on days and off days. There is no limit on
how many employees can be stored.

Task IDs are codes like "AB1234". IDs are generated once, never changed
and never reused.

The code is split by responsibility:
  common.py         shared validation and formatting helpers
  task_store.py     task model, permanent IDs and tasks.json storage
  task_menu.py      task screens
  employee_menu.py  employee screens
  employee_db.py    employee SQLite storage
"""

from pathlib import Path

from employee_db import EmployeeDB
from employee_menu import manage_employees
from task_menu import (
    add_task,
    change_status,
    delete_task,
    edit_task,
    filter_tasks_by_employee,
    show_task_details,
    view_tasks,
)
from task_store import load_tasks, save_tasks

EMPLOYEES_DB = Path(__file__).with_name("employees.db")

WELCOME_MESSAGE = "Welcome to Personal Task Tracker"

MENU = """
What would you like to do?
  1. Add a task
  2. View tasks
  3. View task details
  4. Change a task's status
  5. Edit a task
  6. Delete a task
  7. View tasks for an employee
  8. Manage employees
  9. Exit
"""


def main():
    print("=" * 60)
    print(WELCOME_MESSAGE)
    print("=" * 60)

    tasks = load_tasks()
    db = EmployeeDB(str(EMPLOYEES_DB))

    # Keep showing the menu until the user chooses to exit.
    while True:
        print(MENU)
        choice = input("Enter your choice (1-9): ").strip()

        if choice == "1":
            add_task(tasks, db)
        elif choice == "2":
            view_tasks(tasks)
        elif choice == "3":
            show_task_details(tasks, db)
        elif choice == "4":
            change_status(tasks)
        elif choice == "5":
            edit_task(tasks, db)
        elif choice == "6":
            delete_task(tasks)
        elif choice == "7":
            filter_tasks_by_employee(tasks, db)
        elif choice == "8":
            manage_employees(db, tasks)
        elif choice == "9":
            save_tasks(tasks)
            print("\nYour tasks have been saved. Goodbye!")
            break
        else:
            print("Invalid choice. Please enter 1, 2, 3, 4, 5, 6, 7, 8, or 9.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        # Ctrl+C or the input stream ending should not dump a traceback.
        print("\n\nInterrupted. Your tasks are already saved. Goodbye!")
