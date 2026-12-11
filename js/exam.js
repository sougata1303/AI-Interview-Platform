const BACKEND_ORIGIN = "http://127.0.0.1:5000";
const EXAM_API = `${BACKEND_ORIGIN}/api/exam`;

let questions = [];
let userAnswers = {};
let currentIndex = 0;
let timerInterval = null;
let elapsedSeconds = 0;
let lastReviewResults = [];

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

function renderDiagramBlock(imageUrl) {
    if (!imageUrl) return "";
    const fullSrc = imageUrl.startsWith("http") ? imageUrl : `${BACKEND_ORIGIN}${imageUrl}`;
    return `
        <div class="q-diagram-box">
            <img src="${escapeHtml(fullSrc)}" alt="Question Diagram" class="q-diagram-img" loading="lazy">
        </div>`;
}

function formatQuestionBody(rawText) {
    const lines = String(rawText ?? "").split("\n");
    let htmlOut = "";
    let tableRows = [];

    function flushTable() {
        if (!tableRows.length) return;
        const parsed = tableRows
            .filter((r) => !/^\|?[\s\-:|]+\|?$/.test(r.trim()))
            .map((r) =>
                r
                    .replace(/^\|/, "")
                    .replace(/\|$/, "")
                    .split("|")
                    .map((c) => c.trim())
            );
        if (parsed.length) {
            htmlOut += `<div class="q-table-wrap"><table class="q-table"><thead><tr>`;
            parsed[0].forEach((h) => {
                htmlOut += `<th>${escapeHtml(h)}</th>`;
            });
            htmlOut += `</tr></thead><tbody>`;
            parsed.slice(1).forEach((row) => {
                htmlOut += `<tr>${row.map((c) => `<td>${escapeHtml(c)}</td>`).join("")}</tr>`;
            });
            htmlOut += `</tbody></table></div>`;
        }
        tableRows = [];
    }

    lines.forEach((line) => {
        if (line.includes("|") && line.trim().split("|").length >= 3) {
            tableRows.push(line);
        } else {
            flushTable();
            if (line.trim()) {
                htmlOut += `<p>${escapeHtml(line)}</p>`;
            }
        }
    });
    flushTable();
    return htmlOut || `<p>${escapeHtml(rawText)}</p>`;
}

async function loadExamMeta() {
    const token = getToken();
    const subject = document.getElementById("subjectSelect")?.value || "DBMS";
    if (!token) return;

    showSetupError("");

    try {
        const res = await fetch(`${EXAM_API}/meta?subject=${encodeURIComponent(subject)}`, {
            headers: { Authorization: `Bearer ${token}` },
        });
        if (!res.ok) return;
        const data = await res.json();

        const badge = document.getElementById("questionBankBadge");
        if (badge) {
            const label = subject === "ALL" ? "Total" : data.subject;
            badge.innerHTML = `<i class="fa-solid fa-database"></i> ${data.total_available} ${escapeHtml(label)} Questions Ready`;
        }

        const topicSelect = document.getElementById("topicSelect");
        if (topicSelect) {
            const opts = [`<option value="ALL">All Chapters (${data.total_available} Questions)</option>`];
            if (data.weak_topics && data.weak_topics.length) {
                opts.push(`<option value="WEAK">Weak Chapters Drill (${data.weak_topics.length} Chapters)</option>`);
            }
            (data.topics || []).forEach((t) => {
                opts.push(`<option value="${escapeHtml(t.topic)}">${escapeHtml(t.topic)} (${t.count})</option>`);
            });
            topicSelect.innerHTML = opts.join("");
        }

        const weakBox = document.getElementById("weakAlertBox");
        const weakText = document.getElementById("weakTopicsText");
        if (weakBox && weakText) {
            if (data.weak_topics && data.weak_topics.length) {
                weakText.textContent = " " + data.weak_topics.join(", ");
                weakBox.style.display = "flex";
            } else {
                weakBox.style.display = "none";
            }
        }
    } catch (err) {
        console.error("Failed to load exam metadata:", err);
    }
}

