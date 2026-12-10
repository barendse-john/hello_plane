# Designing in Figma → code

> Note (Dec 2026): the app was rebuilt as RDS with new screens (login, order, pick screen, robot map, stock, admin, AMOS).
> The Figma file still shows the older Hello Plane screens. Use it for the look (colours, components); the frame → file table below
> is out of date until the Figma file is updated.

Figma file: **Hello Plane – Screens**
https://www.figma.com/design/6n15sJHGRvu0EIMUSu7hIy

## What's in the file
**Screens page** – one frame per screen, built from the components:

| Figma frame | Code files |
|---|---|
| 01 Home (role picker) | `app/static/index.html`, `css/home.css` |
| 02 Technician (tablet) | `technician.html`, `js/technician.js`, `css/technician.css` |
| 03 Runner (phone) | `runner.html`, `js/runner.js`, `css/runner.css` |
| 04 Magazine (desktop) | `magazine.html`, `js/magazine.js`, `css/magazine.css` |
| 05 Overview (big screen) | `dashboard.html`, `js/dashboard.js`, `css/dashboard.css` |
| 06 MRO system (mock) | `mro.html`, `js/mro.js` |

**Components page** – Button, Status chip, Progress, Header, Field, Item row, KPI tile, Order card.
These map to the shared styles in `css/components.css` and `css/base.css`.

**Variables** (collection "Hello Plane") – the same colours as the `:root` variables in `css/base.css`:

| Figma variable | CSS variable |
|---|---|
| color/navy, color/navy-2, color/yellow | `--navy`, `--navy-2`, `--yellow` |
| color/bg, color/card, color/text, color/muted, color/line | `--bg`, `--card`, `--text`, `--muted`, `--line` |
| color/green, color/red | `--green`, `--red` |
| status/*-bg, status/*-fg | `.s-<status>` classes in `components.css` |

Change a colour variable in Figma → every screen updates → change the same CSS variable in `base.css`.

**Fonts:** Figma uses Inter (and Roboto Mono for codes) as a stand-in for the app's system font stack.

## Workflow
1. Play with a screen in Figma (duplicate the frame first if you want to keep the original).
2. Copy the link to the frame (right-click → Copy link to selection).
3. Ask the AI: *"Update the technician screen to match this Figma frame: <link>. Keep using the existing API calls and `common.js`."*
4. Only that screen's HTML/CSS/JS (and maybe `components.css` / `base.css`) should change. The backend stays the same.

Rule for the AI: the Figma file is the source of truth for the **look**; the code is the source of truth for **behaviour** (API calls, live updates, status flow).
