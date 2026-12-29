/* ==========================================================================
   Light / Dark mode switch
   --------------------------------------------------------------------------
   The theme is set before the page draws by a small script in each layout's
   <head>; this file only adds the switch button and remembers the choice
   (localStorage "gy-theme"). Light is the default.
   ========================================================================== */
(function () {
    'use strict';

    var root = document.documentElement;

    function currentTheme() {
        return root.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
    }

    function applyTheme(theme) {
        root.setAttribute('data-theme', theme);
        root.setAttribute('data-bs-theme', theme);
        try { localStorage.setItem('gy-theme', theme); } catch (e) { /* private mode */ }
    }

    function updateButton(btn) {
        var dark = currentTheme() === 'dark';
        btn.innerHTML =
            '<span class="gy-theme-icon" aria-hidden="true">' + (dark ? '☀️' : '🌙') + '</span>' +
            '<span>' + (dark ? 'Light mode' : 'Dark mode') + '</span>';
        btn.setAttribute('aria-label', dark ? 'Switch to light mode' : 'Switch to dark mode');
        btn.setAttribute('aria-pressed', dark ? 'true' : 'false');
    }

    function setup() {
        if (document.querySelector('.gy-theme-toggle')) { return; }

        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'gy-theme-toggle';
        updateButton(btn);

        btn.addEventListener('click', function () {
            applyTheme(currentTheme() === 'dark' ? 'light' : 'dark');
            updateButton(btn);
        });

        document.body.appendChild(btn);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', setup);
    } else {
        setup();
    }
    
})();
