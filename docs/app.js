/**
 * TaskTracker Web App (GitHub Pages + Optional Local Python SQLite Server)
 *
 * Works in two modes automatically:
 *   1. Local Server Mode (when run with `python app_web.py`):
 *      Reads and writes the real `employees.db` and `tasks.json` via `/api/*`.
 *   2. Static GitHub Pages Mode (when hosted on GitHub Pages):
 *      Stores all data cleanly in the browser's `localStorage` using the exact
 *      same schemas, permanent codes (`AB1234` / `JD4821`), and retired ID rules.
 */

const STORAGE_KEY = "tasktracker_web_v1";
const ADMIN_PASSWORD_DEFAULT = "admin123";
const PRIORITIES = ["Low", "Medium", "High"];
const STATUSES = ["To do", "In progress", "Complete"];
const DEFAULT_PRIORITY = "Medium";
const DEFAULT_CATEGORY = "General";

// ---------------------------------------------------------------------------
// Utility & Validation Helpers
// ---------------------------------------------------------------------------
function todayISO() {
  return new Date().toISOString().slice(0, 10);
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text == null ? "" : String(text);
  return div.innerHTML;
}

function employeeFullName(emp) {
  return [emp.first_name, emp.middle_name, emp.last_name].filter(Boolean).join(" ");
}

function formatEmployeeOption(emp) {
  return `${emp.emp_id} — ${employeeFullName(emp)}`;
}

function isCompleted(task) {
  return task.status === "Complete";
}

function isValidEmail(email) {
  const parts = email.split("@");
  return parts.length === 2 && parts[0].length > 0 && parts[1].includes(".");
}

function isValidIsoDate(value) {
  if (!value) return true;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const parsed = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value;
}

function randomFourUniqueDigits() {
  const digits = ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"];
  for (let i = digits.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [digits[i], digits[j]] = [digits[j], digits[i]];
  }
  return digits.slice(0, 4).join("");
}

function generateEmployeeCode(firstName, lastName, usedCodes) {
  const letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
  const pickInitial = (part) => {
    const ch = (part || "").trim().charAt(0).toUpperCase();
    return /^[A-Z]$/.test(ch) ? ch : letters[Math.floor(Math.random() * letters.length)];
  };
  const prefix = pickInitial(firstName) + pickInitial(lastName);
  while (true) {
    const candidate = prefix + randomFourUniqueDigits();
    if (!usedCodes.has(candidate)) return candidate;
  }
}

function generateTaskCode(usedCodes) {
  const letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
  while (true) {
    const prefix =
      letters[Math.floor(Math.random() * letters.length)] +
      letters[Math.floor(Math.random() * letters.length)];
    const candidate = prefix + randomFourUniqueDigits();
    if (!usedCodes.has(candidate)) return candidate;
  }
}

// ---------------------------------------------------------------------------
// Storage Adapters (Local Python API vs Static GitHub Pages localStorage)
// ---------------------------------------------------------------------------
class BrowserStorage {
  constructor() {
    this.mode = "browser";
    this.label = "Browser Storage (GitHub Pages)";
  }

  _read() {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      const empty = { employees: [], retired_emp_ids: [], tasks: [], retired_task_ids: [] };
      localStorage.setItem(STORAGE_KEY, JSON.stringify(empty));
      return empty;
    }
    try {
      const parsed = JSON.parse(raw);
      return {
        employees: Array.isArray(parsed.employees) ? parsed.employees : [],
        retired_emp_ids: Array.isArray(parsed.retired_emp_ids) ? parsed.retired_emp_ids : [],
        tasks: Array.isArray(parsed.tasks) ? parsed.tasks : [],
        retired_task_ids: Array.isArray(parsed.retired_task_ids) ? parsed.retired_task_ids : [],
      };
    } catch {
      return { employees: [], retired_emp_ids: [], tasks: [], retired_task_ids: [] };
    }
  }

  _write(data) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(data));
  }

  async bootstrap() {
    const data = this._read();
    return { employees: data.employees, tasks: data.tasks };
  }

  async loginEmployee(code) {
    const data = this._read();
    if (data.employees.length === 0) {
      return { ok: false, error: "No employees found. Ask your Admin to add your account first." };
    }
    const emp = data.employees.find((e) => e.emp_id === code);
    if (!emp) {
      return { ok: false, error: `No employee found with code "${code}".` };
    }
    return { ok: true, employee: emp };
  }

  async loginAdmin(password) {
    if (password !== ADMIN_PASSWORD_DEFAULT) {
      return { ok: false, error: "Incorrect password. Please try again." };
    }
    return { ok: true };
  }

  async createEmployee(payload) {
    const data = this._read();
    const emailLower = payload.email.trim().toLowerCase();
    if (data.employees.some((e) => e.email.toLowerCase() === emailLower)) {
      return { ok: false, error: "That email address already belongs to another employee." };
    }
    const used = new Set([
      ...data.employees.map((e) => e.emp_id),
      ...data.retired_emp_ids,
    ]);
    const emp = {
      emp_id: generateEmployeeCode(payload.first_name, payload.last_name, used),
      first_name: payload.first_name,
      middle_name: payload.middle_name || "",
      last_name: payload.last_name,
      email: emailLower,
      phone: payload.phone || null,
      department: payload.department || "Unassigned",
      job_title: payload.job_title || "Unassigned",
      hire_date: payload.hire_date || null,
      address: payload.address || null,
      on_days: payload.on_days || "Mon-Fri",
      off_days: payload.off_days || "Sat-Sun",
    };
    data.employees.push(emp);
    data.employees.sort((a, b) => a.emp_id.localeCompare(b.emp_id));
    this._write(data);
    return { ok: true, employee: emp };
  }

  async updateEmployee(empId, fields) {
    const data = this._read();
    const idx = data.employees.findIndex((e) => e.emp_id === empId);
    if (idx === -1) return { ok: false, error: "Employee not found." };
    if (fields.email) {
      const nextEmail = fields.email.trim().toLowerCase();
      if (data.employees.some((e) => e.emp_id !== empId && e.email.toLowerCase() === nextEmail)) {
        return { ok: false, error: "Email might already belong to another employee." };
      }
    }
    data.employees[idx] = { ...data.employees[idx], ...fields };
    this._write(data);
    return { ok: true, employee: data.employees[idx] };
  }

  async deleteEmployee(empId) {
    const data = this._read();
    const before = data.employees.length;
    data.employees = data.employees.filter((e) => e.emp_id !== empId);
    if (data.employees.length === before) {
      return { ok: false, error: "Employee not found." };
    }
    if (!data.retired_emp_ids.includes(empId)) {
      data.retired_emp_ids.push(empId);
    }
    let unassigned = 0;
    data.tasks = data.tasks.map((t) => {
      if (t.assignee === empId) {
        unassigned += 1;
        return { ...t, assignee: "" };
      }
      return t;
    });
    this._write(data);
    return { ok: true, unassigned };
  }

  async createTask(payload) {
    const data = this._read();
    const used = new Set([
      ...data.tasks.map((t) => t.id),
      ...data.retired_task_ids,
    ]);
    const task = {
      id: generateTaskCode(used),
      title: payload.title,
      description: payload.description || "",
      priority: payload.priority || DEFAULT_PRIORITY,
      category: payload.category || DEFAULT_CATEGORY,
      status: payload.status || "To do",
      created: payload.created || todayISO(),
      due: payload.due || "",
      assignee: payload.assignee || "",
    };
    data.tasks.push(task);
    this._write(data);
    return { ok: true, task };
  }

  async updateTask(taskId, fields) {
    const data = this._read();
    const idx = data.tasks.findIndex((t) => t.id === taskId);
    if (idx === -1) return { ok: false, error: "Task not found." };
    data.tasks[idx] = { ...data.tasks[idx], ...fields };
    this._write(data);
    return { ok: true, task: data.tasks[idx] };
  }

  async deleteTask(taskId) {
    const data = this._read();
    const before = data.tasks.length;
    data.tasks = data.tasks.filter((t) => t.id !== taskId);
    if (data.tasks.length === before) return { ok: false, error: "Task not found." };
    if (!data.retired_task_ids.includes(taskId)) {
      data.retired_task_ids.push(taskId);
    }
    this._write(data);
    return { ok: true };
  }

  exportSnapshot() {
    return this._read();
  }

  importSnapshot(parsed) {
    const current = this._read();
    const next = {
      employees: Array.isArray(parsed.employees) ? parsed.employees : current.employees,
      retired_emp_ids: Array.isArray(parsed.retired_emp_ids) ? parsed.retired_emp_ids : current.retired_emp_ids,
      tasks: Array.isArray(parsed.tasks) ? parsed.tasks : current.tasks,
      retired_task_ids: Array.isArray(parsed.retired_task_ids)
        ? parsed.retired_task_ids
        : (Array.isArray(parsed.retired_ids) ? parsed.retired_ids : current.retired_task_ids),
    };
    this._write(next);
  }

  seedDemoData() {
    const data = this._read();
    if (data.employees.length > 0 || data.tasks.length > 0) return false;
    data.employees = [
      {
        emp_id: "JD4821",
        first_name: "John",
        middle_name: "",
        last_name: "Doe",
        email: "john.doe@example.com",
        phone: "555-0101",
        department: "Engineering",
        job_title: "Developer",
        hire_date: "2026-01-15",
        address: "100 Main St",
        on_days: "Mon-Fri",
        off_days: "Sat-Sun",
      },
      {
        emp_id: "SM7314",
        first_name: "Sara",
        middle_name: "",
        last_name: "Malik",
        email: "sara.malik@example.com",
        phone: "555-0102",
        department: "Operations",
        job_title: "Coordinator",
        hire_date: "2026-03-01",
        address: "200 Oak Ave",
        on_days: "Tue-Sat",
        off_days: "Sun-Mon",
      },
    ];
    data.tasks = [
      {
        id: "AB1234",
        title: "Prepare weekly status update",
        description: "Summarize completed milestones for team review.",
        priority: "High",
        category: "Reporting",
        status: "In progress",
        created: todayISO(),
        due: todayISO(),
        assignee: "JD4821",
      },
      {
        id: "CD5678",
        title: "Onboard new team equipment",
        description: "Verify laptops and workspace access.",
        priority: "Medium",
        category: "Operations",
        status: "To do",
        created: todayISO(),
        due: "",
        assignee: "SM7314",
      },
      {
        id: "EF9012",
        title: "Archive completed Q1 tickets",
        description: "",
        priority: "Low",
        category: "General",
        status: "Complete",
        created: todayISO(),
        due: "",
        assignee: "JD4821",
      },
    ];
    this._write(data);
    return true;
  }
}

