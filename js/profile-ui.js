// js/profile-ui.js — Mockup UI Interactions, Avatar Cropper, Readiness Ring & Theme Sync
(function () {
    const $ = id => document.getElementById(id);
    const extras = document.querySelectorAll("[data-extra]");
    const email = () => ($("userEmail")?.textContent || "").trim();
    const get = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };
    const set = (k, v) => { try { v ? localStorage.setItem(k, v) : localStorage.removeItem(k); } catch (e) {} };
    let photo = null;

    function applyTheme(name) {
        const mode = name === "dark" ? "dark" : "light";
        document.body.classList.toggle("dark", mode === "dark");
        document.body.classList.toggle("dark-mode", mode === "dark");
        document.querySelectorAll("[data-theme]").forEach(btn => {
            btn.classList.toggle("on", btn.dataset.theme === mode);
        });

        if (typeof window.setAppTheme === "function") {
            window.setAppTheme(mode);
        }
    }

    function syncParentAvatars(data) {
        try {
            if (!window.parent || window.parent === window || !window.parent.document) return;
            const pDoc = window.parent.document;
            ["sidebarAvatar", "topbarAvatar"].forEach(id => {
                const el = pDoc.getElementById(id);
                if (!el) return;
                el.classList.toggle("has-photo", !!data);
                el.style.backgroundImage = data ? `url("${data}")` : "";
            });
        } catch (e) {}
    }

    function showPhoto(data) {
        photo = data;
        const avatar = $("profileAvatar");
        if (avatar) {
            avatar.classList.toggle("has-photo", !!data);
            avatar.style.setProperty("--photo", data ? `url("${data}")` : "none");
        }
        if ($("photoRemove")) $("photoRemove").hidden = !data;
        set("currentProfilePhoto", data);
        syncParentAvatars(data);
    }

    function updateSummary() {
        const currentEmail = ($("editEmail")?.value || email()).trim();
        const roleText = ($("editRole")?.value || $("userRole")?.textContent || "").trim();
        const companyText = ($("editCompany")?.value || $("userCompany")?.textContent || "").trim();
        const collegeText = ($("college")?.value || "").trim();

        if ($("summary")) {
            $("summary").textContent = [
                currentEmail ? "@" + currentEmail.split("@")[0] : "",
                collegeText,
                roleText && companyText ? `Target: ${roleText} @ ${companyText}` : ""
            ].filter(Boolean).join(" • ");
        }

        // Calculate profile completion % and update SVG circular progress ring
        const readinessFields = [
            $("editName")?.value,
            $("editEmail")?.value,
            $("college")?.value,
            $("track")?.value,
            $("skills")?.value,
            photo
        ];
        const pct = Math.round((readinessFields.filter(Boolean).length / readinessFields.length) * 100);
        if ($("ready")) {
            $("ready").textContent = `${pct}% Profile Ready`;
        }
        const ring = $("readyRingCircle");
        if (ring) {
            const circumference = 47.12;
            ring.style.strokeDashoffset = String(circumference - (pct / 100) * circumference);
        }

        // Update inline Verified badge & Google Connected pill
        const isValidEmail = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(currentEmail);
        if ($("emailVerifiedBadge")) {
            $("emailVerifiedBadge").hidden = !isValidEmail;
        }

        const googleBtn = $("googleConnectBtn");
        const googleText = $("googleStatusText");
        if (googleBtn && googleText) {
            const isGoogle = currentEmail.endsWith("@gmail.com");
            googleBtn.classList.toggle("connected", isGoogle);
            googleText.textContent = isGoogle ? "Connected" : "Not connected";
        }
    }

    function loadExtras() {
        const currentEmail = email();
        if ($("editName")) $("editName").value = ($("userName")?.textContent || "").trim();
        if ($("editEmail")) $("editEmail").value = currentEmail;

        let saved = {};
        try {
            saved = JSON.parse(get("profileExtras:" + currentEmail)) || {};
        } catch (e) {}

        extras.forEach(el => {
            el.value = saved[el.id] || (el.tagName === "SELECT" ? el.options[0].value : "");
        });

        const savedTheme = get("studyplanner_theme") || get("profileTheme") || "light";
        applyTheme(savedTheme);
        showPhoto(get("profilePhoto:" + currentEmail));
        updateSummary();
    }

    // Upload & Crop Avatar to 300x300
    if ($("photoBtn") && $("photoInput")) {
        $("photoBtn").addEventListener("click", () => $("photoInput").click());
        $("photoInput").addEventListener("change", () => {
            const file = $("photoInput").files[0];
            $("photoInput").value = "";
            if (!file) return;

            const img = new Image();
            img.onload = () => {
                const side = Math.min(img.width, img.height);
                const canvas = document.createElement("canvas");
                canvas.width = canvas.height = 300;
                canvas.getContext("2d").drawImage(
                    img,
                    (img.width - side) / 2,
                    (img.height - side) / 2,
                    side,
                    side,
                    0,
                    0,
                    300,
                    300
                );
                URL.revokeObjectURL(img.src);
                const dataUrl = canvas.toDataURL("image/jpeg", 0.85);
                showPhoto(dataUrl);
                set("profilePhoto:" + email(), dataUrl);
                updateSummary();
            };
            img.onerror = () => alert("Please choose a valid JPG or PNG image.");
            img.src = URL.createObjectURL(file);
        });
    }

    if ($("photoRemove")) {
        $("photoRemove").addEventListener("click", () => {
            set("profilePhoto:" + email(), null);
            showPhoto(null);
            updateSummary();
        });
    }

    // Theme Switch Buttons (Warm Cream / Dark)
    document.querySelectorAll("[data-theme]").forEach(btn => {
        btn.addEventListener("click", () => {
            const chosen = btn.dataset.theme;
            set("profileTheme", chosen);
            applyTheme(chosen);
        });
    });

    // Save Extra Fields Locally
    if ($("saveProfileBtn")) {
        $("saveProfileBtn").addEventListener("click", () => {
            const who = ($("editEmail")?.value || email()).trim();
            const data = {};
            extras.forEach(el => {
                data[el.id] = el.value;
            });
            set("profileExtras:" + who, JSON.stringify(data));
            if (photo) set("profilePhoto:" + who, photo);

            if ($("saved")) {
                $("saved").textContent = "Changes saved";
                setTimeout(() => { $("saved").textContent = ""; }, 2500);
            }
            updateSummary();
        });
    }

    if ($("cancelEditBtn")) {
        $("cancelEditBtn").addEventListener("click", loadExtras);
    }

    // Live Summary & Readiness Updates
    ["editName", "editEmail", "editRole", "editCompany", "college", "track", "skills"].forEach(id => {
        const el = $(id);
        if (el) {
            el.addEventListener("input", updateSummary);
            el.addEventListener("change", updateSummary);
        }
    });

    // Sync When js/profile.js Loads User Data from Backend
    const observer = new MutationObserver(loadExtras);
    ["userName", "userEmail", "userRole", "userCompany"].forEach(id => {
        const el = $(id);
        if (el) observer.observe(el, { childList: true, characterData: true, subtree: true });
    });

    loadExtras();
})();