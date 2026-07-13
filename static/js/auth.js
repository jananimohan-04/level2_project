// Login / registration for the M7 AI Chat app.
(function () {
  let mode = "login";
  const form = document.getElementById("auth-form");
  const emailField = document.getElementById("email-field");
  const submitBtn = document.getElementById("submit-btn");
  const errorEl = document.getElementById("auth-error");

  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      mode = tab.dataset.tab;
      emailField.style.display = mode === "register" ? "block" : "none";
      submitBtn.textContent = mode === "register" ? "Create account" : "Sign in";
      errorEl.textContent = "";
    });
  });

  // Read the CSRF cookie so Django session login/logout is accepted.
  function getCookie(name) {
    const m = document.cookie.match("(^|;)\\s*" + name + "\\s*=\\s*([^;]+)");
    return m ? m.pop() : "";
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    errorEl.textContent = "";
    const data = Object.fromEntries(new FormData(form).entries());
    const url = mode === "register" ? "/api/auth/register/" : "/api/auth/login/";
    try {
      const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": getCookie("csrftoken") },
        credentials: "same-origin",
        body: JSON.stringify(data),
      });
      const body = await res.json();
      if (!res.ok) {
        errorEl.textContent = body.error || body.detail || JSON.stringify(body);
        return;
      }
      localStorage.setItem("m7_token", body.token);
      localStorage.setItem("m7_user", JSON.stringify(body.user));
      window.location.href = "/chat/";
    } catch (err) {
      errorEl.textContent = "Network error: " + err.message;
    }
  });
})();
