"""Employee screens: add, list, search, edit, delete.

The employee records themselves live in employees.db and are handled by the
EmployeeDB class in employee_db.py. This module only provides the console UI.
"""

from common import ID_PATTERN, ask_date, employee_name, shorten
from task_store import save_tasks

EMPLOYEE_MENU = """
Employee menu
  1. Add an employee
  2. List employees
  3. Search employees
  4. Edit an employee
  5. Delete an employee
  6. Back
"""

EMPLOYEE_EDIT_MENU = """
What would you like to change?
  1. First name
  2. Third name
  3. Second name / last name
  4. Email
  5. Phone
  6. Department
  7. Job title
  8. Hire date
  9. Address
 10. On days
 11. Off days
 12. Back
"""

EMPLOYEE_PAGE_SIZE = 15


def add_employee(db):
    """Collect an onboarding record; emp_id is generated from the name."""
    print("\nNew employee")
    first_name = input("First name (required, blank to cancel): ").strip()
    if not first_name:
        print("Cancelled. The first name is required.")
        return

    last_name = input("Second name / last name (required, blank to cancel): ").strip()
    if not last_name:
        print("Cancelled. The second name is required.")
        return

    middle_name = input("Third name (optional): ").strip()

    email = input("Email (required): ").strip().lower()
    if not email:
        print("Cancelled. An email is required.")
        return
    if "@" not in email or "." not in email.split("@")[-1]:
        print("That does not look like an email address. Nothing was added.")
        return

    phone = input("Phone (optional): ").strip()
    department = input("Department (blank for Unassigned): ").strip() or "Unassigned"
    job_title = input("Job title (blank for Unassigned): ").strip() or "Unassigned"
    hire_date = ask_date("Hire date")
    address = input("Address (optional): ").strip()
    on_days = input("On days (e.g. Mon-Fri, blank for Mon-Fri): ").strip() or "Mon-Fri"
    off_days = input("Off days (e.g. Sat-Sun, blank for Sat-Sun): ").strip() or "Sat-Sun"

    emp_id = db.generate_emp_id(first_name, last_name)

    added = db.add_employee(
        emp_id=emp_id,
        first_name=first_name,
        last_name=last_name,
        email=email,
        phone=phone or None,
        department=department,
        job_title=job_title,
        salary=None,
        hire_date=hire_date or None,
        address=address or None,
        middle_name=middle_name,
        on_days=on_days,
        off_days=off_days,
    )
    if added:
        print(f"Employee code: {emp_id} (permanent - it never changes)")


def print_employee_rows(employees):
    """Print a table of employees."""
    header = (f'{"Code":<8}  {"Name":<26}  {"Department":<12}  {"Job title":<16}  '
              f'{"Email":<24}  {"On days":<9}  {"Off days":<9}')
    print(header)
    print("-" * len(header))
    for employee in employees:
        print(f'{employee["emp_id"]:<8}  {shorten(employee_name(employee), 26):<26}  '
              f'{shorten(employee["department"], 12):<12}  '
              f'{shorten(employee["job_title"], 16):<16}  '
              f'{shorten(employee["email"], 24):<24}  '
              f'{shorten(employee["on_days"] or "-", 9):<9}  '
              f'{shorten(employee["off_days"] or "-", 9):<9}')
    print("-" * len(header))


def list_employees(db):
    """Show employees 15 at a time, no matter how many there are."""
    employees = db.get_all_employees()
    if not employees:
        print("\nThere are no employees yet. Choose option 1 to add one.")
        return

    pages = (len(employees) + EMPLOYEE_PAGE_SIZE - 1) // EMPLOYEE_PAGE_SIZE
    page = 1

    while True:
        start = (page - 1) * EMPLOYEE_PAGE_SIZE
        chunk = employees[start:start + EMPLOYEE_PAGE_SIZE]
        print(f"\nEmployees: {len(employees)} total (page {page} of {pages})")
        print_employee_rows(chunk)

        if pages == 1:
            break

        answer = input("Enter = next page, p = previous, q = quit: ").strip().lower()
        if answer == "q":
            break
        if answer == "p":
            page = max(1, page - 1)
        elif page == pages:
            break
        else:
            page += 1


