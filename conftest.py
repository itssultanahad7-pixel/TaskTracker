"""Shared pytest setup.

Having conftest.py in the project root makes pytest add this folder to
sys.path before collecting tests, so the test files can import the real
modules (task_store, employee_db, common, ...) directly.
"""
