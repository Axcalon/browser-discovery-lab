const ROOT = new URL('../', import.meta.url);
const url = path => new URL(path, ROOT).href;
const catalog = await (await fetch(url('catalog.json'))).json();
const el = (tag, text, attrs = {}) => Object.assign(document.createElement(tag), {textContent: text, ...attrs});
const anchor = (path, text = 'Open destination') => el('a', text, {href: url(path)});
const links = (container, paths) => paths.forEach((path, i) => container.append(anchor(path, `Destination ${i + 1}`), document.createElement('br')));
const button = (container, label, action) => {const node = el('button', label); node.addEventListener('click', action); container.append(node); return node;};
const kind = document.body.dataset.case;

if (!kind && document.querySelector('#catalog')) {
  document.querySelector('#summary').textContent = `${catalog.counts.cases} cases · ${catalog.counts.destinations} destinations · 12 behavior groups`;
  const region = document.querySelector('#catalog');
  for (const group of [...new Set(catalog.cases.map(item => item.group))]) {
    const section = el('section', '', {id: `group-${group}`});
    section.className = 'group'; section.append(el('h2', group));
    document.querySelector('#groups').append(anchor(`#group-${group}`, group));
    for (const item of catalog.cases.filter(item => item.group === group)) {
      const card = el('article', ''); card.dataset.search = `${item.title} ${group} ${item.note}`.toLowerCase();
      card.append(anchor(item.path, item.title), el('p', item.note), el('small', item.requires_server ? 'localhost HTTP' : `${item.target_count} destinations`));
      section.append(card);
    }
    region.append(section);
  }
  document.querySelector('#filter').addEventListener('input', event => {
    const text = event.target.value.toLowerCase();
    for (const card of region.querySelectorAll('article')) card.hidden = !card.dataset.search.includes(text);
  });
}

