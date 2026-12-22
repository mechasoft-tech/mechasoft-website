// Progressive enhancement: submit the contact form via fetch; without JS it posts normally.
(() => {
  const form = document.querySelector("[data-contact-form]");
  if (!form) return;

  const status = form.querySelector("[data-form-status]");
  const button = form.querySelector("button[type=submit]");

  const setStatus = (text, kind) => {
    status.textContent = text;
    status.className = `form-status form-status--${kind}`;
    status.hidden = !text;
  };

  const setErrors = (errors = {}) => {
    form.querySelectorAll("[data-error-for]").forEach((el) => {
      el.textContent = (errors[el.dataset.errorFor] || [])[0] || "";
    });
  };

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    setErrors();
    setStatus("", "");
    button.disabled = true;
    try {
      const res = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { Accept: "application/json" },
      });
      const data = await res.json();
      if (data.ok) {
        form.reset();
        setStatus(data.message, "success");
      } else {
        setErrors(data.errors);
        setStatus(form.dataset.msgCheck, "error");
      }
    } catch {
      setStatus(form.dataset.msgFail, "error");
    } finally {
      button.disabled = false;
    }
  });
})();
