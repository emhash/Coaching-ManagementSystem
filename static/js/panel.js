/* Shared by all panels: table labels for phones, table search, dark mode memory, quiz clock. */

// Phone tables: copy the column names from the table head into each cell
document.querySelectorAll('.orders table').forEach((table) => {
    const labels = [...table.querySelectorAll('thead th')].map((th) => th.textContent.trim());
    if (!labels.length) return;
    table.classList.add('stacked');
    table.querySelectorAll('tbody tr').forEach((row) => {
        [...row.cells].forEach((cell, i) => { cell.dataset.label = labels[i] || ''; });
    });
});

const filterRows = (root, text) => {
    const words = text.trim().toLowerCase();
    root.querySelectorAll('.orders tbody tr, .my_msg > *').forEach((row) => {
        row.hidden = !row.textContent.toLowerCase().includes(words);
        row.style.display = row.hidden ? 'none' : '';
    });
};

// The search icon above a table opens a search box for that table
document.querySelectorAll('.orders .header .bx-search').forEach((icon) => {
    const box = icon.closest('.orders');
    if (!box.querySelector('tbody tr')) { icon.remove(); return; }
    icon.setAttribute('role', 'button');
    icon.setAttribute('tabindex', '0');
    icon.setAttribute('aria-label', 'খুঁজুন');
    const open = () => {
        const old = box.querySelector('.table-search');
        if (old) { old.remove(); filterRows(box, ''); return; }
        const input = document.createElement('input');
        input.type = 'search';
        input.className = 'input-field table-search';
        input.placeholder = 'এই তালিকায় খুঁজুন';
        input.addEventListener('input', () => filterRows(box, input.value));
        icon.closest('.header').after(input);
        input.focus();
    };
    icon.addEventListener('click', open);
    icon.addEventListener('keydown', (event) => { if (event.key === 'Enter') open(); });
});

// Dark mode is remembered in this browser
const darkMemory = {
    get() { try { return localStorage.getItem('dark') === '1'; } catch { return false; } },
    set(on) { try { localStorage.setItem('dark', on ? '1' : '0'); } catch { /* private window */ } },
};

// Quiz clock: sends the answers by itself when the time is over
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
