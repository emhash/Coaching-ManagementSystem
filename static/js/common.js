/* Used on every page. <a href="..." data-post> sends a POST, so logout cannot be triggered by a plain link. */
document.addEventListener('click', (event) => {
    const link = event.target.closest('a[data-post]');
    if (link) {
        event.preventDefault();
        const form = document.createElement('form');
        form.method = 'post';
        form.action = link.href;
        form.innerHTML = '<input type="hidden" name="csrfmiddlewaretoken">';
        form.firstChild.value = document.querySelector('meta[name="csrf-token"]').content;
        document.body.appendChild(form);
        form.submit();
    }
    const close = event.target.closest('.close-button');
    if (close) close.parentElement.remove();
    if (event.target.closest('[data-print]')) window.print();
});
