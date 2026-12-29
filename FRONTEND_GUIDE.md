# Digital Graveyard - Frontend Guide

The frontend uses a **"Moonlit Cemetery"** theme: a night sky with twinkling stars,
a glowing moon, drifting fog, headstone silhouettes, fireflies, the odd bat and
shooting star, carved-stone cards, candle-gold buttons and headstone-shaped grave tiles.

## Folder structure

`static/css` follows the same folders as `Graveyard_App/templates`. Every template
has a stylesheet with the same name:

```
static/
├── css/
│   ├── global/                 <- shared by every page
│   │   ├── variables.css       colours, fonts, timings (change the theme here)
│   │   ├── base.css            page background, typography, Bootstrap dark mapping
│   │   ├── animations.css      keyframes + scroll-reveal + reduced-motion rules
│   │   ├── components.css      cards, buttons, forms, tables, badges, alerts...
│   │   ├── ambient.css         sky, moon, fog, skyline, fireflies, bats, preloader
│   │   └── light-theme.css     light mode colours (default) + Light/Dark switch
│   ├── master/                 base.css, base-form.css, nav.css, messages.css, simple_form.css
│   ├── Auth/                   auth_base.css, login.css, register.css
│   ├── Project/                dashboard.css, customer_dashboard.css
│   ├── public/                 public_base.css, home.css, graveyard_map.css (public website)
│   ├── bookings/  burials/  deceased/  family_graves/
│   ├── graves/  maintenance/  payments/  staff/
├── js/global/graveyard.js      builds the scene and runs the animations
├── js/global/theme.js          Light / Dark mode switch (remembers the choice)
└── images/                     graveyard-skyline.svg, graveyard-skyline-far.svg, favicon.svg
```

## How the CSS is loaded

1. The three layouts (`master/base.html`, `master/base-form.html`, `Auth/auth_base.html`)
   load Bootstrap, the Google Fonts, the five `global/*.css` files and their own layout CSS.
2. Each page template adds its own file inside `{% block extra_css %}`:

   ```django
   {% extends 'master/base.html' %}
   {% load static %}

   {% block extra_css %}
   <link rel="stylesheet" href="{% static 'css/graves/grave_list.css' %}">
   {% endblock %}
   ```

3. All the old inline `<style>` blocks were moved into these files and re-coloured
   for the dark theme. Each page file has two parts:
   *Page styles moved out of the template* and *Graveyard enhancements*.

## Settings

`Project_Graveyard/settings.py` now has:

```python
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'   # only used by collectstatic when deploying
```

## Animations

| Effect | Where |
|---|---|
| Night sky, moon, fog, parallax headstones, fireflies, bats, shooting stars | every page (`ambient.css` + `graveyard.js`) |
| Lantern glow that follows the mouse | desktop only |
| Cards rise out of the mist as you scroll; table rows appear one by one | every page |
| Count-up numbers on stat cards | dashboards, timeline, maintenance |
| Grave tiles rise like headstones; hover glows blue; booked lamps flicker | admin dashboard, customer map |
| Gold sheen + ripple on buttons | all buttons |
| Candle flame on the active sidebar link | sidebar |
| First-visit preloader (shown once per browser session) | all layouts |
| Back-to-top lantern button | all pages |

Animations switch off automatically for people who turn on "reduce motion"
in their operating system, and the scene is hidden when printing.

## Handy tweaks

* **Change colours:** edit `static/css/global/variables.css` (e.g. `--gy-gold`).
* **Turn off the scene on a page:** add `data-gy-no-scene` to that page's `<body>`.
* **Animate any element on scroll:** add the attribute `data-gy-reveal`.
* **Count up any number:** add the attribute `data-gy-count`.
* **Fewer fireflies / bats:** see `buildScene()` in `static/js/global/graveyard.js`.
