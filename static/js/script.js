let menu = document.querySelector('#menu-btn');
let header = document.querySelector('.header');

const setMenu = (open) => {
  menu.classList.toggle('fa-times', open);
  header.classList.toggle('active', open);
  menu.setAttribute('aria-expanded', open);
};
menu.onclick = () => setMenu(!header.classList.contains('active'));

// A menu link or a tap outside closes the menu. (Closing on scroll made it vanish while people were reading it.)
document.addEventListener('click', (event) => {
  if (event.target.closest('.navbar a') || !event.target.closest('.header, #menu-btn')) setMenu(false);
});
