/* ==========================================================================
   Digital Graveyard - ambient scene & UI motion
   - builds the night-sky scene (stars, moon, fog, skyline, fireflies)
   - occasional bats and shooting stars
   - cursor lantern glow, skyline parallax
   - scroll-reveal for cards/panels and staggered table rows
   - count-up numbers on stat cards, ripple on buttons, back-to-top button
   - first-visit preloader
   Everything respects "prefers-reduced-motion".
   ========================================================================== */
(function () {
    'use strict';

    var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var isTouch = window.matchMedia && window.matchMedia('(hover: none)').matches;
    var rand = function (min, max) { return Math.random() * (max - min) + min; };

    /* ---------------- Scene ---------------- */
    function starShadows(count, maxY) {
        var parts = [];
        var w = Math.max(window.innerWidth, 1400);
        for (var i = 0; i < count; i++) {
            var a = rand(0.35, 1).toFixed(2);
            parts.push(Math.round(rand(0, w)) + 'px ' + Math.round(rand(0, maxY)) + 'px rgba(235,240,255,' + a + ')');
        }
        return parts.join(',');
    }

    function buildScene() {
        if (document.querySelector('.gy-scene') || document.body.hasAttribute('data-gy-no-scene')) {
            return;
        }

        var scene = document.createElement('div');
        scene.className = 'gy-scene';
        scene.setAttribute('aria-hidden', 'true');

        var skyH = Math.round(window.innerHeight * 0.75);
        ['layer-1', 'layer-2', 'layer-3'].forEach(function (layer, i) {
            var s = document.createElement('div');
            s.className = 'gy-stars ' + layer;
            s.style.boxShadow = starShadows([140, 60, 30][i], skyH);
            scene.appendChild(s);
        });

        scene.insertAdjacentHTML('beforeend',
            '<div class="gy-moon"></div>' +
            '<div class="gy-fog fog-3"></div>' +
            '<div class="gy-skyline far"></div>' +
            '<div class="gy-fog fog-1"></div>' +
            '<div class="gy-skyline near"></div>' +
            '<div class="gy-fog fog-2"></div>' +
            '<div class="gy-fireflies"></div>' +
            '<div class="gy-bats"></div>' +
            '<div class="gy-vignette"></div>'
        );

        document.body.insertBefore(scene, document.body.firstChild);

        if (reduceMotion) {
            return;
        }

        // fireflies & wisps
        var flies = scene.querySelector('.gy-fireflies');
        var count = window.innerWidth < 768 ? 10 : 22;
        for (var i = 0; i < count; i++) {
            var f = document.createElement('span');
            f.className = 'gy-firefly' + (Math.random() < 0.25 ? ' wisp' : '');
            f.style.left = rand(2, 98) + '%';
            f.style.top = rand(45, 96) + '%';
            f.style.setProperty('--dur', rand(10, 22).toFixed(1) + 's');
            f.style.setProperty('--delay', (-rand(0, 20)).toFixed(1) + 's');
            ['1', '2', '3'].forEach(function (n) {
                f.style.setProperty('--dx' + n, Math.round(rand(-90, 90)) + 'px');
                f.style.setProperty('--dy' + n, Math.round(rand(-70, 40)) + 'px');
            });
            flies.appendChild(f);
        }

        // bats & shooting stars, now and then
        var bats = scene.querySelector('.gy-bats');
        var batSvg = '<svg viewBox="0 0 64 30" fill="currentColor"><path d="M32 10c-2-4-5-5-7-4 1 2 0 4-2 5-3-4-9-6-15-5 4 2 6 6 6 10 3-2 7-2 9 1 2-3 5-4 7-3 1-2 1-3 2-4 1 1 1 2 2 4 2-1 5 0 7 3 2-3 6-3 9-1 0-4 2-8 6-10-6-1-12 1-15 5-2-1-3-3-2-5-2-1-5 0-7 4z"/></svg>';

        function launchBat() {
            if (document.hidden) { return; }
            var flock = Math.random() < 0.35 ? 3 : 1;
            for (var b = 0; b < flock; b++) {
                var bat = document.createElement('div');
                bat.className = 'gy-bat';
                bat.innerHTML = batSvg;
                bat.style.top = rand(6, 30) + 'vh';
                bat.style.setProperty('--s', rand(0.6, 1.1).toFixed(2));
                bat.style.setProperty('--dur', rand(11, 18).toFixed(1) + 's');
                bat.style.animationDelay = (b * rand(0.3, 0.9)).toFixed(2) + 's';
                bats.appendChild(bat);
                bat.addEventListener('animationend', function (e) {
                    if (e.target.classList.contains('gy-bat')) { e.target.remove(); }
                });
            }
        }

        function launchStar() {
            if (document.hidden) { return; }
            var s = document.createElement('div');
            s.className = 'gy-shooting-star';
            s.style.top = rand(4, 30) + 'vh';
            s.style.left = rand(45, 95) + 'vw';
            scene.appendChild(s);
            s.addEventListener('animationend', function () { s.remove(); });
        }

        setTimeout(launchBat, 4000);
        setInterval(launchBat, 26000);
        setInterval(launchStar, 9000);

        // skyline parallax with the mouse
        if (!isTouch) {
            var raf = null;
            window.addEventListener('mousemove', function (e) {
                if (raf) { return; }
                raf = requestAnimationFrame(function () {
                    var p = (e.clientX / window.innerWidth - 0.5).toFixed(3);
                    scene.style.setProperty('--gy-parallax', p);
                    raf = null;
                });
            });
        }
    }

    /* ---------------- Lantern glow ---------------- */
    function buildLantern() {
        if (reduceMotion || isTouch || document.querySelector('.gy-lantern')) { return; }
        var lantern = document.createElement('div');
        lantern.className = 'gy-lantern';
        lantern.setAttribute('aria-hidden', 'true');
        document.body.appendChild(lantern);
        window.addEventListener('mousemove', function (e) {
            lantern.style.setProperty('--gy-mx', e.clientX + 'px');
            lantern.style.setProperty('--gy-my', e.clientY + 'px');
        }, { passive: true });
    }

    /* ---------------- Reveal on scroll ---------------- */
    var REVEAL_SELECTOR = [
        '.content-card', '.card', '.stat-card', '.map-section', '.details-card',
        '.quick-action', '.welcome-panel', '.content-panel', '.action-card',
        '.section-block', '.details-panel', '.map-header', '.form-card', '.auth-card',
        '.page-heading', '.timeline-item', '.info-card', '.summary-card', '.filter-card',
        '.request-card', '.task-card', '.panel', '[data-gy-reveal]'
    ].join(',');

    function setupReveal() {
        var nodes = Array.prototype.slice.call(document.querySelectorAll(REVEAL_SELECTOR));
        // do not animate cards nested in another revealed card
        nodes = nodes.filter(function (n) {
            var p = n.parentElement && n.parentElement.closest(REVEAL_SELECTOR);
            return !p && !n.closest('.modal') && !n.closest('[data-gy-static]');
        });

        if (reduceMotion || !('IntersectionObserver' in window)) {
            return;
        }

        var io = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    var el = entry.target;
                    el.classList.add('is-visible');
                    io.unobserve(el);
                    // hand the element back to its own hover transitions once it has risen
                    var delay = parseInt(el.style.getPropertyValue('--gy-delay'), 10) || 0;
                    setTimeout(function () {
                        el.classList.remove('gy-reveal', 'is-visible');
                    }, delay + 1000);
                }
            });
        }, { threshold: 0.08, rootMargin: '0px 0px -30px 0px' });

        // stagger siblings that share a parent
        var groupIndex = new Map();
        nodes.forEach(function (n) {
            var parent = n.parentElement;
            var i = groupIndex.get(parent) || 0;
            groupIndex.set(parent, i + 1);
            n.style.setProperty('--gy-delay', Math.min(i * 90, 540) + 'ms');
            n.classList.add('gy-reveal');
            io.observe(n);
        });

        // table rows ripple in one after another
        document.querySelectorAll('.table tbody').forEach(function (tbody) {
            Array.prototype.slice.call(tbody.rows, 0, 40).forEach(function (row, i) {
                row.style.setProperty('--gy-delay', (200 + i * 45) + 'ms');
                row.classList.add('gy-row-reveal');
            });
        });
    }

    /* ---------------- Count-up numbers ---------------- */
    function setupCounters() {
        if (reduceMotion) { return; }
        var els = document.querySelectorAll('.stat-number, .stat-value, [data-gy-count]');
        els.forEach(function (el) {
            if (el.children.length) { return; }
            var raw = el.textContent.trim();
            var match = raw.match(/^([^\d-]*)(-?[\d,]+(?:\.\d+)?)(.*)$/);
            if (!match) { return; }
            var target = parseFloat(match[2].replace(/,/g, ''));
            if (!isFinite(target) || Math.abs(target) > 1e9) { return; }
            var decimals = (match[2].split('.')[1] || '').length;
            var prefix = match[1], suffix = match[3];
            var start = null, duration = 1400;
            el.textContent = prefix + (0).toFixed(decimals) + suffix;
            function step(ts) {
                if (!start) { start = ts; }
                var t = Math.min((ts - start) / duration, 1);
                var eased = 1 - Math.pow(1 - t, 3);
                var v = (target * eased).toFixed(decimals);
                el.textContent = prefix + Number(v).toLocaleString(undefined, { minimumFractionDigits: decimals, maximumFractionDigits: decimals }) + suffix;
                if (t < 1) { requestAnimationFrame(step); } else { el.textContent = raw; }
            }
            setTimeout(function () { requestAnimationFrame(step); }, 350);
        });
    }

    /* ---------------- Button ripple ---------------- */
    function setupRipple() {
        if (reduceMotion) { return; }
        document.addEventListener('click', function (e) {
            var btn = e.target.closest('.btn, .btn-auth, .btn-green, .map-button, .form-submit');
            if (!btn) { return; }
            var rect = btn.getBoundingClientRect();
            var size = Math.max(rect.width, rect.height);
            var r = document.createElement('span');
            r.className = 'gy-ripple';
            r.style.width = r.style.height = size + 'px';
            r.style.left = (e.clientX - rect.left - size / 2) + 'px';
            r.style.top = (e.clientY - rect.top - size / 2) + 'px';
            var pos = getComputedStyle(btn).position;
            if (pos === 'static') { btn.style.position = 'relative'; }
            btn.style.overflow = 'hidden';
            btn.appendChild(r);
            setTimeout(function () { r.remove(); }, 700);
        });
    }

    /* ---------------- Back-to-top ---------------- */
    function setupToTop() {
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'gy-to-top';
        btn.setAttribute('aria-label', 'Back to top');
        btn.innerHTML = '<i class="bi bi-arrow-up"></i>';
        document.body.appendChild(btn);
        btn.addEventListener('click', function () { window.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' }); });
        var onScroll = function () { btn.classList.toggle('is-visible', window.scrollY > 420); };
        window.addEventListener('scroll', onScroll, { passive: true });
        onScroll();
    }

    /* ---------------- Preloader ---------------- */
    function finishPreloader() {
        var pre = document.querySelector('.gy-preloader');
        if (!pre) { return; }
        try { sessionStorage.setItem('gyVisited', '1'); } catch (e) { /* private mode */ }
        setTimeout(function () {
            pre.classList.add('is-done');
            setTimeout(function () { pre.remove(); }, 900);
        }, document.documentElement.classList.contains('gy-show-loader') ? 900 : 0);
    }

    /* ---------------- Auto-dismiss flash messages ---------------- */
    function setupAlerts() {
        document.querySelectorAll('[data-page-section="flash-messages"] .alert.alert-dismissible').forEach(function (al, i) {
            setTimeout(function () {
                if (window.bootstrap && window.bootstrap.Alert && document.body.contains(al)) {
                    window.bootstrap.Alert.getOrCreateInstance(al).close();
                }
            }, 7000 + i * 600);
        });
    }

    function init() {
        buildScene();
        buildLantern();
        setupReveal();
        setupCounters();
        setupRipple();
        setupToTop();
        setupAlerts();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
    window.addEventListener('load', finishPreloader);
})();
