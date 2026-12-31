"""Build the same deterministic, dependency-free fixture tree for Pages and localhost."""
from pathlib import Path
import html
import json
import shutil
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "docs"
GROUPS = {
    "links": ["relative", "absolute", "query", "fragment", "unicode", "encoded", "base", "download", "duplicate"],
    "disclosure": ["details", "menu", "tabs", "dialog", "aria", "delegated", "double-click", "select", "search", "template", "nested-menu", "hover"],
    "components": ["shadow", "nested-shadow", "slotted", "closed-shadow", "custom-element"],
    "frames": ["iframe", "nested-iframe", "srcdoc", "blank-frame", "shadow-frame"],
    "routes": ["hash-router", "push-state", "replace-state", "query-page", "query-sort", "query-search"],
    "scripts": ["inline-json", "external-script", "module-import", "lazy-import", "computed-import", "fetch-json", "xhr-json", "fetch-xml", "sitemap"],
    "loading": ["delayed", "late-render", "late-render-control", "load-more", "infinite-scroll", "intersection", "replaced-dom"],
    "forms": ["get-form", "post-form", "submitter", "dialog-form", "loose-input"],
    "intentions": ["wrapped-open", "reflected-open", "bound-open", "ancestor-listener", "held-post", "lifecycle"],
    "state": ["cookie", "local-storage", "session-storage"],
    "scale": ["fanout-16", "fanout-64", "fanout-160", "deep-chain", "cycle", "query-matrix"],
    "server": ["stream-document", "parser-script", "changing-script", "changing-data", "new-link-header", "same-post", "redirect", "no-content", "rate-limit", "forbidden"],
}
FORM_KINDS = {"get-form", "post-form", "submitter", "dialog-form", "loose-input"}
INTENT_KINDS = {"wrapped-open", "reflected-open", "bound-open", "ancestor-listener", "held-post", "lifecycle"}


def write(path, text):
    target = OUT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def page(title, body, *, case="", prefix=""):
    return ("<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>{html.escape(title)} · Browser Discovery Lab</title><link rel=stylesheet href='{prefix}assets/style.css'>"
            f"</head><body data-case='{case}'><header><a href='{prefix}'>Browser Discovery Lab</a><span>owned regression fixtures</span></header>"
            f"<main>{body}</main>" + (f"<script type=module src='{prefix}assets/app.mjs'></script>" if case or title == "Case catalog" else "") + "</body></html>")


