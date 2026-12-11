const API_BASE = "http://127.0.0.1:5000/api";
const DAILY_FOCUS_GOAL_MINS = 120;

function getAuthHeaders() {
    return {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${localStorage.getItem("token")}`
    };
}

function clearUserSession() {
    ["token", "user", "userName", "userEmail", "userRole", "userCompany"].forEach(key => {
        localStorage.removeItem(key);
    });
}

async function authFetch(url, options = {}) {
    const res = await fetch(url, {
        ...options,
        headers: {
            ...getAuthHeaders(),
            ...(options.headers || {})
        }
    });

    if (res.status === 401) {
        clearUserSession();
        window.location.href = "login.html";
        throw new Error("Session expired");
    }

    return res;
}

document.addEventListener("DOMContentLoaded", () => {
    if (!initUserSession()) return;
    syncUserProfile();
    loadOverviewKPIs();
    initNavigation();
    initGlobalSearch();
    initPomodoroTimer();
    initStudyPlanner();
});

function renderUserSessionUI() {
    const userName = localStorage.getItem("userName") || "User";
    const userEmail = localStorage.getItem("userEmail") || "";
    const userRole = localStorage.getItem("userRole") || "Frontend Developer";
    const userCompany = localStorage.getItem("userCompany") || "Google";

    const initials = userName
        .split(" ")
        .filter(Boolean)
        .map(w => w[0].toUpperCase())
        .slice(0, 2)
        .join("") || "U";

    const welcomeHeader = document.getElementById("welcomeHeading") || document.querySelector(".welcome-header h1");
    if (welcomeHeader) {
        welcomeHeader.textContent = `Welcome, ${userName} 👋`;
    }

    const sidebarName = document.getElementById("sidebarName");
    const sidebarEmail = document.getElementById("sidebarEmail");
    const sidebarAvatar = document.getElementById("sidebarAvatar");
    const topbarAvatar = document.getElementById("topbarAvatar");
    const targetRoleBadge = document.getElementById("targetRoleBadge");
    const nextMockTitle = document.getElementById("nextMockTitle");
    const todayDate = document.getElementById("todayDate");

    if (sidebarName) sidebarName.textContent = userName;
    if (sidebarEmail) sidebarEmail.textContent = userEmail;
    if (sidebarAvatar) sidebarAvatar.textContent = initials;
    if (topbarAvatar) topbarAvatar.textContent = initials;
    if (targetRoleBadge) targetRoleBadge.textContent = `${userCompany} • ${userRole}`;
    if (nextMockTitle) nextMockTitle.textContent = `${userCompany} System Design`;
    if (todayDate) {
        todayDate.textContent = new Date().toLocaleDateString("en-IN", {
            weekday: "short",
            month: "short",
            day: "numeric"
        });
    }
}

function initUserSession() {
    const token = localStorage.getItem("token");
    const userName = localStorage.getItem("userName");
    if (!token || !userName) {
        window.location.href = "login.html";
        return false;
    }

    renderUserSessionUI();
    return true;
}

async function syncUserProfile() {
    try {
        const res = await authFetch(`${API_BASE}/auth/me`);
        if (!res.ok) return;
        const data = await res.json();
        if (data.user) {
            localStorage.setItem("user", JSON.stringify(data.user));
            localStorage.setItem("userName", data.user.name || "User");
            localStorage.setItem("userEmail", data.user.email || "");
            localStorage.setItem("userRole", data.user.role || "Frontend Developer");
            localStorage.setItem("userCompany", data.user.company || "Google");
            renderUserSessionUI();
        }
    } catch (err) {
        console.error("Profile sync skipped:", err);
    }
}

async function loadOverviewKPIs() {
    try {
        const res = await authFetch(`${API_BASE}/analytics/summary`);
        if (!res.ok) return;
        const data = await res.json();
        const k = data.kpis;
        if (!k) return;

        // 1. Live Streak Pill
        const streakBadge = document.getElementById("streakBadge") || document.querySelector(".pill-streak span");
        if (streakBadge && typeof k.streak_days === "number") {
            streakBadge.textContent = k.streak_days > 0 ? `${k.streak_days}-Day Streak` : "Start Streak";
        }

        // 2. Focus Target KPI
        const focusMins = k.total_focus_minutes || 0;
        const kpiFocusText = document.getElementById("kpiFocusText");
        if (kpiFocusText) {
            kpiFocusText.textContent = `${focusMins} / ${DAILY_FOCUS_GOAL_MINS} mins`;
        }

        // 3. Live Interview Readiness Score
        const codingPct = k.total_problems ? (k.solved_problems / k.total_problems) * 100 : 0;
        const examPct = k.avg_accuracy || 0;
        const focusPct = Math.min(100, (focusMins / DAILY_FOCUS_GOAL_MINS) * 100);
        const readinessScore = Math.round((codingPct + examPct + focusPct) / 3);

        const readinessCard = document.querySelector(".kpi-grid .kpi-card:nth-child(3)");
        if (readinessCard) {
            const valEl = readinessCard.querySelector(".kpi-value");
            const subEl = readinessCard.querySelector(".kpi-sub");
            if (valEl) valEl.textContent = `${readinessScore}% Score`;
            if (subEl) {
                subEl.textContent = `${k.solved_problems || 0}/${k.total_problems || 0} DSA • ${examPct}% Exam Avg`;
            }
        }
    } catch (err) {
        console.error("Failed to load overview KPIs:", err);
    }
}

function initNavigation() {
    const navItems = document.querySelectorAll(".nav-item");
    const logoutBtn = document.getElementById("logoutBtn");

    navItems.forEach(item => {
        item.addEventListener("click", (e) => {
            e.preventDefault();
            switchView(item.getAttribute("data-target"));
        });
    });

    document.querySelectorAll("[data-open-tab]").forEach(btn => {
        btn.addEventListener("click", () => {
            switchView(btn.getAttribute("data-open-tab"));
        });
    });

    document.addEventListener("keydown", (e) => {
        if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
            const searchInput = document.getElementById("globalSearch");
            if (searchInput) {
                e.preventDefault();
                searchInput.focus();
                searchInput.select();
            }
        }
    });

    window.addEventListener("storage", () => {
        renderUserSessionUI();
    });

    if (logoutBtn) {
        logoutBtn.addEventListener("click", (e) => {
            e.preventDefault();
            clearUserSession();
            window.location.href = "index.html";
        });
    }
}

function initGlobalSearch() {
    const searchInput = document.getElementById("globalSearch");
    if (!searchInput) return;

    const routeKeywords = [
        { target: "coding-practice", words: ["coding", "dsa", "array", "string", "tree", "graph", "dp", "dynamic", "linked list", "leetcode", "problem"] },
        { target: "exam-prep", words: ["exam", "quiz", "mcq", "pyq", "dbms", "os", "operating", "network", "cn", "aptitude", "test"] },
        { target: "ai-interview", words: ["interview", "mock", "system design", "behavioral", "hr"] },
        { target: "resume-analyzer", words: ["resume", "cv", "ats", "pdf", "docx"] },
        { target: "analytics", words: ["analytics", "stats", "chart", "accuracy", "report", "progress"] },
        { target: "profile", words: ["profile", "account", "settings", "role", "company", "email"] },
        { target: "dashboard", words: ["dashboard", "home", "timer", "pomodoro", "focus", "planner", "task"] }
    ];

    searchInput.addEventListener("keydown", (e) => {
        if (e.key !== "Enter") return;
        e.preventDefault();

        const query = searchInput.value.trim().toLowerCase();
        if (!query) return;

        const match = routeKeywords.find(entry =>
            entry.words.some(word => query.includes(word) || word.includes(query))
        );

        if (match) {
            switchView(match.target);
            searchInput.blur();
        } else {
            switchView("coding-practice");
            searchInput.blur();
        }
    });
}

function switchView(viewId) {
    if (!viewId) return;

    const contentViews = document.querySelectorAll(".content-view");
    const navItems = document.querySelectorAll(".nav-item");

    contentViews.forEach(view => {
        view.classList.toggle("active", view.id === viewId);
    });

    navItems.forEach(nav => {
        nav.classList.toggle("active", nav.getAttribute("data-target") === viewId);
    });

    if (viewId === "dashboard") {
        renderUserSessionUI();
        loadOverviewKPIs();
    }

    const iframeIds = {
        "ai-interview": "interviewFrame",
        "exam-prep": "examFrame",
        "coding-practice": "codingFrame",
        "resume-analyzer": "resumeFrame",
        "analytics": "analyticsFrame",
        "profile": "profileFrame"
    };

    if (iframeIds[viewId]) {
        const iframe = document.getElementById(iframeIds[viewId]);
        if (iframe) {
            const baseUrl = iframe.src.split("?")[0];
            iframe.src = `${baseUrl}?t=${Date.now()}`;
        }
    }

    window.scrollTo({ top: 0, behavior: "smooth" });
}

function initPomodoroTimer() {
    let timer = null;
    let isRunning = false;
    let isBreakMode = false;
    let timeRemaining = 1500;
    let currentModeTime = 1500;

    const timeDisplay = document.getElementById("timeDisplay");
    const timerModeLabel = document.getElementById("timerModeLabel");
    const startBtn = document.getElementById("startTimerBtn");
    const resetBtn = document.getElementById("resetTimerBtn");
    const skipBtn = document.getElementById("skipTimerBtn");
    const presetBtns = document.querySelectorAll(".preset-btn");
    const subjectSelect = document.getElementById("subjectSelect");

    if (!timeDisplay || !startBtn || !resetBtn || !skipBtn) return;

    function updateDisplay() {
        const minutes = Math.floor(timeRemaining / 60);
        const seconds = timeRemaining % 60;
        timeDisplay.textContent = `${minutes.toString().padStart(2, "0")}:${seconds.toString().padStart(2, "0")}`;
    }

    async function logCompletedSession() {
        const durationMinutes = Math.max(1, Math.round(currentModeTime / 60));
        const subject = subjectSelect ? subjectSelect.value : "General Focus";
        try {
            await authFetch(`${API_BASE}/sessions`, {
                method: "POST",
                body: JSON.stringify({ subject, duration_minutes: durationMinutes })
            });
            await loadOverviewKPIs();
        } catch (err) {
            console.error("Failed to log session:", err);
        }
    }

    function startTimer() {
        if (isRunning) return;
        isRunning = true;
        startBtn.innerHTML = '<i class="fa-solid fa-pause"></i>';

        timer = setInterval(async () => {
            if (timeRemaining > 0) {
                timeRemaining--;
                updateDisplay();
            } else {
                clearInterval(timer);
                isRunning = false;
                startBtn.innerHTML = '<i class="fa-solid fa-play"></i>';
                if (!isBreakMode) {
                    await logCompletedSession();
                    alert("Focus block complete! Session saved to your progress.");
                } else {
                    alert("Short break complete! Ready for your next focus session.");
                }
                resetTimer();
            }
        }, 1000);
    }

    function pauseTimer() {
        clearInterval(timer);
        isRunning = false;
        startBtn.innerHTML = '<i class="fa-solid fa-play"></i>';
    }

    function resetTimer() {
        pauseTimer();
        timeRemaining = currentModeTime;
        updateDisplay();
    }

    startBtn.addEventListener("click", () => (isRunning ? pauseTimer() : startTimer()));
    resetBtn.addEventListener("click", resetTimer);
    skipBtn.addEventListener("click", () => {
        pauseTimer();
        timeRemaining = 0;
        updateDisplay();
    });

    presetBtns.forEach(button => {
        button.addEventListener("click", () => {
            presetBtns.forEach(btn => btn.classList.remove("active"));
            button.classList.add("active");

            const targetTime = button.getAttribute("data-time");
            if (targetTime === "custom") {
                const userMinutes = prompt("Enter custom focus length (Minutes):", "25");
                const parsed = parseInt(userMinutes, 10);
                currentModeTime = (!isNaN(parsed) && parsed > 0) ? parsed * 60 : 1500;
                isBreakMode = false;
                if (timerModeLabel) timerModeLabel.textContent = "Custom Focus";
            } else {
                currentModeTime = parseInt(targetTime, 10) || 1500;
                isBreakMode = currentModeTime === 300;
                if (timerModeLabel) {
                    timerModeLabel.textContent = isBreakMode ? "Short Break" : "Focus Session";
                }
            }
            resetTimer();
        });
    });

    updateDisplay();
}

function initStudyPlanner() {
    const todoForm = document.getElementById("todoForm");
    const todoInput = document.getElementById("todoInput");
    const todoList = document.getElementById("todoList");
    const progressBar = document.getElementById("progressBar");
    const progressPercent = document.getElementById("progressPercent");
    const kpiProgressText = document.getElementById("kpiProgressText");
    const kpiTaskChip = document.getElementById("kpiTaskChip");

    if (!todoForm || !todoInput || !todoList) return;

    let tasks = [];

    function calculateProgress() {
        if (tasks.length === 0) {
            if (progressBar) progressBar.style.width = "0%";
            if (progressPercent) progressPercent.textContent = "0%";
            if (kpiProgressText) kpiProgressText.textContent = "0% Done";
            if (kpiTaskChip) kpiTaskChip.textContent = "Active";
            return;
        }
        const completedCount = tasks.filter(t => t.completed).length;
        const percentage = Math.round((completedCount / tasks.length) * 100);
        if (progressBar) progressBar.style.width = `${percentage}%`;
        if (progressPercent) progressPercent.textContent = `${percentage}%`;
        if (kpiProgressText) kpiProgressText.textContent = `${percentage}% Done`;
        if (kpiTaskChip) {
            kpiTaskChip.textContent = completedCount === tasks.length ? "Done" : "Active";
        }
    }

    function renderTasks() {
        todoList.innerHTML = "";
        tasks.forEach(task => {
            const li = document.createElement("li");
            li.className = `todo-item ${task.completed ? "completed" : ""}`;
            li.dataset.id = task.id;

            const leftDiv = document.createElement("div");
            leftDiv.className = "todo-left";

            const checkbox = document.createElement("input");
            checkbox.type = "checkbox";
            checkbox.checked = Boolean(task.completed);

            const textSpan = document.createElement("span");
            textSpan.className = "todo-text";
            textSpan.textContent = task.text;

            leftDiv.appendChild(checkbox);
            leftDiv.appendChild(textSpan);

            const deleteBtn = document.createElement("button");
            deleteBtn.className = "delete-task-btn";
            deleteBtn.title = "Delete Task";
            deleteBtn.innerHTML = '<i class="fa-solid fa-trash-can"></i>';

            li.appendChild(leftDiv);
            li.appendChild(deleteBtn);

            checkbox.addEventListener("change", async () => {
                task.completed = checkbox.checked;
                li.classList.toggle("completed", task.completed);
                calculateProgress();
                try {
                    const res = await authFetch(`${API_BASE}/tasks/${task.id}`, {
                        method: "PUT",
                        body: JSON.stringify({ completed: task.completed })
                    });
                    if (!res.ok) await loadTasks();
                } catch (err) {
                    console.error("Failed to update task:", err);
                }
            });

            deleteBtn.addEventListener("click", async () => {
                tasks = tasks.filter(t => t.id !== task.id);
                renderTasks();
                try {
                    const res = await authFetch(`${API_BASE}/tasks/${task.id}`, {
                        method: "DELETE"
                    });
                    if (!res.ok) await loadTasks();
                } catch (err) {
                    console.error("Failed to delete task:", err);
                }
            });

            todoList.appendChild(li);
        });
        calculateProgress();
    }

    async function loadTasks() {
        try {
            const res = await authFetch(`${API_BASE}/tasks`);
            if (!res.ok) return;
            const data = await res.json();
            tasks = data.tasks || [];
            renderTasks();
        } catch (err) {
            console.error("Failed to load tasks:", err);
        }
    }

    todoForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const text = todoInput.value.trim();
        if (!text) return;

        try {
            const res = await authFetch(`${API_BASE}/tasks`, {
                method: "POST",
                body: JSON.stringify({ text })
            });
            if (!res.ok) return;
            const data = await res.json();
            tasks.push(data.task);
            todoInput.value = "";
            renderTasks();
            todoList.scrollTop = todoList.scrollHeight;
        } catch (err) {
            console.error("Failed to add task:", err);
        }
    });

    loadTasks();
}