const API_BASE = "http://127.0.0.1:5000/api";
const DAILY_FOCUS_GOAL_MINS = 120;

let examChartInstance = null;
let codingChartInstance = null;

function getAuthHeaders() {
    return {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${localStorage.getItem("token")}`
    };
}

function redirectToLogin() {
    ["token", "user", "userName", "userEmail", "userRole", "userCompany"].forEach(key => {
        localStorage.removeItem(key);
    });
    (window.top || window).location.href = "login.html";
}

async function authFetch(url, options = {}) {
    const token = localStorage.getItem("token");
    if (!token) {
        redirectToLogin();
        throw new Error("Missing authentication token");
    }

    const res = await fetch(url, {
        ...options,
        headers: {
            ...getAuthHeaders(),
            ...(options.headers || {})
        }
    });

    if (res.status === 401) {
        redirectToLogin();
        throw new Error("Session expired");
    }

    return res;
}

function escapeHtml(str) {
    return String(str ?? "").replace(/[&<>"']/g, m => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    }[m]));
}

function showAnalyticsError(message) {
    const container = document.getElementById("insightsContainer");
    if (!container) return;
    container.innerHTML = `
        <div class="insight-item">
            <span class="insight-dot amber"></span>
            <p>${escapeHtml(message)}</p>
        </div>
    `;
}

function updateDynamicInsights(kpis, subjectAccuracy, topicStats) {
    const container = document.getElementById("insightsContainer");
    if (!container) return;

    const insights = [];

    // 1. Focus time insight
    if (kpis.total_focus_minutes >= DAILY_FOCUS_GOAL_MINS) {
        insights.push({
            color: "teal",
            text: `Great consistency! You have logged ${kpis.total_focus_minutes} minutes across ${kpis.total_sessions} focus sessions.`
        });
    } else {
        const remainingMins = Math.max(0, DAILY_FOCUS_GOAL_MINS - kpis.total_focus_minutes);
        insights.push({
            color: "teal",
            text: `Log ${remainingMins} more focus minutes today to hit your ${DAILY_FOCUS_GOAL_MINS}-minute daily target.`
        });
    }

    // 2. Weakest subject insight
    const subjects = Object.entries(subjectAccuracy || {});
    if (subjects.length > 0) {
        subjects.sort((a, b) => a[1] - b[1]);
        const [weakestSub, weakestAcc] = subjects[0];
        insights.push({
            color: "amber",
            text: `Focus your next PYQ session on ${weakestSub} (currently ${weakestAcc}% accuracy) to lift your overall average.`
        });
    } else {
        insights.push({
            color: "amber",
            text: "Take your first PYQ quiz in Exam Prep to unlock subject-by-subject accuracy tracking."
        });
    }

    // 3. Lowest completion DSA topic insight
    const topics = Object.entries(topicStats || {});
    if (topics.length > 0) {
        topics.sort((a, b) => {
            const pctA = a[1].total ? a[1].solved / a[1].total : 0;
            const pctB = b[1].total ? b[1].solved / b[1].total : 0;
            return pctA - pctB;
        });
        const [nextTopic, stats] = topics[0];
        const left = Math.max(0, stats.total - stats.solved);
        insights.push({
            color: "yellow",
            text: `${nextTopic} has ${left} problem${left === 1 ? "" : "s"} remaining (${stats.solved}/${stats.total} solved) — good candidate for today's practice.`
        });
    } else {
        insights.push({
            color: "yellow",
            text: "Start checking off problems in the DSA Sheet to track topic-wise readiness."
        });
    }

    container.innerHTML = insights.map(item => `
        <div class="insight-item">
            <span class="insight-dot ${item.color}"></span>
            <p>${escapeHtml(item.text)}</p>
        </div>
    `).join("");
}