async function loadExamHistory() {
    const token = getToken();
    const container = document.getElementById("historyContainer");
    if (!token || !container) return;

    try {
        const res = await fetch(`${EXAM_API}/history`, {
            headers: { Authorization: `Bearer ${token}` },
        });
        if (!res.ok) return;
        const data = await res.json();
        const list = data.history || [];

        if (!list.length) {
            container.innerHTML = `<p class="muted-note">No exam attempts recorded yet.</p>`;
            return;
        }

        container.innerHTML = list
            .map((item) => {
                const lowClass = Number(item.accuracy) < 60 ? "low" : "";
                return `
                <div class="history-item">
                    <div>
                        <div style="font-size:0.88rem;font-weight:700;">${escapeHtml(item.topic)}</div>
                        <div style="font-size:0.76rem;color:var(--text-muted);">
                            ${escapeHtml(item.subject)} • ${item.score}/${item.total} correct
                        </div>
                    </div>
                    <span class="history-score ${lowClass}">${item.accuracy}%</span>
                </div>`;
            })
            .join("");
    } catch (err) {
        console.error("Failed to load exam history:", err);
    }
}

function showSetupError(msg) {
    const errEl = document.getElementById("setupError");
    if (!errEl) return;
    errEl.textContent = msg;
    errEl.style.display = msg ? "block" : "none";
}

function startWeakDrill() {
    const topicSelect = document.getElementById("topicSelect");
    if (topicSelect) {
        if (![...topicSelect.options].some((o) => o.value === "WEAK")) {
            const opt = document.createElement("option");
            opt.value = "WEAK";
            opt.textContent = "Weak Chapters Drill";
            topicSelect.appendChild(opt);
        }
        topicSelect.value = "WEAK";
    }
    startExam();
}

