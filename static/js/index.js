/* Teacher panel */
const menuButton = document.getElementById('menu-btn');
const setMenu = (open) => {
    document.body.classList.toggle('menu-open', open);
    menuButton.setAttribute('aria-expanded', open);
};
menuButton.addEventListener('click', () => setMenu(true));
document.getElementById('close-btn').addEventListener('click', () => setMenu(false));
document.querySelector('.overlay').addEventListener('click', () => setMenu(false));
document.addEventListener('keydown', (event) => { if (event.key === 'Escape') setMenu(false); });

const darkButton = document.querySelector('.dark-mode');
const setDark = (on) => {
    document.body.classList.toggle('dark-mode-variables', on);
    darkButton.querySelector('span:nth-child(1)').classList.toggle('active', !on);
    darkButton.querySelector('span:nth-child(2)').classList.toggle('active', on);
};
setDark(darkMemory.get());
darkButton.addEventListener('click', () => {
    const on = !document.body.classList.contains('dark-mode-variables');
    setDark(on);
    darkMemory.set(on);
});