class ServerStorage {
  constructor() {
    this.mode = "server";
    this.label = "Local SQLite + JSON";
  }

  async _json(url, options = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    return res.json();
  }

  bootstrap() { return this._json("/api/bootstrap"); }
  loginEmployee(code) { return this._json("/api/login/employee", { method: "POST", body: JSON.stringify({ code }) }); }
  loginAdmin(password) { return this._json("/api/login/admin", { method: "POST", body: JSON.stringify({ password }) }); }
  createEmployee(payload) { return this._json("/api/employees", { method: "POST", body: JSON.stringify(payload) }); }
  updateEmployee(empId, fields) { return this._json(`/api/employees/${encodeURIComponent(empId)}`, { method: "PATCH", body: JSON.stringify(fields) }); }
  deleteEmployee(empId) { return this._json(`/api/employees/${encodeURIComponent(empId)}`, { method: "DELETE" }); }
  createTask(payload) { return this._json("/api/tasks", { method: "POST", body: JSON.stringify(payload) }); }
  updateTask(taskId, fields) { return this._json(`/api/tasks/${encodeURIComponent(taskId)}`, { method: "PATCH", body: JSON.stringify(fields) }); }
  deleteTask(taskId) { return this._json(`/api/tasks/${encodeURIComponent(taskId)}`, { method: "DELETE" }); }
}

// ---------------------------------------------------------------------------
// Application State
// ---------------------------------------------------------------------------
const state = {
  storage: null,
  employees: [],
  tasks: [],
  role: null,            // "employee" | "admin" | null
  currentEmployee: null, // employee object when role === "employee"
  loginRole: "employee", // selected radio tab on Login Screen
  activePage: null,
  empDashFilter: "All",  // "All" | "Pending" | "Completed"
  selectedEmpDashTaskId: null,
  selectedTaskId: null,
  selectedEmployeeId: null,
  loadedInfoCode: null,
  taskSort: { col: "id", desc: false },
  empSort: { col: "emp_id", desc: false },
};

const el = (id) => document.getElementById(id);

function setStatus(message) {
  el("status-bar").textContent = message;
}

// ---------------------------------------------------------------------------
// Storage Detection & Data Refresh
// ---------------------------------------------------------------------------
async function detectStorage() {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 900);
    const res = await fetch("/api/health", { signal: controller.signal });
    clearTimeout(timer);
    if (res.ok) return new ServerStorage();
  } catch {
    // Running statically (e.g. GitHub Pages or file://) -> use BrowserStorage.
  }
  return new BrowserStorage();
}

async function reloadData(announce = false) {
  const data = await state.storage.bootstrap();
  state.employees = data.employees || [];
  state.tasks = data.tasks || [];

  if (state.role === "employee" && state.currentEmployee) {
    const fresh = state.employees.find((e) => e.emp_id === state.currentEmployee.emp_id);
    if (!fresh) {
      showLoginScreen();
      return;
    }
    state.currentEmployee = fresh;
  }

  populateEmployeeDropdowns();
  renderEmployeeDashboard();
  renderManagerDashboard();
  renderAllTasksPage();
  renderEmployeesPage();
  renderEmployeeInfoPage();
  if (announce) setStatus("Refreshed tasks and employee directory.");
}

// ---------------------------------------------------------------------------
// Role Login Screen
// ---------------------------------------------------------------------------
function updateLoginRoleUI(role) {
  state.loginRole = role;
  const isAdmin = role === "admin";
  el("login-error").classList.add("hidden");
  el("login-error").textContent = "";

  el("role-btn-employee").classList.toggle("active", !isAdmin);
  el("role-btn-employee").setAttribute("aria-checked", String(!isAdmin));
  el("role-btn-admin").classList.toggle("active", isAdmin);
  el("role-btn-admin").setAttribute("aria-checked", String(isAdmin));

  el("login-emp-group").classList.toggle("hidden", isAdmin);
  el("login-admin-group").classList.toggle("hidden", !isAdmin);
  el("login-accent-bar").className = `card-accent ${isAdmin ? "accent-dark" : "accent-primary"}`;

  el("login-role-desc").textContent = isAdmin
    ? "Sign in to manage all employees, tasks, schedules, and Employee Info."
    : "Enter your Employee Code to open your personal task dashboard.";

  const btn = el("login-submit-btn");
  btn.textContent = isAdmin ? "Sign In as Admin" : "Sign In as Employee";
  btn.className = `btn btn-block ${isAdmin ? "btn-dark" : "btn-primary"}`;

  (isAdmin ? el("login-admin-pw") : el("login-emp-code")).focus();
}

function showLoginScreen() {
  state.role = null;
  state.currentEmployee = null;
  state.activePage = null;
  el("login-admin-pw").value = "";
  el("login-error").classList.add("hidden");

  if (state.employees.length === 0) {
    el("login-note").textContent = "No employees found yet. Sign in as Admin to add your first employee.";
  } else {
    el("login-note").textContent = `Database ready · ${state.employees.length} employee(s) · ${state.tasks.length} task(s).`;
  }

  const showDemo = state.storage.mode === "browser" && state.employees.length === 0 && state.tasks.length === 0;
  el("demo-seed-wrap").classList.toggle("hidden", !showDemo);

  el("app-shell").classList.add("hidden");
  el("login-screen").classList.remove("hidden");
  updateLoginRoleUI(state.loginRole);
}

async function handleLoginSubmit(event) {
  event.preventDefault();
  const errEl = el("login-error");
  errEl.classList.add("hidden");

  if (state.loginRole === "admin") {
    const pw = el("login-admin-pw").value;
    const res = await state.storage.loginAdmin(pw);
    if (!res.ok) {
      errEl.textContent = res.error;
      errEl.classList.remove("hidden");
      el("login-admin-pw").focus();
      return;
    }
    state.role = "admin";
    state.currentEmployee = null;
    enterAppShell();
  } else {
    const code = el("login-emp-code").value.trim().toUpperCase();
    if (!code) {
      errEl.textContent = "Please enter your Employee Code.";
      errEl.classList.remove("hidden");
      el("login-emp-code").focus();
      return;
    }
    const res = await state.storage.loginEmployee(code);
    if (!res.ok) {
      errEl.textContent = res.error;
      errEl.classList.remove("hidden");
      el("login-emp-code").focus();
      return;
    }
    state.role = "employee";
    state.currentEmployee = res.employee;
    enterAppShell();
  }
}

