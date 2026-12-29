// Behaviour shared by every page.
(function () {
  "use strict";
  const root = document.documentElement;

  // ----- Dark and light mode -----
  const toggles = document.querySelectorAll("[data-theme-toggle]");

  function labelToggles() {
    const dark = root.dataset.bsTheme === "dark";
    toggles.forEach((button) => {
      button.querySelector("i").className = "bi " + (dark ? "bi-sun" : "bi-moon");
      button.querySelector("span").textContent = dark ? "Light mode" : "Dark mode";
    });
  }

  toggles.forEach((button) =>
    button.addEventListener("click", () => {
      const theme = root.dataset.bsTheme === "dark" ? "light" : "dark";
      root.dataset.bsTheme = theme;
      labelToggles();
      document.dispatchEvent(new Event("themechange"));
      document.cookie = "theme=" + theme + ";path=/;max-age=31536000;samesite=lax";
      if (button.dataset.url) {
        fetch(button.dataset.url, {
          method: "POST",
          headers: { "X-CSRFToken": document.querySelector('meta[name="csrf-token"]').content },
          body: new URLSearchParams({ theme }),
        }).catch(() => {}); // the page has already changed; it is saved on the next click
      }
    })
  );
  labelToggles();

  // ----- Delete confirmation -----
  const modal = document.getElementById("deleteModal");
  if (modal) {
    modal.addEventListener("show.bs.modal", (event) => {
      const data = event.relatedTarget.dataset;
      modal.querySelector("form").action = data.deleteUrl;
      modal.querySelector("h2").textContent = data.deleteTitle;
      modal.querySelector("[data-detail]").textContent = data.deleteDetail;
    });
  }

  // ----- Show only the categories that fit the chosen type -----
  document.querySelectorAll("[data-kind-switch]").forEach((group) => {
    const select = document.getElementById(group.dataset.kindSwitch);
    const groups = [...select.querySelectorAll("optgroup")];
    const update = () => {
      const picked = group.querySelector("input:checked");
      if (!picked) return;
      const wanted = groups.find((g) => g.label.toLowerCase() === picked.value);
      const current = select.value;
      select.replaceChildren(...[...wanted.children].map((o) => o.cloneNode(true)));
      if ([...select.options].some((o) => o.value === current)) select.value = current;
    };
    group.addEventListener("change", update);
    update();
  });

  // ----- Form checks. The server repeats all of these. -----
  function problemWith(input) {
    if (input.dataset.match) {
      const other = input.form.elements[input.dataset.match];
      if (input.value && input.value !== other.value) return "The passwords don't match.";
    }
    if (input.dataset.amount && input.value.trim()) {
      const text = input.value.trim().replace(/,/g, "");
      if (!/^\d*\.?\d+$|^\d+\.$/.test(text)) return "Enter a number, for example 12.50.";
      if (Number(text) <= 0) return "Enter an amount above zero.";
      if (Number(text) > 999999999999) return "That amount is too large.";
      const decimals = (text.split(".")[1] || "").replace(/0+$/, "").length;
      const currency = document.getElementById(input.dataset.amount).value;
      if (currency === "KHR" && decimals) return "Riel amounts can't have decimals.";
      if (decimals > 2) return "Use at most two decimals.";
    }
    if (input.required && !input.value.trim()) return "Fill this in.";
    if (input.type === "date" && input.max && input.value > input.max) return "The date can't be in the future.";
    if (input.validity.tooShort || (input.minLength > 0 && input.value && input.value.length < input.minLength))
      return "Use at least " + input.minLength + " characters.";
    return input.validationMessage;
  }

  function check(input) {
    const message = problemWith(input);
    const box = input.closest(".field")?.querySelector("[data-error]");
    input.classList.toggle("is-invalid", Boolean(message));
    input.setAttribute("aria-invalid", String(Boolean(message)));
    if (box) box.textContent = message;
    return !message;
  }

  document.querySelectorAll("form[data-validate]").forEach((form) => {
    const inputs = [...form.querySelectorAll(".field input, .field select")];
    form.addEventListener("submit", (event) => {
      const bad = inputs.filter((input) => !check(input));
      if (bad.length) {
        event.preventDefault();
        bad[0].focus();
        return;
      }
      if (form.dataset.sent) event.preventDefault(); // ignore a double click
      form.dataset.sent = "1";
    });
    form.addEventListener("input", (event) => {
      if (event.target.classList.contains("is-invalid")) check(event.target);
    });
    form.addEventListener("change", (event) => {
      if (event.target.tagName === "SELECT")
        inputs.filter((i) => i.dataset.amount && i.classList.contains("is-invalid")).forEach(check);
    });
  });
  // Let the form be sent again after using the browser's back button.
  window.addEventListener("pageshow", () =>
    document.querySelectorAll("form[data-sent]").forEach((form) => delete form.dataset.sent)
  );

  // ----- Small helpers -----
  document.querySelectorAll("[data-auto-submit]").forEach((form) =>
    form.addEventListener("change", () => form.submit())
  );
  document.querySelectorAll("[data-filters]").forEach((form) =>
    form.addEventListener("submit", () => {
      // Leave empty filters out of the address.
      form.querySelectorAll("input, select").forEach((el) => (el.disabled = !el.value));
      setTimeout(() => form.querySelectorAll("input, select").forEach((el) => (el.disabled = false)));
    })
  );
  document.querySelectorAll("[data-print]").forEach((button) =>
    button.addEventListener("click", () => window.print())
  );
})();
