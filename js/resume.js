const API_BASE = "http://127.0.0.1:5000/api/resume";
let activeReportId = null;
let historyCache = [];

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

function setStatusBadge(text, stateClass) {
    const badge = document.getElementById("analysisStatusBadge");
    if (!badge) return;
    badge.textContent = text;
    badge.className = `status-badge${stateClass ? ` ${stateClass}` : ""}`;
}

function renderReport(data) {
    const resultEl = document.getElementById("result");
    const exportBtn = document.getElementById("exportPdfBtn");
    resultEl.classList.remove("placeholder");

    activeReportId = data.id || null;
    if (exportBtn) {
        exportBtn.style.display = activeReportId ? "inline-flex" : "none";
    }

    const score = Math.round(Number(data.ats_score ?? data.ATS_score ?? 0));
    const circleClass = score >= 80 ? "" : score >= 60 ? "mid" : "low";
    const cs = data.component_scores || {};
    const svd = data.skill_validation_details || {};
    const jd = data.jd_comparison || data.jd_match_analysis;
    const issues = data.detailed_feedback || [];
    const strengths = data.strengths || [];
    const upgrades = data.bullet_upgrades || [];
    const probes = data.interview_probe_questions || [];

    const components = [
        ["Formatting", cs.formatting ?? 0, 20],
        ["Keywords & Skills", cs.keywords ?? 0, 25],
        ["Content Quality", cs.content ?? 0, 25],
        ["Skill Validation", cs.skill_validation ?? 0, 15],
        ["ATS Compatibility", cs.ats_compatibility ?? 0, 15],
    ];

    const barsHtml = components
        .map(([label, val, max]) => {
            const pct = Math.min(100, Math.max(0, Math.round((Number(val) / max) * 100)));
            return `
            <div class="comp-row">
                <span><strong>${escapeHtml(label)}</strong></span>
                <div class="comp-track"><div class="comp-fill" style="width:${pct}%"></div></div>
                <span class="comp-score">${Number(val).toFixed(0)}/${max}</span>
            </div>`;
        })
        .join("");

    const validatedList = svd.validated || [];
    const unvalidatedList = svd.unvalidated || [];

    const validatedHtml = validatedList.length
        ? validatedList
              .map(
                  (v) => `
                <div class="skill-proof-item">
                    <strong>${escapeHtml(v.skill)}</strong>
                    <div style="font-size:0.77rem;color:var(--teal-dark);margin-top:2px;">
                        Proven in: ${escapeHtml((v.projects || []).join(", "))}
                    </div>
                </div>`
              )
              .join("")
        : `<p class="muted-note">No skills matched against project or internship descriptions.</p>`;

    const unvalidatedHtml = unvalidatedList.length
        ? `<div class="chips-wrap">${unvalidatedList
              .map((s) => `<span class="chip-warn">${escapeHtml(s)}</span>`)
              .join("")}</div>`
        : `<p class="muted-note" style="color:var(--teal-dark);">Every listed skill is backed by project or work evidence.</p>`;

    const jdSectionHtml = jd
        ? `
        <div class="section-block">
            <h3>
                <span>Job Description Match Analysis</span>
                <span class="tag-pill">${jd.match_percentage ?? 0}% Match • ${Math.round((Number(jd.semantic_similarity) || 0) * 100)}% Semantic</span>
            </h3>
            <div class="two-col">
                <div>
                    <p style="font-size:0.78rem;font-weight:700;color:var(--teal-dark);margin-bottom:6px;">MATCHED KEYWORDS</p>
                    <div class="chips-wrap">
                        ${(jd.matched_keywords || []).map((k) => `<span class="chip-ok">${escapeHtml(k)}</span>`).join("") || `<span class="muted-note">None</span>`}
                    </div>
                </div>
                <div>
                    <p style="font-size:0.78rem;font-weight:700;color:var(--danger);margin-bottom:6px;">MISSING JD KEYWORDS &amp; SKILLS GAP</p>
                    <div class="chips-wrap">
                        ${(jd.missing_keywords || []).map((k) => `<span class="chip-warn">+ ${escapeHtml(k)}</span>`).join("")}
                        ${(jd.skills_gap || []).map((k) => `<span class="chip-amber">${escapeHtml(k)}</span>`).join("")}
                    </div>
                </div>
            </div>
        </div>`
        : "";

    const issuesHtml = issues.length
        ? issues
              .map((iss) => {
                  const sev = (iss.severity_level || "Moderate").toLowerCase();
                  const sevClass = sev === "high" ? "sev-high" : sev === "low" ? "sev-low" : "";
                  const steps = (iss.action_items || []).map((st) => `<li>${escapeHtml(st)}</li>`).join("");
                  return `
                  <div class="issue-card ${sevClass}">
                      <div class="issue-top">
                          <strong>${escapeHtml(iss.issue_title)}</strong>
                          <span class="sev-badge ${sev}">${escapeHtml(iss.severity_level)} • ${escapeHtml(iss.ats_impact || "")}</span>
                      </div>
                      <p style="font-size:0.84rem;">${escapeHtml(iss.explanation)}</p>
                      <div class="issue-fix-box"><strong>How to Fix:</strong> ${escapeHtml(iss.how_to_fix)}</div>
                      ${steps ? `<ul class="issue-steps">${steps}</ul>` : ""}
                  </div>`;
              })
              .join("")
        : `<p class="muted-note" style="color:var(--teal-dark);">No structural or content blockers found.</p>`;

    const upgradesHtml = upgrades.length
        ? upgrades
              .map(
                  (u, idx) => `
                <div class="rewrite-box">
                    <div class="rewrite-old">${escapeHtml(u.original)}</div>
                    <div class="rewrite-new" id="xyzBullet-${idx}">${escapeHtml(u.improved)}</div>
                    <div class="rewrite-foot">
                        <span class="rewrite-why">${escapeHtml(u.reason)}</span>
                        <button type="button" class="copy-btn" onclick="copyBullet(${idx}, this)">Copy XYZ Bullet</button>
                    </div>
                </div>`
              )
              .join("")
        : `<p class="muted-note">No bullet rewrites needed.</p>`;

    const probesHtml = probes.length
        ? probes.map((q, i) => `<div class="probe-q"><strong>Q${i + 1}:</strong> ${escapeHtml(q)}</div>`).join("")
        : "";

    resultEl.innerHTML = `
        <div class="score-hero-card">
            <div class="score-circle ${circleClass}">
                <span class="score-big">${score}</span>
                <span class="score-denom">/ 100</span>
            </div>
            <div class="hero-meta">
                <div class="hero-tags">
                    <span class="tag-pill">${escapeHtml(data.target_role || "Software Engineer")} • ${escapeHtml(data.target_company || "")}</span>
                    ${data.estimated_improvement ? `<span class="tag-pill tag-boost">+${data.estimated_improvement} pts potential gain</span>` : ""}
                </div>
                <p style="font-size:0.9rem;font-weight:500;">${escapeHtml(data.interpretation || "")}</p>
            </div>
        </div>

        <div class="section-block">
            <h3>5-Component ATS Breakdown</h3>
            ${barsHtml}
        </div>

        <div class="section-block">
            <h3>
                <span>Skill Validation (${svd.validated_count ?? 0}/${svd.total ?? 0} Proven — ${svd.validation_pct ?? 0}%)</span>
            </h3>
            <div class="two-col">
                <div>
                    <p style="font-size:0.78rem;font-weight:700;color:var(--teal-dark);margin-bottom:8px;">PROVEN IN PROJECTS / EXPERIENCE</p>
                    ${validatedHtml}
                </div>
                <div>
                    <p style="font-size:0.78rem;font-weight:700;color:var(--danger);margin-bottom:8px;">SKILLS LIST ONLY (NEED EVIDENCE)</p>
                    ${unvalidatedHtml}
                </div>
            </div>
        </div>

        ${jdSectionHtml}

        <div class="section-block">
            <h3>Prioritized Issues &amp; Action Checklist (${issues.length})</h3>
            ${issuesHtml}
        </div>

        <div class="section-block">
            <h3>XYZ Impact Bullet Upgrades</h3>
            ${upgradesHtml}
        </div>

        <div class="two-col">
            <div class="section-block">
                <h3>Detected Strengths</h3>
                <ul class="issue-steps" style="color:var(--text-primary);">
                    ${strengths.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}
                </ul>
            </div>
            <div class="section-block">
                <h3>Recruiter Interview Probe Questions</h3>
                ${probesHtml}
            </div>
        </div>
    `;
}

