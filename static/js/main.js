// Always start at the top when the page is refreshed (unless the address has a #section)
if ("scrollRestoration" in history) history.scrollRestoration = "manual";
if (!window.location.hash) {
  document.documentElement.style.scrollBehavior = "auto";
  window.scrollTo(0, 0);
  requestAnimationFrame(() => { document.documentElement.style.scrollBehavior = ""; });
}

// Entrance animations
if (window.AOS) {
  AOS.init({ duration: 700, once: true, disable: window.matchMedia("(prefers-reduced-motion: reduce)").matches });
}

// Show only the doctors of the chosen department in the booking form
document.querySelectorAll("form.booking").forEach((form) => {
  const department = form.querySelector("[name=department]");
  const doctor = form.querySelector("[name=doctor]");
  const list = document.getElementById("doctor-departments");
  if (!department || !doctor || !list) return;
  const map = JSON.parse(list.textContent);
  const filter = () => {
    [...doctor.options].forEach((option) => {
      const hide = Boolean(option.value && department.value && String(map[option.value]) !== department.value);
      option.hidden = hide;
      option.disabled = hide;
    });
    if (doctor.selectedOptions[0]?.disabled) doctor.value = "";
  };
  department.addEventListener("change", filter);
  filter();
});

// Stop double clicks while a form is being sent
document.querySelectorAll("form.booking").forEach((form) => form.addEventListener("submit", () => {
  form.querySelector("[type=submit]").disabled = true;
}));
window.addEventListener("pageshow", () => {
  document.querySelectorAll("form.booking [type=submit]").forEach((button) => { button.disabled = false; });
});
