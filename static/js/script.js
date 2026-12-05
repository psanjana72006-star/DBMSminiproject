document.addEventListener("DOMContentLoaded", () => {
  const today = document.getElementById("today-label");
  if (today) {
    today.textContent = new Intl.DateTimeFormat(undefined, {
      weekday: "short", month: "short", day: "numeric"
    }).format(new Date());
  }

  const menuToggle = document.getElementById("menu-toggle");
  const sidebar = document.getElementById("sidebar");
  if (menuToggle && sidebar) {
    menuToggle.addEventListener("click", () => sidebar.classList.toggle("sidebar-open"));
    document.addEventListener("click", (event) => {
      if (window.innerWidth <= 760 && !sidebar.contains(event.target) && !menuToggle.contains(event.target)) {
        sidebar.classList.remove("sidebar-open");
      }
    });
  }

  document.querySelectorAll("[data-table-search]").forEach((input) => {
    const table = input.closest(".panel").querySelector("tbody");
    const noResults = input.closest(".panel").querySelector(".no-results");
    if (!table) return;
    const rows = [...table.querySelectorAll("tr[data-search]")];
    input.addEventListener("input", () => {
      const query = input.value.trim().toLocaleLowerCase();
      let visible = 0;
      rows.forEach((row) => {
        const matches = (row.dataset.search || "").toLocaleLowerCase().includes(query);
        row.hidden = !matches;
        if (matches) visible += 1;
      });
      if (noResults) noResults.hidden = visible > 0 || rows.length === 0;
    });
  });

  document.querySelectorAll("[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  });

  document.querySelectorAll(".flash-close").forEach((button) => {
    button.addEventListener("click", () => button.closest(".flash").remove());
  });

  const password = document.querySelector("#password");
  const passwordToggle = document.querySelector(".password-toggle");
  if (password && passwordToggle) {
    passwordToggle.addEventListener("click", () => {
      const showing = password.type === "text";
      password.type = showing ? "password" : "text";
      passwordToggle.textContent = showing ? "Show" : "Hide";
      passwordToggle.setAttribute("aria-label", showing ? "Show password" : "Hide password");
    });
  }
});
