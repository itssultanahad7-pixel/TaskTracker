(() => {
  const STORAGE_KEY = "tasktracker_karva_db_v1";
  const ACTIVITY_STORAGE_KEY = "tasktracker_karva_activity_v1";
  const MAX_ACTIVITY_STORED = 10;
  const MAX_ACTIVITY_SHOWN = 8;
  const ADMIN_PASSWORD = "admin123";

  let state = {
    mode: "local", // "api" or "local"
    employees: [],
    tasks: [],
    activity: [],
    currentUser: null // { role: 'admin' } or { role: 'employee', code: '...' }
  };

  let activeView = "dashboard";
  let pendingConfirmAction = null;

  // Helpers
  const $ = (id) => document.getElementById(id);
  const todayStr = () => new Date().toISOString().slice(0, 10);
  const nowIso = () => new Date().toISOString();

  function offsetDateStr(daysOffset) {
    const d = new Date();
    d.setDate(d.getDate() + daysOffset);
    return d.toISOString().slice(0, 10);
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function normalizePriority(val) {
    const v = String(val || "").trim().toLowerCase();
    if (v === "high") return "High";
    if (v === "low") return "Low";
    return "Medium";
  }

  function getDisplayStatus(task) {
    if (!task) return "Pending";
    if (task.status === "Completed") return "Completed";
    if (task.dueDate && task.dueDate < todayStr()) return "Overdue";
    return "Pending";
  }

  function formatRelativeTime(atIso, fallback = "") {
    if (!atIso) return fallback || "just now";
    const diffMs = Date.now() - new Date(atIso).getTime();
    if (!Number.isFinite(diffMs) || diffMs < 0) return fallback || "just now";
    const secs = Math.floor(diffMs / 1000);
    if (secs < 45) return "just now";
    const mins = Math.floor(secs / 60);
    if (mins < 60) return `${mins} min ago`;
    const hours = Math.floor(mins / 60);
    if (hours < 24) return `${hours} hr ago`;
    const days = Math.floor(hours / 24);
    return `${days}d ago`;
  }

  function showToast(message, type = "success") {
    const container = $("toastContainer");
    if (!container) return;
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    requestAnimationFrame(() => toast.classList.add("show"));
    setTimeout(() => {
      toast.classList.remove("show");
      setTimeout(() => toast.remove(), 240);
    }, 2500);
  }

  function generateCode(firstName = "EMP") {
    const prefix = (firstName || "EMP").slice(0, 2).toUpperCase();
    const num = Math.floor(1000 + Math.random() * 9000);
    return `${prefix}${num}`;
  }

  function loadStoredActivity() {
    try {
      const raw = localStorage.getItem(ACTIVITY_STORAGE_KEY);
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed.slice(0, MAX_ACTIVITY_STORED) : [];
    } catch {
      return [];
    }
  }

  function saveStoredActivity() {
    try {
      localStorage.setItem(ACTIVITY_STORAGE_KEY, JSON.stringify((state.activity || []).slice(0, MAX_ACTIVITY_STORED)));
    } catch {}
  }

  function loadLocal() {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return { employees: [], tasks: [], activity: loadStoredActivity() };
    try {
      const parsed = JSON.parse(raw);
      const act = Array.isArray(parsed.activity) && parsed.activity.length
        ? parsed.activity
        : loadStoredActivity();
      return {
        employees: Array.isArray(parsed.employees) ? parsed.employees : [],
        tasks: Array.isArray(parsed.tasks) ? parsed.tasks : [],
        activity: act.slice(0, MAX_ACTIVITY_STORED)
      };
    } catch {
      return { employees: [], tasks: [], activity: loadStoredActivity() };
    }
  }

  function saveLocal() {
    const act = (state.activity || []).slice(0, MAX_ACTIVITY_STORED);
    state.activity = act;
    localStorage.setItem(STORAGE_KEY, JSON.stringify({
      employees: state.employees,
      tasks: state.tasks,
      activity: act
    }));
    saveStoredActivity();
  }

  function addActivity(text, sub = "", at = nowIso()) {
    state.activity = state.activity || [];
    state.activity.unshift({ text, sub, at });
    state.activity = state.activity.slice(0, MAX_ACTIVITY_STORED);
    saveStoredActivity();
  }

  function normalizeTasks(list) {
    return (Array.isArray(list) ? list : []).map(t => ({
      ...t,
      priority: normalizePriority(t.priority),
      status: t.status === "Completed" ? "Completed" : "Pending"
    }));
  }

  async function detectModeAndBootstrap() {
    try {
      const res = await fetch("/api/health");
      if (res.ok) {
        state.mode = "api";
        const boot = await fetch("/api/bootstrap").then(r => r.json());
        state.employees = boot.employees || [];
        state.tasks = normalizeTasks(boot.tasks);
        state.activity = (Array.isArray(boot.activity) && boot.activity.length)
          ? boot.activity.slice(0, MAX_ACTIVITY_STORED)
          : loadStoredActivity();
        saveStoredActivity();
        return;
      }
    } catch {}
    state.mode = "local";
    const data = loadLocal();
    state.employees = data.employees || [];
    state.tasks = normalizeTasks(data.tasks);
    state.activity = data.activity || [];
  }

  async function persist() {
    saveStoredActivity();
    if (state.mode === "local") {
      saveLocal();
    }
  }

  // Demo Seed
  function seedDemoData() {
    state.employees = [
      { code: "JD4821", firstName: "Sarah", middleName: "", lastName: "Miller", email: "sarah@example.com", phone: "555-0101", hireDate: "2025-01-10", address: "NY", department: "Engineering", role: "Frontend Dev", onDays: "Mon-Fri", offDays: "Sat-Sun" },
      { code: "DK7302", firstName: "David", middleName: "", lastName: "Kim", email: "david@example.com", phone: "555-0102", hireDate: "2025-02-15", address: "CA", department: "Operations", role: "Coordinator", onDays: "Mon-Fri", offDays: "Sat-Sun" }
    ];
    state.tasks = [
      { id: "t1", employeeCode: "JD4821", title: "Completed Website Redesign", description: "Finish landing page UI", dueDate: todayStr(), status: "Completed", priority: "Medium" },
      { id: "t2", employeeCode: "DK7302", title: "Onboarding checklist", description: "Prepare docs", dueDate: offsetDateStr(-2), status: "Pending", priority: "High" },
      { id: "t3", employeeCode: "JD4821", title: "API integration review", description: "Check endpoints", dueDate: offsetDateStr(2), status: "Pending", priority: "Low" }
    ];
    state.activity = [];
    addActivity("David Kim updated onboarding checklist", "", new Date(Date.now() - 34 * 60000).toISOString());
    addActivity("Sarah Miller completed Website Redesign", "", new Date(Date.now() - 12 * 60000).toISOString());
    persist();
    renderLoginFooter();
    showToast("Sample data loaded");
  }

  // Built-in 100-Employee / 200-Task Stress Test Generator (manual trigger only)
  function buildStressDataset() {
    let seed = 20261231;
    const rand = () => {
      seed |= 0;
      seed = (seed + 0x6d2b79f5) | 0;
      let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    const pick = (arr) => arr[Math.floor(rand() * arr.length)];
    const randInt = (min, max) => min + Math.floor(rand() * (max - min + 1));
    const shuffle = (arr) => {
      const out = arr.slice();
      for (let i = out.length - 1; i > 0; i--) {
        const j = Math.floor(rand() * (i + 1));
        [out[i], out[j]] = [out[j], out[i]];
      }
      return out;
    };
    const pad = (n, w) => String(n).padStart(w, "0");

    const firstNames = [
      "Liam", "Olivia", "Noah", "Emma", "Oliver", "Ava", "Elijah", "Charlotte",
      "James", "Sophia", "William", "Amelia", "Benjamin", "Isabella", "Lucas", "Mia",
      "Henry", "Evelyn", "Theodore", "Harper", "Mateo", "Camila", "Daniel", "Sofia",
      "Aiden", "Aria", "Joseph", "Layla", "Samuel", "Chloe", "David", "Grace",
      "Tariq", "Amina", "Zain", "Nadia", "Rohan", "Priya", "Arjun", "Ananya",
      "Kenji", "Yuki", "Sora", "Mei", "Carlos", "Elena", "Diego", "Lucia",
      "Marcus", "Hannah", "Caleb", "Nora", "Owen", "Zoe", "Nathan", "Leah",
      "Isaac", "Maya", "Ryan", "Ruby", "Adrian", "Stella", "Leo", "Hazel"
    ];
    const middleNames = [
      "Marie", "James", "Lee", "Grace", "Alexander", "Rose", "Ray", "Anne",
      "Paul", "Lynn", "Raza", "Claire", "Alan", "Hope", "Jay", "Nicole",
      "Scott", "Mae", "Dean", "Beth", "Kiran", "Dawn", "Cole", "Jean"
    ];
    const lastNames = [
      "Miller", "Kim", "Patel", "Garcia", "Nguyen", "Johnson", "Williams", "Brown",
      "Jones", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas",
      "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson", "White",
      "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Walker", "Young",
      "Allen", "King", "Wright", "Scott", "Torres", "Hill", "Flores", "Green",
      "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell", "Carter",
      "Roberts", "Ahmed", "Khan", "Hassan", "Ali", "Malik", "Sato", "Tanaka",
      "Park", "Choi", "Silva", "Costa", "Novak", "Kowalski", "Brooks", "Bennett"
    ];
    const streets = [
      "Oak Ave", "Maple St", "Cedar Blvd", "Pine Ln", "Market St", "Elm Rd",
      "Sunset Dr", "Highland Ave", "River Rd", "Parkway Blvd", "Main St", "Lakeview Dr",
      "Birch Way", "Walnut St", "Sycamore Ave", "Meadow Ln"
    ];
    const cities = [
      "Austin, TX", "Seattle, WA", "Denver, CO", "Chicago, IL", "Boston, MA",
      "Atlanta, GA", "San Diego, CA", "Portland, OR", "Raleigh, NC", "Phoenix, AZ",
      "Minneapolis, MN", "Miami, FL", "Nashville, TN", "Columbus, OH", "Dallas, TX"
    ];
    const schedules = [
      { on: "Mon-Fri", off: "Sat-Sun" },
      { on: "Mon-Fri", off: "Sat-Sun" },
      { on: "Tue-Sat", off: "Sun-Mon" },
      { on: "Sun-Thu", off: "Fri-Sat" },
      { on: "Mon-Thu", off: "Fri-Sun" }
    ];
    const departments = [
      {
        name: "Engineering",
        roles: ["Frontend Developer", "Backend Engineer", "QA Automation Engineer", "DevOps Engineer", "Staff Engineer"],
        tasks: [
          ["Refactor authentication middleware", "Simplify token verification and add unit tests."],
          ["Fix mobile table horizontal overflow", "Verify responsive wrapping on 390px viewports."],
          ["Upgrade CI build cache", "Trim dependency install time in pull request checks."],
          ["Audit API error handling", "Standardize HTTP status codes and JSON error messages."],
          ["Optimize SQLite query indexes", "Add covering index checks for large employee rosters."],
          ["Review pull request backlog", "Complete code review for pending feature branches."]
        ]
      },
      {
        name: "Operations",
        roles: ["Operations Coordinator", "Logistics Analyst", "Facilities Lead", "Process Manager", "Supply Specialist"],
        tasks: [
          ["Update quarterly vendor scorecard", "Score delivery SLAs and renewal terms for Q1."],
          ["Audit warehouse safety checklist", "Confirm fire exit signage and equipment logs."],
          ["Reconcile regional shipping invoices", "Match carrier charges against dispatch manifests."],
          ["Prepare office seating plan", "Assign desks for incoming new hires this month."],
          ["Schedule fleet maintenance", "Book preventative service windows for delivery vans."],
          ["Document escalation SOP", "Clarify weekend on-call contacts and SLA thresholds."]
        ]
      },
      {
        name: "Product",
        roles: ["Product Manager", "Associate PM", "Product Analyst", "Technical PM", "Growth Strategist"],
        tasks: [
          ["Draft Q1 roadmap brief", "Outline top three customer-requested workflow upgrades."],
          ["Analyze feature adoption funnel", "Summarize weekly active usage across admin roles."],
          ["Run customer feedback synthesis", "Tag recurring pain points from recent interviews."],
          ["Prioritize backlog bugs", "Triage high-impact issues ahead of next sprint planning."],
          ["Write release notes draft", "Highlight priority badges, edit modal, and toast alerts."],
          ["Align KPI targets with leadership", "Finalize quarterly completion-rate goals."]
        ]
      },
      {
        name: "Design",
        roles: ["UI/UX Designer", "Product Designer", "Visual Designer", "Research Lead", "Design Systems Engineer"],
        tasks: [
          ["Audit color contrast ratios", "Verify espresso ink and brick badges pass WCAG AA."],
          ["Polish mobile sidebar navigation", "Design accessible drawer trigger for narrow screens."],
          ["Create empty-state illustrations", "Draft lightweight SVG art for zero-task dashboards."],
          ["Refine modal spacing tokens", "Align form padding across add, edit, and confirm dialogs."],
          ["Test onboarding prototype", "Run 5 moderated sessions with new team leads."],
          ["Update typography scale docs", "Document Inter Tight heading weights and line heights."]
        ]
      },
      {
        name: "Finance",
        roles: ["Financial Analyst", "Senior Accountant", "Payroll Specialist", "FP&A Lead", "Accounts Payable Clerk"],
        tasks: [
          ["Close monthly expense ledger", "Verify corporate card receipts and department codes."],
          ["Prepare payroll variance report", "Compare overtime costs against budgeted forecast."],
          ["Review contractor tax forms", "Collect updated W-9 and W-8BEN filings before deadline."],
          ["Forecast Q2 SaaS renewals", "Flag annual seat upgrades needing manager approval."],
          ["Audit travel reimbursement claims", "Approve pending field-visit receipts."],
          ["Reconcile bank statement balances", "Resolve outstanding checks from last billing cycle."]
        ]
      },
      {
        name: "Human Resources",
        roles: ["HR Generalist", "Talent Acquisition Lead", "People Ops Specialist", "Training Coordinator", "HRBP"],
        tasks: [
          ["Finalize new-hire onboarding packet", "Add updated remote-work and security guidelines."],
          ["Schedule annual review check-ins", "Coordinate calendar invites for all department managers."],
          ["Review benefits enrollment tracker", "Follow up with staff missing plan selections."],
          ["Update shift rotation policy", "Document Tue-Sat and Sun-Thu swap approval steps."],
          ["Post engineering job opening", "Publish role requirements on internal referral board."],
          ["Compile engagement survey summary", "Group anonymous themes by team and tenure."]
        ]
      },
      {
        name: "Marketing",
        roles: ["Content Strategist", "Demand Gen Manager", "SEO Specialist", "Brand Designer", "Social Media Lead"],
        tasks: [
          ["Publish winter product announcement", "Coordinate blog post, changelog, and social assets."],
          ["Audit email drip conversion rates", "Test subject lines for trial-to-active onboarding flow."],
          ["Prepare partner webinar deck", "Build slides showing team productivity workflows."],
          ["Update landing page metadata", "Improve search descriptions and Open Graph previews."],
          ["Plan Q1 content calendar", "Assign weekly case studies and tutorial topics."],
          ["Track campaign attribution tags", "Clean up UTM naming conventions across ad channels."]
        ]
      },
      {
        name: "Customer Support",
        roles: ["Support Lead", "Technical Support Rep", "Client Success Manager", "Escalation Specialist", "Helpdesk Analyst"],
        tasks: [
          ["Clear escalated ticket queue", "Respond to priority billing and access requests."],
          ["Update PWA install help article", "Add iOS Safari and Android Chrome screenshots."],
          ["Review CSAT weekly trends", "Flag tickets with response times above 4 hours."],
          ["Run client renewal check-in calls", "Confirm seat counts and upcoming training needs."],
          ["Build macro templates for imports", "Explain JSON backup format and recovery steps."],
          ["QA employee code login FAQ", "Clarify case-insensitive code entry for new hires."]
        ]
      }
    ];

    const employees = [];
    const usedEmails = new Set();
    for (let i = 1; i <= 100; i++) {
      const code = `EMP${pad(i, 3)}`;
      const firstName = firstNames[(i * 7 + randInt(0, firstNames.length - 1)) % firstNames.length];
      const lastName = lastNames[(i * 11 + randInt(0, lastNames.length - 1)) % lastNames.length];
      const middleName = rand() < 0.6 ? pick(middleNames) : "";
      const slug = `${firstName}.${lastName}`.toLowerCase().replace(/[^a-z.]/g, "");
      let email = `${slug}${pad(i, 3)}@tasktracker.io`;
      let suffix = 1;
      while (usedEmails.has(email)) email = `${slug}${pad(i, 3)}_${suffix++}@tasktracker.io`;
      usedEmails.add(email);
      const phone = `(555) ${randInt(201, 899)}-${pad(randInt(0, 9999), 4)}`;
      const hireYear = randInt(2021, 2026);
      const hireMonth = hireYear === 2026 ? randInt(1, 11) : randInt(1, 12);
      const hireDay = randInt(1, 28);
      const hireDate = `${hireYear}-${pad(hireMonth, 2)}-${pad(hireDay, 2)}`;
      const address = `${randInt(100, 9899)} ${pick(streets)}, ${pick(cities)}`;
      const dept = departments[(i - 1) % departments.length];
      const role = pick(dept.roles);
      const sched = pick(schedules);
      employees.push({
        code,
        firstName,
        middleName,
        lastName,
        email,
        phone,
        hireDate,
        address,
        department: dept.name,
        role,
        onDays: sched.on,
        offDays: sched.off
      });
    }

    const counts = shuffle([...Array(25).fill(1), ...Array(50).fill(2), ...Array(25).fill(3)]);
    const assignees = [];
    employees.forEach((emp, idx) => {
      const dept = departments.find(d => d.name === emp.department);
      for (let k = 0; k < counts[idx]; k++) assignees.push({ emp, dept });
    });

    const buckets = shuffle([...Array(70).fill("Completed"), ...Array(85).fill("Pending"), ...Array(45).fill("Overdue")]);
    const priorities = shuffle([...Array(60).fill("High"), ...Array(85).fill("Medium"), ...Array(55).fill("Low")]);

    const tasks = [];
    for (let i = 1; i <= 200; i++) {
      const { emp, dept } = assignees[i - 1];
      const [baseTitle, baseDesc] = dept.tasks[(i + randInt(0, dept.tasks.length - 1)) % dept.tasks.length];
      const bucket = buckets[i - 1];
      let dueDate;
      let status = "Pending";
      if (bucket === "Completed") {
        dueDate = offsetDateStr(randInt(-28, 7));
        status = "Completed";
      } else if (bucket === "Pending") {
        dueDate = offsetDateStr(randInt(0, 21));
      } else {
        dueDate = offsetDateStr(randInt(-25, -1));
      }
      tasks.push({
        id: `TSK${pad(i, 3)}`,
        employeeCode: emp.code,
        title: `${baseTitle} (#${i})`,
        description: `${baseDesc} Owner: ${emp.firstName} ${emp.lastName} (${emp.department}).`,
        dueDate,
        priority: priorities[i - 1],
        status
      });
    }

    const activity = [];
    for (let i = 0; i < 10; i++) {
      const t = tasks[i * 19];
      const emp = employees.find(e => e.code === t.employeeCode);
      const verb = t.status === "Completed" ? "completed" : "updated";
      activity.push({
        text: `${emp.firstName} ${emp.lastName} ${verb} "${t.title}"`,
        sub: "",
        at: new Date(Date.now() - (i + 1) * 14 * 60000).toISOString()
      });
    }

    return { employees, tasks, activity };
  }

  function loadStressTestData() {
    const dataset = buildStressDataset();
    state.employees = dataset.employees;
    state.tasks = dataset.tasks;
    state.activity = dataset.activity.slice(0, MAX_ACTIVITY_STORED);
    const actor = state.currentUser ? state.currentUser.name : "Admin";
    addActivity(`${actor} loaded 100 test employees & 200 tasks`);
    saveLocal();
    persist();
    renderLoginFooter();
    if (state.currentUser) renderAll();
    showToast("Loaded 100 test employees & 200 tasks");
  }

  function promptLoadStressData() {
    openConfirmModal(
      "Load 100 Test Employees & 200 Tasks",
      "Replace the current workspace data with 100 generated employees (EMP001–EMP100) and 200 mixed-status tasks (including overdue items)?",
      loadStressTestData,
      "Load Test Data",
      false
    );
  }

  // Login UI
  let loginRole = "employee";
    function setLoginRole(role) {
    loginRole = role;
    $("tabEmployee").classList.toggle("active", role === "employee");
    $("tabEmployee").setAttribute("aria-selected", String(role === "employee"));
    $("tabAdmin").classList.toggle("active", role === "admin");
    $("tabAdmin").setAttribute("aria-selected", String(role === "admin"));
    $("employeeFields").classList.toggle("hidden", role !== "employee");
    $("adminFields").classList.toggle("hidden", role !== "admin");
    const btnText = role === "admin" ? "Login as Admin" : "Login as Employee";
    $("loginSubmitBtn").innerHTML =
      `<span class="btn-label">${btnText}</span>` +
      `<svg class="btn-arrow" viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 8h11M9 4l4 4-4 4"></path></svg>`;
    $("loginMessage").textContent = "";
    if (window.TaskTrackerLoginIntro) window.TaskTrackerLoginIntro.syncTabIndicator();
  }

  function renderLoginFooter() {
    if (state.employees.length === 0) {
      $("loginFooterText").textContent = "No employees found yet. Sign in as Admin to add your first employee.";
      $("seedDemoBtn").classList.remove("hidden");
    } else {
      $("loginFooterText").textContent = `Workspace ready • ${state.employees.length} employee(s) registered.`;
      $("seedDemoBtn").classList.add("hidden");
    }
  }

  // Auth
  function handleLogin(e) {
    e.preventDefault();
    $("loginMessage").textContent = "";
    if (loginRole === "admin") {
      const pass = $("adminPasswordInput").value.trim();
      if (pass !== ADMIN_PASSWORD) {
        $("loginMessage").textContent = "Incorrect admin password. Try admin123";
        return;
      }
      state.currentUser = { role: "admin", name: "Admin" };
      enterApp();
    } else {
      const code = $("employeeCodeInput").value.trim().toUpperCase();
      const emp = state.employees.find(x => (x.code || "").toUpperCase() === code);
      if (!emp) {
        $("loginMessage").textContent = "Employee code not found. Ask Admin to register you first.";
        return;
      }
      state.currentUser = { role: "employee", code: emp.code, name: `${emp.firstName} ${emp.lastName}` };
      enterApp();
    }
  }

  function enterApp() {
    $("loginView").classList.add("hidden");
    if (window.TaskTrackerLoginIntro) window.TaskTrackerLoginIntro.onHide();
    $("appShell").classList.remove("hidden");
    const isAdmin = state.currentUser.role === "admin";
    document.querySelectorAll(".admin-only").forEach(el => el.classList.toggle("hidden", !isAdmin));
    $("sidebarUserName").textContent = state.currentUser.name;
    $("sidebarUserRole").textContent = isAdmin ? "Administrator" : "Employee";
    $("sidebarAvatar").textContent = (state.currentUser.name || "U").slice(0, 1).toUpperCase();
    switchView("dashboard");
  }

  function logout() {
    state.currentUser = null;
    $("appShell").classList.add("hidden");
    $("loginView").classList.remove("hidden");
    if (window.TaskTrackerLoginIntro) window.TaskTrackerLoginIntro.onShow();
    $("employeeCodeInput").value = "";
    $("adminPasswordInput").value = "";
    renderLoginFooter();
  }

  // Filtering
  function scopedTasks() {
    if (!state.currentUser) return [];
    if (state.currentUser.role === "admin") return state.tasks;
    return state.tasks.filter(t => (t.employeeCode || "").toUpperCase() === state.currentUser.code.toUpperCase());
  }

  // Views
  function switchView(view) {
    activeView = view;
    document.querySelectorAll(".nav-item[data-view]").forEach(btn => {
      btn.classList.toggle("active", btn.dataset.view === view);
    });
    ["dashboard", "employees", "employeeInfo", "tasks"].forEach(v => {
      $(`view-${v}`).classList.toggle("hidden", v !== view);
    });
    const titles = { dashboard: "Dashboard", employees: "Team / Employees", employeeInfo: "Employee Info", tasks: "Tasks" };
    $("pageTitle").textContent = titles[view] || "Dashboard";
    renderAll();
  }

  function renderAll() {
    if (!state.currentUser) return;
    renderHeader();
    renderKPIs();
    renderTodayStats();
    renderChart();
    renderHeatmap();
    renderActivity();
    renderEmployeesTable();
    renderEmployeeInfoForm();
    renderTasksTable();
  }

  function renderHeader() {
    const hour = new Date().getHours();
    const greet = hour < 12 ? "Good Morning" : hour < 18 ? "Good Afternoon" : "Good Evening";
    $("greetingText").textContent = `${greet}, ${state.currentUser.name}! 👋`;
    $("dashboardRoleBadge").textContent = state.currentUser.role.toUpperCase();
    $("greetingSub").textContent = state.currentUser.role === "admin"
      ? "Here's what's happening across your team today."
      : "Here's an overview of your personal tasks.";
  }

  function renderKPIs() {
    const tasks = scopedTasks();
    const empCount = state.currentUser.role === "admin" ? state.employees.length : 1;
    const completed = tasks.filter(t => getDisplayStatus(t) === "Completed").length;
    const overdue = tasks.filter(t => getDisplayStatus(t) === "Overdue").length;
    const activePending = tasks.filter(t => getDisplayStatus(t) === "Pending").length;
    const pendingTotal = activePending + overdue;

    $("kpiEmployees").textContent = empCount;
    $("kpiPending").textContent = pendingTotal;
    $("kpiCompleted").textContent = completed;
    $("kpiTotalTasks").textContent = tasks.length;

    const rate = tasks.length ? Math.round((completed / tasks.length) * 100) : 0;
    const pendingPct = tasks.length ? Math.round((pendingTotal / tasks.length) * 100) : 0;
    $("completionRate").textContent = `${rate}%`;

    const pendingFoot = $("kpiPendingFoot");
    if (pendingFoot) {
      pendingFoot.textContent = overdue > 0
        ? `${overdue} overdue • ${activePending} active`
        : "Waiting to be completed";
    }
    const totalFoot = $("kpiTotalFoot");
    if (totalFoot) {
      totalFoot.textContent = overdue > 0
        ? `${overdue} overdue across workspace`
        : "Across workspace";
    }

    if ($("kpiEmployeesBar")) $("kpiEmployeesBar").style.width = `${Math.min(100, empCount * 20)}%`;
    if ($("kpiPendingBar")) $("kpiPendingBar").style.width = `${pendingPct}%`;
    if ($("kpiCompletedBar")) $("kpiCompletedBar").style.width = `${rate}%`;
    if ($("kpiTotalBar")) $("kpiTotalBar").style.width = `${tasks.length ? Math.min(100, Math.max(15, tasks.length * 12)) : 0}%`;
  }

  function renderTodayStats() {
    const tasks = scopedTasks();
    const completed = tasks.filter(t => getDisplayStatus(t) === "Completed").length;
    const overdue = tasks.filter(t => getDisplayStatus(t) === "Overdue").length;
    const inProg = tasks.filter(t => getDisplayStatus(t) === "Pending").length;
    $("todayCompleted").textContent = completed;
    $("todayInProgress").textContent = inProg;
    $("todayOverdue").textContent = overdue;
  }

  function renderChart() {
    const wrap = $("barChart");
    wrap.innerHTML = "";
    const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
    const counts = Array(7).fill(0);
    const tasks = scopedTasks();
    tasks.forEach(t => {
      if (!t.dueDate) return;
      const d = new Date(`${t.dueDate}T00:00:00`);
      if (Number.isNaN(d.getTime())) return;
      const monIdx = (d.getDay() + 6) % 7;
      counts[monIdx]++;
    });
    const maxCount = Math.max(1, ...counts);
    const frag = document.createDocumentFragment ? document.createDocumentFragment() : null;
    const target = frag || wrap;
    days.forEach((d, idx) => {
      const count = counts[idx];
      const pct = tasks.length ? Math.max(6, Math.round((count / maxCount) * 100)) : 6;
      const col = document.createElement("div");
      col.className = "bar-col";
      col.title = `${d}: ${count} task(s)`;
      col.innerHTML = `<div class="bar" style="height:${pct}%"></div><span class="bar-label">${d}</span>`;
      target.appendChild(col);
    });
    if (frag) wrap.appendChild(frag);
  }

  function renderHeatmap() {
    const grid = $("heatmapGrid");
    grid.innerHTML = "";
    const frag = document.createDocumentFragment ? document.createDocumentFragment() : null;
    const target = frag || grid;
    target.appendChild(Object.assign(document.createElement("div"), { className: "hm-head" }));
    ["W1", "W2", "W3", "W4"].forEach(w => {
      const h = document.createElement("div");
      h.className = "hm-head";
      h.textContent = w;
      target.appendChild(h);
    });
    const byDate = new Map();
    scopedTasks().forEach(t => {
      if (!t.dueDate) return;
      const st = getDisplayStatus(t);
      const prev = byDate.get(t.dueDate);
      if (prev === "Overdue" || st === "Overdue") byDate.set(t.dueDate, "Overdue");
      else if (prev === "Pending" || st === "Pending") byDate.set(t.dueDate, "Pending");
      else byDate.set(t.dueDate, "Completed");
    });
    const statusClass = { Completed: "green", Pending: "blue", Overdue: "red" };
    const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
    days.forEach((d, r) => {
      const label = document.createElement("div");
      label.className = "hm-day";
      label.textContent = d;
      target.appendChild(label);
      for (let c = 0; c < 4; c++) {
        const dayOffset = -((3 - c) * 7 + (6 - r));
        const iso = offsetDateStr(dayOffset);
        const st = byDate.get(iso);
        const cls = st ? statusClass[st] : "purple";
        const cell = document.createElement("div");
        cell.className = `hm-cell ${cls}`;
        cell.title = `${iso}: ${st || "No tasks"}`;
        target.appendChild(cell);
      }
    });
    if (frag) grid.appendChild(frag);
  }

  function renderActivity() {
    const wrap = $("recentActivity");
    wrap.innerHTML = "";
    const list = (state.activity && state.activity.length)
      ? state.activity.slice(0, MAX_ACTIVITY_SHOWN)
      : [{ text: "TaskTracker workspace initialized", sub: "just now" }];
    list.forEach(item => {
      const div = document.createElement("div");
      div.className = "activity-item";
      const safeText = escapeHtml(item.text || "Activity");
      const timeText = escapeHtml(formatRelativeTime(item.at, item.sub || item.time || ""));
      div.innerHTML = `
        <div class="avatar">${escapeHtml((item.text || "A").slice(0, 1).toUpperCase())}</div>
        <div>
          <div class="act-title">${safeText}</div>
          <div class="act-sub">${timeText}</div>
        </div>`;
      wrap.appendChild(div);
    });
  }

  function renderEmployeesTable() {
    const body = $("employeesTableBody");
    if (!body) return;
    body.innerHTML = "";
    const frag = document.createDocumentFragment ? document.createDocumentFragment() : null;
    const target = frag || body;
    state.employees.forEach(emp => {
      const tr = document.createElement("tr");
      const fullName = `${emp.firstName || ""} ${emp.middleName || ""} ${emp.lastName || ""}`.replace(/\s+/g, " ").trim();
      tr.innerHTML = `
        <td><strong>${escapeHtml(emp.code)}</strong></td>
        <td>${escapeHtml(fullName)}</td>
        <td>${escapeHtml(emp.email || "")}</td>
        <td>${escapeHtml(emp.phone || "")}</td>
        <td>${escapeHtml(emp.hireDate || "-")}</td>
        <td><button class="btn-outline btn-sm" type="button" onclick="window.__deleteEmployee('${escapeHtml(emp.code)}')">Delete</button></td>`;
      target.appendChild(tr);
    });
    if (frag) body.appendChild(frag);
  }

  function renderEmployeeInfoForm() {
    const select = $("infoEmployeeSelect");
    if (!select) return;
    select.innerHTML = "";
    state.employees.forEach(emp => {
      const opt = document.createElement("option");
      opt.value = emp.code;
      opt.textContent = `${emp.code} — ${emp.firstName} ${emp.lastName}`;
      select.appendChild(opt);
    });
    syncEmployeeInfoFields();
  }

  function syncEmployeeInfoFields() {
    const code = $("infoEmployeeSelect")?.value;
    const emp = state.employees.find(e => e.code === code);
    if (!emp) return;
    $("infoCode").value = emp.code || "";
    $("infoDepartment").value = emp.department || "Unassigned";
    $("infoRole").value = emp.role || "Unassigned";
    $("infoShiftDays").value = emp.onDays || "Mon-Fri";
    $("infoOffDays").value = emp.offDays || "Sat-Sun";
  }

  function renderTasksTable() {
    const body = $("tasksTableBody");
    if (!body) return;
    const filter = $("taskStatusFilter")?.value || "All";
    const isAdmin = state.currentUser && state.currentUser.role === "admin";
    const empMap = new Map(state.employees.map(e => [e.code, e]));
    const tasks = scopedTasks().filter(t => filter === "All" || getDisplayStatus(t) === filter);
    body.innerHTML = "";
    const frag = document.createDocumentFragment ? document.createDocumentFragment() : null;
    const target = frag || body;
    tasks.forEach(t => {
      const emp = empMap.get(t.employeeCode);
      const priority = normalizePriority(t.priority);
      const displayStatus = getDisplayStatus(t);
      const safeId = escapeHtml(t.id);
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td><strong>${escapeHtml(t.title)}</strong><div class="muted">${escapeHtml(t.description || "")}</div></td>
        <td class="${isAdmin ? "admin-only" : "admin-only hidden"}">${escapeHtml(emp ? `${emp.firstName} ${emp.lastName}` : t.employeeCode)}</td>
        <td><span class="priority-badge ${priority}">${priority}</span></td>
        <td>${escapeHtml(t.dueDate || "-")}</td>
        <td><span class="pill ${displayStatus}">${displayStatus}</span></td>
        <td>
          <div class="table-actions">
            <button class="btn-outline btn-sm" type="button" onclick="window.__editTask('${safeId}')">Edit</button>
            <button class="btn-outline btn-sm" type="button" onclick="window.__toggleTask('${safeId}')">${t.status === "Completed" ? "Reopen" : "Complete"}</button>
            <button class="btn-outline btn-sm" type="button" onclick="window.__deleteTask('${safeId}')">Delete</button>
          </div>
        </td>`;
      target.appendChild(tr);
    });
    if (frag) body.appendChild(frag);
  }

  // Confirmation Modal Helper
  function openConfirmModal(title, message, onConfirm, confirmLabel = "Delete", isDanger = true) {
    $("confirmModalTitle").textContent = title;
    $("confirmModalText").textContent = message;
    const btn = $("confirmDeleteBtn");
    if (btn) {
      btn.textContent = confirmLabel;
      btn.className = isDanger ? "btn-danger" : "btn-primary";
    }
    pendingConfirmAction = onConfirm;
    $("confirmDeleteModal").classList.remove("hidden");
  }

  // Actions
  window.__deleteEmployee = (code) => {
    const emp = state.employees.find(e => e.code === code);
    const label = emp ? `${emp.firstName} ${emp.lastName} (${emp.code})` : code;
    openConfirmModal(
      "Delete Employee",
      `Delete ${label} and all of their assigned tasks? This cannot be undone.`,
      () => {
        state.employees = state.employees.filter(e => e.code !== code);
        state.tasks = state.tasks.filter(t => t.employeeCode !== code);
        addActivity(`${state.currentUser.name} deleted employee ${label}`);
        persist();
        renderAll();
        showToast("Employee deleted");
      }
    );
  };

  window.__editTask = (id) => {
    const t = state.tasks.find(x => x.id === id);
    if (!t) return;
    populateTaskEmployeeSelect();
    $("editTaskId").value = t.id;
    $("editTaskTitleInput").value = t.title || "";
    $("editTaskDescInput").value = t.description || "";
    $("editTaskPriorityInput").value = normalizePriority(t.priority);
    $("editTaskDueDateInput").value = t.dueDate || "";
    const empSelect = $("editTaskEmployeeSelect");
    if (empSelect && t.employeeCode) {
      empSelect.value = t.employeeCode;
    }
    openModal("editTaskModal");
  };

  window.__toggleTask = (id) => {
    const t = state.tasks.find(x => x.id === id);
    if (!t) return;
    t.status = t.status === "Completed" ? "Pending" : "Completed";
    addActivity(`${state.currentUser.name} marked "${t.title}" as ${t.status}`);
    persist();
    renderAll();
    showToast(`Task marked ${t.status}`);
  };

  window.__deleteTask = (id) => {
    const t = state.tasks.find(x => x.id === id);
    const label = t ? `"${t.title}"` : "this task";
    openConfirmModal(
      "Delete Task",
      `Delete ${label}? This cannot be undone.`,
      () => {
        state.tasks = state.tasks.filter(x => x.id !== id);
        if (t) addActivity(`${state.currentUser.name} deleted task "${t.title}"`);
        persist();
        renderAll();
        showToast("Task deleted");
      }
    );
  };

  // Forms Submit
  function handleAddEmployee(e) {
    e.preventDefault();
    const firstName = $("empFirstName").value.trim();
    const lastName = $("empLastName").value.trim();
    const email = $("empEmail").value.trim();
    if (!firstName || !lastName || !email) return;
    const code = generateCode(firstName);
    const emp = {
      code,
      firstName,
      middleName: $("empMiddleName").value.trim(),
      lastName,
      email,
      phone: $("empPhone").value.trim(),
      hireDate: $("empHireDate").value.trim(),
      address: $("empAddress").value.trim(),
      department: "Unassigned",
      role: "Unassigned",
      onDays: "Mon-Fri",
      offDays: "Sat-Sun"
    };
    state.employees.push(emp);
    addActivity(`Admin added ${firstName} ${lastName} (${code})`);
    persist();
    closeModal("addEmployeeModal");
    $("addEmployeeForm").reset();
    renderAll();
    showToast("Employee added");
  }

  function handleSaveEmployeeInfo(e) {
    e.preventDefault();
    const selectedCode = $("infoEmployeeSelect").value;
    const emp = state.employees.find(x => x.code === selectedCode);
    if (!emp) return;
    const newCode = $("infoCode").value.trim() || emp.code;
    const oldCode = emp.code;
    emp.code = newCode;
    emp.department = $("infoDepartment").value.trim() || "Unassigned";
    emp.role = $("infoRole").value.trim() || "Unassigned";
    emp.onDays = $("infoShiftDays").value.trim() || "Mon-Fri";
    emp.offDays = $("infoOffDays").value.trim() || "Sat-Sun";
    state.tasks.forEach(t => {
      if (t.employeeCode === oldCode) t.employeeCode = newCode;
    });
    addActivity(`Employee Info updated for ${emp.firstName} ${emp.lastName} (${newCode})`);
    persist();
    renderAll();
    showToast("Employee info saved");
  }

  function handleAddTask(e) {
    e.preventDefault();
    const title = $("taskTitleInput").value.trim();
    if (!title) return;
    let employeeCode = state.currentUser.role === "employee"
      ? state.currentUser.code
      : $("taskEmployeeSelect").value;
    if (!employeeCode) {
      const fallback = state.employees[0]?.code;
      if (!fallback) {
        showToast("Add an employee first!", "error");
        return;
      }
      employeeCode = fallback;
    }
    const task = {
      id: "t" + Date.now(),
      employeeCode,
      title,
      description: $("taskDescInput").value.trim(),
      dueDate: $("taskDueDateInput").value || todayStr(),
      priority: normalizePriority($("taskPriorityInput")?.value),
      status: "Pending"
    };
    state.tasks.unshift(task);
    addActivity(`${state.currentUser.name} added task "${title}"`);
    persist();
    closeModal("addTaskModal");
    $("addTaskForm").reset();
    if ($("taskPriorityInput")) $("taskPriorityInput").value = "Medium";
    populateTaskEmployeeSelect();
    renderAll();
    showToast("Task saved");
  }

  function handleEditTask(e) {
    e.preventDefault();
    const id = $("editTaskId").value;
    const t = state.tasks.find(x => x.id === id);
    if (!t) return;
    const title = $("editTaskTitleInput").value.trim();
    if (!title) return;
    t.title = title;
    t.description = $("editTaskDescInput").value.trim();
    t.priority = normalizePriority($("editTaskPriorityInput")?.value);
    t.dueDate = $("editTaskDueDateInput").value || "";
    if (state.currentUser && state.currentUser.role === "admin") {
      const assigned = $("editTaskEmployeeSelect")?.value;
      if (assigned) t.employeeCode = assigned;
    }
    addActivity(`${state.currentUser.name} updated task "${t.title}"`);
    persist();
    closeModal("editTaskModal");
    renderAll();
    showToast("Task updated");
  }

  function populateTaskEmployeeSelect() {
    ["taskEmployeeSelect", "editTaskEmployeeSelect"].forEach(id => {
      const sel = $(id);
      if (!sel) return;
      const prev = sel.value;
      sel.innerHTML = "";
      state.employees.forEach(emp => {
        const opt = document.createElement("option");
        opt.value = emp.code;
        opt.textContent = `${emp.code} — ${emp.firstName} ${emp.lastName}`;
        sel.appendChild(opt);
      });
      if (prev && state.employees.some(e => e.code === prev)) sel.value = prev;
    });
  }

  // Modals
  function openModal(id) {
    $(id).classList.remove("hidden");
    if (id === "addTaskModal") {
      populateTaskEmployeeSelect();
      if ($("taskPriorityInput") && !$("taskPriorityInput").value) {
        $("taskPriorityInput").value = "Medium";
      }
    }
  }
  function closeModal(id) {
    $(id).classList.add("hidden");
    if (id === "confirmDeleteModal") pendingConfirmAction = null;
  }

  // Export / Import
  function exportJson() {
    const data = {
      employees: state.employees,
      tasks: state.tasks,
      activity: (state.activity || []).slice(0, MAX_ACTIVITY_STORED),
      exportedAt: nowIso()
    };
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "TaskTracker-backup.json";
    a.click();
    showToast("Backup exported");
  }

  function importJson(e) {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const parsed = JSON.parse(reader.result);
        if (Array.isArray(parsed.employees)) state.employees = parsed.employees;
        if (Array.isArray(parsed.tasks)) state.tasks = normalizeTasks(parsed.tasks);
        if (Array.isArray(parsed.activity)) {
          state.activity = parsed.activity.slice(0, MAX_ACTIVITY_STORED);
        }
        addActivity(`${state.currentUser ? state.currentUser.name : "User"} imported JSON backup`);
        persist();
        renderAll();
        showToast("Backup imported");
      } catch {
        showToast("Invalid JSON backup file.", "error");
      }
    };
    reader.readAsText(file);
    e.target.value = "";
  }

  // Bind Events
  function bindEvents() {
    $("tabEmployee").addEventListener("click", () => setLoginRole("employee"));
    $("tabAdmin").addEventListener("click", () => setLoginRole("admin"));
    $("loginForm").addEventListener("submit", handleLogin);
    $("seedDemoBtn").addEventListener("click", () => { seedDemoData(); if (state.currentUser) renderAll(); });
    $("logoutBtn").addEventListener("click", logout);

    document.querySelectorAll(".nav-item[data-view]").forEach(btn => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });

    $("topAddEmployeeBtn").addEventListener("click", () => openModal("addEmployeeModal"));
    $("addEmployeeInlineBtn")?.addEventListener("click", () => openModal("addEmployeeModal"));
    $("topAddTaskBtn").addEventListener("click", () => openModal("addTaskModal"));
    $("addTaskInlineBtn")?.addEventListener("click", () => openModal("addTaskModal"));

    document.querySelectorAll("[data-close]").forEach(btn => {
      btn.addEventListener("click", () => closeModal(btn.dataset.close));
    });

    $("confirmDeleteBtn").addEventListener("click", () => {
      const fn = pendingConfirmAction;
      closeModal("confirmDeleteModal");
      if (typeof fn === "function") fn();
    });

    $("addEmployeeForm").addEventListener("submit", handleAddEmployee);
    $("employeeInfoForm").addEventListener("submit", handleSaveEmployeeInfo);
    $("infoEmployeeSelect").addEventListener("change", syncEmployeeInfoFields);
    $("addTaskForm").addEventListener("submit", handleAddTask);
    $("editTaskForm").addEventListener("submit", handleEditTask);
    $("taskStatusFilter").addEventListener("change", renderTasksTable);

    $("exportBtn").addEventListener("click", exportJson);
    $("importBtn").addEventListener("click", () => $("importFileInput").click());
    $("importFileInput").addEventListener("change", importJson);
    $("loadStressDataBtn")?.addEventListener("click", promptLoadStressData);
    $("loginLoadStressBtn")?.addEventListener("click", promptLoadStressData);
  }

  // Init
  async function init() {
    bindEvents();
    setLoginRole("employee");
    await detectModeAndBootstrap();
    renderLoginFooter();
  }

  document.addEventListener("DOMContentLoaded", init);

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("./sw.js").catch(() => {});
    });
  }
})();