// ---------------------------------------------------------------------------
// Authenticated App Shell & Navigation
// ---------------------------------------------------------------------------
function enterAppShell() {
  const nav = el("sidebar-nav");
  nav.innerHTML = "";
  let items = [];
  let startPage = "";

  if (state.role === "employee") {
    const emp = state.currentEmployee;
    el("sidebar-role-badge").textContent = "EMPLOYEE PORTAL";
    el("sidebar-user-label").textContent = `${employeeFullName(emp)} (${emp.emp_id})`;
    items = [{ key: "employee-dashboard", label: "☑  My Tasks" }];
    startPage = "employee-dashboard";
  } else {
    el("sidebar-role-badge").textContent = "ADMIN";
    el("sidebar-user-label").textContent = "Full administrative access";
    items = [
      { key: "manager-dashboard", label: "▦  Admin Dashboard" },
      { key: "tasks", label: "☑  All Tasks" },
      { key: "employees", label: "👥  Employees" },
      { key: "employee-info", label: "▤  Employee Info" },
    ];
    startPage = "manager-dashboard";
  }

  items.forEach((item) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "nav-btn";
    btn.dataset.page = item.key;
    btn.textContent = item.label;
    btn.addEventListener("click", () => {
      showPage(item.key);
      el("sidebar").classList.remove("open");
    });
    nav.appendChild(btn);
  });

  el("storage-mode-pill").textContent = `Mode: ${state.storage.label}`;
  el("login-screen").classList.add("hidden");
  el("app-shell").classList.remove("hidden");

  reloadData();
  showPage(startPage);
  setStatus(
    state.role === "employee"
      ? `Signed in as ${employeeFullName(state.currentEmployee)} (${state.currentEmployee.emp_id}).`
      : "Signed in as Admin."
  );
}

function showPage(pageKey) {
  if (state.role === "employee" && pageKey !== "employee-dashboard") return;
  state.activePage = pageKey;

  document.querySelectorAll(".page").forEach((section) => {
    section.classList.toggle("hidden", section.id !== `page-${pageKey}`);
  });
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.page === pageKey);
  });
}

// ---------------------------------------------------------------------------
// Badge & Row Styling Helpers
// ---------------------------------------------------------------------------
function statusBadge(status) {
  const cls =
    status === "Complete"
      ? "badge-complete"
      : status === "In progress"
      ? "badge-progress"
      : "badge-todo";
  return `<span class="badge ${cls}">${escapeHtml(status)}</span>`;
}

function priorityBadge(priority) {
  const cls =
    priority === "High" ? "badge-high" : priority === "Low" ? "badge-low" : "badge-medium";
  return `<span class="badge ${cls}">${escapeHtml(priority)}</span>`;
}

function taskRowClass(task, selectedId) {
  const classes = [];
  if (task.id === selectedId) classes.push("selected");
  if (isCompleted(task)) classes.push("row-complete");
  else if (task.due && task.due < todayISO()) classes.push("row-overdue");
  else if (task.status === "In progress") classes.push("row-in-progress");
  return classes.join(" ");
}

function renderEmptyBox(container, icon, title, sub, btnLabel, onClick) {
  container.innerHTML = `
    <div class="empty-icon">${escapeHtml(icon)}</div>
    <div class="empty-title">${escapeHtml(title)}</div>
    <div class="empty-sub">${escapeHtml(sub)}</div>
    <button type="button" class="btn btn-primary">${escapeHtml(btnLabel)}</button>
  `;
  container.querySelector("button").addEventListener("click", onClick);
  container.classList.remove("hidden");
}

function populateEmployeeDropdowns() {
  const optionsHtml = [
    `<option value="__ALL__">All employees</option>`,
    `<option value="">Unassigned only</option>`,
    ...state.employees.map((e) => `<option value="${escapeHtml(e.emp_id)}">${escapeHtml(formatEmployeeOption(e))}</option>`),
  ].join("");

  ["mgr-filter-emp", "tasks-filter-emp"].forEach((id) => {
    const select = el(id);
    const prev = select.value || "__ALL__";
    select.innerHTML = optionsHtml;
    select.value = Array.from(select.options).some((o) => o.value === prev) ? prev : "__ALL__";
  });

  const infoSelect = el("info-select-emp");
  const prevInfo = infoSelect.value;
  infoSelect.innerHTML = [
    `<option value="">-- Choose an employee --</option>`,
    ...state.employees.map((e) => `<option value="${escapeHtml(e.emp_id)}">${escapeHtml(formatEmployeeOption(e))}</option>`),
  ].join("");
  if (prevInfo && state.employees.some((e) => e.emp_id === prevInfo)) {
    infoSelect.value = prevInfo;
  }
}

// ---------------------------------------------------------------------------
// Page A: Employee Dashboard
// ---------------------------------------------------------------------------
function renderEmployeeDashboard() {
  if (state.role !== "employee" || !state.currentEmployee) return;
  const emp = state.currentEmployee;
  el("emp-dash-heading").textContent = `My Tasks — ${employeeFullName(emp)}`;
  el("emp-dash-subtitle").textContent =
    `${emp.emp_id} · ${emp.department || "Unassigned"} · ${emp.job_title || "Unassigned"} · Shift: ${emp.on_days || "Mon-Fri"}`;

  const myTasks = state.tasks.filter((t) => t.assignee === emp.emp_id);
  const completed = myTasks.filter(isCompleted).length;
  el("emp-kpi-total").textContent = myTasks.length;
  el("emp-kpi-pending").textContent = myTasks.length - completed;
  el("emp-kpi-completed").textContent = completed;

  const query = el("emp-dash-search").value.trim().toLowerCase();
  const filtered = myTasks.filter((t) => {
    if (state.empDashFilter === "Pending" && isCompleted(t)) return false;
    if (state.empDashFilter === "Completed" && !isCompleted(t)) return false;
    if (query && !`${t.id} ${t.title} ${t.description} ${t.category}`.toLowerCase().includes(query)) return false;
    return true;
  });

  const tbody = el("emp-dash-tbody");
  tbody.innerHTML = "";
  const emptyEl = el("emp-dash-empty");

  if (filtered.length === 0) {
    if (myTasks.length === 0) {
      renderEmptyBox(emptyEl, "☑", "No tasks assigned to you yet.", "Click '+ Add Task' to create your first personal task!", "+ Add Task", () => openTaskModal());
    } else {
      renderEmptyBox(emptyEl, "🔍", "No tasks match your filter.", "Try switching between All, Pending, and Completed.", "Show All", () => {
        el("emp-dash-search").value = "";
        setEmpDashFilter("All");
      });
    }
  } else {
    emptyEl.classList.add("hidden");
    filtered.forEach((task) => {
      const tr = document.createElement("tr");
      tr.className = taskRowClass(task, state.selectedEmpDashTaskId);
      tr.innerHTML = `
        <td><strong>${escapeHtml(task.id)}</strong></td>
        <td>${escapeHtml(task.title)}</td>
        <td>${priorityBadge(task.priority)}</td>
        <td>${escapeHtml(task.category)}</td>
        <td>${statusBadge(task.status)}</td>
        <td>${escapeHtml(task.due || "—")}</td>
      `;
      tr.addEventListener("click", () => {
        state.selectedEmpDashTaskId = task.id;
        renderEmployeeDashboard();
      });
      tr.addEventListener("dblclick", () => openTaskModal(task));
      tbody.appendChild(tr);
    });
  }

  renderEmployeeTaskDetails(myTasks);
}