async function startExam() {
    showSetupError("");
    const token = getToken();
    if (!token) {
        showSetupError("Please log in first to take a practice exam.");
        return;
    }

    const subject = document.getElementById("subjectSelect").value;
    const topic = document.getElementById("topicSelect").value;
    const difficulty = document.getElementById("difficultySelect").value;
    const limit = document.getElementById("limitSelect").value;
    const startBtn = document.getElementById("startExamBtn");

    startBtn.disabled = true;
    startBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Loading Questions...`;

    try {
        const params = new URLSearchParams({ subject, topic, difficulty, limit });
        const res = await fetch(`${EXAM_API}/questions?${params.toString()}`, {
            headers: { Authorization: `Bearer ${token}` },
        });
        const data = await res.json();

        if (!res.ok || !data.questions || !data.questions.length) {
            showSetupError(data.error || "No questions matched that filter. Try 'All Chapters' or 'Mixed' difficulty.");
            return;
        }

        questions = data.questions;
        userAnswers = {};
        currentIndex = 0;
        elapsedSeconds = 0;

        document.getElementById("setupView").style.display = "none";
        document.getElementById("resultsView").style.display = "none";
        document.getElementById("quizView").style.display = "block";

        startTimer();
        renderQuestion();
    } catch (err) {
        showSetupError("Could not connect to the Flask server on port 5000.");
    } finally {
        startBtn.disabled = false;
        startBtn.innerHTML = `<i class="fa-solid fa-play"></i> Start Practice Test`;
    }
}

function startTimer() {
    clearInterval(timerInterval);
    const display = document.getElementById("timerDisplay");
    timerInterval = setInterval(() => {
        elapsedSeconds += 1;
        const mins = String(Math.floor(elapsedSeconds / 60)).padStart(2, "0");
        const secs = String(elapsedSeconds % 60).padStart(2, "0");
        if (display) display.textContent = `${mins}:${secs}`;
    }, 1000);
}

function renderQuestion() {
    const q = questions[currentIndex];
    if (!q) return;

    document.getElementById("quizTopicBadge").textContent = `${q.subject || "DBMS"} • ${q.topic_tag || "General"}`;
    document.getElementById("quizDiffBadge").textContent = q.difficulty || "Medium";
    document.getElementById("quizProgressText").textContent = `Question ${currentIndex + 1} of ${questions.length}`;
    document.getElementById("qNumberLabel").textContent = `Q${currentIndex + 1}.`;

    const chosen = userAnswers[q.id];
    const stateEl = document.getElementById("qAnsweredState");
    stateEl.textContent = chosen !== undefined ? "Answered" : "Unanswered";
    stateEl.style.color = chosen !== undefined ? "var(--teal-dark)" : "var(--text-muted)";

    document.getElementById("questionBody").innerHTML =
        formatQuestionBody(q.question_text) + renderDiagramBlock(q.image_url);

    const letters = ["A", "B", "C", "D", "E"];
    document.getElementById("optionsContainer").innerHTML = (q.options || [])
        .map((optText, idx) => {
            const isSelected = chosen === idx ? "selected" : "";
            return `
            <button type="button" class="option-btn ${isSelected}" onclick="selectOption(${idx})">
                <span class="opt-letter">${letters[idx] || idx + 1}</span>
                <span>${escapeHtml(optText)}</span>
            </button>`;
        })
        .join("");

    document.getElementById("prevBtn").disabled = currentIndex === 0;
    const nextBtn = document.getElementById("nextBtn");
    nextBtn.innerHTML =
        currentIndex === questions.length - 1
            ? `Review &amp; Submit <i class="fa-solid fa-check"></i>`
            : `Next <i class="fa-solid fa-arrow-right"></i>`;

    renderPalette();
}

function renderPalette() {
    const grid = document.getElementById("paletteGrid");
    if (!grid) return;
    grid.innerHTML = questions
        .map((q, idx) => {
            const isAnswered = userAnswers[q.id] !== undefined ? "answered" : "";
            const isCurrent = idx === currentIndex ? "current" : "";
            return `<button type="button" class="pal-btn ${isAnswered} ${isCurrent}" onclick="jumpToQuestion(${idx})">${idx + 1}</button>`;
        })
        .join("");
}

window.selectOption = function (idx) {
    const q = questions[currentIndex];
    if (!q) return;
    userAnswers[q.id] = idx;
    renderQuestion();
};

window.clearCurrentAnswer = function () {
    const q = questions[currentIndex];
    if (!q) return;
    delete userAnswers[q.id];
    renderQuestion();
};

window.prevQuestion = function () {
    if (currentIndex > 0) {
        currentIndex -= 1;
        renderQuestion();
    }
};

window.nextQuestion = function () {
    if (currentIndex < questions.length - 1) {
        currentIndex += 1;
        renderQuestion();
    } else {
        submitExam();
    }
};

window.jumpToQuestion = function (idx) {
    currentIndex = idx;
    renderQuestion();
};

window.confirmQuitExam = function () {
    if (confirm("Exit the active test? Your current progress will not be saved.")) {
        clearInterval(timerInterval);
        resetToSetup();
    }
};

window.resetToSetup = function () {
    clearInterval(timerInterval);
    document.getElementById("quizView").style.display = "none";
    document.getElementById("resultsView").style.display = "none";
    document.getElementById("setupView").style.display = "grid";
    loadExamMeta();
    loadExamHistory();
};

async function submitExam() {
    const token = getToken();
    const submitBtn = document.getElementById("submitExamBtn");
    clearInterval(timerInterval);

    const answersPayload = questions.map((q) => ({
        question_id: q.id,
        selected_option: userAnswers[q.id] !== undefined ? userAnswers[q.id] : null,
    }));

    const subject = document.getElementById("subjectSelect").value;
    const topicSelect = document.getElementById("topicSelect");
    const topicLabel = topicSelect.options[topicSelect.selectedIndex]?.text || "Mixed Topics";

    submitBtn.disabled = true;
    submitBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Grading...`;

    try {
        const res = await fetch(`${EXAM_API}/submit`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${token}`,
            },
            body: JSON.stringify({
                subject,
                topic: topicLabel,
                time_taken_seconds: elapsedSeconds,
                answers: answersPayload,
            }),
        });
        const data = await res.json();

        if (!res.ok) {
            alert(data.error || "Failed to submit exam.");
            return;
        }

        renderResults(data);
    } catch (err) {
        alert("Network error while submitting exam.");
    } finally {
        submitBtn.disabled = false;
        submitBtn.innerHTML = `<i class="fa-solid fa-paper-plane"></i> Submit Test`;
    }
}

function renderResults(data) {
    document.getElementById("quizView").style.display = "none";
    document.getElementById("setupView").style.display = "none";
    document.getElementById("resultsView").style.display = "block";

    const acc = Number(data.accuracy || 0);
    document.getElementById("resultAccuracy").textContent = `${acc}%`;
    document.getElementById("resultFraction").textContent = `${data.score} / ${data.total}`;
    document.getElementById("resultSubjectBadge").textContent = data.subject || "Exam";

    const ring = document.getElementById("resultScoreRing");
    ring.className = `score-ring ${acc >= 75 ? "" : acc >= 50 ? "mid" : "low"}`;

    const mins = Math.floor(elapsedSeconds / 60);
    const secs = elapsedSeconds % 60;
    document.getElementById("resultTimeBadge").innerHTML = `<i class="fa-regular fa-clock"></i> ${mins}m ${secs}s`;
    document.getElementById("aiAdviceText").textContent = data.ai_advice || "";

    const retryWeakBtn = document.getElementById("retryWeakBtn");
    if (retryWeakBtn) {
        retryWeakBtn.style.display = data.weak_topics && data.weak_topics.length ? "inline-flex" : "none";
    }

    const bdList = document.getElementById("topicBreakdownList");
    bdList.innerHTML = (data.topic_breakdown || [])
        .map((t) => {
            const isWeak = Number(t.accuracy) < 60;
            return `
            <div class="bd-card">
                <div class="bd-top">
                    <span>${escapeHtml(t.topic)}</span>
                    <span>${t.correct}/${t.total} (${t.accuracy}%)</span>
                </div>
                <div class="bd-track">
                    <div class="bd-fill ${isWeak ? "weak" : ""}" style="width:${t.accuracy}%"></div>
                </div>
            </div>`;
        })
        .join("");

    lastReviewResults = data.results || [];
    renderReviewCards("ALL");
}

window.filterReview = function (mode, btn) {
    document.querySelectorAll(".filter-btn").forEach((b) => b.classList.remove("active"));
    if (btn) btn.classList.add("active");
    renderReviewCards(mode);
};

function renderReviewCards(mode) {
    const letters = ["A", "B", "C", "D", "E"];
    const items =
        mode === "WRONG"
            ? lastReviewResults.filter((r) => !r.is_correct)
            : lastReviewResults;

    const container = document.getElementById("reviewContainer");
    if (!items.length) {
        container.innerHTML = `<p class="muted-note" style="color:var(--teal-dark);">No incorrect answers to review — clean sweep!</p>`;
        return;
    }

    container.innerHTML = items
        .map((r) => {
            const optsHtml = (r.options || [])
                .map((opt, oIdx) => {
                    let cls = "rev-opt";
                    let tag = "";
                    if (oIdx === r.correct_answer) {
                        cls += " correct-ans";
                        tag = " ✓ Correct";
                    } else if (oIdx === r.selected_option && !r.is_correct) {
                        cls += " wrong-ans";
                        tag = " ✗ Your Choice";
                    }
                    return `<div class="${cls}"><strong>${letters[oIdx] || oIdx + 1}.</strong> ${escapeHtml(opt)}${tag}</div>`;
                })
                .join("");

            return `
            <div class="review-item ${r.is_correct ? "" : "wrong"}">
                <div class="rev-head">
                    <span class="tag-pill">${escapeHtml(r.topic_tag)} • ${escapeHtml(r.difficulty)}</span>
                    <span class="rev-status ${r.is_correct ? "ok" : "bad"}">
                        ${r.is_correct ? "Correct" : r.selected_option === null ? "Skipped" : "Incorrect"}
                    </span>
                </div>
                <div class="question-body">${formatQuestionBody(r.question_text)}${renderDiagramBlock(r.image_url)}</div>
                <div>${optsHtml}</div>
                ${
                    r.explanation
                        ? `<div class="explanation-box"><strong>Solution:</strong> ${escapeHtml(r.explanation)}</div>`
                        : ""
                }
            </div>`;
        })
        .join("");
}

document.addEventListener("DOMContentLoaded", () => {
    loadExamMeta();
    loadExamHistory();
});