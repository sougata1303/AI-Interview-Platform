document.addEventListener("DOMContentLoaded", () => {
    const navbar = document.getElementById("navbar");

    if (navbar) {
        const updateNavbarShadow = () => {
            if (window.scrollY > 12) {
                navbar.classList.add("scrolled");
            } else {
                navbar.classList.remove("scrolled");
            }
        };

        updateNavbarShadow();
        window.addEventListener("scroll", updateNavbarShadow, { passive: true });
    }
});