async function loadAnalytics() {
    const refreshBtn = document.getElementById("refreshAnalyticsBtn");
    if (refreshBtn) {
        refreshBtn.disabled = true;
        refreshBtn.innerHTML = `<i class="fa-solid fa-rotate-right fa-spin"></i> Syncing...`;
    }

    try {
        const res = await authFetch(`${API_BASE}/analytics/summary`);
        const data = await res.json();

        if (!res.ok) {
            showAnalyticsError(data.error || "Could not load analytics summary.");
            return;
        }

        const k = data.kpis || {};

        // KPI Cards & Mini Progress Bars
        const kpiFocus = document.getElementById("kpiFocus");
        const kpiSessions = document.getElementById("kpiSessions");
        if (kpiFocus) kpiFocus.textContent = `${k.total_focus_minutes || 0} min`;
        if (kpiSessions) kpiSessions.textContent = `${k.total_sessions || 0} Pomodoro sessions`;
        const focusPct = Math.min(100, Math.round(((k.total_focus_minutes || 0) / DAILY_FOCUS_GOAL_MINS) * 100));
        const focusBar = document.getElementById("kpiFocusBar");
        if (focusBar) focusBar.style.width = `${focusPct}%`;

        const totalProblems = k.total_problems || 0;
        const solvedProblems = k.solved_problems || 0;
        const codingPct = totalProblems ? Math.round((solvedProblems / totalProblems) * 100) : 0;
        const kpiCoding = document.getElementById("kpiCoding");
        const kpiCodingPct = document.getElementById("kpiCodingPct");
        if (kpiCoding) kpiCoding.textContent = `${solvedProblems} / ${totalProblems}`;
        if (kpiCodingPct) kpiCodingPct.textContent = `${codingPct}% complete`;
        const codingBar = document.getElementById("kpiCodingBar");
        if (codingBar) codingBar.style.width = `${codingPct}%`;

        const avgAccuracy = k.avg_accuracy || 0;
        const kpiExamAcc = document.getElementById("kpiExamAcc");
        const kpiExamCount = document.getElementById("kpiExamCount");
        if (kpiExamAcc) kpiExamAcc.textContent = `${avgAccuracy}%`;
        if (kpiExamCount) kpiExamCount.textContent = `${k.total_exams || 0} quizzes taken`;
        const examBar = document.getElementById("kpiExamBar");
        if (examBar) examBar.style.width = `${Math.min(100, Math.round(avgAccuracy))}%`;

        const totalTasks = k.total_tasks || 0;
        const completedTasks = k.completed_tasks || 0;
        const tasksPct = totalTasks ? Math.round((completedTasks / totalTasks) * 100) : 0;
        const kpiTasks = document.getElementById("kpiTasks");
        const kpiTasksPct = document.getElementById("kpiTasksPct");
        if (kpiTasks) kpiTasks.textContent = `${completedTasks} / ${totalTasks}`;
        if (kpiTasksPct) kpiTasksPct.textContent = `${tasksPct}% completed`;
        const tasksBar = document.getElementById("kpiTasksBar");
        if (tasksBar) tasksBar.style.width = `${tasksPct}%`;

        if (typeof Chart !== "undefined") {
            // Chart 1: Exam Accuracy by Subject
            const examCanvas = document.getElementById("examChart");
            if (examCanvas) {
                const examLabels = Object.keys(data.subject_accuracy || {});
                const examValues = Object.values(data.subject_accuracy || {});

                if (examChartInstance) examChartInstance.destroy();
                examChartInstance = new Chart(examCanvas, {
                    type: "bar",
                    data: {
                        labels: examLabels.length ? examLabels : ["No Attempts Yet"],
                        datasets: [{
                            label: "Avg Accuracy (%)",
                            data: examValues.length ? examValues : [0],
                            backgroundColor: "#419577",
                            hoverBackgroundColor: "#347a61",
                            borderRadius: 8,
                            maxBarThickness: 48
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        scales: {
                            y: {
                                beginAtZero: true,
                                max: 100,
                                ticks: { color: "#6B7280", font: { weight: "500" } },
                                grid: { color: "#EDE2D4" },
                                border: { display: false }
                            },
                            x: {
                                ticks: { color: "#1F2937", font: { weight: "600" } },
                                grid: { display: false },
                                border: { color: "#EDE2D4" }
                            }
                        },
                        plugins: {
                            legend: {
                                labels: {
                                    color: "#1F2937",
                                    usePointStyle: true,
                                    pointStyle: "circle",
                                    font: { weight: "600" }
                                }
                            }
                        }
                    }
                });
            }

            // Chart 2: DSA Problems Solved by Topic
            const codingCanvas = document.getElementById("codingChart");
            if (codingCanvas) {
                const topicLabels = Object.keys(data.topic_stats || {});
                const topicSolved = topicLabels.map(t => data.topic_stats[t].solved);
                const topicRemaining = topicLabels.map(t => data.topic_stats[t].total - data.topic_stats[t].solved);

                if (codingChartInstance) codingChartInstance.destroy();
                codingChartInstance = new Chart(codingCanvas, {
                    type: "bar",
                    data: {
                        labels: topicLabels,
                        datasets: [
                            {
                                label: "Solved",
                                data: topicSolved,
                                backgroundColor: "#419577",
                                borderRadius: 6,
                                maxBarThickness: 44
                            },
                            {
                                label: "Remaining",
                                data: topicRemaining,
                                backgroundColor: "#F5D649",
                                borderRadius: 6,
                                maxBarThickness: 44
                            }
                        ]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        scales: {
                            x: {
                                stacked: true,
                                ticks: { color: "#1F2937", font: { weight: "600" } },
                                grid: { display: false },
                                border: { color: "#EDE2D4" }
                            },
                            y: {
                                stacked: true,
                                beginAtZero: true,
                                ticks: { stepSize: 1, color: "#6B7280", font: { weight: "500" } },
                                grid: { color: "#EDE2D4" },
                                border: { display: false }
                            }
                        },
                        plugins: {
                            legend: {
                                labels: {
                                    color: "#1F2937",
                                    usePointStyle: true,
                                    pointStyle: "circle",
                                    font: { weight: "600" }
                                }
                            }
                        }
                    }
                });
            }
        }

        updateDynamicInsights(k, data.subject_accuracy, data.topic_stats);
    } catch (err) {
        if (err.message === "Session expired" || err.message === "Missing authentication token") return;
        console.error("Failed to load analytics:", err);
        showAnalyticsError("Could not connect to the backend. Make sure Flask is running on port 5000.");
    } finally {
        if (refreshBtn) {
            refreshBtn.disabled = false;
            refreshBtn.innerHTML = `<i class="fa-solid fa-rotate-right"></i> Refresh`;
        }
    }
}

document.addEventListener("DOMContentLoaded", () => {
    const refreshBtn = document.getElementById("refreshAnalyticsBtn");
    if (refreshBtn) {
        refreshBtn.addEventListener("click", loadAnalytics);
    }
    loadAnalytics();
});