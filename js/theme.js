// js/theme.js — Cross-Iframe Global Theme Controller for StudyPlanner
(function () {
    const STORAGE_KEY = "studyplanner_theme";

    function applyToDocument(doc, mode) {
        if (!doc || !doc.documentElement) return;
        doc.documentElement.setAttribute("data-theme", mode);
        if (doc.body) {
            doc.body.classList.toggle("dark-mode", mode === "dark");
        }
    }

    function syncAllFrames(mode) {
        // 1. Apply to current document
        applyToDocument(document, mode);

        // 2. If running inside an iframe, also update the parent dashboard
        try {
            if (window.parent && window.parent !== window && window.parent.document) {
                applyToDocument(window.parent.document, mode);
                const siblingFrames = window.parent.document.querySelectorAll("iframe");
                siblingFrames.forEach((frame) => {
                    try {
                        applyToDocument(frame.contentDocument, mode);
                    } catch (e) {}
                });
            }
        } catch (e) {}

        // 3. If running on the parent dashboard, update all child iframes
        document.querySelectorAll("iframe").forEach((frame) => {
            try {
                applyToDocument(frame.contentDocument, mode);
            } catch (e) {}
        });
    }

    window.setAppTheme = function (theme) {
        const mode = theme === "dark" ? "dark" : "light";
        try {
            localStorage.setItem(STORAGE_KEY, mode);
        } catch (e) {}
        syncAllFrames(mode);
    };

    // Listen for changes from any iframe or browser tab
    window.addEventListener("storage", (e) => {
        if (e.key === STORAGE_KEY) {
            syncAllFrames(e.newValue === "dark" ? "dark" : "light");
        }
    });

    // Apply immediately on load (and re-sync once DOM & iframes finish loading)
    const initialMode = (localStorage.getItem(STORAGE_KEY) === "dark") ? "dark" : "light";
    applyToDocument(document, initialMode);

    document.addEventListener("DOMContentLoaded", () => {
        syncAllFrames(initialMode);
        document.querySelectorAll("iframe").forEach((frame) => {
            frame.addEventListener("load", () => {
                const current = (localStorage.getItem(STORAGE_KEY) === "dark") ? "dark" : "light";
                applyToDocument(frame.contentDocument, current);
            });
        });
    });
})();