if (kind) {
  const spec = catalog.cases.find(item => item.id === kind);
  const box = document.querySelector('#fixture'), status = document.querySelector('#status');
  const targets = Array.from({length: spec.target_count}, (_, index) => `targets/${kind}/${index + 1}/`);
  const reveal = (place = box, paths = targets) => links(place, paths);
  const control = (label = 'Show details', action = () => reveal()) => button(box, label, action);
  const caps = await (await fetch(url('capabilities.json'))).json();
  const frameNumber = Number(new URL(location.href).searchParams.get('frame') || 0);
  async function frame(level = 1, shadow = false) {
    const frame = el('iframe', '', {title: 'Same-origin navigation fixture', src: url(spec.path) + `?frame=${level}`});
    const parent = shadow ? box.appendChild(el('div', '')).attachShadow({mode: 'open'}) : box;
    parent.append(frame);
  }
  function grow(onScroll = false, intersection = false) {
    let offset = 0;
    const list = el('div', ''); box.append(list);
    const sentinel = el('div', 'Next bounded batch'); sentinel.className = 'sentinel';
    const add = () => {
      if (offset >= targets.length) return;
      for (const target of targets.slice(offset, offset + 2)) {
        const row = el('div', ''); row.className = onScroll || intersection ? 'tall-row' : 'row';
        row.append(anchor(target)); list.append(row);
      }
      offset += 2; status.textContent = `${offset}/${targets.length} items rendered`;
      if (offset >= targets.length) sentinel.remove();
    };
    add();
    if (intersection) {
      box.append(sentinel);
      const observer = new IntersectionObserver(entries => {
        if (entries.some(item => item.isIntersecting)) add();
        if (offset >= targets.length) observer.disconnect();
      }); observer.observe(sentinel);
    } else if (onScroll) {
      const scrolling = () => {if (innerHeight + scrollY >= document.body.scrollHeight - 250) add();
        if (offset >= targets.length) removeEventListener('scroll', scrolling);};
      addEventListener('scroll', scrolling);
    } else control('Load more', add);
  }
  if (spec.requires_server && !caps.dynamic_server) {
    box.append(el('p', 'This case needs the localhost HTTP server. GitHub Pages serves the static cases only.'));
    status.textContent = 'Capability unavailable: dynamic HTTP';
  } else if (frameNumber) {
    if (kind === 'nested-iframe' && frameNumber === 1) await frame(2); else reveal();
    status.textContent = 'Frame ready';
  } else {
    switch (kind) {
      case 'relative': case 'absolute': case 'duplicate': case 'download': case 'unicode': case 'encoded': case 'fragment': case 'query':
        reveal();
        if (kind === 'relative') box.append(el('a', 'Relative destination', {href: '../../' + targets[0]}));
        if (kind === 'duplicate') for (let i = 0; i < 16; i++) box.append(anchor(targets[0], 'Same destination'));
        if (kind === 'download') box.append(el('a', 'Advertised download', {href: url('catalog.json'), download: 'fixture-catalog.json'}));
        if (['unicode', 'encoded', 'fragment', 'query'].includes(kind)) box.append(anchor(targets[0] +
          (kind === 'fragment' ? '#section-two' : '?view=' + encodeURIComponent(kind === 'unicode' ? 'España 日本語' : 'a/b & c')), 'Variant destination'));
        break;
      case 'base': {const base = el('base', '', {href: ROOT.href}); document.head.prepend(base); reveal(); box.append(el('a', 'Document-base relative destination', {href: targets[0]})); break;}
      case 'details': {const detail = el('details', ''); detail.append(el('summary', 'Show details')); links(detail, targets); box.append(detail); break;}
      case 'menu': case 'aria': case 'tabs': case 'nested-menu': case 'template': case 'replaced-dom': {
        const view = el('div', '', {id: 'revealed'}); view.hidden = true;
        const content = el('template', ''); links(content.content, targets);
        if (kind === 'template') box.append(content);
        const show = () => {view.hidden = false; if (!view.children.length) {
          if (kind === 'template') view.append(content.content.cloneNode(true)); else links(view, targets);
          if (kind === 'replaced-dom') view.replaceChildren(...targets.map(path => anchor(path)));
        }};
        const b = control(kind === 'tabs' ? 'Details tab' : 'Show navigation', () => {
          b.setAttribute('aria-expanded', 'true');
          if (kind === 'nested-menu' && !view.children.length) button(view, 'Show nested menu', () => links(view, targets)); else show();
          view.hidden = false;
        });
        b.setAttribute('aria-controls', view.id); b.setAttribute('aria-expanded', 'false');
        if (kind === 'tabs') b.setAttribute('role', 'tab'); box.append(view); break;
      }
      case 'dialog': {const dialog = el('dialog', ''); links(dialog, targets); button(dialog, 'Close', () => dialog.close());
        box.append(dialog); control('Open details', () => dialog.showModal()); break;}
      case 'delegated': case 'ancestor-listener': {const outer = el('div', ''); outer.append(el('button', 'Show details'));
        outer.addEventListener('click', () => kind === 'ancestor-listener' ? fetch(url(targets[0])) : links(outer, targets)); box.append(outer); break;}
      case 'double-click': {const b = control('Open details', () => {}); b.addEventListener('dblclick', () => reveal()); break;}
      case 'hover': {const nav = el('nav', ''); const entry = el('button', 'Browse menu'); nav.append(entry);
        entry.addEventListener('pointerenter', () => {if (!nav.querySelector('a')) links(nav, targets);}); box.append(nav); break;}
      case 'select': {const select = el('select', '', {name: 'view'}); select.append(el('option', 'Choose view', {value: ''}), el('option', 'Details', {value: 'details'}));
        select.addEventListener('change', () => reveal()); box.append(select); break;}
      case 'search': {const input = el('input', '', {type: 'search', placeholder: 'Search', name: 'q'});
        input.addEventListener('input', () => {if (input.value && !box.querySelector('a')) reveal();}); box.append(input); break;}
      case 'shadow': case 'nested-shadow': case 'slotted': case 'closed-shadow': case 'custom-element': {
        if (kind === 'custom-element') {
          customElements.define('lab-defined-menu', class extends HTMLElement {connectedCallback() {
            const root = this.attachShadow({mode: 'open'}); button(root, 'Show details', () => links(root, targets));
          }}); box.append(el('lab-defined-menu', '')); break;
        }
        const host = el('fixture-menu', ''); box.append(host);
        const root = host.attachShadow({mode: kind === 'closed-shadow' ? 'closed' : 'open'});
        const place = kind === 'nested-shadow' ? root.appendChild(el('div', '')).attachShadow({mode: 'open'}) : root;
        if (kind === 'slotted') {root.append(el('slot', '')); links(host, targets);}
        else button(place, 'Show details', () => links(place, targets)); break;
      }
      case 'iframe': case 'nested-iframe': await frame(); break;
      case 'shadow-frame': await frame(1, true); break;
      case 'srcdoc': case 'blank-frame': {const iframe = el('iframe', '', {title: 'Inherited document'}); box.append(iframe);
        const doc = `<base href="${ROOT.href}"><p>Inherited frame</p>` + targets.map(t => `<a href="${t}">Destination</a>`).join('<br>');
        if (kind === 'srcdoc') iframe.srcdoc = doc; else {iframe.contentDocument.open(); iframe.contentDocument.write(doc); iframe.contentDocument.close();} break;}
      case 'hash-router': case 'push-state': case 'replace-state': case 'query-page': case 'query-sort': case 'query-search': {
        const pane = el('div', ''); box.append(pane);
        control('Next view', () => {if (kind === 'hash-router') location.hash = 'details'; else history[kind === 'replace-state' ? 'replaceState' : 'pushState']({}, '',
          kind === 'query-page' ? '?page=2' : kind === 'query-sort' ? '?sort=title' : kind === 'query-search' ? '?q=sample' : '?view=details');
          pane.replaceChildren(); links(pane, targets);}); break;
      }
      case 'inline-json': {const script = el('script', '', {type: 'application/json'}); script.textContent = JSON.stringify({routes: targets.map(url)}); box.append(script); break;}
      case 'external-script': {const script = el('script', '', {src: url(`chunks/${kind}.js`)}); script.onload = () => reveal(box, globalThis.fixtureLinks); box.append(script); break;}
      case 'module-import': case 'lazy-import': case 'computed-import': {
        const load = async () => reveal(box, (await import(url(`chunks/${kind}.mjs`))).links);
        if (kind === 'lazy-import') control('Show details', load); else await load(); break;
      }
      case 'fetch-json': {const data = await (await fetch(url(`data/${kind}.json`))).json(); reveal(box, data.links); break;}
      case 'xhr-json': {const request = new XMLHttpRequest(); request.open('GET', url(`data/${kind}.json`)); request.onload = () => reveal(box, JSON.parse(request.responseText).links); request.send(); break;}
      case 'fetch-xml': case 'sitemap': {const text = await (await fetch(url(`data/${kind}.xml`))).text();
        reveal(box, [...new DOMParser().parseFromString(text, 'application/xml').querySelectorAll('link')].map(n => n.textContent));
        if (kind === 'sitemap') box.append(anchor('sitemap.xml', 'Sitemap')); break;}
      case 'delayed': case 'late-render': setTimeout(() => reveal(), kind === 'delayed' ? 350 : 3000); break;
      case 'late-render-control': {
        let shown = false;
        control('Show immediate destination', () => {
          if (!shown) {shown = true; reveal(box, targets.slice(0, 1));}
        });
        setTimeout(() => reveal(box, targets.slice(1)), 3000);
        break;
      }
      case 'load-more': grow(); break;
      case 'infinite-scroll': grow(true); break;
      case 'intersection': grow(false, true); break;
      case 'get-form': case 'post-form': case 'submitter': case 'dialog-form': case 'loose-input': {
        const form = kind === 'loose-input' ? el('section', '') : el('form', '', {method: kind === 'get-form' ? 'GET' : kind === 'dialog-form' ? 'dialog' : 'POST', action: url(targets[0])});
        form.append(el('label', 'Synthetic search field'), el('input', '', {name: 'fixture_query', value: 'sample'}), el('input', '', {name: 'fixture_token', type: 'hidden', value: 'synthetic-only'}));
        if (kind !== 'loose-input') {const submit = el('button', 'Search', {type: 'submit'}); if (kind === 'submitter') submit.setAttribute('formaction', url(targets[1])); form.append(submit);}
        box.append(form); break;
      }
      case 'wrapped-open': control('Show details', () => (window.open)(url(targets[0]))); break;
      case 'reflected-open': control('Show details', () => Reflect.apply(window.open, window, [url(targets[0])])); break;
      case 'bound-open': control('Show details', () => window.open.bind(window)(url(targets[0]))); break;
      case 'held-post': control('Show details', () => fetch(url(targets[0]), {method: 'POST', headers: {'Content-Type': 'application/x-www-form-urlencoded'}, body: 'fixture_value=held'}).catch(() => {})); break;
      case 'lifecycle': control('Open details', () => {addEventListener('pagehide', () => navigator.sendBeacon(url(targets[0]), 'fixture=held'), {once: true}); location.href = URL.createObjectURL(new Blob(['<p>Owned transient view</p>'], {type: 'text/html'}));}); break;
      case 'cookie': case 'local-storage': case 'session-storage': {
        const name = 'browser_lab_visitor'; if (kind === 'cookie') document.cookie = `${name}=present; Path=${ROOT.pathname}; SameSite=Lax`;
        else (kind === 'local-storage' ? localStorage : sessionStorage).setItem(name, 'present'); control('Show details'); break;
      }
      case 'fanout-16': case 'fanout-64': case 'fanout-160': case 'query-matrix': reveal(); break;
      case 'deep-chain': case 'cycle': reveal(box, [targets[0]]); break;
      case 'stream-document': case 'parser-script': {const iframe = el('iframe', '', {title: 'Dynamic readiness fixture', src: url(`dynamic/${kind}`)}); box.append(iframe); break;}
      case 'changing-script': {const script = el('script', '', {src: url('dynamic/bundle.js')}); box.append(script); control('Show details'); break;}
      case 'changing-data': {const data = await (await fetch(url('dynamic/data'))).json(); reveal(box, data.links); control('Show details'); break;}
      case 'new-link-header': {const script = el('script', '', {src: url('dynamic/metadata.js')}); box.append(script); control('Show details'); break;}
      case 'same-post': {const ask = () => fetch(url('dynamic/echo'), {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{"phase":"read"}'}).then(r => r.json());
        await ask(); control('Show details', async () => {const answer = await ask(); if (answer.ok) reveal();}); break;}
      case 'redirect': case 'no-content': case 'rate-limit': case 'forbidden': box.append(anchor(`dynamic/${kind}`, 'Inspect HTTP response')); break;
      default: throw new Error(`Unknown fixture: ${kind}`);
    }
    status.textContent = 'Fixture ready';
  }
  document.documentElement.dataset.fixtureReady = 'true';
}
