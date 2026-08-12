/* 登录页 / 密码设置引导页（PRD 7.1、13.1）。批次 10。 */
(function () {
  "use strict";
  const cfg = window.LOGIN || { setup_guide: false, next: "/icons" };
  const { api, toast } = window.App;

  function redirect() {
    location.href = cfg.next;
  }

  const loginForm = document.getElementById("login-form");
  if (loginForm) {
    loginForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const password = loginForm.querySelector("#login-password").value;
      try {
        await api("/api/auth/login", {
          method: "POST",
          body: JSON.stringify({ password }),
        });
        redirect();
      } catch (error) {
        toast(error.message, "error");
      }
    });
  }

  const setupForm = document.getElementById("setup-form");
  if (setupForm) {
    setupForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const password = setupForm.querySelector("#setup-password").value;
      const confirm = setupForm.querySelector("#setup-confirm").value;
      if (password !== confirm) {
        toast("两次输入的密码不一致", "error");
        return;
      }
      try {
        await api("/api/settings/password", {
          method: "POST",
          body: JSON.stringify({ new_password: password }),
        });
        await api("/api/auth/login", {
          method: "POST",
          body: JSON.stringify({ password }),
        });
        redirect();
      } catch (error) {
        toast(error.message, "error");
      }
    });
    const skipButton = document.getElementById("setup-skip");
    skipButton.addEventListener("click", async () => {
      try {
        await api("/api/auth/skip-setup", { method: "POST" });
        redirect();
      } catch (error) {
        toast(error.message, "error");
      }
    });
  }
})();
