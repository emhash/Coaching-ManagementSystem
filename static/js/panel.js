/* Every panel: menu, dark mode, table labels for phones, search, quiz clock. */
const body = document.body;
const remember = (key, value) => { try { localStorage.setItem(key, value); } catch { /* private window */ } };

// The browser tab shows the heading of the page
const heading = document.querySelector('.page-head h1');
if (heading) document.title = `${heading.textContent.trim()} | ${document.title}`;

// ---------- Menu: a small one on a computer, a sliding one on a phone ----------
const menuButton = document.querySelector('.menu-button');
const phone = window.matchMedia('(max-width: 900px)');
const setMenu = (open) => {
    body.classList.toggle('menu-open', open);
    menuButton?.setAttribute('aria-expanded', open);
};
menuButton?.addEventListener('click', () => {
    if (phone.matches) setMenu(!body.classList.contains('menu-open'));
    else remember('menu', body.classList.toggle('menu-small') ? 'small' : 'full');
});
document.querySelector('.overlay')?.addEventListener('click', () => setMenu(false));
document.addEventListener('keydown', (event) => { if (event.key === 'Escape') setMenu(false); });
phone.addEventListener('change', () => setMenu(false));

// ---------- Dark mode ----------
const darkSwitch = document.querySelector('.dark-switch input');
if (darkSwitch) {
    darkSwitch.checked = body.classList.contains('dark');
    darkSwitch.addEventListener('change', () => {
        body.classList.toggle('dark', darkSwitch.checked);
        remember('dark', darkSwitch.checked ? '1' : '0');
    });
}

// ---------- Tables on a phone: copy the column names into each cell ----------
document.querySelectorAll('.table:not(.month-sheet)').forEach((table) => {
    const labels = [...table.querySelectorAll('thead th')].map((th) => th.textContent.trim());
    table.classList.add('stacked');
    table.querySelectorAll('tbody tr').forEach((row) => {
        [...row.cells].forEach((cell, i) => {
            cell.dataset.label = labels[i] || '';
            // Keep "name + small text" together on the right side of the card
            if (cell.childNodes.length > 1) {
                const group = document.createElement('div');
                group.append(...cell.childNodes);
                cell.append(group);
            }
        });
    });
});

// ---------- Search ----------
const ROWS = '.table tbody tr, .rows > li';
const filterRows = (root, text) => {
    const words = text.trim().toLowerCase();
    root.querySelectorAll(ROWS).forEach((row) => { row.hidden = !row.textContent.toLowerCase().includes(words); });
};
// The icon above a list opens a search box for that list
document.querySelectorAll('.table-find').forEach((button) => {
    const box = button.closest('.box');
    if (box.querySelectorAll(ROWS).length < 2) { button.remove(); return; }
    button.addEventListener('click', () => {
        const old = box.querySelector('.table-search');
        if (old) { old.remove(); filterRows(box, ''); return; }
        const input = document.createElement('input');
        input.type = 'search';
        input.className = 'field-input table-search';
        input.placeholder = 'এই তালিকায় খুঁজুন';
        input.addEventListener('input', () => filterRows(box, input.value));
        button.closest('.box-head').after(input);
        input.focus();
    });
});
// The box in the top bar searches everything on the page
const pageSearch = document.querySelector('.page-search');
if (pageSearch && document.querySelectorAll(`main :is(${ROWS})`).length > 3) {
    pageSearch.hidden = false;
    const input = pageSearch.querySelector('input');
    input.addEventListener('input', () => filterRows(document.querySelector('main'), input.value));
    pageSearch.addEventListener('submit', (event) => event.preventDefault());
}

// ---------- Ask before deleting ----------
document.querySelectorAll('form[data-ask]').forEach((form) => {
    form.addEventListener('submit', (event) => { if (!window.confirm(form.dataset.ask)) event.preventDefault(); });
});

// ---------- Quiz clock: sends the answers by itself when the time is over ----------
document.querySelectorAll('form[data-seconds]').forEach((form) => {
    const box = form.querySelector('.quiz-timer');
    const end = Date.now() + Number(form.dataset.seconds) * 1000;
    const bn = (text) => text.replace(/\d/g, (d) => '০১২৩৪৫৬৭৮৯'[d]);
    const tick = () => {
        const left = Math.max(0, Math.ceil((end - Date.now()) / 1000));
        box.querySelector('b').textContent = bn(`${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`);
        box.classList.toggle('ending', left <= 60);
        if (left === 0) { clearInterval(clock); form.submit(); }
    };
    const clock = setInterval(tick, 500);
    tick();
});
