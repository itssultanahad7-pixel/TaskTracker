"""Tests for employee_db.py: add, read, search, update, delete, ID generation.

Every test builds its own employees.db inside pytest's tmp_path, so the real
database in the project folder is never touched.
"""

import random
import re
import sqlite3

from employee_db import EmployeeDB

ID_PATTERN = re.compile(r"^[A-Z]{2}[0-9]{4}$")


def person(emp_id="JD4821", first="John", last="Doe", email=None, **extra):
    """Arguments for db.add_employee() with sensible defaults."""
    return dict(
        emp_id=emp_id,
        first_name=first,
        last_name=last,
        email=email or "john.doe@example.com",
        phone=None,
        department="IT",
        job_title="Developer",
        salary=None,
        hire_date=None,
        address=None,
        **extra,
    )


def make_db(tmp_path, name="employees.db"):
    return EmployeeDB(str(tmp_path / name))


# ---------------------------------------------------------------- create

def test_add_then_get_employee(tmp_path):
    db = make_db(tmp_path)

    assert db.add_employee(**person()) is True

    found = db.get_employee("JD4821")
    assert found is not None
    assert found["first_name"] == "John"
    assert found["last_name"] == "Doe"
    assert found["email"] == "john.doe@example.com"
    assert found["department"] == "IT"


def test_get_unknown_code_returns_none(tmp_path):
    db = make_db(tmp_path)

    assert db.get_employee("ZZ9999") is None


def test_get_is_case_insensitive(tmp_path):
    db = make_db(tmp_path)
    db.add_employee(**person())

    assert db.get_employee("jd4821")["emp_id"] == "JD4821"


def test_new_columns_are_saved(tmp_path):
    db = make_db(tmp_path)
    db.add_employee(**person(middle_name="Marie", on_days="Mon-Thu",
                             off_days="Fri-Sun"))

    found = db.get_employee("JD4821")

    assert found["middle_name"] == "Marie"
    assert found["on_days"] == "Mon-Thu"
    assert found["off_days"] == "Fri-Sun"


def test_duplicate_email_is_rejected(tmp_path):
    db = make_db(tmp_path)
    db.add_employee(**person())

    again = db.add_employee(**person(emp_id="AB9999",
                                     first="Jane", last="Roe",
                                     email="john.doe@example.com"))

    assert again is False
    assert db.count_employees() == 1


def test_duplicate_emp_id_is_rejected(tmp_path):
    db = make_db(tmp_path)
    db.add_employee(**person())

    again = db.add_employee(**person(email="jane.roe@example.com"))

    assert again is False
    assert db.count_employees() == 1


def test_many_employees_supported(tmp_path):
    """150 employees across many initials - the old JSON-as-table limit."""
    db = make_db(tmp_path)
    for number in range(150):
        letter = "ABCDEFGHIJKLMNOPQR"[number % 18]
        ok = db.add_employee(**person(
            emp_id=f"{letter}{letter}{number:04d}",
            first=f"First{number}",
            last=f"Last{number}",
            email=f"emp{number}@example.com",
        ))
        assert ok, f"employee {number} not inserted"

    assert db.count_employees() == 150
    assert len(db.get_all_employees()) == 150


# ------------------------------------------------------------------ read

def test_get_all_orders_by_code(tmp_path):
    db = make_db(tmp_path)
    db.add_employee(**person(emp_id="CD2222", first="A", last="One",
                             email="a@example.com"))
    db.add_employee(**person(emp_id="AA1111", first="B", last="Two",
                             email="b@example.com"))

    codes = [row["emp_id"] for row in db.get_all_employees()]

    assert codes == ["AA1111", "CD2222"]


def test_count_counts(tmp_path):
    db = make_db(tmp_path)

    assert db.count_employees() == 0
    db.add_employee(**person())
    db.add_employee(**person(emp_id="AB1234", first="Ann", last="Lee",
                             email="ann@example.com"))

    assert db.count_employees() == 2


def test_search_finds_by_name_email_and_code(tmp_path):
    db = make_db(tmp_path)
    db.add_employee(**person())

    assert len(db.search_employees("John")) == 1        # first name
    assert len(db.search_employees("Doe")) == 1         # last name
    assert len(db.search_employees("john.doe@example.com")) == 1  # email
    assert len(db.search_employees("JD4821")) == 1      # code
    assert db.search_employees("nobody-with-this-text") == []


def test_search_matches_middle_name(tmp_path):
    db = make_db(tmp_path)
    db.add_employee(**person(middle_name="Marie"))

    assert len(db.search_employees("Marie")) == 1


# ---------------------------------------------------------------- update

def test_update_fields_changes_only_requested(tmp_path):
    db = make_db(tmp_path)
    db.add_employee(**person())

    ok = db.update_employee_fields("JD4821", department="Engineering",
                                   phone="555-0100")

    assert ok is True
    found = db.get_employee("JD4821")
    assert found["department"] == "Engineering"
    assert found["phone"] == "555-0100"
    assert found["first_name"] == "John"      # untouched
    assert found["email"] == "john.doe@example.com"


def test_update_rejects_unknown_fields(tmp_path):
    db = make_db(tmp_path)
    db.add_employee(**person())

    assert db.update_employee_fields("JD4821", salary=999) is False
    assert db.update_employee_fields("JD4821") is False  # nothing to update


def test_update_unknown_employee_fails(tmp_path):
    db = make_db(tmp_path)

    assert db.update_employee_fields("ZZ9999", department="X") is False


