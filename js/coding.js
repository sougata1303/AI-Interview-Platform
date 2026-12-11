const CODING_API = "http://127.0.0.1:5000/api/coding";

let allProblems = [];
let openDays = new Set([1]); // Day 1 expanded by default

function getToken() {
    return (
        localStorage.getItem("token") ||
        localStorage.getItem("access_token") ||
        localStorage.getItem("jwt") ||
        ""
    );
}

function escapeHtml(str) {
    return String(str ?? "").replace(/[&<>"']/g, (m) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
    }[m]));
}

async function loadDsaSheet() {
    const token = getToken();
    const container = document.getElementById("daysContainer");

    if (!token) {
        container.innerHTML = `<div class="loading-card">Please log in to track your 190-problem DSA sheet progress.</div>`;
        return;
    }

    try {
        const res = await fetch(`${CODING_API}/sheet`, {
            headers: { Authorization: `Bearer ${token}` },
        });
        const data = await res.json();
        if (!res.ok) {
            container.innerHTML = `<div class="loading-card">${escapeHtml(data.error || "Failed to load DSA sheet.")}</div>`;
            return;
        }

        allProblems = data.problems || [];
        populateTopicDropdown(allProblems);
        refreshProgressBars();
        applyFilters();
    } catch (err) {
        container.innerHTML = `<div class="loading-card">Could not connect to Flask backend on port 5000.</div>`;
    }
}

function populateTopicDropdown(problems) {
    const select = document.getElementById("topicFilter");
    if (!select) return;
    const topics = [...new Set(problems.map((p) => p.topic))];
    select.innerHTML =
        `<option value="ALL">All ${topics.length} Topics (${problems.length})</option>` +
        topics.map((t) => `<option value="${escapeHtml(t)}">${escapeHtml(t)}</option>`).join("");
}

function refreshProgressBars() {
    const total = allProblems.length || 190;
    const solvedTotal = allProblems.filter((p) => p.solved).length;
    const totalPct = Math.round((solvedTotal / total) * 100);

    document.getElementById("totalProgressLabel").textContent = `${solvedTotal} / ${total} (${totalPct}%)`;
    document.getElementById("totalProgressBar").style.width = `${totalPct}%`;

    ["Easy", "Medium", "Hard"].forEach((diff) => {
        const subset = allProblems.filter((p) => p.difficulty === diff);
        const done = subset.filter((p) => p.solved).length;
        const pct = subset.length ? Math.round((done / subset.length) * 100) : 0;
        const key = diff.toLowerCase();

        document.getElementById(`${key}ProgressLabel`).textContent = `${done} / ${subset.length}`;
        document.getElementById(`${key}ProgressBar`).style.width = `${pct}%`;
    });
}

window.applyFilters = function () {
    const query = (document.getElementById("searchInput")?.value || "").trim().toLowerCase();
    const topicVal = document.getElementById("topicFilter")?.value || "ALL";
    const diffVal = document.getElementById("difficultyFilter")?.value || "ALL";
    const statusVal = document.getElementById("statusFilter")?.value || "ALL";

    const filtered = allProblems.filter((p) => {
        if (topicVal !== "ALL" && p.topic !== topicVal) return false;
        if (diffVal !== "ALL" && p.difficulty !== diffVal) return false;
        if (statusVal === "SOLVED" && !p.solved) return false;
        if (statusVal === "UNSOLVED" && p.solved) return false;
        if (statusVal === "BOOKMARKED" && !p.bookmarked) return false;

        if (query) {
            const haystack = `${p.title} ${p.topic} ${p.day_title} ${(p.companies || []).join(" ")}`.toLowerCase();
            if (!haystack.includes(query)) return false;
        }
        return true;
    });

    const autoExpand = Boolean(query || topicVal !== "ALL" || diffVal !== "ALL" || statusVal !== "ALL");
    renderGroupedDays(filtered, autoExpand);
};

