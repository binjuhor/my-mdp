// Loaded by myMPD on every page. The gateway serves this file in place of
// myMPD's own "custom_js" setting.
'use strict';

(() => {
    // Return to the login page when the session has ended.
    const originalFetch = window.fetch;
    window.fetch = async (...args) => {
        const response = await originalFetch(...args);
        if (response.status === 401 && new URL(response.url).origin === location.origin) {
            location.assign('/login?next=classic');
        }
        return response;
    };

    // Add "Log out" to the end of the main menu.
    const menu = document.querySelector('#offcanvasMenu .offcanvas-body');
    if (!menu) {
        return;
    }
    const icon = document.createElement('span');
    icon.className = 'mi me-2';
    icon.textContent = 'logout';

    const button = document.createElement('button');
    button.className = 'dropdown-item py-2 alwaysEnabled';
    button.append(icon, 'Log out');

    const form = document.createElement('form');
    form.method = 'post';
    form.action = '/logout?next=classic';
    form.append(button);

    const divider = document.createElement('div');
    divider.className = 'dropdown-divider';
    menu.append(divider, form);
})();