def search_employees(db):
    """Find employees by code, name or email."""
    term = input("\nSearch by code, name or email: ").strip()
    if not term:
        print("Please enter something to search for.")
        return

    found = db.search_employees(term)
    if not found:
        print(f'\nNo employees match "{term}".')
        return

    print(f'\n{len(found)} employee(s) match "{term}":')
    print_employee_rows(found)


def edit_employee(db):
    """Change one field of an employee. The emp_id never changes."""
    code = input("\nEmployee code to edit (e.g. JD4821, 0 to cancel): ").strip().upper()
    if code in ("", "0"):
        print("Cancelled. Nothing was changed.")
        return
    if not ID_PATTERN.match(code):
        print("That is not a valid employee code. It looks like JD4821.")
        return

    employee = db.get_employee(code)
    if employee is None:
        print(f"There is no employee with code {code}.")
        return

    # field name -> (label, is required in the database)
    fields = {
        "1": ("first_name", "First name", True),
        "2": ("middle_name", "Third name", False),
        "3": ("last_name", "Second name / last name", True),
        "4": ("email", "Email", True),
        "5": ("phone", "Phone", False),
        "6": ("department", "Department", True),
        "7": ("job_title", "Job title", True),
        "8": ("hire_date", "Hire date", False),
        "9": ("address", "Address", False),
        "10": ("on_days", "On days", False),
        "11": ("off_days", "Off days", False),
    }

    while True:
        print(f'\nEditing {code}: {employee_name(employee)}')
        print(EMPLOYEE_EDIT_MENU)
        choice = input("Enter your choice (1-12): ").strip()

        if choice == "12":
            print("Done editing. The employee code is unchanged.")
            break

        if choice not in fields:
            print("Invalid choice. Please enter a number from 1 to 12.")
            continue

        field, label, required = fields[choice]
        current = employee.get(field) or ""

        if field == "hire_date":
            new_value = ask_date("New hire date", current)
        elif field == "email":
            new_value = input(f"New email [{current or 'none'}]: ").strip().lower()
            if not new_value:
                print("Email was not changed.")
                continue
            if "@" not in new_value or "." not in new_value.split("@")[-1]:
                print("That does not look like an email address. Not changed.")
                continue
        else:
            new_value = input(f"New {label.lower()} [{current or 'none'}]: ").strip()
            if not new_value and required:
                print(f"{label} cannot be blank. Not changed.")
                continue

        if db.update_employee_fields(code, **{field: new_value or None}):
            employee = db.get_employee(code)
            print(f"{label} updated.")
        else:
            print("Update failed; nothing was changed.")


def delete_employee(db, tasks):
    """Delete an employee after confirmation and unassign their tasks."""
    code = input("\nEmployee code to delete (e.g. JD4821, 0 to cancel): ").strip().upper()
    if code in ("", "0"):
        print("Cancelled. Nothing was deleted.")
        return
    if not ID_PATTERN.match(code):
        print("That is not a valid employee code. It looks like JD4821.")
        return

    employee = db.get_employee(code)
    if employee is None:
        print(f"There is no employee with code {code}.")
        return

    print(f'\n{employee_name(employee)} ({code})')
    answer = input("Delete this employee? Type y to confirm: ").strip().lower()
    if answer not in ("y", "yes"):
        print("Cancelled. Nothing was deleted.")
        return

    if not db.delete_employee_by_id(code):
        print("Nothing was deleted.")
        return

    db.retire_emp_id(code)

    unassigned = 0
    for task in tasks:
        if task["assignee"] == code:
            task["assignee"] = ""
            unassigned += 1
    if unassigned:
        save_tasks(tasks)
    print(f"Deleted employee {code}.")
    if unassigned:
        print(f"{unassigned} task(s) are now unassigned.")


def manage_employees(db, tasks):
    """Employee sub-menu: add, list, search, edit, delete."""
    while True:
        print(EMPLOYEE_MENU)
        choice = input("Enter your choice (1-6): ").strip()

        if choice == "1":
            add_employee(db)
        elif choice == "2":
            list_employees(db)
        elif choice == "3":
            search_employees(db)
        elif choice == "4":
            edit_employee(db)
        elif choice == "5":
            delete_employee(db, tasks)
        elif choice == "6":
            break
        else:
            print("Invalid choice. Please enter 1, 2, 3, 4, 5, or 6.")
