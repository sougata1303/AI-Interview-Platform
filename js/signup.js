const API_BASE = "http://127.0.0.1:5000/api";
const GOOGLE_CLIENT_ID = "801561354562-d8gdptidpfg4si7k827vgtglcdfoto67.apps.googleusercontent.com";

let googleInitialized = false;

function togglePassword(inputId, icon) {
    const input = document.getElementById(inputId);
    if (!input) return;

    if (input.type === "password") {
        input.type = "text";
        icon.classList.replace("fa-eye-slash", "fa-eye");
    } else {
        input.type = "password";
        icon.classList.replace("fa-eye", "fa-eye-slash");
    }
}

function saveUserSession(data) {
    localStorage.setItem("token", data.token);
    localStorage.setItem("user", JSON.stringify(data.user));
    if (data.user) {
        localStorage.setItem("userName", data.user.name || "User");
        localStorage.setItem("userEmail", data.user.email || "");
        localStorage.setItem("userRole", data.user.role || "Frontend Developer");
        localStorage.setItem("userCompany", data.user.company || "Google");
    }
}

async function signupUser() {
    const name = document.getElementById("name").value.trim();
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;
    const confirmPassword = document.getElementById("confirmPassword").value;
    const submitBtn = document.querySelector(".button-field button");

    if (!name || !email || !password) {
        alert("Please fill in all required fields.");
        return;
    }

    if (password !== confirmPassword) {
        alert("Passwords do not match.");
        return;
    }

    if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = "Creating account...";
    }

    try {
        const res = await fetch(`${API_BASE}/auth/signup`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name, email, password })
        });

        const data = await res.json();
        if (!res.ok) {
            alert(data.error || "Signup failed.");
            return;
        }

        saveUserSession(data);
        window.location.href = "dashboard.html";
    } catch (err) {
        console.error(err);
        alert("Cannot reach the server. Make sure Flask is running on port 5000.");
    } finally {
        if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.textContent = "Sign up";
        }
    }
}

async function handleGoogleResponse(response) {
    try {
        const res = await fetch(`${API_BASE}/auth/google`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ credential: response.credential })
        });

        const data = await res.json();
        if (!res.ok) {
            alert(data.error || "Google signup failed.");
            return;
        }

        saveUserSession(data);
        window.location.href = "dashboard.html";
    } catch (err) {
        console.error(err);
        alert("Server error during Google signup.");
    }
}

function initGoogleSignIn() {
    if (googleInitialized) return;
    const btnContainer = document.getElementById("googleBtnContainer");
    if (btnContainer && window.google && google.accounts && google.accounts.id) {
        googleInitialized = true;
        btnContainer.innerHTML = "";
        google.accounts.id.initialize({
            client_id: GOOGLE_CLIENT_ID,
            callback: handleGoogleResponse
        });
        google.accounts.id.renderButton(btnContainer, {
            theme: "outline",
            size: "large",
            width: 356
        });
    }
}

window.togglePassword = togglePassword;
window.signupUser = signupUser;
window.handleGoogleResponse = handleGoogleResponse;

window.addEventListener("load", initGoogleSignIn);