function renderEmployeeTaskDetails(myTasks) {
  const container = el("emp-dash-details");
  const task = myTasks.find((t) => t.id === state.selectedEmpDashTaskId);
  if (!task) {
    container.innerHTML = `<p class="muted-text">Select a task from the table to inspect or update it.</p>`;
    return;
  }

  container.innerHTML = `
    <div><div class="detail-item-key">Task ID</div><div class="detail-item-val"><strong>${escapeHtml(task.id)}</strong></div></div>
    <div><div class="detail-item-key">Title</div><div class="detail-item-val">${escapeHtml(task.title)}</div></div>
    <div><div class="detail-item-key">Description</div><div class="detail-item-val">${escapeHtml(task.description || "(none)")}</div></div>
    <div><div class="detail-item-key">Priority</div><div class="detail-item-val">${priorityBadge(task.priority)}</div></div>
    <div><div class="detail-item-key">Category</div><div class="detail-item-val">${escapeHtml(task.category)}</div></div>
    <div><div class="detail-item-key">Status</div><div class="detail-item-val">${statusBadge(task.status)}</div></div>
    <div><div class="detail-item-key">Created</div><div class="detail-item-val">${escapeHtml(task.created)}</div></div>
    <div><div class="detail-item-key">Due Date</div><div class="detail-item-val">${escapeHtml(task.due || "(none)")}</div></div>
    <div class="detail-actions">
      <button type="button" class="btn btn-success btn-sm" id="ed-complete">✓ Mark Complete</button>
      <button type="button" class="btn btn-warning btn-sm" id="ed-pending">↺ Mark Pending (To do)</button>
      <button type="button" class="btn btn-secondary btn-sm" id="ed-edit">Edit Task</button>
      <button type="button" class="btn btn-danger btn-sm" id="ed-delete">Delete Task</button>
    </div>
  `;
  el("ed-complete").addEventListener("click", () => changeTaskStatus(task, "Complete"));
  el("ed-pending").addEventListener("click", () => changeTaskStatus(task, "To do"));
  el("ed-edit").addEventListener("click", () => openTaskModal(task));
  el("ed-delete").addEventListener("click", () => deleteTaskConfirm(task));
}

function setEmpDashFilter(mode) {
  state.empDashFilter = mode;
  document.querySelectorAll("[data-emp-filter]").forEach((b) => {
    b.classList.toggle("active", b.dataset.empFilter === mode);
  });
  renderEmployeeDashboard();
}

