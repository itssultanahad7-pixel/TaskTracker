"""Tests for task_store.py: permanent IDs, JSON storage and old-file migration.

Every test writes into pytest's tmp_path, so the real tasks.json file in the
project folder is never touched.
"""

import random
import re
from datetime import date
from pathlib import Path

import pytest

import task_store
from task_store import (
    DEFAULT_CATEGORY,
    DEFAULT_PRIORITY,
    RETIRED_TASK_IDS,
    build_task,
    find_task,
    generate_task_id,
    load_tasks,
    new_task_id,
    retire_task_id,
    save_tasks,
)

ID_PATTERN = re.compile(r"^[A-Z]{2}[0-9]{4}$")


@pytest.fixture(autouse=True)
def clean_retired_ids():
    """Every test starts with an empty retired set, whatever ran before it."""
    RETIRED_TASK_IDS.clear()
    yield
    RETIRED_TASK_IDS.clear()


# ---------------------------------------------------------------- IDs

def test_task_id_matches_layout():
    """An ID is 2 capital letters followed by 4 different digits."""
    task_id = generate_task_id(set())

    assert ID_PATTERN.match(task_id)
    letters, digits = task_id[:2], task_id[2:]
    assert letters.isupper()
    assert len(set(digits)) == 4  # no digit repeats


def test_task_id_avoids_used_ids():
    """Two generations from the same randomness must differ if one is taken.

    This is the strongest way to test the "not already used" check: re-running
    the generator with the same seed reproduces the same candidate, so the
    only way to get a different ID is that the used set actually blocked it.
    """
    random.seed(42)
    first = generate_task_id(set())
    random.seed(42)
    second = generate_task_id({first})

    assert second != first
    assert ID_PATTERN.match(second)


def test_many_generated_ids_are_all_unique():
    used = set()
    for _ in range(2000):
        task_id = generate_task_id(used)
        assert ID_PATTERN.match(task_id)
        assert task_id not in used
        used.add(task_id)

    assert len(used) == 2000


def test_new_task_id_matches_existing_tasks():
    tasks = [build_task(task_id="AB1234", title="One"),
             build_task(task_id="CD5678", title="Two")]

    fresh = new_task_id(tasks)

    assert fresh not in {task["id"] for task in tasks}
    assert ID_PATTERN.match(fresh)


# ---------------------------------------------------------------- build

def test_build_task_fills_every_field():
    from datetime import date
    today = date.today().isoformat()

    task = build_task(task_id="AB1234", title="Write report")

    assert task["id"] == "AB1234"
    assert task["title"] == "Write report"
    assert task["description"] == ""
    assert task["priority"] == DEFAULT_PRIORITY
    assert task["category"] == DEFAULT_CATEGORY
    assert task["status"] == "To do"
    assert task["created"] == today  # defaults to today, not blank
    assert task["due"] == ""
    assert task["assignee"] == ""


def test_build_task_keeps_given_values():
    task = build_task(
        task_id="AB1234",
        title="Write report",
        description="Details",
        priority="High",
        category="Work",
        status="In progress",
        created="2026-01-01",
        due="2026-02-02",
        assignee="JD4821",
    )

    assert task["description"] == "Details"
    assert task["priority"] == "High"
    assert task["status"] == "In progress"
    assert task["created"] == "2026-01-01"
    assert task["due"] == "2026-02-02"
    assert task["assignee"] == "JD4821"


# ------------------------------------------------- save / load round-trip

def test_save_then_load_round_trip(tmp_path):
    """Everything saved must come back identical."""
    path = tmp_path / "tasks.json"
    tasks = [
        build_task(task_id="AB1234", title="Write report",
                   description="Details", priority="High", category="Work",
                   status="In progress", created="2026-01-01",
                   due="2026-02-02", assignee="JD4821"),
        build_task(task_id="CD5678", title="Simple task"),
    ]

    assert save_tasks(tasks, path) is True
    loaded = load_tasks(path)

    assert loaded == tasks


def test_save_is_json_on_disk(tmp_path):
    path = tmp_path / "tasks.json"
    save_tasks([build_task(task_id="AB1234", title="X")], path)

    import json
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["tasks"][0]["id"] == "AB1234"
    assert "retired_ids" in data