def test_update_email_conflict_rejected(tmp_path):
    db = make_db(tmp_path)
    db.add_employee(**person())
    db.add_employee(**person(emp_id="AB1234", first="Ann", last="Lee",
                             email="ann@example.com"))

    assert db.update_employee_fields("AB1234",
                                     email="john.doe@example.com") is False
    assert db.get_employee("AB1234")["email"] == "ann@example.com"


# ---------------------------------------------------------------- delete

def test_delete_then_count(tmp_path):
    db = make_db(tmp_path)
    db.add_employee(**person())

    assert db.delete_employee_by_id("JD4821") is True
    assert db.get_employee("JD4821") is None
    assert db.count_employees() == 0


def test_delete_unknown_code_fails(tmp_path):
    db = make_db(tmp_path)

    assert db.delete_employee_by_id("ZZ9999") is False


def test_delete_only_removes_that_one(tmp_path):
    db = make_db(tmp_path)
    db.add_employee(**person())
    db.add_employee(**person(emp_id="AB1234", first="Ann", last="Lee",
                             email="ann@example.com"))

    db.delete_employee_by_id("JD4821")

    assert db.get_employee("AB1234") is not None


# -------------------------------------------------------- ID generation

def test_generated_emp_id_format(tmp_path):
    db = make_db(tmp_path)
    emp_id = db.generate_emp_id("John", "Doe")

    assert ID_PATTERN.match(emp_id)
    assert emp_id.startswith("JD")          # initials from first + last
    assert len(set(emp_id[2:])) == 4        # 4 different digits


def test_generated_emp_id_avoids_existing(tmp_path):
    """Same seed twice: the second ID must differ because the first is taken."""
    db = make_db(tmp_path)

    random.seed(7)
    first = db.generate_emp_id("John", "Doe")
    db.add_employee(**person(emp_id=first))
    random.seed(7)
    second = db.generate_emp_id("John", "Doe")

    assert second != first
    assert second.startswith("JD")


def test_generated_emp_id_two_same_initials_people_differ(tmp_path):
    """Two John Does in the database must never share a code."""
    db = make_db(tmp_path)
    first = db.generate_emp_id("John", "Doe")
    db.add_employee(**person(emp_id=first))

    second = db.generate_emp_id("John", "Doe")

    assert second != first
    assert second.startswith("JD")


def test_delete_then_retire_keeps_code_burned(tmp_path):
    """Full flow: delete an employee, their code can never be issued again."""
    db = make_db(tmp_path)
    random.seed(11)
    first = db.generate_emp_id("John", "Doe")
    db.add_employee(**person(emp_id=first))
    db.delete_employee_by_id(first)
    db.retire_emp_id(first)

    random.seed(11)  # same randomness -> same candidate would appear
    second = db.generate_emp_id("John", "Doe")

    assert second != first
    assert db.get_retired_emp_ids() == {first}
    assert db.get_employee(first) is None


def test_retired_codes_survive_reconnect(tmp_path):
    """Reopening the database later still refuses the retired code."""
    path = tmp_path / "survive.db"
    db = EmployeeDB(str(path))
    view = db.get_retired_emp_ids()
    assert view == set()
    db.retire_emp_id("ZZ1111")
    db.retire_emp_id("ZZ1122")  # duplicate insert must be ignored
    db.retire_emp_id("zz3333")  # lower-case entry is stored upper-case

    db2 = EmployeeDB(str(path))

    assert db2.get_retired_emp_ids() == {"ZZ1111", "ZZ1122", "ZZ3333"}


def test_retired_table_exists_in_old_database(tmp_path):
    """An 11-column database gains the retired table on first open."""
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.execute("""
        CREATE TABLE employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            emp_id TEXT UNIQUE NOT NULL,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT,
            department TEXT NOT NULL,
            job_title TEXT NOT NULL,
            salary REAL,
            hire_date TEXT,
            address TEXT
        )
    """)
    conn.commit()
    conn.close()

    EmployeeDB(str(path))

    tables = {row[0] for row in sqlite3.connect(path).execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    assert "retired_emp_ids" in tables


# ------------------------------------------------ old-database migration

def test_old_eleven_column_database_is_upgraded(tmp_path):
    """A database from before the Stage 3 columns must open without loss."""
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.execute("""
        CREATE TABLE employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            emp_id TEXT UNIQUE NOT NULL,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT,
            department TEXT NOT NULL,
            job_title TEXT NOT NULL,
            salary REAL,
            hire_date TEXT,
            address TEXT
        )
    """)
    conn.execute(
        "INSERT INTO employees (emp_id, first_name, last_name, email, "
        "phone, department, job_title) "
        "VALUES ('JD4821', 'John', 'Doe', 'john.doe@example.com', "
        "'555-0100', 'IT', 'Developer')")
    conn.commit()
    conn.close()

    db = EmployeeDB(str(path))  # constructor must add the new columns

    columns = {row[1] for row in sqlite3.connect(path).execute(
        "PRAGMA table_info(employees)")}
    assert {"middle_name", "on_days", "off_days"} <= columns

    found = db.get_employee("JD4821")
    assert found["first_name"] == "John"
    assert found["middle_name"] is None     # old row simply has no value yet

    # New columns are usable right away.
    assert db.update_employee_fields("JD4821", on_days="Mon-Fri") is True
    assert db.get_employee("JD4821")["on_days"] == "Mon-Fri"