window.copyBullet = function (idx, btn) {
    const txt = document.getElementById(`xyzBullet-${idx}`)?.textContent || "";
    navigator.clipboard.writeText(txt).then(() => {
        const old = btn.textContent;
        btn.textContent = "Copied!";
        setTimeout(() => (btn.textContent = old), 1400);
    });
};

window.openPrintableReport = async function () {
    if (!activeReportId) return;
    const token = getToken();
    try {
        const res = await fetch(`${API_BASE}/report/${activeReportId}`, {
            headers: { Authorization: `Bearer ${token}` },
        });
        if (!res.ok) return;
        const htmlStr = await res.text();
        const win = window.open("", "_blank");
        if (win) {
            win.document.open();
            win.document.write(htmlStr);
            win.document.close();
        }
    } catch (err) {
        console.error("Report open failed:", err);
    }
};

async function loadHistory() {
    const token = getToken();
    const listEl = document.getElementById("historyList");
    if (!token || !listEl) return;

    try {
        const res = await fetch(`${API_BASE}/history`, {
            headers: { Authorization: `Bearer ${token}` },
        });
        if (!res.ok) return;
        const data = await res.json();
        historyCache = data.history || [];

        if (!historyCache.length) {
            listEl.innerHTML = `<p class="muted-note">No saved resume reports yet.</p>`;
            return;
        }

        listEl.innerHTML = historyCache
            .map(
                (item, idx) => `
                <div class="history-item" onclick="selectHistoryItem(${idx})">
                    <div>
                        <div style="font-size:0.86rem;font-weight:700;">${escapeHtml(item.target_role)}</div>
                        <div style="font-size:0.76rem;color:var(--text-muted);">${escapeHtml(item.filename)}</div>
                    </div>
                    <div class="history-right">
                        <span class="tag-pill">${Math.round(Number(item.ats_score))}%</span>
                        <button type="button" class="del-btn" title="Delete" onclick="deleteHistoryItem(event, '${item.id}')">
                            <i class="fa-solid fa-trash-can"></i>
                        </button>
                    </div>
                </div>`
            )
            .join("");
    } catch (err) {
        console.error("Failed to fetch history:", err);
    }
}