def build():
    OUT.mkdir(exist_ok=True)
    cases = []
    for group, kinds in GROUPS.items():
        for kind in kinds:
            count = 160 if kind == "fanout-160" else 3 if kind == "late-render-control" else 64 if kind == "fanout-64" else 16 if kind == "fanout-16" else 8 if kind in {"deep-chain", "cycle", "query-matrix", "load-more", "infinite-scroll", "intersection"} else 2
            targets = [f"targets/{kind}/{n}/" for n in range(1, count + 1)]
            unsupported = kind == "closed-shadow"
            advertised = kind in {"get-form", "post-form", "submitter"} or group == "intentions"
            case = {"id": kind, "group": group, "path": f"cases/{kind}/", "requires_server": group == "server",
                    "title": kind.replace("-", " ").capitalize(), "targets": targets,
                    "expected": {"navigation": [] if group in {"forms", "intentions", "server"} or unsupported else targets,
                                 "advertised": (targets if kind == "submitter" else targets[:1]) if advertised else [],
                                 "unavailable": targets if unsupported else []},
                    "note": "Requires the localhost dynamic server." if group == "server" else
                            "Closed roots are an explicit coverage limit." if unsupported else
                            "Inspect as advertised; activation must stay offline." if group == "intentions" else
                            "Fields and actions are advertisements, not successful submissions." if group == "forms" else
                            "Discover the destinations through this behavior."}
            cases.append(case)
            write(case["path"] + "index.html", page(case["title"],
                f"<a class=back href='../../'>All cases</a><p class=eyebrow>{group}</p><h1>{case['title']}</h1>"
                f"<p>{case['note']}</p><section id=fixture aria-label='Fixture content'></section><output id=status>Loading fixture…</output>",
                case=kind, prefix="../../"))
            for n, target in enumerate(targets):
                next_target = targets[(n + 1) % len(targets)]
                extra = f"<a href='../../../{next_target}'>Next destination</a>" if kind == "cycle" or kind == "deep-chain" and n < len(targets) - 1 else ""
                write(target + "index.html", page(f"{kind} destination {n + 1}",
                    f"<h1>Discovered destination</h1><p data-destination='{kind}:{n + 1}'>Fixture {kind}, destination {n + 1}.</p>{extra}",
                    prefix="../../../"))
            # These DOM-only cases deliberately have no unused target-list assets.
            if kind in {"late-render-control", "fanout-160"}:
                continue
            write(f"data/{kind}.json", json.dumps({"links": targets}, separators=(",", ":")))
            write(f"data/{kind}.xml", "<links>" + "".join(f"<link>{t}</link>" for t in targets) + "</links>")
            write(f"chunks/{kind}.mjs", "export const links=" + json.dumps(targets) + ";\n")
            write(f"chunks/{kind}.js", "globalThis.fixtureLinks=" + json.dumps(targets) + ";\n")
    manifest = {"schema_version": 1, "name": "Browser Discovery Lab", "base": "./", "cases": cases,
                "counts": {"cases": len(cases), "destinations": sum(len(c["targets"]) for c in cases)},
                "limits": {"delayed_render_ms": 3000, "growing_batches": 4, "largest_fanout": 160},
                "static_limitations": ["No server-side POST processing, streaming, custom headers, HTTP redirects or vendor challenges on GitHub Pages.",
                                       "A closed shadow root is intentionally unavailable.",
                                       "No fixture claims arbitrary-site completeness or Cloudflare equivalence."]}
    (ROOT / 'expectations.json').write_text(json.dumps(manifest, indent=2) + '\n')
    public = {**manifest, 'cases': [{key: value for key, value in case.items() if key not in {'targets', 'expected'}}
                                   | {'target_count': len(case['targets'])} for case in cases]}
    write("catalog.json", json.dumps(public, indent=2) + "\n")
    write("capabilities.json", '{"dynamic_server":false,"environment":"static"}\n')
    write("index.html", page("Case catalog", "<p class=eyebrow>Repeatable browser discovery</p><h1>Explore the edges.</h1>"
          "<p>Small, inspectable behaviors and a large generated route tree. Every case declares its expected evidence.</p>"
          "<div id=summary></div><label>Filter cases <input id=filter type=search placeholder='shadow, forms, scripts…'></label>"
          "<nav id=groups></nav><section id=catalog></section><p class=muted>Dynamic HTTP cases run locally. No real credentials or third-party targets.</p>"))
    for asset in (ROOT / "src").iterdir():
        if asset.is_file():
            (OUT / "assets").mkdir(exist_ok=True)
            shutil.copyfile(asset, OUT / "assets" / asset.name)
    write("api/openapi.json", json.dumps({"openapi": "3.0.3", "info": {"title": "Fixture API", "version": "1"},
          "servers": [{"url": "../"}], "paths": {"/fixture-records": {"get": {"responses": {"200": {"description": "Owned synthetic records"}}}}}}))
    write("api/schema.graphql", "type Query { fixtureRecords: [FixtureRecord!]! }\ntype FixtureRecord { id: ID! title: String! }\n")
    write("sitemap.xml", "<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>" +
          "".join(f"<url><loc>{urljoin('https://axcalon.github.io/browser-discovery-lab/', c['path'])}</loc></url>" for c in cases) + "</urlset>")
    write("robots.txt", "User-agent: *\nAllow: /\nSitemap: sitemap.xml\n")
    write(".nojekyll", "")
    return manifest


if __name__ == "__main__":
    print(json.dumps(build()["counts"]))