def test_load_missing_file_returns_empty(tmp_path):
    assert load_tasks(tmp_path / "no_such_file.json") == []


def test_load_corrupt_file_returns_empty(tmp_path, capsys):
    path = tmp_path / "tasks.json"
    path.write_text("{ this is not json", encoding="utf-8")

    assert load_tasks(path) == []
    assert "Warning" in capsys.readouterr().out


def test_load_non_list_file_returns_empty(tmp_path):
    path = tmp_path / "tasks.json"
    path.write_text('"just a string"', encoding="utf-8")

    assert load_tasks(path) == []


def test_load_skips_junk_entries(tmp_path):
    path = tmp_path / "tasks.json"
    path.write_text('[42, "text", {"title": ""}, {"id": "AB1234", "title": "Keep"}]',
                    encoding="utf-8")

    tasks = load_tasks(path)

    assert len(tasks) == 1
    assert tasks[0]["title"] == "Keep"


# ------------------------------------------------------------ migration

def test_old_format_migrates_to_new(tmp_path):
    """Files from before Stage 3 used id/name/done and had no extra fields."""
    path = tmp_path / "tasks.json"
    path.write_text('[{"id": 1, "name": "Old task", "done": true}]',
                    encoding="utf-8")

    tasks = load_tasks(path)

    assert len(tasks) == 1
    task = tasks[0]
    assert ID_PATTERN.match(task["id"])  # numeric ID replaced by a real code
    assert task["title"] == "Old task"
    assert task["status"] == "Complete"       # done=True -> Complete
    assert task["description"] == ""
    assert task["priority"] == DEFAULT_PRIORITY
    assert task["category"] == DEFAULT_CATEGORY
    assert task["created"] == date.today().isoformat()
    assert task["due"] == ""
    assert task["assignee"] == ""


def test_old_undone_task_becomes_to_do(tmp_path):
    path = tmp_path / "tasks.json"
    path.write_text('[{"id": 2, "name": "Open task", "done": false}]',
                    encoding="utf-8")

    tasks = load_tasks(path)

    assert tasks[0]["status"] == "To do"


def test_new_fields_survive_migration(tmp_path):
    """Modern files already holding all fields must not be changed."""
    path = tmp_path / "tasks.json"
    path.write_text(
        '[{"id": "CD5678", "title": "Modern", "description": "d",'
        ' "priority": "High", "category": "Work", "status": "In progress",'
        ' "created": "2025-01-01", "due": "2025-02-02", "assignee": "JD4821"}]',
        encoding="utf-8")

    tasks = load_tasks(path)

    assert tasks[0]["id"] == "CD5678"
    assert tasks[0]["title"] == "Modern"
    assert tasks[0]["priority"] == "High"
    assert tasks[0]["status"] == "In progress"
    assert tasks[0]["created"] == "2025-01-01"
    assert tasks[0]["due"] == "2025-02-02"
    assert tasks[0]["assignee"] == "JD4821"


def test_duplicate_and_missing_ids_get_fresh_codes(tmp_path):
    path = tmp_path / "tasks.json"
    path.write_text('[{"id": "AB1234", "title": "A"},'
                    ' {"id": "AB1234", "title": "B"},'
                    ' {"title": "No id at all"}]',
                    encoding="utf-8")

    tasks = load_tasks(path)

    ids = [task["id"] for task in tasks]
    assert len(ids) == 3
    assert len(set(ids)) == 3               # every ID unique after loading
    assert all(ID_PATTERN.match(task_id) for task_id in ids)
    assert [task["title"] for task in tasks] == ["A", "B", "No id at all"]


def test_invalid_assigned_field_is_dropped(tmp_path):
    path = tmp_path / "tasks.json"
    path.write_text('[{"id": "AB1234", "title": "A", "assignee": "not a code"}]',
                    encoding="utf-8")

    tasks = load_tasks(path)

    assert tasks[0]["assignee"] == ""


# ------------------------------------------------------------- find_task

def test_find_task_returns_match_and_none():
    tasks = [build_task(task_id="AB1234", title="One")]

    assert find_task(tasks, "AB1234")["title"] == "One"
    assert find_task(tasks, "CD5678") is None


# ------------------------------------------------------------ retired IDs

