/* Website: side menu, current section in the menu, sample quiz */
const menu = document.querySelector('#menu-btn');
const header = document.querySelector('.header');

const setMenu = (open) => {
  menu.classList.toggle('fa-times', open);
  header.classList.toggle('active', open);
  menu.setAttribute('aria-expanded', open);
};
menu.addEventListener('click', () => setMenu(!header.classList.contains('active')));
document.addEventListener('keydown', (event) => { if (event.key === 'Escape') setMenu(false); });
// A menu link or a tap outside closes the menu
document.addEventListener('click', (event) => {
  if (event.target.closest('.navbar a') || !event.target.closest('.header, #menu-btn')) setMenu(false);
});

// The menu shows which section is on the screen
const links = new Map([...document.querySelectorAll('.navbar a')].filter((a) => a.hash && a.pathname === location.pathname)
  .map((a) => [a.hash.slice(1), a]));
const watcher = new IntersectionObserver((entries) => entries.forEach((entry) => {
  if (!entry.isIntersecting) return;
  links.forEach((link) => link.classList.remove('here'));
  links.get(entry.target.id)?.classList.add('here');
}), { rootMargin: '-40% 0px -55% 0px' });
links.forEach((_, id) => { const part = document.getElementById(id); if (part) watcher.observe(part); });

// "Test yourself": marks the answers on the page, nothing is sent anywhere
const sample = document.querySelector('.sample-quiz');
sample?.addEventListener('submit', (event) => {
  event.preventDefault();
  const questions = [...sample.querySelectorAll('fieldset')];
  const picked = questions.map((q) => q.querySelector(':checked'));
  const result = sample.querySelector('.result');
  const bn = (n) => String(n).replace(/\d/g, (d) => '০১২৩৪৫৬৭৮৯'[d]);
  if (picked.includes(null)) { result.textContent = `আরও ${bn(picked.filter((p) => !p).length)}টি প্রশ্নের উত্তর বাকি।`; return; }
  questions.forEach((q, i) => {
    q.querySelectorAll('label').forEach((label) => label.classList.remove('right', 'wrong'));
    picked[i].closest('label').classList.add('wrong');
    const right = q.querySelector('[data-right]').closest('label');
    right.classList.remove('wrong');
    right.classList.add('right');
  });
  const score = picked.filter((p) => 'right' in p.dataset).length;
  result.textContent = `${bn(questions.length)}টির মধ্যে ${bn(score)}টি ঠিক হয়েছে।`;
});
