document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-auth-transition]').forEach((link) => {
        link.addEventListener('click', (event) => {
            if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
            if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
            event.preventDefault();
            document.body.classList.add('auth-leaving');
            window.setTimeout(() => { window.location.assign(link.href); }, 360);
        });
    });
});
