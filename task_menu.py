"""Task screens: add, view, inspect, change status, edit, delete, filter."""

from datetime import date

from common import ID_PATTERN, ask_date, clean_choice, employee_name, shorten
from task_store import (
    DEFAULT_CATEGORY,
    DEFAULT_PRIORITY,
    PRIORITIES,
    STATUSES,
    build_task,
    find_task,
    new_task_id,
    retire_task_id,
    save_tasks,
)

STATUS_BY_CHOICE = {"1": "To do", "2": "In progress", "3": "Complete"}

STATUS_MENU = """
Choose the new status:
  1. To do
  2. In progress
  3. Complete
"""

EDIT_MENU = """
What would you like to change?
  1. Title
  2. Description
  3. Priority
  4. Category
  5. Created date
  6. Due date
  7. Assignee
  8. Back
"""

TITLE_WIDTH = 30
CATEGORY_WIDTH = 12


def ask_for_task(tasks, action):
    """Show the tasks, ask for an ID, and return that task (or None)."""
    view_tasks(tasks)

    raw_id = input(f"\nEnter the ID of the task to {action} (e.g. AB1234, 0 to cancel): ").strip().upper()
    if raw_id in ("", "0"):
        print("Cancelled. Nothing was changed.")
        return None

    if not ID_PATTERN.match(raw_id):
        print("That is not a valid task ID. IDs look like AB1234.")
        return None

    task = find_task(tasks, raw_id)
    if task is None:
        print(f"There is no task with ID {raw_id}.")
    return task


def ask_priority(default=DEFAULT_PRIORITY):
    """Ask for a priority; blank or unrecognised falls back to the default."""
    raw = input(f"Priority (Low/Medium/High, blank for {default}): ").strip()
    if not raw:
        return default
    priority = clean_choice(raw, PRIORITIES, None)
    if priority is None:
        print(f"Unknown priority; using {default}.")
        return default
    return priority


def ask_status(default="To do"):
    """Ask for a status; blank or unrecognised falls back to the default."""
    raw = input(f"Status (To do/In progress/Complete, blank for {default}): ").strip()
    if not raw:
        return default
    status = clean_choice(raw, STATUSES, None)
    if status is None:
        print(f"Unknown status; using {default}.")
        return default
    return status


def ask_assignee(db, current=""):
    """Ask for an employee code; returns "" for unassigned."""
    hint = f"blank to keep {current}" if current else "blank for unassigned"
    raw = input(f"Assign to employee code ({hint}, - to unassign): ").strip().upper()
    if raw == "-":
        return ""
    if not raw:
        return current

    if not ID_PATTERN.match(raw):
        print("That is not a valid employee code (it looks like JD4821). Not changed.")
        return current

    employee = db.get_employee(raw)
    if employee is None:
        print(f"There is no employee with code {raw}. Not changed.")
        return current
    return raw


def add_task(tasks, db):
    """Ask for the task details and add the task with a permanent ID."""
    print("\nNew task")
    title = input("Title (blank to cancel): ").strip()
    if not title:
        print("A task title cannot be blank. Nothing was added.")
        return

    description = input("Description (optional): ").strip()
    priority = ask_priority()
    category = input(f"Category (blank for {DEFAULT_CATEGORY}): ").strip() or DEFAULT_CATEGORY
    status = ask_status()
    created = ask_date("Created date", date.today().isoformat())
    due = ask_date("Due date")
    assignee = ask_assignee(db)

    task = build_task(
        task_id=new_task_id(tasks),
        title=title,
        description=description,
        priority=priority,
        category=category,
        status=status,
        created=created,
        due=due,
        assignee=assignee,
    )
    tasks.append(task)
    save_tasks(tasks)
    print(f'\nAdded task {task["id"]}: "{title}" '
          f'[{status}, {priority}, {category}, created {created}, due {due or "none"}, '
          f'assigned {assignee or "nobody"}]')


def print_task_rows(tasks):
    """Print a table of the given tasks."""
    header = (f'{"ID":>6}  {"Title":<{TITLE_WIDTH}}  {"Priority":<8}  '
              f'{"Category":<{CATEGORY_WIDTH}}  {"Status":<11}  {"Due":<10}  Assigned')
    print(header)
    print("-" * len(header))
    for task in tasks:
        print(f'{task["id"]:>6}  {shorten(task["title"], TITLE_WIDTH):<{TITLE_WIDTH}}  '
              f'{task["priority"]:<8}  {shorten(task["category"], CATEGORY_WIDTH):<{CATEGORY_WIDTH}}  '
              f'{task["status"]:<11}  {task["due"] or "-":<10}  {task["assignee"] or "-"}')
    print("-" * len(header))


def view_tasks(tasks):
    """Print every task in a compact table."""
    if not tasks:
        print("\nThere are no tasks yet. Choose option 1 to add one.")
        return

    print("\nYour tasks")
    print_task_rows(tasks)


