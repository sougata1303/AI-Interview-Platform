// js/profile-dropdown.js — Topbar Profile Popover Controller
(function () {
    const READINESS_STATES = [
        "Ready to interview",
        "Deep focus mode",
        "Open to placements",
        "Practicing PYQs"
    ];

    const $ = id => document.getElementById(id);

    function getInitials(name) {
        return (name || "U")
            .split(" ")
            .filter(Boolean)
            .map(w => w[0].toUpperCase())
            .slice(0, 2)
            .join("") || "U";
    }

    function syncIdentityAndPhoto() {
        const name = localStorage.getItem("userName") || "User";
        const initials = getInitials(name);
        let photo = null;
        try { photo = localStorage.getItem("currentProfilePhoto"); } catch (e) {}

        if ($("popoverUserName")) $("popoverUserName").textContent = name;

        ["topbarAvatar", "sidebarAvatar", "popoverAvatar"].forEach(id => {
            const el = $(id);
            if (!el) return;
            el.textContent = initials;
            el.classList.toggle("has-photo", !!photo);
            el.style.backgroundImage = photo ? `url("${photo}")` : "";
        });

        const savedStatus = localStorage.getItem("studyplanner_readiness") || READINESS_STATES[0];
        if ($("popoverReadinessText")) $("popoverReadinessText").textContent = savedStatus;
    }

    function syncThemeRow() {
        const isDark = (localStorage.getItem("studyplanner_theme") === "dark");
        const icon = $("popoverThemeIcon");
        const label = $("popoverThemeLabel");
        const pill = $("popoverThemePill");

        if (icon) icon.className = isDark ? "fa-regular fa-moon" : "fa-regular fa-sun";
        if (label) label.textContent = isDark ? "Theme: Dark Mode" : "Theme: Warm Cream";
        if (pill) {
            pill.innerHTML = isDark
                ? `<i class="fa-regular fa-sun"></i> Warm Cream`
                : `<i class="fa-regular fa-moon"></i> Dark`;
        }
    }

    function openPopover() {
        const popover = $("profilePopover");
        const btn = $("topbarAvatarBtn");
        if (!popover || !btn) return;
        syncIdentityAndPhoto();
        syncThemeRow();
        popover.hidden = false;
        btn.setAttribute("aria-expanded", "true");
    }

    function closePopover() {
        const popover = $("profilePopover");
        const btn = $("topbarAvatarBtn");
        if (!popover || !btn) return;
        popover.hidden = true;
        btn.setAttribute("aria-expanded", "false");
    }

    function switchTab(targetName) {
        const navLink = document.querySelector(`.nav-item[data-target="${targetName}"]`);
        if (navLink) navLink.click();
        closePopover();
    }

    async function checkBackendStatus() {
        const badge = $("backendStatusBadge");
        if (!badge) return;
        try {
            const token = localStorage.getItem("token");
            const res = await fetch("http://127.0.0.1:5000/api/auth/me", {
                headers: token ? { Authorization: `Bearer ${token}` } : {}
            });
            if (res.ok || res.status === 401) {
                badge.textContent = "● Online";
                badge.classList.remove("offline");
            } else {
                badge.textContent = "● Degraded";
                badge.classList.add("offline");
            }
        } catch (e) {
            badge.textContent = "● Offline";
            badge.classList.add("offline");
        }
    }

    document.addEventListener("DOMContentLoaded", () => {
        const triggerBtn = $("topbarAvatarBtn");
        const popover = $("profilePopover");
        if (!triggerBtn || !popover) return;

        syncIdentityAndPhoto();
        syncThemeRow();
        checkBackendStatus();

        // Toggle popover on topbar avatar click
        triggerBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            popover.hidden ? openPopover() : closePopover();
        });

        // Close on outside click or Escape key
        document.addEventListener("click", (e) => {
            if (!popover.hidden && !popover.contains(e.target) && !triggerBtn.contains(e.target)) {
                closePopover();
            }
        });
        document.addEventListener("keydown", (e) => {
            if (e.key === "Escape" && !popover.hidden) closePopover();
        });

        // Cycle readiness status when clicking "Change"
        const changeBtn = $("changeReadinessBtn");
        if (changeBtn) {
            changeBtn.addEventListener("click", (e) => {
                e.stopPropagation();
                const current = localStorage.getItem("studyplanner_readiness") || READINESS_STATES[0];
                const next = READINESS_STATES[(READINESS_STATES.indexOf(current) + 1) % READINESS_STATES.length];
                localStorage.setItem("studyplanner_readiness", next);
                if ($("popoverReadinessText")) $("popoverReadinessText").textContent = next;
            });
        }

        // Toggle Warm Cream / Dark Mode directly from the popover
        const themeBtn = $("popoverThemeToggle");
        if (themeBtn) {
            themeBtn.addEventListener("click", (e) => {
                e.stopPropagation();
                const nextMode = localStorage.getItem("studyplanner_theme") === "dark" ? "light" : "dark";
                if (typeof window.setAppTheme === "function") {
                    window.setAppTheme(nextMode);
                }
                syncThemeRow();
            });
        }

        // Route menu items
        popover.querySelectorAll("[data-popover-action]").forEach(btn => {
            btn.addEventListener("click", () => {
                const action = btn.dataset.popoverAction;
                if (action === "edit-profile" || action === "settings") {
                    switchTab("profile");
                } else if (action === "start-interview") {
                    switchTab("ai-interview");
                } else if (action === "notifications") {
                    const dot = $("notifUnreadDot");
                    if (dot) dot.hidden = true;
                    closePopover();
                    alert("You're all caught up! Complete a 25-minute Focus Session to keep your streak going.");
                } else if (action === "help") {
                    closePopover();
                    alert("StudyPlanner Shortcuts:\n• ⌘K — Global topic & problem search\n• Focus Timer — Logs study hours for ML weak-subject predictions\n• Profile — Set target company, role & theme");
                } else if (action === "status") {
                    checkBackendStatus();
                } else if (action === "logout") {
                    try { localStorage.removeItem("currentProfilePhoto"); } catch (e) {}
                    const logoutBtn = $("logoutBtn");
                    if (logoutBtn) {
                        logoutBtn.click();
                    } else {
                        localStorage.removeItem("token");
                        window.location.href = "login.html";
                    }
                }
            });
        });

        // Stay synced if profile.html updates photo, name, or theme in another frame
        window.addEventListener("storage", () => {
            syncIdentityAndPhoto();
            syncThemeRow();
        });
    });
})();