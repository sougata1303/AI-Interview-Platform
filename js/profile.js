const API_BASE = "http://127.0.0.1:5000/api";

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

function getInitials(name) {
    return (name || "U")
        .split(" ")
        .filter(Boolean)
        .map(word => word.charAt(0).toUpperCase())
        .slice(0, 2)
        .join("") || "U";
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

function renderProfileUI(user) {
    const name = user.name || "User";
    const email = user.email || "";
    const role = user.role || "Frontend Developer";
    const company = user.company || "Google";

    const nameEl = document.getElementById("userName");
    const emailEl = document.getElementById("userEmail");
    const roleEl = document.getElementById("userRole");
    const companyEl = document.getElementById("userCompany");
    const avatar = document.getElementById("profileAvatar");

    if (nameEl) nameEl.textContent = name;
    if (emailEl) emailEl.textContent = email;
    if (roleEl) roleEl.textContent = role;
    if (companyEl) companyEl.textContent = company;
    if (avatar) avatar.textContent = getInitials(name);

    // Sync visible form inputs with latest saved values
    const editName = document.getElementById("editName");
    const editEmail = document.getElementById("editEmail");
    if (editName) editName.value = name;
    if (editEmail) editEmail.value = email;
    setSelectValue(document.getElementById("editRole"), role);
    setSelectValue(document.getElementById("editCompany"), company);
}

function syncParentDashboard(user) {
    try {
        if (!window.parent || window.parent === window || !window.parent.document) return;
        const pDoc = window.parent.document;
        const initials = getInitials(user.name);

        const welcomeHeading = pDoc.getElementById("welcomeHeading") || pDoc.querySelector(".welcome-header h1");
        if (welcomeHeading) welcomeHeading.textContent = `Welcome, ${user.name} 👋`;

        const sidebarName = pDoc.getElementById("sidebarName");
        if (sidebarName) sidebarName.textContent = user.name;

        const sidebarEmail = pDoc.getElementById("sidebarEmail");
        if (sidebarEmail) sidebarEmail.textContent = user.email;

        const sidebarAvatar = pDoc.getElementById("sidebarAvatar");
        if (sidebarAvatar) sidebarAvatar.textContent = initials;

        const topbarAvatar = pDoc.getElementById("topbarAvatar");
        if (topbarAvatar) topbarAvatar.textContent = initials;

        const targetRoleBadge = pDoc.getElementById("targetRoleBadge");
        if (targetRoleBadge) targetRoleBadge.textContent = `${user.company} • ${user.role}`;

        const nextMockTitle = pDoc.getElementById("nextMockTitle");
        if (nextMockTitle) nextMockTitle.textContent = `${user.company} System Design`;
    } catch (err) {
        // Ignore cross-origin frame access errors if opened standalone
    }
}

async function loadProfile() {
    const cachedUser = {
        name: localStorage.getItem("userName") || "User",
        email: localStorage.getItem("userEmail") || "",
        role: localStorage.getItem("userRole") || "Frontend Developer",
        company: localStorage.getItem("userCompany") || "Google"
    };

    try {
        const res = await authFetch(`${API_BASE}/auth/me`);
        if (!res.ok) {
            renderProfileUI(cachedUser);
            return;
        }

        const data = await res.json();
        const user = data.user;

        localStorage.setItem("user", JSON.stringify(user));
        localStorage.setItem("userName", user.name);
        localStorage.setItem("userEmail", user.email);
        localStorage.setItem("userRole", user.role);
        localStorage.setItem("userCompany", user.company);

        renderProfileUI(user);
        syncParentDashboard(user);
    } catch (err) {
        if (err.message === "Session expired" || err.message === "Missing authentication token") return;
        console.error(err);
        renderProfileUI(cachedUser);
    }
}

async function loadProfileStats() {
    try {
        const res = await authFetch(`${API_BASE}/analytics/summary`);
        if (!res.ok) return;

        const data = await res.json();
        const k = data.kpis;
        if (!k) return;

        const interviewsEl = document.getElementById("statInterviews");
        const examScoreEl = document.getElementById("statExamScore");
        const codingEl = document.getElementById("statCodingAttempts");

        if (interviewsEl && typeof k.total_sessions === "number") {
            interviewsEl.textContent = k.total_sessions;
        }
        if (examScoreEl && typeof k.avg_accuracy === "number") {
            examScoreEl.textContent = `${k.avg_accuracy}%`;
        }
        if (codingEl && typeof k.solved_problems === "number") {
            codingEl.textContent = k.solved_problems;
        }
    } catch (err) {
        if (err.message === "Session expired" || err.message === "Missing authentication token") return;
        console.error("Failed to load profile stats:", err);
    }
}

function toggleEditMode(showEdit) {
    // Keep the always-editable card visible in the redesigned StudyPlanner Profile UI
    const editSection = document.getElementById("profileEdit");
    if (editSection) editSection.classList.remove("hidden");

    if (showEdit) {
        const nameEl = document.getElementById("userName");
        const emailEl = document.getElementById("userEmail");
        const roleEl = document.getElementById("userRole");
        const companyEl = document.getElementById("userCompany");

        const editName = document.getElementById("editName");
        const editEmail = document.getElementById("editEmail");
        if (editName && nameEl) editName.value = nameEl.textContent.trim();
        if (editEmail && emailEl) editEmail.value = emailEl.textContent.trim();
        if (roleEl) setSelectValue(document.getElementById("editRole"), roleEl.textContent.trim());
        if (companyEl) setSelectValue(document.getElementById("editCompany"), companyEl.textContent.trim());
    }
}

async function saveProfileChanges() {
    const editName = document.getElementById("editName");
    const editEmail = document.getElementById("editEmail");
    const editRole = document.getElementById("editRole");
    const editCompany = document.getElementById("editCompany");
    const saveBtn = document.getElementById("saveProfileBtn");

    const name = editName ? editName.value.trim() : "";
    const email = editEmail ? editEmail.value.trim().toLowerCase() : "";
    const role = editRole ? editRole.value : "Frontend Developer";
    const company = editCompany ? editCompany.value : "Google";

    if (!name || !email) {
        alert("Name and email are required fields.");
        return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        alert("Please enter a valid email address.");
        return;
    }

    if (saveBtn) {
        saveBtn.disabled = true;
        saveBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Saving...`;
    }

    try {
        const res = await authFetch(`${API_BASE}/auth/me`, {
            method: "PUT",
            body: JSON.stringify({ name, email, role, company })
        });

        const rawText = await res.text();
        let data = {};
        try {
            data = rawText ? JSON.parse(rawText) : {};
        } catch {
            throw new Error(`Unexpected server response (HTTP ${res.status}). Make sure backend server is running.`);
        }

        if (!res.ok) {
            alert(data.error || `Could not update profile (HTTP ${res.status}).`);
            return;
        }

        const user = data.user;
        localStorage.setItem("user", JSON.stringify(user));
        localStorage.setItem("userName", user.name);
        localStorage.setItem("userEmail", user.email);
        localStorage.setItem("userRole", user.role);
        localStorage.setItem("userCompany", user.company);

        renderProfileUI(user);
        syncParentDashboard(user);
    } catch (err) {
        if (err.message === "Session expired" || err.message === "Missing authentication token") return;
        console.error("Save profile error:", err);
        alert(
            err instanceof TypeError
                ? "Cannot reach backend at http://127.0.0.1:5000. Check that your server is running."
                : err.message
        );
    } finally {
        if (saveBtn) {
            saveBtn.disabled = false;
            saveBtn.textContent = "Save Changes";
        }
    }
}

window.toggleEditMode = toggleEditMode;
window.saveProfileChanges = saveProfileChanges;

document.addEventListener("DOMContentLoaded", () => {
    loadProfile();
    loadProfileStats();
});