def show_task_details(tasks, db):
    """Print every field of one task."""
    if not tasks:
        print("\nThere are no tasks yet. Choose option 1 to add one.")
        return

    task = ask_for_task(tasks, "show")
    if task is None:
        return

    assignee = task["assignee"]
    if assignee:
        employee = db.get_employee(assignee)
        if employee:
            assignee = f'{assignee} ({employee_name(employee)})'
        else:
            assignee = f"{assignee} (not in employee database)"

    print(f'\nTask {task["id"]}')
    print("-" * 60)
    print(f'Title:       {task["title"]}')
    print(f'Description: {task["description"] or "(none)"}')
    print(f'Priority:    {task["priority"]}')
    print(f'Category:    {task["category"]}')
    print(f'Status:      {task["status"]}')
    print(f'Created:     {task["created"]}')
    print(f'Due:         {task["due"] or "(none)"}')
    print(f'Assigned:    {assignee or "(unassigned)"}')
    print("-" * 60)


def change_status(tasks):
    """Move a task between To do, In progress and Complete."""
    if not tasks:
        print("\nThere are no tasks yet. Add one first.")
        return

    task = ask_for_task(tasks, "change status for")
    if task is None:
        return

    print(f'\nTask {task["id"]} is currently "{task["status"]}".')
    print(STATUS_MENU)
    choice = input("New status (blank to cancel): ").strip()

    new_status = STATUS_BY_CHOICE.get(choice)
    if new_status is None:
        print("Cancelled. The status was not changed.")
        return

    if new_status == task["status"]:
        print(f'Task {task["id"]} is already "{new_status}".')
        return

    old_status = task["status"]
    task["status"] = new_status
    save_tasks(tasks)
    print(f'Task {task["id"]}: "{old_status}" -> "{new_status}".')


def edit_task(tasks, db):
    """Change one field at a time, keeping the same ID."""
    if not tasks:
        print("\nThere are no tasks to edit yet. Add one first.")
        return

    task = ask_for_task(tasks, "edit")
    if task is None:
        return

    while True:
        print(f'\nEditing task {task["id"]}: "{task["title"]}"')
        print(EDIT_MENU)
        choice = input("Enter your choice (1-8): ").strip()

        if choice == "1":
            new_title = input("New title (blank to keep current): ").strip()
            if not new_title:
                print("Title unchanged.")
            else:
                task["title"] = new_title
                save_tasks(tasks)
                print("Title updated.")
        elif choice == "2":
            print(f'Current description: {task["description"] or "(none)"}')
            task["description"] = input("New description (blank to clear): ").strip()
            save_tasks(tasks)
            print("Description updated.")
        elif choice == "3":
            task["priority"] = ask_priority(task["priority"])
            save_tasks(tasks)
            print("Priority updated.")
        elif choice == "4":
            new_category = input(f'New category (blank for {DEFAULT_CATEGORY}): ').strip()
            task["category"] = new_category or DEFAULT_CATEGORY
            save_tasks(tasks)
            print("Category updated.")
        elif choice == "5":
            task["created"] = ask_date("New created date", task["created"])
            save_tasks(tasks)
            print(f'Created date updated to {task["created"]}.')
        elif choice == "6":
            task["due"] = ask_date("New due date", task["due"])
            save_tasks(tasks)
            print(f'Due date updated to {task["due"] or "none"}.')
        elif choice == "7":
            task["assignee"] = ask_assignee(db, task["assignee"])
            save_tasks(tasks)
            print(f'Assignment updated to {task["assignee"] or "nobody"}.')
        elif choice == "8":
            print("Done editing.")
            break
        else:
            print("Invalid choice. Please enter 1, 2, 3, 4, 5, 6, 7, or 8.")


def delete_task(tasks):
    """Delete a task by ID, but only after the user confirms."""
    if not tasks:
        print("\nThere are no tasks to delete yet.")
        return

    task = ask_for_task(tasks, "delete")
    if task is None:
        return

    answer = input(f'Delete task {task["id"]} ("{task["title"]}")? Type y to confirm: ').strip().lower()
    if answer not in ("y", "yes"):
        print("Cancelled. Nothing was deleted.")
        return

    tasks.remove(task)
    retire_task_id(task["id"])
    save_tasks(tasks)
    print(f'Deleted task {task["id"]} ("{task["title"]}").')
    print(f"The ID {task['id']} is retired - no new task will ever get it.")


def filter_tasks_by_employee(tasks, db):
    """Show only the tasks assigned to one employee."""
    if not tasks:
        print("\nThere are no tasks yet. Add one first.")
        return

    raw = input("\nEnter the employee code (e.g. JD4821, 0 to cancel): ").strip().upper()
    if raw in ("", "0"):
        print("Cancelled. Nothing was shown.")
        return
    if not ID_PATTERN.match(raw):
        print("That is not a valid employee code. It looks like JD4821.")
        return

    employee = db.get_employee(raw)
    if employee is None:
        print(f"There is no employee with code {raw}.")
        return

    matches = [task for task in tasks if task["assignee"] == raw]
    print(f'\nTasks assigned to {employee_name(employee)} ({raw})')
    if not matches:
        print("That employee has no tasks assigned.")
        return

    print_task_rows(matches)