function renderGroupedDays(problems, forceOpen = false) {
    const container = document.getElementById("daysContainer");
    if (!problems.length) {
        container.innerHTML = `<div class="loading-card">No DSA problems match the current filter.</div>`;
        return;
    }

    // Group by Day number
    const dayMap = new Map();
    problems.forEach((p) => {
        if (!dayMap.has(p.day)) {
            dayMap.set(p.day, { day: p.day, title: p.day_title, items: [] });
        }
        dayMap.get(p.day).items.push(p);
    });

    const htmlParts = [];
    dayMap.forEach((group) => {
        const daySolved = group.items.filter((i) => i.solved).length;
        const dayTotal = group.items.length;
        const pct = Math.round((daySolved / dayTotal) * 100);
        const isOpen = forceOpen || openDays.has(group.day);
        const completeClass = daySolved === dayTotal ? "complete" : "";

        const rowsHtml = group.items
            .map((p) => {
                const companiesHtml = (p.companies || [])
                    .slice(0, 3)
                    .map((c) => `<span class="comp-chip">${escapeHtml(c)}</span>`)
                    .join("");
                const extraCount = (p.companies || []).length > 3 ? `<span class="comp-chip">+${p.companies.length - 3}</span>` : "";

                return `
                <tr class="${p.solved ? "solved-row" : ""}" id="row-${p.problem_id}">
                    <td style="width:44px;text-align:center;">
                        <input type="checkbox" class="solve-checkbox" ${p.solved ? "checked" : ""}
                            onchange="toggleProblemSolved('${p.problem_id}', this.checked)">
                    </td>
                    <td style="width:46px;color:var(--text-muted);font-weight:600;">#${p.number}</td>
                    <td>
                        <a href="${escapeHtml(p.leetcode_url)}" target="_blank" rel="noopener noreferrer" class="lc-title-link">
                            <span>${escapeHtml(p.title)}</span>
                            <i class="fa-solid fa-arrow-up-right-from-square"></i>
                        </a>
                    </td>
                    <td>
                        <a href="${escapeHtml(p.leetcode_url)}" target="_blank" rel="noopener noreferrer" class="lc-solve-btn">
                            <i class="fa-solid fa-code"></i> LeetCode
                        </a>
                    </td>
                    <td><span class="diff-badge ${escapeHtml(p.difficulty)}">${escapeHtml(p.difficulty)}</span></td>
                    <td style="color:var(--text-muted);font-size:0.82rem;white-space:nowrap;">${p.estimated_mins}m</td>
                    <td><div class="company-tags">${companiesHtml}${extraCount}</div></td>
                    <td style="width:46px;text-align:center;">
                        <button type="button" class="star-btn ${p.bookmarked ? "active" : ""}"
                            title="Bookmark question"
                            onclick="toggleProblemBookmark('${p.problem_id}')">
                            <i class="fa-solid fa-star"></i>
                        </button>
                    </td>
                </tr>`;
            })
            .join("");

        htmlParts.push(`
            <div class="day-card ${isOpen ? "open" : ""}" id="day-card-${group.day}">
                <div class="day-header" onclick="toggleDayAccordion(${group.day})">
                    <div class="day-title-wrap">
                        <i class="fa-solid fa-chevron-right day-chevron"></i>
                        <span class="day-title">${escapeHtml(group.title)}</span>
                    </div>
                    <div class="day-right">
                        <div class="day-mini-bar">
                            <div class="day-mini-fill" style="width:${pct}%"></div>
                        </div>
                        <span class="day-count-pill ${completeClass}">${daySolved} / ${dayTotal}</span>
                    </div>
                </div>
                <div class="day-body">
                    <table class="prob-table">
                        <thead>
                            <tr>
                                <th style="text-align:center;">Done</th>
                                <th>#</th>
                                <th>Problem (Click to Open on LeetCode)</th>
                                <th>Practice</th>
                                <th>Level</th>
                                <th>Timer</th>
                                <th>Asked By</th>
                                <th style="text-align:center;">Save</th>
                            </tr>
                        </thead>
                        <tbody>${rowsHtml}</tbody>
                    </table>
                </div>
            </div>
        `);
    });

    container.innerHTML = htmlParts.join("");
}

window.toggleDayAccordion = function (dayNum) {
    if (openDays.has(dayNum)) {
        openDays.delete(dayNum);
    } else {
        openDays.add(dayNum);
    }
    const card = document.getElementById(`day-card-${dayNum}`);
    if (card) card.classList.toggle("open", openDays.has(dayNum));
};

window.toggleAllDays = function (expand) {
    if (expand) {
        for (let d = 1; d <= 34; d++) openDays.add(d);
    } else {
        openDays.clear();
    }
    applyFilters();
};

window.openRandomUnsolved = function () {
    const unsolved = allProblems.filter((p) => !p.solved);
    const pool = unsolved.length ? unsolved : allProblems;
    if (!pool.length) return;
    const pick = pool[Math.floor(Math.random() * pool.length)];
    openDays.add(pick.day);
    applyFilters();
    window.open(pick.leetcode_url, "_blank", "noopener,noreferrer");
};

window.toggleProblemSolved = async function (problemId, isSolved) {
    const item = allProblems.find((p) => p.problem_id === problemId);
    if (!item) return;

    item.solved = isSolved;
    refreshProgressBars();
    applyFilters();

    const token = getToken();
    try {
        await fetch(`${CODING_API}/progress`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${token}`,
            },
            body: JSON.stringify({ problem_id: problemId, solved: isSolved }),
        });
    } catch (err) {
        console.error("Failed to save solved state:", err);
    }
};

window.toggleProblemBookmark = async function (problemId) {
    const item = allProblems.find((p) => p.problem_id === problemId);
    if (!item) return;

    item.bookmarked = !item.bookmarked;
    applyFilters();

    const token = getToken();
    try {
        await fetch(`${CODING_API}/progress`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${token}`,
            },
            body: JSON.stringify({ problem_id: problemId, bookmarked: item.bookmarked }),
        });
    } catch (err) {
        console.error("Failed to save bookmark state:", err);
    }
};

document.addEventListener("DOMContentLoaded", () => {
    loadDsaSheet();
});