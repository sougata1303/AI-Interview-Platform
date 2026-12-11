const questions = {
    easy: [
        "What is HTML?",
        "What is CSS?",
        "What is JavaScript?"
    ],
    medium: [
        "Explain the DOM.",
        "What is Event Bubbling?",
        "Explain API Integration."
    ],
    hard: [
        "Explain Virtual DOM.",
        "Authentication vs Authorization?",
        "How does React State Management work?"
    ]
};

let currentQuestions = [];
let currentIndex = 0;
let totalScore = 0;
let isCompleted = false;

function escapeHtml(str) {
    return String(str ?? "").replace(/[&<>"']/g, m => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    }[m]));
}

function setSelectValue(selectEl, value) {
    if (!selectEl || !value) return;
    const exists = Array.from(selectEl.options).some(opt => opt.value === value);
    if (!exists) {
        const opt = document.createElement("option");
        opt.value = value;
        opt.textContent = value;
        selectEl.appendChild(opt);
    }
    selectEl.value = value;
}

function startInterview() {
    const company = document.getElementById("company").value;
    const role = document.getElementById("role").value;
    const difficulty = document.getElementById("difficulty").value.toLowerCase();

    currentQuestions = questions[difficulty] || questions.easy;
    currentIndex = 0;
    totalScore = 0;
    isCompleted = false;

    document.getElementById("question").textContent = currentQuestions[currentIndex];
    document.getElementById("feedback").textContent =
        `Session started for ${company} (${role} • ${difficulty.toUpperCase()}). Answer the question above and click Submit Answer.`;
    document.getElementById("answer").value = "";

    const submitBtn = document.getElementById("submitAnswerBtn");
    if (submitBtn) submitBtn.disabled = false;

    updateProgress();
}

function checkAnswer() {
    if (currentQuestions.length === 0) {
        document.getElementById("feedback").textContent =
            "Click Start Interview above to load your first question.";
        return;
    }

    if (isCompleted) {
        document.getElementById("feedback").textContent =
            "This session is already complete. Click Restart Interview to start a new round.";
        return;
    }

    const answerInput = document.getElementById("answer");
    const answer = answerInput.value.trim();

    if (!answer) {
        document.getElementById("feedback").textContent =
            "Please type your answer before submitting.";
        answerInput.focus();
        return;
    }

    let score = 0;
    let remark = "";

    if (answer.length < 20) {
        score = 3;
        remark = "Too brief — try adding a clear definition and a practical example.";
    } else if (answer.length < 60) {
        score = 6;
        remark = "Good start — expanding on edge cases or real-world usage will strengthen it.";
    } else {
        score = 9;
        remark = "Strong, detailed explanation with solid structure.";
    }

    totalScore += score;
    currentIndex++;

    updateProgress();
    answerInput.value = "";

    if (currentIndex < currentQuestions.length) {
        document.getElementById("question").textContent = currentQuestions[currentIndex];
        document.getElementById("feedback").textContent =
            `Question ${currentIndex} scored ${score}/10 — ${remark}`;
    } else {
        isCompleted = true;
        const finalScore = (totalScore / currentQuestions.length).toFixed(1);

        document.getElementById("question").textContent = "Interview Completed 🎉";
        document.getElementById("feedback").innerHTML =
            `<strong>Final Score: ${escapeHtml(finalScore)} / 10</strong> (Total Points: ${totalScore})<br><br>Great job completing the interview. Review your responses or click Restart Interview to practice another round.`;

        document.getElementById("progress-fill").style.width = "100%";

        const submitBtn = document.getElementById("submitAnswerBtn");
        if (submitBtn) submitBtn.disabled = true;
    }
}

function updateProgress() {
    const total = currentQuestions.length;
    if (total === 0) return;

    const percentage = (currentIndex / total) * 100;

    document.getElementById("question-count").textContent =
        `Question ${Math.min(currentIndex + 1, total)}/${total}`;
    document.getElementById("current-score").textContent = `Score: ${totalScore}`;
    document.getElementById("progress-fill").style.width = `${percentage}%`;
}

function restartInterview() {
    currentQuestions = [];
    currentIndex = 0;
    totalScore = 0;
    isCompleted = false;

    document.getElementById("question").textContent = "Your interview question will appear here.";
    document.getElementById("feedback").textContent = "Feedback and score will appear here.";
    document.getElementById("answer").value = "";
    document.getElementById("question-count").textContent = "Question 0/0";
    document.getElementById("current-score").textContent = "Score: 0";
    document.getElementById("progress-fill").style.width = "0%";

    const submitBtn = document.getElementById("submitAnswerBtn");
    if (submitBtn) submitBtn.disabled = false;
}

window.startInterview = startInterview;
window.checkAnswer = checkAnswer;
window.restartInterview = restartInterview;

document.addEventListener("DOMContentLoaded", () => {
    const savedCompany = localStorage.getItem("userCompany");
    const savedRole = localStorage.getItem("userRole");

    setSelectValue(document.getElementById("company"), savedCompany);
    setSelectValue(document.getElementById("role"), savedRole);
});