def test_retired_id_is_never_issued():
    """Same seed twice: the second ID differs because the first was retired."""
    random.seed(42)
    first = generate_task_id(set())
    retire_task_id(first)

    random.seed(42)
    second = new_task_id([])

    assert second != first


def test_new_task_id_avoids_retired_after_deletion():
    """The exact flow of delete-then-add-on-a-different-day."""
    task = build_task(task_id="AB1234", title="To remove")
    retire_task_id(task["id"])

    fresh = new_task_id([])

    assert fresh != "AB1234"


def test_retired_ids_survive_save_and_load(tmp_path):
    """Deleting a task, closing and reopening the program keeps it retired."""
    path = tmp_path / "tasks.json"

    random.seed(42)
    first = generate_task_id(set())   # the candidate seed 42 produces first
    retire_task_id(first)
    save_tasks([build_task(task_id="CD5678", title="Kept")], path)

    loaded = load_tasks(path)

    assert [t["id"] for t in loaded] == ["CD5678"]
    assert RETIRED_TASK_IDS == {first}

    # Replaying the same randomness: the identical candidate is refused.
    random.seed(42)
    after = new_task_id([])
    assert after != first


def test_old_list_file_has_no_retired_ids(tmp_path):
    """A pre-retirement tasks.json loads as if nothing was ever retired."""
    path = tmp_path / "tasks.json"
    path.write_text('[{"id": "AB1234", "title": "Old"}]', encoding="utf-8")

    tasks = load_tasks(path)

    assert tasks[0]["id"] == "AB1234"
    assert RETIRED_TASK_IDS == set()


def test_retired_table_in_file_blocks_file_ids(tmp_path):
    """A tasks.json whose live task holds a retired ID gets a fresh code."""
    path = tmp_path / "tasks.json"
    path.write_text(
        '{"tasks": [{"id": "AB1234", "title": "Confused"}],'
        ' "retired_ids": ["AB1234"]}',
        encoding="utf-8")

    tasks = load_tasks(path)

    assert tasks[0]["id"] != "AB1234"          # a live task can't use it
    assert ID_PATTERN.match(tasks[0]["id"])
    assert tasks[0]["title"] == "Confused"


def test_retire_ignores_invalid_code():
    """Only real 'AB1234'-style codes may enter the retired list."""
    retire_task_id("not a code")
    retire_task_id(None)
    retire_task_id("")
    retire_task_id("ab123d")  # lowercase + wrong layout (only 3 digits)

    assert RETIRED_TASK_IDS == set()


# ------------------------------------------------------- atomic saving

def test_save_leaves_no_temporary_file_behind(tmp_path):
    path = tmp_path / "tasks.json"
    save_tasks([build_task(task_id="AB1234", title="X")], path)

    assert path.exists()
    assert list(tmp_path.glob("*.tmp")) == []  # nothing half-written left


def test_failed_save_keeps_the_old_file_intact(tmp_path, capsys, monkeypatch):
    """If saving fails midway, the previous data must survive untouched."""
    path = tmp_path / "tasks.json"
    good = [build_task(task_id="AB1234", title="Safe data")]
    save_tasks(good, path)
    original_text = path.read_text(encoding="utf-8")

    # Break os.replace, i.e. "the program died during the final swap".
    def broken_replace(source, destination):
        raise OSError("simulated crash during save")

    monkeypatch.setattr(task_store.os, "replace", broken_replace)

    assert save_tasks([build_task(task_id="CD5678", title="New data")], path) is False
    assert "Warning" in capsys.readouterr().out

    # The old file is exactly as it was, and no .tmp file is left behind.
    assert path.read_text(encoding="utf-8") == original_text
    assert list(tmp_path.glob("*.tmp")) == []

    # Sanity check: the surviving file really holds the old tasks.
    assert load_tasks(path) == good


def test_temp_file_observes_a_clean_directory(tmp_path):
    """Saving many times in a row never accumulates junk files."""
    path = tmp_path / "tasks.json"
    for number in range(5):
        save_tasks([build_task(task_id="AB1234", title=f"v{number}")], path)

    files = sorted(entry.name for entry in tmp_path.iterdir())
    assert files == ["tasks.json"]
    assert load_tasks(path)[0]["title"] == "v4"
