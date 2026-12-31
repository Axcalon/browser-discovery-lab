# Browser Discovery Lab

Owned, deterministic fixtures for automatic browser enumeration. The generated static tree is published through GitHub Pages; the same files run locally with additional HTTP behavior.

`expectations.json` declares each case, its destinations, required capabilities and expected evidence. It stays outside the served tree. The website's `catalog.json` contains public case metadata; each fixture reveals its own destinations. Navigation, advertised operations and intentionally unavailable content are separate expectations. Counts describe fixtures, not scanner coverage.

## Run

```sh
python3 build.py
python3 server.py --port 8080
```

Open `http://127.0.0.1:8080/`. The server binds to loopback. `--static` serves the Pages capabilities instead of the dynamic HTTP cases.

## Coverage

Links and document bases; queries and hash/history routes; menus, dialogs, tabs and controls; open/closed shadow roots; same-origin and inherited frames; modules, JSON and XML; delayed rendering and bounded growing lists; native forms; opaque listeners and held intentions; visitor storage; deep, cyclic and wide route graphs.

`late-render-control` schedules two computed DOM destinations after 3000 ms and has a separate button revealing one immediate destination. The timer belongs to each page instance; exploring the button in another page does not reveal the original page’s immediate destination. `fanout-160` links 160 ordinary destination pages with the standard repeated header, independently of the smaller fanout cases. Both cases work on Pages and have no unused target-list data or chunk assets.

Local-only HTTP cases cover streamed documents, parser-blocking assets, changing scripts/data, new metadata headers on unchanged bodies, real POST responses, redirects, 204, 403 and 429. GitHub Pages cannot reproduce these server behaviors. Generic denied responses are not replicas of Cloudflare or other providers.

## Validate

```sh
python3 -m unittest discover -s tests
python3 tests/browser_smoke.py
```

The browser check needs Playwright and its Chromium browser, or `LAB_CAMOUFOX=1` with an existing Camoufox installation. It tests fixture behavior, including the independent delayed-page timer and all 160 fanout links; it does not assert that a crawler discovers them. Axcalon's actual enumeration and production-image acceptance remain separate checks.

Add a minimal case and expected outcomes for each reproduced discovery regression. Keep examples synthetic, bounded and contained in this site. No real scan artifacts, credentials, production URLs, third-party network calls or provider-bypass claims belong here.
