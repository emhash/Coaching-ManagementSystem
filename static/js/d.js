/* Student and guardian panel */
const menuBar = document.querySelector('.content nav .bx-menu');
const sideBar = document.querySelector('.sidebar');
const overlay = document.querySelector('.overlay');
const phone = window.matchMedia('(max-width: 768px)');

// Desktop: the menu shrinks to icons. Phone: it slides over the page.
menuBar.addEventListener('click', () => {
    if (phone.matches) document.body.classList.toggle('menu-open');
    else sideBar.classList.toggle('close');
});
overlay.addEventListener('click', () => document.body.classList.remove('menu-open'));
document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') document.body.classList.remove('menu-open');
});
phone.addEventListener('change', () => {
    document.body.classList.remove('menu-open');
    sideBar.classList.remove('close');
});

// The search box on top searches the list on this page
const searchForm = document.querySelector('.content nav form');
if (searchForm) {
    const input = searchForm.querySelector('input');
    if (!document.querySelector('.orders tbody tr, .my_msg > *')) searchForm.style.visibility = 'hidden';
    input.addEventListener('input', () => filterRows(document.querySelector('main'), input.value));
    searchForm.addEventListener('submit', (event) => {
        event.preventDefault();
        if (window.innerWidth <= 576) {
            searchForm.classList.toggle('show');
            if (searchForm.classList.contains('show')) input.focus();
        }
    });
}

const toggler = document.getElementById('theme-toggle');
toggler.checked = darkMemory.get();
document.body.classList.toggle('dark', toggler.checked);
toggler.addEventListener('change', () => {
    document.body.classList.toggle('dark', toggler.checked);
    darkMemory.set(toggler.checked);
});