window.selectHistoryItem = function (idx) {
    const entry = historyCache[idx];
    if (entry && entry.analysis_result) {
        setStatusBadge("Loaded from History", "done");
        renderReport({ ...entry.analysis_result, id: entry.id });
    }
};

window.deleteHistoryItem = async function (event, reportId) {
    event.stopPropagation();
    const token = getToken();
    try {
        const res = await fetch(`${API_BASE}/history/${reportId}`, {
            method: "DELETE",
            headers: { Authorization: `Bearer ${token}` },
        });
        if (res.ok) {
            loadHistory();
        }
    } catch (err) {
        console.error("Delete failed:", err);
    }
};

async function analyzeResume() {
    const fileInput = document.getElementById("resumeFile");
    const resultEl = document.getElementById("result");
    const analyzeBtn = document.getElementById("analyzeBtn");
    const file = fileInput && fileInput.files ? fileInput.files[0] : null;

    if (!file) {
        setStatusBadge("No File Selected", "error");
        resultEl.classList.remove("placeholder");
        resultEl.innerHTML = `<strong>Please upload a resume first.</strong> Choose a PDF, DOCX, or TXT file above to run the ATS check.`;
        return;
    }

    const token = getToken();
    if (!token) {
        setStatusBadge("Not Logged In", "error");
        resultEl.classList.remove("placeholder");
        resultEl.innerHTML = `<strong>Authentication required.</strong> Please log in first so your report can be saved.`;
        return;
    }

    const targetRole = document.getElementById("targetRole")?.value.trim() || "Software Engineer";
    const targetCompany = document.getElementById("targetCompany")?.value.trim() || "Product / MNC";
    const jobDescription = document.getElementById("jobDescription")?.value.trim() || "";

    const formData = new FormData();
    formData.append("resume", file);
    formData.append("target_role", targetRole);
    formData.append("target_company", targetCompany);
    formData.append("job_description", jobDescription);

    setStatusBadge("Analyzing...", "analyzing");
    if (analyzeBtn) {
        analyzeBtn.disabled = true;
        analyzeBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Running 5-Rubric ATS Check...`;
    }

    try {
        const response = await fetch(`${API_BASE}/analyze`, {
            method: "POST",
            headers: { Authorization: `Bearer ${token}` },
            body: formData,
        });
        const data = await response.json();

        if (!response.ok) {
            setStatusBadge("Analysis Failed", "error");
            resultEl.classList.remove("placeholder");
            resultEl.innerHTML = `<strong>Error:</strong> ${escapeHtml(data.error || "Could not analyze resume.")}`;
            return;
        }

        setStatusBadge("Analysis Complete", "done");
        renderReport(data);
        loadHistory();
    } catch (err) {
        setStatusBadge("Network Error", "error");
        resultEl.classList.remove("placeholder");
        resultEl.innerHTML = `<strong>Connection error:</strong> Make sure your Flask server is running on port 5000.`;
    } finally {
        if (analyzeBtn) {
            analyzeBtn.disabled = false;
            analyzeBtn.innerHTML = `<i class="fa-solid fa-magnifying-glass-chart"></i> Run ATS Analysis`;
        }
    }
}

window.analyzeResume = analyzeResume;

document.addEventListener("DOMContentLoaded", () => {
    const roleInput = document.getElementById("targetRole");
    const companyInput = document.getElementById("targetCompany");
    if (roleInput && localStorage.getItem("userRole")) {
        roleInput.value = localStorage.getItem("userRole");
    }
    if (companyInput && localStorage.getItem("userCompany")) {
        companyInput.value = localStorage.getItem("userCompany");
    }

    const fileInput = document.getElementById("resumeFile");
    if (fileInput) {
        fileInput.addEventListener("change", () => {
            setStatusBadge(fileInput.files[0] ? "Ready to Analyze" : "Awaiting File", "");
        });
    }

    loadHistory();
});