// ---------------------------------------------------------------------------
// Page B: Admin Dashboard
// ---------------------------------------------------------------------------
function renderManagerDashboard() {
  const total = state.tasks.length;
  const completed = state.tasks.filter(isCompleted).length;
  const pending = total - completed;
  const pct = total ? Math.round((completed / total) * 100) : 0;

  el("mgr-kpi-employees").textContent = state.employees.length;
  el("mgr-kpi-total").textContent = total;
  el("mgr-kpi-pending").textContent = pending;
  el("mgr-kpi-completed").textContent = completed;
  el("mgr-progress-text").textContent = `${pct}% complete (${completed} of ${total} tasks)`;
  el("mgr-progress-fill").style.width = `${pct}%`;

  const empFilter = el("mgr-filter-emp").value || "__ALL__";
  const statusFilter = el("mgr-filter-status").value || "All";
  const empMap = Object.fromEntries(state.employees.map((e) => [e.emp_id, employeeFullName(e)]));

  const rows = state.tasks.filter((t) => {
    if (empFilter !== "__ALL__" && t.assignee !== empFilter) return false;
    if (statusFilter === "Pending" && isCompleted(t)) return false;
    if (statusFilter === "Completed" && !isCompleted(t)) return false;
    return true;
  });

  const tbody = el("mgr-tasks-tbody");
  tbody.innerHTML = "";
  const emptyTasks = el("mgr-tasks-empty");

  if (rows.length === 0) {
    if (total === 0) {
      renderEmptyBox(emptyTasks, "☑", "No tasks yet!", "Add your first task to start tracking progress.", "+ Add Task", () => openTaskModal());
    } else {
      renderEmptyBox(emptyTasks, "🔍", "No tasks match these filters.", "Try selecting All employees and All statuses.", "Clear Filters", () => {
        el("mgr-filter-emp").value = "__ALL__";
        el("mgr-filter-status").value = "All";
        renderManagerDashboard();
      });
    }
  } else {
    emptyTasks.classList.add("hidden");
    rows.forEach((task) => {
      const tr = document.createElement("tr");
      tr.className = taskRowClass(task, null);
      const assigned = task.assignee ? (empMap[task.assignee] || task.assignee) : "Unassigned";
      const toggleLabel = isCompleted(task) ? "↺ Pending" : "✓ Complete";
      const toggleNext = isCompleted(task) ? "To do" : "Complete";
      const toggleClass = isCompleted(task) ? "btn-warning" : "btn-success";

      tr.innerHTML = `
        <td><strong>${escapeHtml(task.id)}</strong></td>
        <td>${escapeHtml(task.title)}</td>
        <td>${statusBadge(task.status)}</td>
        <td>${priorityBadge(task.priority)}</td>
        <td>${escapeHtml(assigned)}</td>
        <td>
          <div class="inline-actions">
            <button type="button" class="btn ${toggleClass} btn-sm" data-act="toggle">${toggleLabel}</button>
            <button type="button" class="btn btn-secondary btn-sm" data-act="reassign">Reassign</button>
            <button type="button" class="btn btn-danger btn-sm" data-act="delete">Delete</button>
          </div>
        </td>
      `;
      tr.querySelector('[data-act="toggle"]').addEventListener("click", (e) => {
        e.stopPropagation();
        changeTaskStatus(task, toggleNext);
      });
      tr.querySelector('[data-act="reassign"]').addEventListener("click", (e) => {
        e.stopPropagation();
        openReassignModal(task);
      });
      tr.querySelector('[data-act="delete"]').addEventListener("click", (e) => {
        e.stopPropagation();
        deleteTaskConfirm(task);
      });
      tr.addEventListener("dblclick", () => openTaskModal(task));
      tbody.appendChild(tr);
    });
  }

  // Right panel: All Employees
  const empBody = el("mgr-emps-tbody");
  empBody.innerHTML = "";
  const emptyEmps = el("mgr-emps-empty");
  if (state.employees.length === 0) {
    renderEmptyBox(emptyEmps, "👥", "No employees found. Add your first employee!", "Employees are saved automatically.", "+ Add Employee", () => openEmployeeModal());
  } else {
    emptyEmps.classList.add("hidden");
    state.employees.forEach((emp) => {
      const count = state.tasks.filter((t) => t.assignee === emp.emp_id).length;
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td><strong>${escapeHtml(emp.emp_id)}</strong></td>
        <td>${escapeHtml(employeeFullName(emp))}</td>
        <td>${escapeHtml(emp.department)}</td>
        <td>${count}</td>
      `;
      tr.addEventListener("click", () => {
        showPage("employee-info");
        loadEmployeeInfo(emp.emp_id);
      });
      empBody.appendChild(tr);
    });
  }
}

// ---------------------------------------------------------------------------
// Page C: All Tasks (Admin)
// ---------------------------------------------------------------------------
function renderAllTasksPage() {
  const query = el("tasks-search").value.trim().toLowerCase();
  const statusFilter = el("tasks-filter-status").value || "All";
  const priorityFilter = el("tasks-filter-priority").value || "All";
  const empFilter = el("tasks-filter-emp").value || "__ALL__";

  const filtered = state.tasks.filter((t) => {
    if (statusFilter === "Pending" && isCompleted(t)) return false;
    else if (statusFilter === "Completed" && !isCompleted(t)) return false;
    else if (!["All", "Pending", "Completed"].includes(statusFilter) && t.status !== statusFilter) return false;
    if (priorityFilter !== "All" && t.priority !== priorityFilter) return false;
    if (empFilter !== "__ALL__" && t.assignee !== empFilter) return false;
    if (query && !`${t.id} ${t.title} ${t.description} ${t.category} ${t.assignee}`.toLowerCase().includes(query)) return false;
    return true;
  });

  const pRank = { Low: 0, Medium: 1, High: 2 };
  const sRank = { "To do": 0, "In progress": 1, Complete: 2 };
  filtered.sort((a, b) => {
    const col = state.taskSort.col;
    let cmp = 0;
    if (col === "priority") cmp = (pRank[a.priority] ?? -1) - (pRank[b.priority] ?? -1);
    else if (col === "status") cmp = (sRank[a.status] ?? -1) - (sRank[b.status] ?? -1);
    else if (col === "due") cmp = (a.due || "9999-99-99").localeCompare(b.due || "9999-99-99");
    else cmp = String(a[col] || "").localeCompare(String(b[col] || ""));
    return state.taskSort.desc ? -cmp : cmp;
  });

  el("tasks-count-label").textContent =
    filtered.length === state.tasks.length
      ? `${state.tasks.length} task(s)`
      : `Showing ${filtered.length} of ${state.tasks.length} task(s)`;

  const tbody = el("tasks-tbody");
  tbody.innerHTML = "";
  const emptyEl = el("tasks-empty");

  if (filtered.length === 0) {
    if (state.tasks.length === 0) {
      renderEmptyBox(emptyEl, "☑", "No tasks found. Add your first task!", "Click '+ Add Task' to create a new task.", "+ Add Task", () => openTaskModal());
    } else {
      renderEmptyBox(emptyEl, "🔍", "No tasks match your current filters.", "Try changing your search text or clearing filters.", "Clear Filters", clearAllTasksFilters);
    }
  } else {
    emptyEl.classList.add("hidden");
    filtered.forEach((task) => {
      const tr = document.createElement("tr");
      tr.className = taskRowClass(task, state.selectedTaskId);
      tr.innerHTML = `
        <td><strong>${escapeHtml(task.id)}</strong></td>
        <td>${escapeHtml(task.title)}</td>
        <td>${priorityBadge(task.priority)}</td>
        <td>${escapeHtml(task.category)}</td>
        <td>${statusBadge(task.status)}</td>
        <td>${escapeHtml(task.due || "—")}</td>
        <td>${escapeHtml(task.assignee || "—")}</td>
      `;
      tr.addEventListener("click", () => {
        state.selectedTaskId = task.id;
        renderAllTasksPage();
      });
      tr.addEventListener("dblclick", () => openTaskModal(task));
      tbody.appendChild(tr);
    });
  }

  renderAllTasksDetails();
}

function renderAllTasksDetails() {
  const container = el("tasks-details");
  const task = state.tasks.find((t) => t.id === state.selectedTaskId);
  if (!task) {
    container.innerHTML = `<p class="muted-text">Select a task from the table to view details, reassign, or change status.</p>`;
    return;
  }
  let assignedText = "Unassigned";
  if (task.assignee) {
    const emp = state.employees.find((e) => e.emp_id === task.assignee);
    assignedText = emp ? `${task.assignee} (${employeeFullName(emp)})` : `${task.assignee} (not in database)`;
  }

  container.innerHTML = `
    <div><div class="detail-item-key">Task ID</div><div class="detail-item-val"><strong>${escapeHtml(task.id)}</strong></div></div>
    <div><div class="detail-item-key">Title</div><div class="detail-item-val">${escapeHtml(task.title)}</div></div>
    <div><div class="detail-item-key">Description</div><div class="detail-item-val">${escapeHtml(task.description || "(none)")}</div></div>
    <div><div class="detail-item-key">Priority</div><div class="detail-item-val">${priorityBadge(task.priority)}</div></div>
    <div><div class="detail-item-key">Category</div><div class="detail-item-val">${escapeHtml(task.category)}</div></div>
    <div><div class="detail-item-key">Status</div><div class="detail-item-val">${statusBadge(task.status)}</div></div>
    <div><div class="detail-item-key">Created</div><div class="detail-item-val">${escapeHtml(task.created)}</div></div>
    <div><div class="detail-item-key">Due Date</div><div class="detail-item-val">${escapeHtml(task.due || "(none)")}</div></div>
    <div><div class="detail-item-key">Assigned To</div><div class="detail-item-val">${escapeHtml(assignedText)}</div></div>
    <div class="detail-actions">
      <button type="button" class="btn btn-success btn-sm" id="td-complete">✓ Mark Complete</button>
      <button type="button" class="btn btn-warning btn-sm" id="td-pending">↺ Mark Pending (To do)</button>
      <button type="button" class="btn btn-secondary btn-sm" id="td-reassign">Reassign</button>
      <button type="button" class="btn btn-secondary btn-sm" id="td-edit">Edit Task</button>
      <button type="button" class="btn btn-danger btn-sm" id="td-delete">Delete Task</button>
    </div>
  `;
  el("td-complete").addEventListener("click", () => changeTaskStatus(task, "Complete"));
  el("td-pending").addEventListener("click", () => changeTaskStatus(task, "To do"));
  el("td-reassign").addEventListener("click", () => openReassignModal(task));
  el("td-edit").addEventListener("click", () => openTaskModal(task));
  el("td-delete").addEventListener("click", () => deleteTaskConfirm(task));
}

function clearAllTasksFilters() {
  el("tasks-search").value = "";
  el("tasks-filter-status").value = "All";
  el("tasks-filter-priority").value = "All";
  el("tasks-filter-emp").value = "__ALL__";
  renderAllTasksPage();
}

// ---------------------------------------------------------------------------
// Page D: Employees (Admin)
// ---------------------------------------------------------------------------
function renderEmployeesPage() {
  const term = el("emps-search").value.trim().toLowerCase();
  const rows = state.employees.filter((e) => {
    if (!term) return true;
    return `${e.emp_id} ${employeeFullName(e)} ${e.email}`.toLowerCase().includes(term);
  });

  rows.sort((a, b) => {
    const col = state.empSort.col;
    const va = col === "name" ? employeeFullName(a) : (a[col] || "");
    const vb = col === "name" ? employeeFullName(b) : (b[col] || "");
    const cmp = String(va).localeCompare(String(vb));
    return state.empSort.desc ? -cmp : cmp;
  });

  el("emps-count-label").textContent = term
    ? `Showing ${rows.length} of ${state.employees.length} employee(s)`
    : `${state.employees.length} employee(s)`;

  const tbody = el("emps-tbody");
  tbody.innerHTML = "";
  const emptyEl = el("emps-empty");

  if (rows.length === 0) {
    if (state.employees.length === 0) {
      renderEmptyBox(emptyEl, "👥", "No employees found. Add your first employee!", "Employees are saved automatically.", "+ Add Employee", () => openEmployeeModal());
    } else {
      renderEmptyBox(emptyEl, "🔍", "No employees match your search.", "Try searching by another code, name, or email.", "Clear Search", () => {
        el("emps-search").value = "";
        renderEmployeesPage();
      });
    }
  } else {
    emptyEl.classList.add("hidden");
    rows.forEach((emp) => {
      const tr = document.createElement("tr");
      if (emp.emp_id === state.selectedEmployeeId) tr.className = "selected";
      tr.innerHTML = `
        <td><strong>${escapeHtml(emp.emp_id)}</strong></td>
        <td>${escapeHtml(employeeFullName(emp))}</td>
        <td>${escapeHtml(emp.department)}</td>
        <td>${escapeHtml(emp.job_title)}</td>
        <td>${escapeHtml(emp.email)}</td>
        <td>${escapeHtml(emp.on_days || "—")}</td>
        <td>${escapeHtml(emp.off_days || "—")}</td>
      `;
      tr.addEventListener("click", () => {
        state.selectedEmployeeId = emp.emp_id;
        renderEmployeesPage();
      });
      tr.addEventListener("dblclick", () => openEmployeeModal(emp));
      tbody.appendChild(tr);
    });
  }

  renderEmployeeDetails();
}

function renderEmployeeDetails() {
  const container = el("emps-details");
  const emp = state.employees.find((e) => e.emp_id === state.selectedEmployeeId);
  if (!emp) {
    container.innerHTML = `<p class="muted-text">Select an employee from the table to view or edit their record.</p>`;
    return;
  }
  const assignedCount = state.tasks.filter((t) => t.assignee === emp.emp_id).length;

  container.innerHTML = `
    <div><div class="detail-item-key">Employee Code</div><div class="detail-item-val"><strong>${escapeHtml(emp.emp_id)}</strong></div></div>
    <div><div class="detail-item-key">Full Name</div><div class="detail-item-val">${escapeHtml(employeeFullName(emp))}</div></div>
    <div><div class="detail-item-key">Department</div><div class="detail-item-val">${escapeHtml(emp.department)}</div></div>
    <div><div class="detail-item-key">Job Title</div><div class="detail-item-val">${escapeHtml(emp.job_title)}</div></div>
    <div><div class="detail-item-key">Email</div><div class="detail-item-val">${escapeHtml(emp.email)}</div></div>
    <div><div class="detail-item-key">Phone</div><div class="detail-item-val">${escapeHtml(emp.phone || "—")}</div></div>
    <div><div class="detail-item-key">Hire Date</div><div class="detail-item-val">${escapeHtml(emp.hire_date || "—")}</div></div>
    <div><div class="detail-item-key">Work Schedule</div><div class="detail-item-val">On: ${escapeHtml(emp.on_days || "—")} | Off: ${escapeHtml(emp.off_days || "—")}</div></div>
    <div><div class="detail-item-key">Address</div><div class="detail-item-val">${escapeHtml(emp.address || "—")}</div></div>
    <div><div class="detail-item-key">Assigned Tasks</div><div class="detail-item-val">${assignedCount} task(s)</div></div>
    <div class="detail-actions">
      <button type="button" class="btn btn-primary btn-sm" id="edemp-tasks">View Assigned Tasks →</button>
      <button type="button" class="btn btn-secondary btn-sm" id="edemp-info">Manage Work Info →</button>
      <button type="button" class="btn btn-secondary btn-sm" id="edemp-edit">Edit Employee</button>
      <button type="button" class="btn btn-danger btn-sm" id="edemp-delete">Delete Employee</button>
    </div>
  `;
  el("edemp-tasks").addEventListener("click", () => {
    clearAllTasksFilters();
    el("tasks-filter-emp").value = emp.emp_id;
    renderAllTasksPage();
    showPage("tasks");
  });
  el("edemp-info").addEventListener("click", () => {
    showPage("employee-info");
    loadEmployeeInfo(emp.emp_id);
  });
  el("edemp-edit").addEventListener("click", () => openEmployeeModal(emp));
  el("edemp-delete").addEventListener("click", () => deleteEmployeeConfirm(emp));
}

// ---------------------------------------------------------------------------
// Page E: Employee Info (Admin Work Details Form)
// ---------------------------------------------------------------------------
function setInfoBanner(text, tone = "neutral") {
  const banner = el("info-banner");
  banner.textContent = text;
  banner.className = `info-banner banner-${tone}`;
}

function renderEmployeeInfoPage() {
  if (state.loadedInfoCode && !state.employees.some((e) => e.emp_id === state.loadedInfoCode)) {
    clearEmployeeInfoForm();
  }

  const term = el("info-search").value.trim().toLowerCase();
  const rows = state.employees.filter((e) => {
    if (!term) return true;
    return `${e.emp_id} ${employeeFullName(e)} ${e.email}`.toLowerCase().includes(term);
  });

  const tbody = el("info-tbody");
  tbody.innerHTML = "";
  const emptyEl = el("info-empty");

  if (rows.length === 0) {
    if (state.employees.length === 0) {
      renderEmptyBox(emptyEl, "👥", "No employees found. Add your first employee!", "Once added, you can manage their work details here.", "+ Add Employee", () => openEmployeeModal());
    } else {
      renderEmptyBox(emptyEl, "🔍", "No employees match your search.", "Try searching by another code, name, or email.", "Clear Search", () => {
        el("info-search").value = "";
        renderEmployeeInfoPage();
      });
    }
  } else {
    emptyEl.classList.add("hidden");
    rows.forEach((emp) => {
      const tr = document.createElement("tr");
      if (emp.emp_id === state.loadedInfoCode) tr.className = "selected";
      tr.innerHTML = `
        <td><strong>${escapeHtml(emp.emp_id)}</strong></td>
        <td>${escapeHtml(employeeFullName(emp))}</td>
        <td>${escapeHtml(emp.department)}</td>
        <td>${escapeHtml(emp.job_title)}</td>
      `;
      tr.addEventListener("click", () => loadEmployeeInfo(emp.emp_id));
      tbody.appendChild(tr);
    });
  }
}

function loadEmployeeInfo(codeOverride = null) {
  const code = (codeOverride ?? el("info-code").value).trim().toUpperCase();
  if (!code) {
    setInfoBanner("Please enter an Employee Code or select one from the list.", "error");
    el("info-code").focus();
    return;
  }

  const emp = state.employees.find((e) => e.emp_id === code);
  if (!emp) {
    state.loadedInfoCode = null;
    el("info-code").value = code;
    setInfoBanner(`No employee found with code "${code}".`, "error");
    return;
  }

  state.loadedInfoCode = emp.emp_id;
  el("info-select-emp").value = emp.emp_id;
  el("info-code").value = emp.emp_id;
  el("info-dept").value = emp.department || "Unassigned";
  el("info-role").value = emp.job_title || "Unassigned";
  el("info-on-days").value = emp.on_days || "Mon-Fri";
  el("info-off-days").value = emp.off_days || "Sat-Sun";
  setInfoBanner(`Loaded: ${emp.emp_id} — ${employeeFullName(emp)} (${emp.email})`, "loaded");
  renderEmployeeInfoPage();
}

function clearEmployeeInfoForm() {
  state.loadedInfoCode = null;
  el("info-select-emp").value = "";
  el("info-code").value = "";
  el("info-dept").value = "";
  el("info-role").value = "";
  el("info-on-days").value = "";
  el("info-off-days").value = "";
  setInfoBanner("No employee loaded yet. Enter a code or select one from the list.", "neutral");
  renderEmployeeInfoPage();
}

async function handleSaveEmployeeInfo(event) {
  event.preventDefault();
  const code = el("info-code").value.trim().toUpperCase();
  if (!code) {
    setInfoBanner("Please enter an Employee Code or select an employee first.", "error");
    el("info-code").focus();
    return;
  }

  const emp = state.employees.find((e) => e.emp_id === code);
  if (!emp) {
    setInfoBanner(`No employee found with code "${code}". Nothing was saved.`, "error");
    return;
  }

  const department = el("info-dept").value.trim() || "Unassigned";
  const job_title = el("info-role").value.trim() || "Unassigned";
  const on_days = el("info-on-days").value.trim() || "Mon-Fri";
  const off_days = el("info-off-days").value.trim() || "Sat-Sun";

  const res = await state.storage.updateEmployee(code, { department, job_title, on_days, off_days });
  if (!res.ok) {
    setInfoBanner(res.error || "Could not update employee work details.", "error");
    return;
  }

  state.loadedInfoCode = code;
  el("info-dept").value = department;
  el("info-role").value = job_title;
  el("info-on-days").value = on_days;
  el("info-off-days").value = off_days;
  await reloadData();
  setInfoBanner(`Saved work details for ${employeeFullName(emp)} (${code}).`, "success");
  setStatus(`Updated Employee Info for ${employeeFullName(emp)} (${code}).`);
}

// ---------------------------------------------------------------------------
// Modals: Add/Edit Task, Reassign Task, Add/Edit Employee, Export/Import
// ---------------------------------------------------------------------------
function openModal(title, html) {
  el("modal-title").textContent = title;
  el("modal-body").innerHTML = html;
  el("modal-backdrop").classList.remove("hidden");
}

function closeModal() {
  el("modal-backdrop").classList.add("hidden");
  el("modal-body").innerHTML = "";
}

function openTaskModal(task = null) {
  const isEdit = task !== null;
  const lockedAssignee = state.role === "employee" ? state.currentEmployee.emp_id : null;
  const currentAssignee = lockedAssignee ?? (isEdit ? task.assignee : "");

  const empOptions = [
    `<option value="">Unassigned</option>`,
    ...state.employees.map((e) => `<option value="${escapeHtml(e.emp_id)}">${escapeHtml(formatEmployeeOption(e))}</option>`),
  ];
  if (currentAssignee && !state.employees.some((e) => e.emp_id === currentAssignee)) {
    empOptions.push(`<option value="${escapeHtml(currentAssignee)}">${escapeHtml(currentAssignee)} (not in database)</option>`);
  }

  openModal(isEdit ? `Edit Task — ${task.id}` : "Add New Task", `
    <form id="modal-task-form" novalidate>
      <div class="form-group">
        <label for="mt-title">Title *</label>
        <input id="mt-title" type="text" value="${escapeHtml(isEdit ? task.title : "")}" required />
      </div>
      <div class="form-group">
        <label for="mt-desc">Description</label>
        <textarea id="mt-desc" rows="3">${escapeHtml(isEdit ? task.description : "")}</textarea>
      </div>
      <div class="form-group">
        <label for="mt-priority">Priority</label>
        <select id="mt-priority">${PRIORITIES.map((p) => `<option value="${p}" ${(isEdit ? task.priority : DEFAULT_PRIORITY) === p ? "selected" : ""}>${p}</option>`).join("")}</select>
      </div>
      <div class="form-group">
        <label for="mt-category">Category</label>
        <input id="mt-category" type="text" value="${escapeHtml(isEdit ? task.category : DEFAULT_CATEGORY)}" />
      </div>
      <div class="form-group">
        <label for="mt-status">Status</label>
        <select id="mt-status">${STATUSES.map((s) => `<option value="${s}" ${(isEdit ? task.status : "To do") === s ? "selected" : ""}>${s}</option>`).join("")}</select>
      </div>
      <div class="form-group">
        <label for="mt-created">Created Date (YYYY-MM-DD)</label>
        <input id="mt-created" type="text" value="${escapeHtml(isEdit ? task.created : todayISO())}" />
      </div>
      <div class="form-group">
        <label for="mt-due">Due Date (YYYY-MM-DD, optional)</label>
        <input id="mt-due" type="text" value="${escapeHtml(isEdit ? task.due : "")}" placeholder="YYYY-MM-DD" />
      </div>
      ${
        lockedAssignee !== null
          ? `<div class="form-group"><label>Assigned To</label><div class="detail-item-val">${escapeHtml(formatEmployeeOption(state.currentEmployee))}</div><span class="field-hint">Assigned automatically to your account.</span></div>`
          : `<div class="form-group"><label for="mt-assignee">Assigned To</label><select id="mt-assignee">${empOptions.join("")}</select></div>`
      }
      <p id="mt-error" class="login-error hidden"></p>
      <div class="form-actions">
        <button type="button" class="btn btn-secondary" id="mt-cancel">Cancel</button>
        <button type="submit" class="btn btn-primary">${isEdit ? "Save Changes" : "Add Task"}</button>
      </div>
    </form>
  `);

  if (lockedAssignee === null) el("mt-assignee").value = currentAssignee;
  el("mt-cancel").addEventListener("click", closeModal);
  el("mt-title").focus();

  el("modal-task-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = el("mt-error");
    errEl.classList.add("hidden");

    const title = el("mt-title").value.trim();
    const created = el("mt-created").value.trim() || todayISO();
    const due = el("mt-due").value.trim();

    if (!title) {
      errEl.textContent = "Please enter a title for the task.";
      errEl.classList.remove("hidden");
      return;
    }
    if (!isValidIsoDate(created) || !isValidIsoDate(due)) {
      errEl.textContent = "Dates must be valid YYYY-MM-DD values (for example 2026-12-31).";
      errEl.classList.remove("hidden");
      return;
    }

    const payload = {
      title,
      description: el("mt-desc").value.trim(),
      priority: el("mt-priority").value || DEFAULT_PRIORITY,
      category: el("mt-category").value.trim() || DEFAULT_CATEGORY,
      status: el("mt-status").value || "To do",
      created,
      due,
      assignee: lockedAssignee !== null ? lockedAssignee : el("mt-assignee").value,
    };

    const res = isEdit
      ? await state.storage.updateTask(task.id, payload)
      : await state.storage.createTask(payload);
    if (!res.ok) {
      errEl.textContent = res.error || "Could not save task.";
      errEl.classList.remove("hidden");
      return;
    }

    closeModal();
    if (!isEdit) {
      if (state.role === "employee") state.selectedEmpDashTaskId = res.task.id;
      else state.selectedTaskId = res.task.id;
    }
    await reloadData();
    setStatus(isEdit ? `Updated task ${task.id}.` : `Added task ${res.task.id}: "${res.task.title}".`);
  });
}

function openReassignModal(task) {
  const options = [
    `<option value="">Unassigned</option>`,
    ...state.employees.map((e) => `<option value="${escapeHtml(e.emp_id)}">${escapeHtml(formatEmployeeOption(e))}</option>`),
  ];
  openModal(`Reassign Task — ${task.id}`, `
    <form id="modal-reassign-form">
      <p class="muted-text" style="margin-bottom: 14px;"><strong>${escapeHtml(task.id)}:</strong> ${escapeHtml(task.title)}</p>
      <div class="form-group">
        <label for="mr-assignee">Assign To</label>
        <select id="mr-assignee">${options.join("")}</select>
      </div>
      <div class="form-actions">
        <button type="button" class="btn btn-secondary" id="mr-cancel">Cancel</button>
        <button type="submit" class="btn btn-primary">Save Assignment</button>
      </div>
    </form>
  `);
  el("mr-assignee").value = task.assignee || "";
  el("mr-cancel").addEventListener("click", closeModal);
  el("modal-reassign-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const assignee = el("mr-assignee").value;
    const res = await state.storage.updateTask(task.id, { assignee });
    if (res.ok) {
      closeModal();
      await reloadData();
      setStatus(`Task ${task.id} reassigned to ${assignee || "Unassigned"}.`);
    }
  });
}

function openEmployeeModal(emp = null) {
  const isEdit = emp !== null;
  // Add New Employee shows ONLY the 7 personal fields; Department, Job title,
  // On days, and Off days are applied automatically as defaults.
  openModal(isEdit ? `Edit Employee — ${emp.emp_id}` : "Add New Employee", `
    <form id="modal-emp-form" novalidate>
      <p class="field-hint" style="margin-bottom: 14px;">
        ${isEdit ? "The employee code is permanent and never changes." : "An employee code (e.g. JD4821) will be generated automatically."}
      </p>
      <div class="form-group"><label for="me-first">First Name *</label><input id="me-first" type="text" value="${escapeHtml(isEdit ? emp.first_name : "")}" required /></div>
      <div class="form-group"><label for="me-middle">Third / Middle Name</label><input id="me-middle" type="text" value="${escapeHtml(isEdit ? emp.middle_name || "" : "")}" /></div>
      <div class="form-group"><label for="me-last">Last Name *</label><input id="me-last" type="text" value="${escapeHtml(isEdit ? emp.last_name : "")}" required /></div>
      <div class="form-group"><label for="me-email">Email *</label><input id="me-email" type="email" value="${escapeHtml(isEdit ? emp.email : "")}" required /></div>
      <div class="form-group"><label for="me-phone">Phone</label><input id="me-phone" type="text" value="${escapeHtml(isEdit ? emp.phone || "" : "")}" /></div>
      ${isEdit ? `
        <div class="form-group"><label for="me-dept">Department</label><input id="me-dept" type="text" value="${escapeHtml(emp.department || "Unassigned")}" /></div>
        <div class="form-group"><label for="me-title">Job Title</label><input id="me-title" type="text" value="${escapeHtml(emp.job_title || "Unassigned")}" /></div>
      ` : ""}
      <div class="form-group"><label for="me-hire">Hire Date (YYYY-MM-DD, optional)</label><input id="me-hire" type="text" value="${escapeHtml(isEdit ? emp.hire_date || "" : "")}" placeholder="YYYY-MM-DD" /></div>
      <div class="form-group"><label for="me-address">Address</label><input id="me-address" type="text" value="${escapeHtml(isEdit ? emp.address || "" : "")}" /></div>
      ${isEdit ? `
        <div class="form-group"><label for="me-on">On Days</label><input id="me-on" type="text" value="${escapeHtml(emp.on_days || "Mon-Fri")}" /></div>
        <div class="form-group"><label for="me-off">Off Days</label><input id="me-off" type="text" value="${escapeHtml(emp.off_days || "Sat-Sun")}" /></div>
      ` : ""}
      <p id="me-error" class="login-error hidden"></p>
      <div class="form-actions">
        <button type="button" class="btn btn-secondary" id="me-cancel">Cancel</button>
        <button type="submit" class="btn btn-primary">${isEdit ? "Save Changes" : "Add Employee"}</button>
      </div>
    </form>
  `);

  el("me-cancel").addEventListener("click", closeModal);
  el("me-first").focus();

  el("modal-emp-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = el("me-error");
    errEl.classList.add("hidden");

    const first_name = el("me-first").value.trim();
    const middle_name = el("me-middle").value.trim();
    const last_name = el("me-last").value.trim();
    const email = el("me-email").value.trim().toLowerCase();
    const hire_date = el("me-hire").value.trim();

    if (!first_name || !last_name || !email) {
      errEl.textContent = "First name, Last name, and Email are required.";
      errEl.classList.remove("hidden");
      return;
    }
    if (!isValidEmail(email)) {
      errEl.textContent = "That does not look like a valid email address.";
      errEl.classList.remove("hidden");
      return;
    }
    if (!isValidIsoDate(hire_date)) {
      errEl.textContent = "Hire date must be a valid YYYY-MM-DD date.";
      errEl.classList.remove("hidden");
      return;
    }

    const payload = {
      first_name,
      middle_name,
      last_name,
      email,
      phone: el("me-phone").value.trim() || null,
      department: isEdit ? (el("me-dept").value.trim() || "Unassigned") : "Unassigned",
      job_title: isEdit ? (el("me-title").value.trim() || "Unassigned") : "Unassigned",
      hire_date: hire_date || null,
      address: el("me-address").value.trim() || null,
      on_days: isEdit ? (el("me-on").value.trim() || "Mon-Fri") : "Mon-Fri",
      off_days: isEdit ? (el("me-off").value.trim() || "Sat-Sun") : "Sat-Sun",
    };

    const res = isEdit
      ? await state.storage.updateEmployee(emp.emp_id, payload)
      : await state.storage.createEmployee(payload);
    if (!res.ok) {
      errEl.textContent = res.error || "Could not save employee.";
      errEl.classList.remove("hidden");
      return;
    }

    closeModal();
    if (!isEdit) state.selectedEmployeeId = res.employee.emp_id;
    await reloadData();
    setStatus(
      isEdit
        ? `Updated employee ${emp.emp_id}.`
        : `Added employee ${first_name} ${last_name} (Code: ${res.employee.emp_id}).`
    );
  });
}

function openBackupModal() {
  const isBrowser = state.storage.mode === "browser";
  openModal("Export / Import Data", `
    <p class="muted-text" style="margin-bottom: 14px;">
      ${isBrowser
        ? "In Browser Storage mode (GitHub Pages), your data lives in this browser's localStorage. Download a JSON backup anytime or import a saved backup."
        : "Connected to Local SQLite + JSON mode. You can download a JSON snapshot of your current employees and tasks."}
    </p>
    <div class="form-actions" style="justify-content: flex-start; margin-bottom: 16px;">
      <button type="button" class="btn btn-primary" id="bk-download">⬇ Download JSON Backup</button>
    </div>
    ${isBrowser ? `
      <hr class="divider" />
      <div class="form-group">
        <label for="bk-file">Restore from JSON file (backup or tasks.json)</label>
        <input id="bk-file" type="file" accept=".json,application/json" />
      </div>
      <p id="bk-msg" class="field-hint"></p>
    ` : ""}
  `);

  el("bk-download").addEventListener("click", () => {
    const snapshot = isBrowser
      ? state.storage.exportSnapshot()
      : { employees: state.employees, tasks: state.tasks };
    const blob = new Blob([JSON.stringify(snapshot, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `tasktracker-backup-${todayISO()}.json`;
    a.click();
    URL.revokeObjectURL(url);
    setStatus("Downloaded JSON backup.");
  });

  if (isBrowser) {
    el("bk-file").addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      try {
        const parsed = JSON.parse(await file.text());
        state.storage.importSnapshot(parsed);
        await reloadData();
        closeModal();
        setStatus(`Imported data from ${file.name}.`);
      } catch {
        el("bk-msg").textContent = "Could not parse that JSON file.";
      }
    });
  }
}

// ---------------------------------------------------------------------------
// Task & Employee Actions
// ---------------------------------------------------------------------------
async function changeTaskStatus(task, newStatus) {
  if (task.status === newStatus) {
    setStatus(`Task ${task.id} is already "${newStatus}".`);
    return;
  }
  const old = task.status;
  const res = await state.storage.updateTask(task.id, { status: newStatus });
  if (res.ok) {
    await reloadData();
    setStatus(`Task ${task.id} changed from "${old}" to "${newStatus}".`);
  }
}

async function deleteTaskConfirm(task) {
  if (!window.confirm(`Delete task ${task.id} ("${task.title}")?\n\nIts ID (${task.id}) will be retired permanently and never reused.`)) {
    return;
  }
  const res = await state.storage.deleteTask(task.id);
  if (res.ok) {
    if (state.selectedEmpDashTaskId === task.id) state.selectedEmpDashTaskId = null;
    if (state.selectedTaskId === task.id) state.selectedTaskId = null;
    await reloadData();
    setStatus(`Deleted task ${task.id}. Its ID is permanently retired.`);
  }
}

async function deleteEmployeeConfirm(emp) {
  const assignedCount = state.tasks.filter((t) => t.assignee === emp.emp_id).length;
  const note = assignedCount ? `\n\n${assignedCount} task(s) assigned to them will become unassigned.` : "";
  if (!window.confirm(`Delete ${employeeFullName(emp)} (${emp.emp_id})?\n\nTheir code (${emp.emp_id}) will be retired permanently.${note}`)) {
    return;
  }
  const res = await state.storage.deleteEmployee(emp.emp_id);
  if (res.ok) {
    if (state.selectedEmployeeId === emp.emp_id) state.selectedEmployeeId = null;
    await reloadData();
    setStatus(`Deleted employee ${emp.emp_id}.${res.unassigned ? ` ${res.unassigned} task(s) unassigned.` : ""}`);
  }
}

// ---------------------------------------------------------------------------
// Wire Up Events & Boot
// ---------------------------------------------------------------------------
function bindEvents() {
  // Login screen
  el("role-btn-employee").addEventListener("click", () => updateLoginRoleUI("employee"));
  el("role-btn-admin").addEventListener("click", () => updateLoginRoleUI("admin"));
  el("login-form").addEventListener("submit", handleLoginSubmit);
  el("btn-seed-demo").addEventListener("click", async () => {
    if (state.storage instanceof BrowserStorage && state.storage.seedDemoData()) {
      await reloadData();
      showLoginScreen();
      el("login-emp-code").value = "JD4821";
      el("login-note").textContent = "Loaded demo data! Try Employee Code JD4821 (or SM7314), or sign in as Admin (admin123).";
    }
  });

  // Shell & Logout
  el("btn-logout").addEventListener("click", showLoginScreen);
  el("mobile-logout-btn").addEventListener("click", showLoginScreen);
  el("mobile-menu-btn").addEventListener("click", () => el("sidebar").classList.toggle("open"));

  // Employee Dashboard
  el("emp-btn-add-task").addEventListener("click", () => openTaskModal());
  el("emp-dash-search").addEventListener("input", renderEmployeeDashboard);
  document.querySelectorAll("[data-emp-filter]").forEach((b) => {
    b.addEventListener("click", () => setEmpDashFilter(b.dataset.empFilter));
  });

  // Admin Dashboard
  el("mgr-btn-add-task").addEventListener("click", () => openTaskModal());
  el("mgr-btn-add-emp").addEventListener("click", () => openEmployeeModal());
  el("mgr-btn-emp-info").addEventListener("click", () => showPage("employee-info"));
  el("mgr-btn-open-info-tab").addEventListener("click", () => showPage("employee-info"));
  el("mgr-btn-backup").addEventListener("click", openBackupModal);
  el("mgr-filter-emp").addEventListener("change", renderManagerDashboard);
  el("mgr-filter-status").addEventListener("change", renderManagerDashboard);

  // All Tasks page
  el("tasks-btn-add").addEventListener("click", () => openTaskModal());
  el("tasks-search").addEventListener("input", renderAllTasksPage);
  el("tasks-filter-status").addEventListener("change", renderAllTasksPage);
  el("tasks-filter-priority").addEventListener("change", renderAllTasksPage);
  el("tasks-filter-emp").addEventListener("change", renderAllTasksPage);
  el("tasks-btn-clear").addEventListener("click", clearAllTasksFilters);
  document.querySelectorAll("[data-task-sort]").forEach((th) => {
    th.addEventListener("click", () => {
      const col = th.dataset.taskSort;
      state.taskSort.desc = state.taskSort.col === col ? !state.taskSort.desc : false;
      state.taskSort.col = col;
      renderAllTasksPage();
    });
  });

  // Employees page
  el("emps-btn-add").addEventListener("click", () => openEmployeeModal());
  el("emps-search").addEventListener("input", renderEmployeesPage);
  el("emps-btn-clear").addEventListener("click", () => {
    el("emps-search").value = "";
    renderEmployeesPage();
  });
  document.querySelectorAll("[data-emp-sort]").forEach((th) => {
    th.addEventListener("click", () => {
      const col = th.dataset.empSort;
      state.empSort.desc = state.empSort.col === col ? !state.empSort.desc : false;
      state.empSort.col = col;
      renderEmployeesPage();
    });
  });

  // Employee Info page
  el("info-btn-add-emp").addEventListener("click", () => openEmployeeModal());
  el("info-select-emp").addEventListener("change", (e) => {
    if (e.target.value) loadEmployeeInfo(e.target.value);
  });
  el("info-btn-load").addEventListener("click", () => loadEmployeeInfo());
  el("info-code").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      loadEmployeeInfo();
    }
  });
  el("info-form").addEventListener("submit", handleSaveEmployeeInfo);
  el("info-btn-clear").addEventListener("click", clearEmployeeInfoForm);
  el("info-search").addEventListener("input", renderEmployeeInfoPage);
  el("info-btn-clear-search").addEventListener("click", () => {
    el("info-search").value = "";
    renderEmployeeInfoPage();
  });

  // Modal close
  el("modal-close-btn").addEventListener("click", closeModal);
  el("modal-backdrop").addEventListener("click", (e) => {
    if (e.target === el("modal-backdrop")) closeModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !el("modal-backdrop").classList.contains("hidden")) {
      closeModal();
    }
  });
}

async function init() {
  state.storage = await detectStorage();
  bindEvents();
  await reloadData();
  showLoginScreen();
}

document.addEventListener("DOMContentLoaded", init);
