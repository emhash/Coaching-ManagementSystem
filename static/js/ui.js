/* Menus, dismissible messages and print buttons. No dependencies; hooks are data attributes. */
document.addEventListener("click", (event) => {
  const el = event.target.closest("[data-toggle-nav], [data-toggle-menu], [data-dismiss], [data-print]");
  if (!el) return;
  if ("toggleNav" in el.dataset) {
    const open = document.body.classList.toggle("nav-open");
    document.querySelector(".menu-btn")?.setAttribute("aria-expanded", open);
  } else if ("toggleMenu" in el.dataset) {
    const open = document.getElementById(el.dataset.toggleMenu).classList.toggle("open");
    el.setAttribute("aria-expanded", open);
  } else if ("dismiss" in el.dataset) {
    el.parentElement.remove();
  } else {
    window.print();
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  document.body.classList.remove("nav-open");
  document.querySelectorAll("details[data-menu][open]").forEach((d) => d.removeAttribute("open"));
});

document.querySelectorAll(".site-nav a").forEach((link) =>
  link.addEventListener("click", () => link.closest(".site-nav").classList.remove("open")));
