import sqlite3
import os
import random
import string
from typing import Optional

DB_NAME = "employees.db"

class EmployeeDB:
    def __init__(self, db_name: str = DB_NAME):
        self.db_name = db_name
        self.init_db()
    
    def init_db(self):
        """Initialize the database and create employees table if it doesn't exist"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS employees (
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
        ''')

        # Upgrade older databases in place: add the Stage 3 columns if missing.
        existing_columns = {row[1] for row in cursor.execute("PRAGMA table_info(employees)")}
        for column, column_type in (
            ("middle_name", "TEXT"),
            ("on_days", "TEXT"),
            ("off_days", "TEXT"),
        ):
            if column not in existing_columns:
                cursor.execute(f"ALTER TABLE employees ADD COLUMN {column} {column_type}")

        # Codes of deleted employees. They are never issued again, so an
        # emp_id always points to the same person it was first given to.
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS retired_emp_ids (
                emp_id TEXT PRIMARY KEY
            )
        ''')

        conn.commit()
        conn.close()
    
    def add_employee(self, emp_id: str, first_name: str, last_name: str, 
                    email: str, phone: str, department: str, job_title: str,
                    salary: float, hire_date: str, address: str,
                    middle_name: str = "", on_days: str = "", off_days: str = ""):
        """Add a new employee to the database"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO employees 
                (emp_id, first_name, last_name, email, phone, department, 
                 job_title, salary, hire_date, address, middle_name, on_days, off_days)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (emp_id, first_name, last_name, email, phone, department,
                  job_title, salary, hire_date, address, middle_name, on_days, off_days))
            
            conn.commit()
            print(f"\nEmployee {first_name} {last_name} (ID: {emp_id}) added successfully!")
            return True
        except sqlite3.IntegrityError as e:
            print(f"\nError: {e}")
            print("Employee ID or Email might already exist.")
            return False
        finally:
            conn.close()

    def generate_emp_id(self, first_name: str, last_name: str) -> str:
        """Build an ID like JD4821 from the initials, unique in the database."""
        initials = ""
        for part in (first_name, last_name):
            part = part.strip()
            if part:
                letter = part[0].upper()
                initials += letter if letter in string.ascii_uppercase else random.choice(string.ascii_uppercase)
            else:
                initials += random.choice(string.ascii_uppercase)

        conn = sqlite3.connect(self.db_name)
        used = {row[0] for row in conn.execute("SELECT emp_id FROM employees")}
        # Deleted employees' codes stay burned forever.
        used.update(row[0] for row in conn.execute("SELECT emp_id FROM retired_emp_ids"))
        conn.close()

        while True:
            candidate = initials + "".join(random.sample(string.digits, 4))
            if candidate not in used:
                return candidate

    def get_all_employees(self):
        """Return every employee as a list of dicts, ordered by emp_id."""
        conn = sqlite3.connect(self.db_name)
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM employees ORDER BY emp_id").fetchall()
        conn.close()
        return [dict(row) for row in rows]

    def search_employees(self, term: str):
        """Return employees whose ID, name or email contains the search term."""
        conn = sqlite3.connect(self.db_name)
        conn.row_factory = sqlite3.Row
        pattern = f"%{term}%"
        rows = conn.execute('''
            SELECT * FROM employees
            WHERE emp_id LIKE ? OR first_name LIKE ? OR middle_name LIKE ?
               OR last_name LIKE ? OR email LIKE ?
            ORDER BY emp_id
        ''', (pattern, pattern, pattern, pattern, pattern)).fetchall()
        conn.close()
        return [dict(row) for row in rows]

    def count_employees(self) -> int:
        """Return the total number of employees (no practical limit)."""
        conn = sqlite3.connect(self.db_name)
        total = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
        conn.close()
        return total

    def get_employee(self, emp_id: str):
        """Return one employee as a dict, or None if the code is unknown."""
        conn = sqlite3.connect(self.db_name)
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM employees WHERE emp_id = ?", (emp_id.upper(),)
        ).fetchone()
        conn.close()
        return dict(row) if row else None

    def update_employee_fields(self, emp_id: str, **fields) -> bool:
        """Update the given columns of one employee. Returns True if updated."""
        allowed = {"first_name", "middle_name", "last_name", "email", "phone",
                   "department", "job_title", "hire_date", "address",
                   "on_days", "off_days"}
        updates = {key: value for key, value in fields.items() if key in allowed}
        if not updates:
            return False

        conn = sqlite3.connect(self.db_name)
        try:
            assignments = ", ".join(f"{key} = ?" for key in updates)
            cursor = conn.execute(
                f"UPDATE employees SET {assignments} WHERE emp_id = ?",
                (*updates.values(), emp_id.upper()),
            )
            conn.commit()
            return cursor.rowcount > 0
        except sqlite3.IntegrityError as error:
            print(f"\nError: {error}")
            print("Email might already belong to another employee.")
            return False
        finally:
            conn.close()

    def delete_employee_by_id(self, emp_id: str) -> bool:
        """Delete one employee without prompting. Returns True if deleted."""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.execute("DELETE FROM employees WHERE emp_id = ?", (emp_id.upper(),))
        conn.commit()
        deleted = cursor.rowcount > 0
        conn.close()
        return deleted

    def retire_emp_id(self, emp_id: str):
        """Remember a deleted employee's code so it is never issued again."""
        conn = sqlite3.connect(self.db_name)
        conn.execute(
            "INSERT OR IGNORE INTO retired_emp_ids (emp_id) VALUES (?)",
            (emp_id.upper(),),
        )
        conn.commit()
        conn.close()

    def get_retired_emp_ids(self) -> set:
        """Return the employee codes that are retired and can never come back."""
        conn = sqlite3.connect(self.db_name)
        rows = conn.execute("SELECT emp_id FROM retired_emp_ids").fetchall()
        conn.close()
        return {row[0] for row in rows}

    def view_all_employees(self):
        """View all employees in the database"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        cursor.execute('SELECT id, emp_id, first_name, last_name, email, phone, department, job_title, salary, hire_date, address FROM employees ORDER BY id')
        employees = cursor.fetchall()
        
        conn.close()
        
        if not employees:
            print("\nNo employees found in the database.")
            return
        
        print("\n" + "="*120)
        print(f"{'ID':<5} {'Emp ID':<10} {'Name':<20} {'Email':<30} {'Phone':<15} {'Department':<15} {'Job Title':<20} {'Salary':<12} {'Hire Date':<12}")
        print("="*120)
        
        for emp in employees:
            emp_id_db, emp_id, first_name, last_name, email, phone, department, job_title, salary, hire_date, address = emp
            full_name = f"{first_name} {last_name}"
            salary_str = f"${salary:,.2f}" if salary else "N/A"
            phone_str = phone if phone else "N/A"
            hire_str = hire_date if hire_date else "N/A"
            print(f"{emp_id_db:<5} {emp_id:<10} {full_name:<20} {email:<30} {phone_str:<15} {department:<15} {job_title:<20} {salary_str:<12} {hire_str:<12}")
        
        print("="*120)
        print(f"Total employees: {len(employees)}\n")
    
    def search_employee(self, search_term: str):
        """Search for an employee by ID, name, or email"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, emp_id, first_name, last_name, email, phone, department, job_title, salary, hire_date, address
            FROM employees 
            WHERE emp_id LIKE ? OR first_name LIKE ? OR middle_name LIKE ?
               OR last_name LIKE ? OR email LIKE ?
            ORDER BY id
        ''', (f'%{search_term}%', f'%{search_term}%', f'%{search_term}%',
              f'%{search_term}%', f'%{search_term}%'))
        
        employees = cursor.fetchall()
        conn.close()
        
        if not employees:
            print(f"\nNo employees found matching '{search_term}'.")
            return
        
        print("\n" + "="*120)
        print(f"{'ID':<5} {'Emp ID':<10} {'Name':<20} {'Email':<30} {'Phone':<15} {'Department':<15} {'Job Title':<20} {'Salary':<12} {'Hire Date':<12}")
        print("="*120)
        
        for emp in employees:
            emp_id_db, emp_id, first_name, last_name, email, phone, department, job_title, salary, hire_date, address = emp
            full_name = f"{first_name} {last_name}"
            salary_str = f"${salary:,.2f}" if salary else "N/A"
            phone_str = phone if phone else "N/A"
            hire_str = hire_date if hire_date else "N/A"
            print(f"{emp_id_db:<5} {emp_id:<10} {full_name:<20} {email:<30} {phone_str:<15} {department:<15} {job_title:<20} {salary_str:<12} {hire_str:<12}")
        
        print("="*120)
        print(f"Found {len(employees)} employee(s)\n")
    
    def update_employee(self, emp_id: str):
        """Update an employee's information"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM employees WHERE emp_id = ?', (emp_id,))
        employee = cursor.fetchone()
        
        if not employee:
            print(f"\nEmployee with ID '{emp_id}' not found.")
            conn.close()
            return False
        
        print(f"\nUpdating employee: {employee[2]} {employee[3]} (Current values shown)")
        print("Leave blank to keep current value.\n")
        
        # Get new values
        new_phone = input(f"Phone [{employee[5] or 'N/A'}]: ").strip() or employee[5]
        new_department = input(f"Department [{employee[6]}]: ").strip() or employee[6]
        new_job_title = input(f"Job Title [{employee[7]}]: ").strip() or employee[7]
        new_salary = input(f"Salary [{employee[8]}]: ").strip()
        new_salary = float(new_salary) if new_salary else employee[8]
        new_address = input(f"Address [{employee[10] or 'N/A'}]: ").strip() or employee[10]
        
        try:
            cursor.execute('''
                UPDATE employees 
                SET phone = ?, department = ?, job_title = ?, salary = ?, address = ?
                WHERE emp_id = ?
            ''', (new_phone, new_department, new_job_title, new_salary, new_address, emp_id))
            
            conn.commit()
            print(f"\nEmployee {emp_id} updated successfully!")
            return True
        except Exception as e:
            print(f"\nError updating employee: {e}")
            return False
        finally:
            conn.close()
    
    def delete_employee(self, emp_id: str):
        """Delete an employee from the database"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        cursor.execute('SELECT first_name, last_name FROM employees WHERE emp_id = ?', (emp_id,))
        employee = cursor.fetchone()
        
        if not employee:
            print(f"\nEmployee with ID '{emp_id}' not found.")
            conn.close()
            return False
        
        confirm = input(f"\nAre you sure you want to delete {employee[0]} {employee[1]} (ID: {emp_id})? (y/n): ").strip().lower()
        
        if confirm == 'y':
            cursor.execute('DELETE FROM employees WHERE emp_id = ?', (emp_id,))
            conn.commit()
            print(f"\nEmployee {emp_id} deleted successfully!")
            return True
        else:
            print("\nDeletion cancelled.")
            return False
        
        conn.close()
    
    def get_statistics(self):
        """Get database statistics"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        cursor.execute('SELECT COUNT(*) FROM employees')
        total = cursor.fetchone()[0]
        
        cursor.execute('SELECT department, COUNT(*) FROM employees GROUP BY department')
        dept_stats = cursor.fetchall()
        
        cursor.execute('SELECT AVG(salary), MIN(salary), MAX(salary) FROM employees WHERE salary IS NOT NULL')
        salary_stats = cursor.fetchone()
        
        conn.close()
        
        print("\n" + "="*50)
        print("EMPLOYEE DATABASE STATISTICS")
        print("="*50)
        print(f"Total Employees: {total}")
        print("\nEmployees by Department:")
        for dept, count in dept_stats:
            print(f"  - {dept}: {count}")
        if salary_stats[0]:
            print(f"\nSalary Statistics:")
            print(f"  - Average: ${salary_stats[0]:,.2f}")
            print(f"  - Minimum: ${salary_stats[1]:,.2f}")
            print(f"  - Maximum: ${salary_stats[2]:,.2f}")
        print("="*50 + "\n")

def clear_screen():
    """Clear the terminal screen"""
    os.system('cls' if os.name == 'nt' else 'clear')

def main():
    db = EmployeeDB()
    
    while True:
        clear_screen()
        print("="*50)
        print("EMPLOYEE DATABASE MANAGEMENT SYSTEM")
        print("="*50)
        print("1. Add New Employee")
        print("2. View All Employees")
        print("3. Search Employee")
        print("4. Update Employee")
        print("5. Delete Employee")
        print("6. View Statistics")
        print("7. Exit")
        print("="*50)
        
        choice = input("\nEnter your choice (1-7): ").strip()
        
        if choice == '1':
            clear_screen()
            print("="*50)
            print("ADD NEW EMPLOYEE")
            print("="*50)
            
            try:
                emp_id = input("Employee ID (e.g., EMP001): ").strip().upper()
                first_name = input("First Name: ").strip()
                last_name = input("Last Name: ").strip()
                email = input("Email: ").strip().lower()
                phone = input("Phone (optional): ").strip() or None
                department = input("Department: ").strip()
                job_title = input("Job Title: ").strip()
                salary_input = input("Salary (optional): ").strip()
                salary = float(salary_input) if salary_input else None
                hire_date = input("Hire Date (YYYY-MM-DD, optional): ").strip() or None
                address = input("Address (optional): ").strip() or None
                
                if not all([emp_id, first_name, last_name, email, department, job_title]):
                    print("\nError: Employee ID, First Name, Last Name, Email, Department, and Job Title are required.")
                else:
                    db.add_employee(emp_id, first_name, last_name, email, phone, 
                                  department, job_title, salary, hire_date, address)
            
            except ValueError:
                print("\nError: Invalid salary format. Please enter a number.")
            except Exception as e:
                print(f"\nError: {e}")
            
            input("\nPress Enter to continue...")
        
        elif choice == '2':
            clear_screen()
            print("VIEW ALL EMPLOYEES")
            db.view_all_employees()
            input("Press Enter to continue...")
        
        elif choice == '3':
            clear_screen()
            print("="*50)
            print("SEARCH EMPLOYEE")
            print("="*50)
            search_term = input("Enter Employee ID, Name, or Email: ").strip()
            if search_term:
                db.search_employee(search_term)
            else:
                print("\nPlease enter a search term.")
            input("Press Enter to continue...")
        
        elif choice == '4':
            clear_screen()
            print("="*50)
            print("UPDATE EMPLOYEE")
            print("="*50)
            emp_id = input("Enter Employee ID to update: ").strip().upper()
            if emp_id:
                db.update_employee(emp_id)
            else:
                print("\nPlease enter an Employee ID.")
            input("Press Enter to continue...")
        
        elif choice == '5':
            clear_screen()
            print("="*50)
            print("DELETE EMPLOYEE")
            print("="*50)
            emp_id = input("Enter Employee ID to delete: ").strip().upper()
            if emp_id:
                db.delete_employee(emp_id)
            else:
                print("\nPlease enter an Employee ID.")
            input("Press Enter to continue...")
        
        elif choice == '6':
            clear_screen()
            db.get_statistics()
            input("Press Enter to continue...")
        
        elif choice == '7':
            clear_screen()
            print("Thank you for using the Employee Database Management System!")
            print("Goodbye!")
            break
        
        else:
            print("\nInvalid choice. Please enter a number between 1-7.")
            input("Press Enter to continue...")

if __name__ == "__main__":
    main()
