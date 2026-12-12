import { el, api, add, date } from '/common.js';
import { ca, tr, t, icon, localize, get, save } from './text.js';
import {
  walks,
  balanced,
  hasTotal,
  matchesFilter,
  picks,
  nextRadius,
  walkingWeight,
} from './choices.js';
import { due, calendar } from './reminders.js';
import { Atlas } from './map.js';
import { calculator } from './calculator.js';
import { wall, addMin, routes, coordinateText } from './locations.js';

const publicView = document.body.hasAttribute('data-public');
const incoming = new URLSearchParams(location.search);
const shared =
  [incoming.get('shared'), incoming.get('url')].filter(Boolean).join(' ') || incoming.get('title');
if (shared) history.replaceState(null, '', '/');
let selected,
  timingMode = 'all';
const entries = new Map();

localize();
let atlas,
  choice,
  route = '',
  request = 0,
  display = 30,
  toastTimer,
  focusIndex = -1,
  options = [],
  dirty = false;
let profile = get('vehicle') || { profile: 'visitor', badge: 'C', authorized: false };
let parked = get('parked');
let previewId = 0,
  simulationState;
const stamp = (v) => date(v) + ' · ' + v.slice(11, 16);
const stay = () => ({ ...profile, start: el('arrival').value, end: el('departure').value });
const distance = (n) => Math.round(n) + ' m';
function tell(text, delay = 6000) {
  clearTimeout(toastTimer);
  el('toast').textContent = text;
  el('toast').hidden = false;
  toastTimer = null;
  if (delay) toastTimer = setTimeout(() => (el('toast').hidden = true), delay);
}
function fail(err) {
  tell(['dst', 'duration', 'date', 'stale'].includes(err.message) ? t(err.message) : t('error'));
}
function btn(parent, text, fn, cls = '', ic) {
  const b = add(parent, 'button', text, cls);
  b.type = 'button';
  b.onclick = fn;
  if (ic) b.prepend(icon(ic));
  return b;
}
function link(parent, text, url, cls = '') {
  const a = add(parent, 'a', text, cls);
  a.href = url;
  return a;
}
function internalLink(...args) {
  if (!publicView) link(...args);
}
function summary() {
  const key = profile.profile;
  const label = t(key) + ' · ' + (profile.badge === 'none' ? t('none') : profile.badge);
  el('vehicle').replaceChildren(icon(key === 'visitor' ? 'car' : 'van'), label);
  const { start, end } = stay();
  el('compact').replaceChildren(
    icon('clock'),
    start.slice(8, 10) +
      '/' +
      start.slice(5, 7) +
      ' · ' +
      start.slice(11) +
      ' – ' +
      (end.slice(0, 10) !== start.slice(0, 10)
        ? end.slice(8, 10) + '/' + end.slice(5, 7) + ' '
        : '') +
      end.slice(11) +
      ' · ' +
      t(key),
    icon('up'),
  );
  for (const b of document.querySelectorAll('[data-duration]'))
    b.setAttribute('aria-pressed', String(!!start && addMin(start, +b.dataset.duration) === end));
  if (atlas && (!route || route === 'detail')) preview();
}
function setDates(start = wall(), end = addMin(start, 60)) {
  el('arrival').value = start;
  el('departure').value = end;
  summary();
}
function profileDialog() {
  const form = el('profileForm');
  form.elements.profile.value = profile.profile;
  el('permission').hidden = el('deliveryVehicle').hidden = profile.profile !== 'delivery';
  el('deliveryCar').checked = profile.deliveryCar === 'yes';
  el('authorized').checked = profile.authorized;
  el('badge').value = profile.badge;
  el('height').value = profile.height || '';
  el('remember').checked = !!get('vehicle');
  el('settings').showModal();
}
el('vehicle').onclick = profileDialog;
el('close').onclick = () => el('settings').close();
el('profileForm').onchange = (e) => {
  if (e.target.name === 'profile')
    el('permission').hidden = el('deliveryVehicle').hidden = e.target.value !== 'delivery';
};
el('profileForm').onsubmit = (e) => {
  e.preventDefault();
  const kind = e.target.elements.profile.value;
  profile = {
    profile: kind,
    badge: el('badge').value,
    height: String(el('height').valueAsNumber || ''),
    deliveryCar: kind === 'delivery' && el('deliveryCar').checked ? 'yes' : 'no',
    authorized: kind === 'delivery' && el('authorized').checked,
  };
  if (!save('vehicle', el('remember').checked ? profile : null)) tell(t('storage'));
  el('settings').close();
  summary();
  if (route === 'simulate') simulation();
  else if (route === 'detail') detail(atlas.active);
};
setDates();
el('arrival').onchange = () => {
  const { start, end } = stay();
  if (start && start >= end) el('departure').value = addMin(start, 60);
  summary();
};
el('departure').onchange = summary;
el('now').onclick = () => setDates();
for (const b of document.querySelectorAll('[data-duration]'))
  b.onclick = () => {
    const v = stay().start || wall();
    const end = addMin(v, +b.dataset.duration);
    if (!end) {
      tell(t('dst'));
      return;
    }
    setDates(v, end);
  };
function language() {
  el('language').replaceChildren(icon('globe'), ca ? 'CA' : 'ES');
  el('language').title = ca ? 'Castellano' : 'Català';
  el('regional').href = '/municipios?lang=' + (ca ? 'ca' : 'es');
  el('query').placeholder = t('destination');
  if (document.body.hasAttribute('data-simulation'))
    el('pilot').textContent = tr('Simulación', 'Simulació');
}
language();
el('language').onclick = () => {
  if (!save('lang', ca ? 'es' : 'ca')) {
    tell(t('storage'));
    return;
  }
  localize();
  language();
  summary();
  el('toast').hidden = true;
  if (atlas) {
    areaFilter();
    describeDestination();
    if (dirty) showChoices();
  }
  if (route === 'detail' && atlas.active) detail(atlas.active);
  else if (route === 'sources') el('sources').click();
  else if (route === 'session') session();
  else if (route === 'simulate') simulation();
  else if (atlas) renderList();
};
function config(open) {
  document.body.classList.toggle('editing', open);
  el('compact').setAttribute('aria-expanded', String(open));
}
el('compact').onclick = () => config(!document.body.classList.contains('editing'));
function expand(open) {
  document.body.classList.toggle('expanded', open);
  el('expand').setAttribute('aria-expanded', String(open));
}
el('expand').onclick = () => expand(!document.body.classList.contains('expanded'));
let sheetStart;
el('count').onpointerdown = (e) => {
  if (e.pointerType === 'mouse') return;
  sheetStart = e.clientY;
  el('count').setPointerCapture(e.pointerId);
};
el('count').onpointerup = (e) => {
  if (sheetStart != null && Math.abs(e.clientY - sheetStart) > 30) expand(e.clientY < sheetStart);
  sheetStart = null;
};
el('count').onpointercancel = () => {
  sheetStart = null;
};
function filter(mode) {
  timingMode = mode;
  for (const b of el('timingFilter').children)
    b.setAttribute('aria-pressed', String(b.dataset.mode === mode));
}
for (const b of el('timingFilter').children)
  b.onclick = () => {
    filter(b.dataset.mode);
    selected = null;
    if (!atlas) return;
    el('results').scrollTop = 0;
    display = 30;
    if (!el('rows').hasAttribute('aria-busy')) renderList();
  };
function valid() {
  const { start, end } = stay();
  if (start && (!addMin(start, 0) || (end && !addMin(end, 0)))) {
    tell(t('dst'));
    return false;
  }
  if (!start || !end || start >= end) {
    tell(t('duration'));
    return false;
  }
  return true;
}
function view(mode, heading) {
  route = mode;
  if (mode && toastTimer) el('toast').hidden = true;
  if (atlas) {
    atlas.entry = null;
    atlas.paint();
  }
  ++request;
  expand(false);
  config(false);
  document.body.classList.toggle('opened', !!mode);
  el('search').hidden = !!mode;
  const box = el('panel');
  box.hidden = !mode;
  box.replaceChildren();
  el('rail').scrollTop = 0;
  box.scrollTop = 0;
  for (const id of ['explore', 'simulate', 'session'])
    el(id)?.setAttribute(
      'aria-pressed',
      String(id === (['session', 'simulate'].includes(mode) ? mode : 'explore')),
    );
  if (mode) {
    const b = btn(box, t('back'), back, 'plain back', 'back');
    b.focus({ preventScroll: true });
    if (heading) add(box, 'h1', heading);
  }
  return box;
}
function back() {
  view('');
  if (atlas) {
    atlas.active = null;
    atlas.focus(atlas.dest);
    atlas.candidates(Number(el('radius').value));
    preview();
  }
}
el('explore').onclick = back;
function showChoices() {
  const list = el('choices');
  list.replaceChildren();
  focusIndex = -1;
  el('query').removeAttribute('aria-activedescendant');
  options = atlas?.lookup(el('query').value) || [];
  if (!options.length)
    add(list, 'p', t(!el('query').value.trim() ? 'pasteHelp' : atlas?.lookupError || 'noMatch'));
  else if (atlas.ambiguous) add(list, 'p', t('choose'));
  for (const [i, o] of options.entries()) {
    const b = btn(list, '', () => go(o), 'suggestion', 'pin');
    b.id = 'option' + i;
    b.setAttribute('role', 'option');
    b.tabIndex = -1;
    const cell = add(b, 'span');
    add(cell, 'strong', o.name);
    add(
      cell,
      'small',
      o.id
        ? [o.area, 'ID ' + o.id].join(' · ')
        : o.neighborhood
          ? t('area') + ' · ≈'
          : o.coords
            ? 'Barcelona'
            : t('approx'),
    );
    b.onpointerdown = (e) => e.preventDefault();
  }
  list.hidden = false;
  el('query').setAttribute('aria-expanded', 'true');
}
function hideChoices() {
  el('choices').hidden = true;
  el('query').setAttribute('aria-expanded', 'false');
  el('query').removeAttribute('aria-activedescendant');
}
el('query').oninput = () => {
  dirty = true;
  if (atlas) showChoices();
};
el('query').onfocus = () => {
  el('query').select();
  if (dirty && atlas) showChoices();
};
el('query').onblur = () => setTimeout(hideChoices, 150);
el('query').onkeydown = (e) => {
  if (e.key === 'Escape') {
    hideChoices();
    return;
  }
  if (!['ArrowDown', 'ArrowUp'].includes(e.key)) return;
  e.preventDefault();
  if (el('choices').hidden) showChoices();
  if (!options.length) return;
  focusIndex = (focusIndex + (e.key === 'ArrowDown' ? 1 : -1) + options.length) % options.length;
  const id = 'option' + focusIndex;
  el('query').setAttribute('aria-activedescendant', id);
  for (const b of el('choices').children) b.setAttribute('aria-selected', String(b.id === id));
  el(id).scrollIntoView({ block: 'nearest' });
};
el('planning').onsubmit = (e) => {
  e.preventDefault();
  if (!atlas) {
    tell(t('loading'), 1600);
    return;
  }
  if (!valid()) return;
  if (dirty) {
    const hits = atlas.lookup(el('query').value);
    const o = atlas.ambiguous && focusIndex < 0 ? null : hits[Math.max(0, focusIndex)];
    if (!o) {
      el('query').focus();
      showChoices();
      return;
    }
    go(o);
  } else {
    config(false);
    atlas.focus(atlas.dest);
    refresh();
  }
};
function go(place) {
  if (!atlas) return;
  if (!atlas.inCity(place.point)) {
    tell(t('outsideCity'));
    return;
  }
  if (route) view('');
  selected = null;
  choice = place;
  describeDestination();
  dirty = false;
  hideChoices();
  el('query').blur();
  config(false);
  el('query').value = place.name;
  el('query').setSelectionRange(0, 0);
  atlas.place(place.point, place.accuracy);
  expand(false);
  refresh();
}
function describeDestination() {
  const target = el('interpreted');
  target.textContent = choice?.neighborhood
    ? t('area') + ' · ' + tr('Punto aproximado', 'Punt aproximat')
    : choice?.coords
      ? ''
      : choice && !choice.id && !choice.accuracy && choice.name !== t('point')
        ? t('approx')
        : '';
}
function refresh() {
  el('results').scrollTop = 0;
  el('rail').scrollTop = 0;
  display = 30;
  atlas.active = null;
  atlas.candidates(Number(el('radius').value));
  preview();
}
const euro = (c) =>
  c == null
    ? t('noTotal')
    : new Intl.NumberFormat(ca ? 'ca-ES' : 'es-ES', { style: 'currency', currency: 'EUR' }).format(
        c / 100,
      );
const total = (q) =>
  q.cents == null ? t('noTotal') : (q.reason === 'publishedHour' ? '' : '≈ ') + euro(q.cents);
const openness = (value) => t(value == null ? 'unknownLimit' : value ? 'open' : 'closed');
const batch = (ids, params = stay()) => ({
  ...params,
  ids,
  version: atlas.data.version,
  parking_version: atlas.data.parking_version,
});
function group(s) {
  if (s.quote?.group === 'excluded') return 2;
  if (el('sort').value === 'near') return 0;
  return s.quote?.cents == null ? 1 : 0;
}
function walkText(s) {
  return s.walk === 0
    ? tr('En destino', 'A la destinació')
    : '≈ ' + s.walk + tr(' min a pie', ' min a peu');
}
function changeText(change) {
  const sameDay = change.at.slice(0, 10) === stay().start.slice(0, 10);
  return t(change.kind + 'Change') + ' · ' + (sameDay ? change.at.slice(11, 16) : stamp(change.at));
}
function recommendations(box, usable, balance) {
  const { closest, cheapest, best } = picks(usable.filter((s) => s.zone !== 'P'));
  const { garage } = picks(usable);
  const items = new Map();
  function include(s, label) {
    if (s && !items.has(s)) items.set(s, label);
  }
  if (balance) include(best, t('balance'));
  if (el('sort').value === 'near') include(closest, t('nearest'));
  include(cheapest, t('cheapest'));
  include(closest, t('nearest'));
  include(best, t('balance'));
  include(garage, t('P'));
  atlas.highlights = [...items.keys()].map((s) => s.id);
  if (!items.size) return;
  const pair = add(box, 'div', '', 'comparePair');
  for (const [s, label] of items) {
    const b = btn(pair, '', () => detail(s), s.zone);
    const ref = s.quote.budget;
    const desc = add(b, 'div', '', 'pickDesc');
    add(desc, 'small', label);
    add(desc, 'span', s.name);
    const metrics = add(b, 'div', '', 'pickMetric');
    add(
      metrics,
      'strong',
      ref ? 'Ref. ' + budgetAmount(ref) : total(s.quote),
      ref ? 'budgetLabel' : '',
    );
    add(metrics, 'small', s.walk == null ? distance(s.distance) : walkText(s)).title =
      t('walkEstimate');
    if (ref) add(desc, 'small', budgetTitle(ref), 'budgetCaption');
  }
  if (closest && cheapest && cheapest.quote.cents < closest.quote.cents) {
    const extra =
      cheapest.walk != null && closest.walk != null ? cheapest.walk - closest.walk : null;
    const note =
      tr('Ahorro estimado de ', 'Estalvi estimat de ') +
      euro(closest.quote.cents - cheapest.quote.cents) +
      (extra > 0
        ? tr(' por ', ' per ') + extra + tr(' min más a pie', ' min més a peu')
        : tr(' frente a la más cercana', ' respecte de la més propera'));
    add(box, 'p', note, 'saving');
  }
}
function fallback(box, usable) {
  const note = add(box, 'div', '', 'noMatch');
  const radius = nextRadius(+el('radius').value);
  const message = usable.length
    ? tr('Sin total para toda la estancia.', 'Sense total per a tota l’estada.')
    : tr('Sin resultados con estos filtros.', 'Sense resultats amb aquests filtres.');
  add(note, 'strong', message);
  const defaultScope = atlas.filter === 'all' && timingMode === 'all';
  const has = (test) => atlas.results.some((s) => s.quote?.group !== 'excluded' && test(s.quote));
  if (timingMode !== 'free' && has((q) => q?.timing?.free_hint))
    btn(note, t('possibleFree'), () =>
      el('timingFilter').querySelector('[data-mode=free]').click(),
    );
  if (!defaultScope)
    btn(note, tr('Ver todas', 'Veure-les totes'), () => {
      filter('all');
      atlas.filter = 'all';
      areaFilter();
      selected = null;
      refresh();
    });
  if (radius)
    btn(
      note,
      t('expandRadius') + (radius === 1000 ? '1 km' : radius + ' m'),
      () => {
        el('radius').value = String(radius);
        selected = null;
        expand(false);
        const span = Math.min(atlas.canvas.clientWidth, atlas.canvas.clientHeight);
        if (span > 0) atlas.scale = Math.max(0.16, Math.min(atlas.scale, span / (radius * 2.15)));
        atlas.focus(atlas.dest);
        refresh();
      },
      'moreArea',
    );
  if (atlas.filter === 'all' && has((q) => q?.budget))
    btn(note, t('P'), () => {
      filter('all');
      el('categories').querySelector('.P').click();
    });
  if (defaultScope && !radius)
    btn(note, tr('Cambiar horario', 'Canvia l’horari'), () => {
      expand(false);
      config(true);
      el('departure').focus();
    });
}
function timingBlock(box, q, params) {
  const timing = q.timing;
  if (!timing) return;
  const parts = timing.parts || [];
  const time = (iso) =>
    params.start.slice(0, 10) === params.end.slice(0, 10) ? iso.slice(11, 16) : stamp(iso);
  if (timing.free_hint) {
    add(box, 'strong', t('freeCheck'), 'possible');
    const src = timing.free_source;
    if (src)
      external(
        box,
        tr('BSM · AREA Verde · consulta ', 'BSM · AREA Verda · consulta ') + date(src.reference),
        src.url,
      );
  } else if (['mixed', 'outside'].includes(timing.state)) add(box, 'p', t('noAssumption'), 'hint');
  if (timing.vh_source) {
    add(
      box,
      'p',
      tr(
        'Dos horarios distintos en Vall d’Hebron. Comprueba si la regulación se amplía de 20 a 22 h.',
        'Dos horaris diferents a la Vall d’Hebron. Comprova si la regulació s’amplia de 20 a 22 h.',
      ),
      'difference',
    );
    external(box, 'BSM · 21/05/2025', timing.vh_source.url);
  }
  if (!parts.length) return;
  const track = add(box, 'div', '', 'timing');
  add(
    track,
    'strong',
    timing.first ? changeText(timing.first) : tr('Horario de tu estancia', 'Horari de l’estada'),
  );
  const line = add(track, 'div', '', 'track');
  line.setAttribute('aria-hidden', 'true');
  for (const p of parts) {
    add(line, 'span', '', p.state).style.flexGrow = String(p.minutes);
    const row = add(track, 'div', '', 'timePart ' + p.state);
    add(row, 'span', time(p.start) + ' – ' + time(p.end));
    add(row, 'span', t({ limit: 'timingLimit', unknown: 'timingUnknown' }[p.state] || p.state));
  }
}
function renderList() {
  const box = el('rows');
  box.replaceChildren();
  const matches = atlas.results.filter((s) => matchesFilter(s, timingMode));
  const balance = el('sort').value === 'balance';
  const price = el('sort').value !== 'near';
  matches.sort(
    (a, b) =>
      group(a) - group(b) ||
      (balance && hasTotal(a) && hasTotal(b) ? balanced(a, b) : 0) ||
      (price ? (a.quote?.cents ?? Infinity) - (b.quote?.cents ?? Infinity) : 0) ||
      a.distance - b.distance ||
      a.id.localeCompare(b.id),
  );
  const usable = matches.filter((s) => group(s) !== 2);
  el('count').textContent = usable.length + ' ' + t('results').toLowerCase();
  const priced = usable.filter((s) => s.quote?.cents != null);
  const scope = el('scope');
  scope.textContent = t('scope');
  if (priced.some((s) => s.zone !== 'P')) add(scope, 'span', t('streetWarning'), 'streetWarning');
  if (timingMode === 'outside' || timingMode === 'free')
    add(scope, 'span', t(timingMode === 'free' ? 'freeCheck' : 'noAssumption'), 'streetWarning');
  if (balance)
    add(
      scope,
      'span',
      tr('Para ordenar se suman ', 'Per ordenar se sumen ') +
        euro(walkingWeight) +
        tr(
          ' por minuto a pie. El importe mostrado no cambia.',
          ' per minut a peu. L’import mostrat no canvia.',
        ),
      'sortNote',
    );
  let previous, section;
  atlas.visibleResults = matches;
  atlas.matching = timingMode === 'all' ? null : new Set(matches.map((s) => s.id));
  recommendations(box, usable, balance);
  if (!usable.length || (!priced.length && !['free', 'outside'].includes(timingMode)))
    fallback(box, usable);
  const city = usable.find((s) => s.quote?.budget?.kind === 'city');
  if (city) budgetBlock(box, city.quote, true);
  const selectedIndex = usable.findIndex((s) => s.id === selected);
  const shown = usable.slice(0, Math.max(display, selectedIndex + 1));
  const discarded = matches.slice(usable.length);
  function card(parent, s, i) {
    const q = s.quote;
    const b = btn(parent, '', () => detail(s), 'result');
    b.dataset.id = s.id;
    b.setAttribute('aria-current', String(s.id === selected));
    add(b, 'span', (s.zone === 'P' ? 'P ' : '') + (i + 1), 'number ' + s.zone);
    const desc = add(b, 'div');
    add(desc, 'strong', s.name);
    const info = add(desc, 'small');
    add(info, 'span', t(s.zone), 'ink ' + s.zone);
    const lines = [];
    if (s.zone === 'P') {
      if (s.rotation) lines.push(t('rotation'));
      if (q?.entry && q.exit) lines.push(tr('En horario', 'En horari'));
    } else if (q?.state) lines.push(t(q.state));
    if (lines.length) info.append(' · ' + lines.join(' · '));
    let reason = q ? t(q.reason) : '…';
    if (q?.cents != null && s.zone !== 'P') reason = t('verifySign');
    if (q?.timing?.free_hint) reason = t('freeCheck');
    if (q?.timing?.first) reason += ' · ' + changeText(q.timing.first);
    if (q?.needs_loading) reason = t('noDUM');
    if (q?.alerts) reason = t('reported');
    if (s.work) reason = t('work') + ' · ' + reason;
    if (q?.review) reason += ' · ' + t('dispute');
    if ((s.conflict || q?.state === 'conflict') && q?.reason !== 'dispute')
      reason = t('dispute') + ' · ' + reason;
    add(
      desc,
      'small',
      reason,
      'preview' + (s.conflict || s.work || q?.alerts || group(s) === 2 ? ' difference' : ''),
    );
    if (q?.budget && q.budget.kind !== 'city')
      add(desc, 'small', budgetTitle(q.budget) + ' · ' + budgetAmount(q.budget), 'budgetLabel');
    const metrics = add(b, 'span', '', 'metrics');
    add(metrics, 'strong', q ? total(q) : '…', q?.cents == null ? 'muted' : '');
    add(metrics, 'small', distance(s.distance));
    if (s.walk != null) add(metrics, 'small', walkText(s), 'walkTime').title = t('walkEstimate');
    b.onmouseenter = () => {
      atlas.active = s;
      atlas.paint();
    };
    b.onmouseleave = () => {
      if (!route) {
        atlas.active = null;
        atlas.paint();
      }
    };
  }
  for (const [i, s] of shown.entries()) {
    if (previous !== group(s)) {
      section = add(box, 'section');
      if (price)
        add(
          section,
          'h3',
          group(s) === 1 ? t('unconfirmed') : t('priceGroup') + ' · ' + priced.length,
          'groupTitle',
        );
      previous = group(s);
    }
    card(section, s, i);
  }
  if (usable.length > shown.length)
    btn(
      box,
      t('showMore'),
      () => {
        display = shown.length + 30;
        renderList();
      },
      'plain wide',
    );
  if (discarded.length) {
    const d = fold(box, t('excluded') + ' · ' + discarded.length);
    d.className = 'excluded';
    d.ontoggle = () => {
      if (d.open && d.children.length === 1)
        discarded.forEach((s, i) => card(d, s, usable.length + i));
    };
  }
  atlas.paint();
}
async function preview() {
  const seq = ++previewId;
  const params = stay(),
    matches = atlas.results;
  const box = el('rows');
  const top = el('results').scrollTop,
    rail = el('rail').scrollTop;
  el('scope').textContent = t('scope');
  atlas.visibleResults = [];
  atlas.matching = timingMode === 'all' ? null : new Set();
  atlas.paint();
  for (const s of matches) delete s.quote;
  if (!params.start || params.start >= params.end) {
    box.removeAttribute('aria-busy');
    box.replaceChildren();
    add(box, 'p', t('duration'), 'empty');
    el('count').textContent = '—';
    return;
  }
  el('count').textContent = tr('Calculando…', 'Calculant…');
  box.setAttribute('aria-busy', 'true');
  try {
    const data = {};
    for (let i = 0; i < Math.max(1, matches.length); i += 180) {
      const ids =
        matches
          .slice(i, i + 180)
          .map((s) => s.id)
          .join(',') || '0';
      Object.assign(data, await api('compare', batch(ids, params)));
      if (seq !== previewId) return;
    }
    for (const s of matches) s.quote = data[s.id];
    atlas.results = matches.filter((s) => s.quote);
    if (atlas.results.some((s) => s.walk === undefined)) {
      const estimate = walks(atlas.roads, atlas.dest, Number(el('radius').value));
      for (const s of atlas.results) s.walk = estimate(s.point);
    }
    renderList();
    if (!route) {
      el('results').scrollTop = top;
      el('rail').scrollTop = rail;
    }
    if (selected && !route) {
      if (matches.find((s) => s.id === selected)?.quote?.group === 'excluded') {
        const excluded = box.querySelector('.excluded');
        if (excluded) excluded.open = true;
      }
      const current = box.querySelector('[aria-current=true]');
      if (current && !matchMedia('(max-width:880px)').matches)
        current.scrollIntoView({ block: 'nearest' });
    }
  } catch (e) {
    if (seq !== previewId) return;
    el('count').textContent = '—';
    box.replaceChildren();
    add(box, 'p', t(e.message) == e.message ? t('error') : t(e.message), 'empty');
    if (!route) fail(e);
  } finally {
    if (seq === previewId) box.removeAttribute('aria-busy');
  }
}
el('sort').onchange = () => {
  if (atlas) renderList();
};
el('radius').onchange = () => {
  if (atlas) refresh();
};
el('locate').onclick = () => {
  if (!navigator.geolocation || !atlas) {
    tell(t('geoError'));
    return;
  }
  el('locate').disabled = true;
  navigator.geolocation.getCurrentPosition(
    ({ coords }) => {
      el('locate').disabled = false;
      const { latitude: lat, longitude: lon, accuracy } = coords;
      if (lon < 2.04 || lon > 2.267 || lat < 41.3 || lat > 41.48) {
        tell(t('geoError'));
        return;
      }
      go({
        point: atlas.geo(lon, lat),
        accuracy,
        name: t('myLocation') + ' ±' + distance(accuracy),
      });
    },
    () => {
      el('locate').disabled = false;
      tell(t('geoError'));
    },
    { maximumAge: 0, timeout: 12000 },
  );
};
function areaFilter() {
  el('categories').replaceChildren();
  for (const key of ['all', 'P', 'street', 'AZL', 'VM', 'DUM', 'VR', 'BUS']) {
    const b = btn(
      el('categories'),
      t(key),
      () => {
        if (route) view('');
        selected = null;
        if (key === 'P' && ['free', 'outside'].includes(timingMode)) filter('all');
        atlas.filter = key;
        for (const opt of el('categories').children)
          opt.setAttribute('aria-pressed', String(opt === b));
        refresh();
      },
      key,
    );
    b.setAttribute('aria-pressed', String(key === atlas.filter));
  }
}
async function boot() {
  try {
    const [data, coverage] = await Promise.all([api('city'), api('coverage')]);
    if (data.version !== coverage.version || data.parking_version !== coverage.parking_version)
      throw Error('stale');
    atlas = new Atlas(
      el('atlas'),
      data,
      (s, p) => (s ? detail(s) : go({ point: p, name: t('point') })),
      (show) => (el('searchHere').hidden = !show),
    );
    atlas.paused = coverage.paused;
    el('plus').onclick = () => atlas.zoom(1.45);
    el('minus').onclick = () => atlas.zoom(1 / 1.45);
    el('target').onclick = () => atlas.focus(atlas.dest);
    el('searchHere').onclick = () => go({ point: atlas.center, name: t('point') });
    el('loading').hidden = true;
    areaFilter();
    const id = new URLSearchParams(location.search).get('tramo');
    const start =
      atlas.byId.get(id) || atlas.byId.get('19') || atlas.byId.get('8999') || atlas.segments[0];
    if (shared && !dirty) {
      const hits = atlas.lookup(shared);
      if (hits.length === 1 && !atlas.ambiguous) go(hits[0]);
      else {
        atlas.place(start.point);
        choice = start;
        dirty = true;
        el('query').value = shared.slice(0, 4096);
        el('query').focus();
        showChoices();
      }
      tick();
      return;
    }
    const previousRoute = route;
    if (dirty && !previousRoute) {
      choice = start;
      atlas.place(start.point);
      refresh();
      showChoices();
    } else go(start);
    if (previousRoute === 'session' || (incoming.get('sesion') === '1' && parked)) session();
    else if (previousRoute === 'simulate') simulation();
    else if (!dirty && id && id === start.id) detail(start);
    else if (!dirty && id) tell(t('out_of_coverage'));
    tick();
  } catch (e) {
    el('loading').textContent = t('error');
    btn(el('loading'), tr('Reintentar', 'Torna-ho a provar'), () => location.reload());
  }
}
document.addEventListener('visibilitychange', async () => {
  if (!document.hidden && atlas) {
    try {
      const coverage = await api('coverage');
      if (
        coverage.version !== atlas.data.version ||
        coverage.parking_version !== atlas.data.parking_version
      ) {
        tell(t('stale'), 0);
        return;
      }
      const changed = JSON.stringify(atlas.paused) !== JSON.stringify(coverage.paused);
      atlas.paused = coverage.paused;
      if (changed && !route) refresh();
      else if (!route) preview();
      if (route === 'detail' && atlas.active) detail(atlas.active);
      if (changed && route === 'session') session();
    } catch (e) {
      fail(e);
    }
    tick();
  }
});

function facts(box, items) {
  const dl = add(box, 'dl');
  for (const [name, value] of items) {
    add(dl, 'dt', name);
    add(dl, 'dd', value);
  }
}
function fold(box, title, open = false) {
  const d = add(box, 'details');
  d.open = open;
  add(d, 'summary', title);
  return d;
}
function official(box, key, m) {
  const a = link(box, key + ' · ' + m.name, m.url);
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
  const meaning =
    key === 'B08'
      ? tr('Día observado', 'Dia observat')
      : ['B01', 'B02', 'B03'].includes(key)
        ? tr('Alta en el catálogo', 'Alta al catàleg')
        : tr('Modificación en el catálogo', 'Modificació al catàleg');
  add(box, 'small', m.publisher);
  add(box, 'small', meaning + ' · ' + date(m.reference));
}
function external(box, label, url, cls = '') {
  const a = link(box, label, url, cls);
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
  return a;
}
function navigation(box, label, coords, walking = false, address = '') {
  const area = add(box, 'div', '', 'navigation');
  add(area, 'strong', label);
  const links = add(area, 'div', '', 'providers');
  for (const [provider, url] of Object.entries(routes(coords, walking, address)))
    external(links, t(provider), url, 'actionLink');
  const value = address ? address + ', Barcelona' : coordinateText(coords);
  const copy = btn(
    area,
    t('copy'),
    async () => {
      try {
        await navigator.clipboard.writeText(value);
        tell(t('copied'), 1800);
      } catch {
        window.prompt(t('copy'), value);
      }
    },
    'plain',
  );
  add(area, 'small', value);
  copy.title = value;
}
function drive(box, s, q) {
  const park = q.park;
  const point = atlas.geographic(s.point);
  if (q.group === 'excluded') {
    add(box, 'p', t('excluded') + ' · ' + t(q.reason), 'warning');
    return;
  }
  const options = park?.entrances || [];
  let select;
  if (options.length) {
    select = add(add(box, 'label', t('entrance')), 'select');
    options.forEach((v, i) => select.add(new Option(v.text, i)));
    select.value = String(entries.get(s.id) || 0);
  }
  const dest = add(box, 'div');
  function choose() {
    dest.replaceChildren();
    const entry = options[select?.value];
    atlas.entry = entry?.coords ? atlas.geo(...entry.coords) : null;
    atlas.paint();
    if (entry) entries.set(s.id, +select.value);
    const note = entry
      ? entry.coords
        ? tr('Punto de la dirección, comprueba la rampa.', 'Punt de l’adreça, comprova la rampa.')
        : tr('El navegador localizará esta dirección.', 'El navegador localitzarà aquesta adreça.')
      : t(park ? 'centerOnly' : 'streetOnly');
    add(dest, 'small', note);
    navigation(
      dest,
      t('navigate'),
      entry?.coords || point,
      false,
      entry && !entry.coords ? entry.text : '',
    );
  }
  if (select) select.onchange = choose;
  choose();
}
function budgetTitle(b) {
  if (b.kind === 'city')
    return (
      tr('Parkings de Barcelona', 'Pàrquings de Barcelona') +
      ' · ' +
      atlas.data.budget_sources.city.reference
    );
  if (b.kind === 'ceiling')
    return tr('Si se aplica el máximo de ', 'Si s’aplica el màxim de ') + b.group;
  return tr('Si se aplica la ficha de ', 'Si s’aplica la fitxa de ') + b.year;
}
function budgetAmount(b) {
  return b.kind === 'city' ? euro(b.low) + ' – ' + euro(b.high) : '≈ ' + euro(b.amount);
}
function budgetBlock(box, q, compact = false) {
  const b = q.budget;
  const sources = atlas.data.budget_sources;
  const city = b.kind === 'city';
  const ceiling = b.kind === 'ceiling';
  const card = add(box, 'div', '', 'budget ' + b.kind);
  const heading = budgetTitle(b);
  const period = q.minutes + ' min';
  const context = city
    ? tr(
        'Referencia general de 2024. El precio de cada parking puede quedar fuera de este intervalo.',
        'Referència general de 2024. El preu de cada pàrquing pot quedar fora d’aquest interval.',
      )
    : ceiling
      ? tr(
          'Máximo publicado con IVA. Confirma en la entrada si se aplica aquí y cuánto cobran.',
          'Màxim publicat amb IVA. Confirma a l’entrada si s’aplica aquí i quant cobren.',
        )
      : tr(
          'La ficha recoge un precio por minuto. Falta confirmar el vehículo, la modalidad y la vigencia.',
          'La fitxa recull un preu per minut. Cal confirmar el vehicle, la modalitat i la vigència.',
        );
  if (!compact) {
    add(card, 'small', heading);
    add(card, 'strong', budgetAmount(b) + ' · ' + period);
    add(card, 'p', context);
  }
  const d = fold(
    card,
    compact
      ? heading + ' · ' + tr('Referencia', 'Referència') + ' ' + period + ' · ' + budgetAmount(b)
      : tr('Cálculo y fuente', 'Càlcul i font'),
  );
  if (compact) add(d, 'p', context);
  if (city) {
    const src = sources.city;
    add(d, 'p', src.hour_cents.map(euro).join(' – ') + '/h × ' + period + ' ÷ 60');
    add(
      d,
      'p',
      tr(
        'Proyección lineal de ParkAgent. Los precios por minuto pueden variar durante la estancia. Confirma la rotación y el cartel.',
        'Projecció lineal de ParkAgent. Els preus per minut poden variar durant l’estada. Confirma la rotació i el cartell.',
      ),
    );
    external(d, 'Ajuntament de Barcelona · ' + src.id, src.url);
  } else {
    add(d, 'p', period + ' × ' + b.minute_eur.replace('.', ',') + ' €/min ≈ ' + euro(b.amount));
    add(
      d,
      'p',
      tr(
        'Precio constante, sin bonos ni topes diarios.',
        'Preu constant, sense bons ni topalls diaris.',
      ),
    );
    if (ceiling) {
      const src = sources.ceiling;
      external(d, 'Ajuntament de Barcelona · BOPB · ' + date(src.reference), src.url);
      add(
        d,
        'small',
        tr('Máximo desde ', 'Màxim des del ') + date(src.effective_at) + ' · ' + src.id,
      );
    }
    external(
      d,
      'Open Data BCN · B11 · ' + q.park.id + (b.tag ? ' / ' + b.tag : ''),
      atlas.data.parking_source.url,
    );
    add(
      d,
      'small',
      tr('Ficha modificada el ', 'Fitxa modificada el ') + date(q.park.modified) + ' · CC BY 4.0',
    );
  }
  add(d, 'small', tr('Fuentes revisadas el ', 'Fonts revisades el ') + date(sources.reviewed));
  add(
    d,
    'small',
    tr(
      'Esta referencia queda fuera de la ordenación por precio.',
      'Aquesta referència queda fora de l’ordenació per preu.',
    ),
  );
}
function priceBlock(box, s, q) {
  const header = add(box, 'div', '', 'quote');
  const left = add(header, 'span');
  add(left, 'strong', q.budget ? tr('Tarifa por confirmar', 'Tarifa per confirmar') : total(q));
  if (q.budget) header.classList.add('pendingQuote');
  add(left, 'small', t(q.reason));
  const right = add(header, 'span');
  add(right, 'strong', q.minutes + ' min');
  add(
    right,
    'small',
    distance(s.distance ?? Math.hypot(s.point[0] - atlas.dest[0], s.point[1] - atlas.dest[1])) +
      ' · ' +
      t('straight'),
  );
  if (q.cents == null) {
    if (q.budget) budgetBlock(box, q);
    if (q.reason === 'overLimit')
      add(
        box,
        'p',
        t('limit') +
          ' · ' +
          q.limit +
          ' min. ' +
          tr(
            'Prueba una salida anterior y confirma el máximo de la señal.',
            'Prova una sortida anterior i confirma el màxim del senyal.',
          ),
        'difference',
      );
    if (q.reason === 'partial')
      add(
        box,
        'p',
        (q.windows?.length ? q.windows.join(' · ') + '. ' : '') +
          tr(
            'No hay una franja que cubra toda la estancia. El resto del tiempo podría tener otro coste.',
            'No hi ha una franja que cobreixi tota l’estada. La resta del temps podria tenir un altre cost.',
          ),
        'difference',
      );
    if (q.season) {
      external(
        box,
        'Ajuntament de Barcelona · Sant Martí · ' + date(q.season.reference),
        q.season.url,
      );
      add(
        box,
        'small',
        tr('Hay cambios desde el ', 'Hi ha canvis des del ') +
          date(q.season.effective_at) +
          tr('. Falta confirmar esta acera.', '. Cal confirmar aquesta vorera.'),
      );
      internalLink(
        box,
        t('review'),
        '/revision#' + encodeURIComponent('BCN:' + s.id + ':season_area'),
      );
    }
    if (q.reason === 'vehicleRate')
      add(
        box,
        'p',
        tr(
          'Si repartes en turismo, indícalo en el perfil. Para otros vehículos verifica el cartel.',
          'Si reparteixes en turisme, indica-ho al perfil. Per a altres vehicles comprova el cartell.',
        ),
        'hint',
      );
    if (!q.budget && (q.reason === 'unassignedRate' || q.reason === 'noRate'))
      add(
        box,
        'p',
        tr(
          'Comprueba el precio de tu vehículo y los minutos por fracción en el cartel. Introdúcelos en la calculadora.',
          'Comprova el preu del vehicle i els minuts per fracció al cartell. Introdueix-los a la calculadora.',
        ),
        'hint',
      );
    return;
  }
  if (!q.park)
    add(
      box,
      'p',
      tr(
        'Comprueba la señal y el parquímetro. Calculamos hasta ',
        'Comprova el senyal i el parquímetre. Calculem fins a ',
      ) +
        q.limit +
        ' min.',
      'streetWarning',
    );
  const d = fold(box, t('priceDetails'));
  if (q.park) {
    add(d, 'p', tr('Turismo · Rotación sin reserva', 'Turisme · Rotació sense reserva'));
    add(
      d,
      'p',
      q.reason === 'publishedHour'
        ? tr('1 hora publicada', '1 hora publicada') + ' · ' + euro(q.hour_cents)
        : q.minutes + ' min × ' + q.minute_eur.replace('.', ',') + ' € ≈ ' + euro(q.cents),
    );
    add(
      d,
      'p',
      tr(
        'Se usa el importe publicado para 60 min. Para otras duraciones se supone el mismo precio por minuto hasta la salida, sin bonos, mínimos ni topes. Redondeo al céntimo al final.',
        'Es fa servir l’import publicat per a 60 min. Per a altres durades se suposa el mateix preu per minut fins a la sortida, sense bons, mínims ni topalls. Arrodoniment al cèntim al final.',
      ),
    );
  } else {
    add(
      d,
      'p',
      t(s.zone) +
        ' ' +
        q.letter +
        ' · ' +
        tr('No residente', 'No resident') +
        ' · ' +
        (profile.badge === 'none' ? t('none') : profile.badge),
    );
    const rate = euro(q.hour_cents) + '/h';
    add(
      d,
      'p',
      q.special_zero
        ? tr('Tarifa especial 0', 'Tarifa especial 0') + ' · ' + rate
        : tr('Base y distintivo', 'Base i distintiu') +
            ' · ' +
            euro(q.base_cents) +
            ' + ' +
            euro(q.extra_cents) +
            ' = ' +
            rate,
    );
    add(d, 'p', q.minutes + ' min × ' + rate + ' ÷ 60 ≈ ' + euro(q.cents));
    add(
      d,
      'small',
      tr(
        'Se redondea una vez hacia abajo a múltiplos de 0,05 €. Sin abonos ni tarifas profesionales.',
        'S’arrodoneix un cop a la baixa a múltiples de 0,05 €. Sense abonaments ni tarifes professionals.',
      ),
    );
    add(
      d,
      'small',
      'B01/' +
        s.id +
        ' · B03/' +
        q.tariff_id +
        ' · ' +
        q.code +
        (q.festive ? tr(' · Incluye festivos', ' · Inclou festius') : ''),
    );
    if (q.source === 'synthetic') {
      add(d, 'p', t('fiction'));
      return;
    }
    add(d, 'small', 'Ajuntament de Barcelona', 'ratePublisher');
    external(d, 'OF 3.12 · BOPB · ' + date(q.published), q.url);
    external(d, tr('Calendario municipal', 'Calendari municipal') + ' · 2026–2027', q.calendar_url);
    add(d, 'small', tr('Fuentes consultadas el ', 'Fonts consultades el ') + date(q.observed));
    return;
  }
  external(
    d,
    q.park.operator.publisher + ' · ' + tr('Consulta', 'Consulta') + ' ' + date(q.observed),
    q.url,
  );
}
function garage(box, s, q) {
  const p = q.park,
    op = p.operator;
  add(box, 'small', p.address + ' · ' + s.area);
  add(
    box,
    'p',
    (p.rotation ? t('rotation') : t('checkRotation')) +
      ' · ' +
      (q.entry && q.exit
        ? tr('Entrada y salida en horario', 'Entrada i sortida en horari')
        : t('arrival') +
          ' · ' +
          openness(q.entry) +
          ' · ' +
          t('departure') +
          ' · ' +
          openness(q.exit)),
    'accessLine',
  );
  if (profile.profile === 'delivery' && profile.deliveryCar !== 'yes')
    add(
      box,
      'p',
      p.van
        ? tr(
            'Admite furgonetas según B11. Confirma la tarifa y dimensiones.',
            'Admet furgonetes segons B11. Confirma la tarifa i les dimensions.',
          )
        : tr('No consta acceso para furgonetas.', 'No hi consta accés per a furgonetes.'),
      'warning',
    );
  if (q.alerts)
    for (const a of q.alerts)
      add(
        box,
        'p',
        [t('community'), date(a.date), t('report_' + a.kind), t('reported')].join(' · '),
        'warning',
      );
  if (p.conflicts.length)
    add(box, 'p', t('dispute') + ' · ' + p.conflicts.map(t).join(' · '), 'hint difference');
  const sizes = [p.attributes.height_cm?.[1], op?.height_cm].filter(Boolean);
  if (sizes.length)
    add(
      box,
      'p',
      t('height_cm') +
        ' · ' +
        [...new Set(sizes)].join(' / ') +
        ' cm · ' +
        tr('Confirma el gálibo', 'Confirma el gàlib'),
    );
  drive(box, s, q);
  btn(box, t('identify'), () => park(s, null, q), 'primary wide', 'car');
  calculator(fold(box, t('manual')), stay(), euro);
  external(
    box,
    tr(
      'Consultar ocupación en SMOU si hay cobertura',
      'Consulta l’ocupació a SMOU si hi ha cobertura',
    ),
    'https://www.smou.cat/parquing',
    'caseLink',
  );
  facts(box, [
    [t('owner'), p.owner ? t(p.owner) : t('unknownLimit')],
    [t('parkingHours'), p.hours || t('unknownLimit')],
    [t('occupancy'), t('unknownOccupancy')],
    [tr('A pie', 'A peu'), t('noExit')],
  ]);
  const d = fold(box, t('evidence'), !!p.conflicts.length);
  const meta = atlas.data.parking_source;
  if (meta.schema === 2 && p.tags.includes(36800726) && Object.keys(p.rates).length)
    internalLink(
      d,
      t('review'),
      '/revision#' + encodeURIComponent('BCN:' + p.id + ':parking_profile'),
      'caseLink',
    );
  external(d, 'B11 · ' + t('municipal') + ' · ' + s.id, meta.url);
  add(d, 'small', meta.publisher + ' · CC BY 4.0');
  add(
    d,
    'small',
    tr('Modificación de la ficha', 'Modificació de la fitxa') + ' · ' + date(p.modified),
  );
  add(
    d,
    'small',
    tr('Datos descargados', 'Dades descarregades') +
      ' · ' +
      date(meta.files.find((f) => f.name.endsWith('json')).retrieved_at),
  );
  for (const [k, [, v]] of Object.entries(p.attributes))
    add(d, 'small', t(k) + ' · ' + v + (k === 'height_cm' ? ' cm' : ''));
  if (Object.keys(p.rates).length)
    add(
      d,
      'p',
      tr('Sin vehículo identificado', 'Sense vehicle identificat') +
        ' · ' +
        Object.values(p.rates).join(' / '),
    );
  if (op) {
    external(
      d,
      op.publisher + ' · ' + tr('Consulta', 'Consulta') + ' ' + date(op.observed),
      op.url,
    );
    if (op.minute_eur)
      add(
        d,
        'p',
        '1 h · ' + euro(op.hour_cents) + ' · ' + op.minute_eur.replace('.', ',') + ' €/min',
      );
    if (op.height_cm) add(d, 'small', t('height_cm') + ' · ' + op.height_cm + ' cm');
    if (op.capacity) add(d, 'small', t('capacity') + ' · ' + op.capacity);
    if (p.conflicts.includes('rounding'))
      add(
        d,
        'small',
        tr(
          'El precio por minuto multiplicado por 60 no coincide con la hora publicada.',
          'El preu per minut multiplicat per 60 no coincideix amb l’hora publicada.',
        ),
      );
    if (op.observed.slice(0, 10) > p.modified.slice(0, 10))
      add(
        d,
        'small',
        t('latest') +
          ' · ' +
          op.publisher +
          ' · ' +
          tr(
            'fecha de consulta, vigencia sin acreditar',
            'data de consulta, vigència sense acreditar',
          ),
      );
  }
  for (const k of p.conflicts)
    internalLink(
      d,
      t('review') + ' · ' + t(k),
      '/revision#' + encodeURIComponent('BCN:' + s.id + ':parking_' + k),
      'caseLink',
    );
  internalLink(box, t('report'), '/comunidad?aviso=1&tramo=' + s.id, 'actionLink wide');
}
function editStay() {
  el('editArrival').value = stay().start;
  el('editDeparture').value = stay().end;
  el('badTime').textContent = '';
  el('changeTime').showModal();
}
el('dismiss').onclick = () => el('changeTime').close();
el('changeForm').onsubmit = async (e) => {
  e.preventDefault();
  const start = el('editArrival').value,
    end = el('editDeparture').value,
    current = atlas.active;
  try {
    await api('option', batch(current.id, { ...profile, start, end }));
    if (!el('changeTime').open) return;
    el('changeTime').close();
    setDates(start, end);
    detail(current);
  } catch (e) {
    el('badTime').textContent = t(e.message) === e.message ? t('error') : t(e.message);
  }
};

function detail(s) {
  if (!valid()) {
    back();
    config(true);
    return;
  }
  const box = view('detail');
  selected = s.id;
  const seq = request;
  atlas.active = s;
  atlas.focus(s.point);
  add(box, 'span', t(s.zone), 'tag ' + s.zone);
  add(box, 'h1', s.name);
  if (s.zone !== 'P') add(box, 'small', s.area + ' · ' + t('segment') + ' ' + s.id);
  const params = stay();
  const edit = btn(box, '', editStay, 'summary detailTime', 'clock');
  edit.title = t('update');
  edit.append(
    stamp(params.start) +
      ' – ' +
      (params.end.slice(0, 10) === params.start.slice(0, 10)
        ? params.end.slice(11)
        : stamp(params.end)),
  );
  const pending = add(box, 'p', t('loading'));
  Promise.all([
    api('option', batch(s.id, params)),
    s.zone === 'P' ? null : api('stay', { ...params, segment: s.id, version: atlas.data.version }),
  ])
    .then(([quotes, d]) => {
      if (seq !== request) return;
      pending.remove();
      const q = quotes[s.id];
      if (!q) {
        add(box, 'p', t(atlas.paused.includes(s.area) ? 'pause' : 'out_of_coverage'), 'warning');
        return;
      }
      priceBlock(box, s, q);
      const walking = s.walk ?? atlas.results.find((x) => x.id === s.id)?.walk;
      if (walking > 0) {
        const walk = add(
          box,
          'small',
          walkText({ walk: walking }) + ' · ' + t('walkEstimate'),
          'walkNote',
        );
        walk.prepend(icon('walk'));
      }
      timingBlock(box, q, params);
      if (q.cents != null && q.group !== 'excluded') {
        const longer = addMin(params.end, 30);
        if (longer) {
          const extra = btn(
            box,
            tr('¿Y si me quedo 30 min más?', 'I si em quedo 30 min més?'),
            async () => {
              extra.disabled = true;
              try {
                const next = (await api('option', batch(s.id, { ...params, end: longer })))[s.id];
                if (seq !== request || !next) return;
                const text =
                  stamp(longer) +
                  ' · ' +
                  (hasTotal({ quote: next }) ? total(next) : t(next.reason));
                const result = add(box, 'div', '', 'extension');
                extra.replaceWith(result);
                add(result, 'strong', text);
                if (next.timing?.first) add(result, 'small', changeText(next.timing.first));
                btn(
                  result,
                  t('update'),
                  () => {
                    setDates(params.start, longer);
                    detail(s);
                  },
                  'plain',
                );
              } catch (e) {
                if (seq === request) fail(e);
              } finally {
                extra.disabled = false;
              }
            },
            'plain extension',
          );
        }
      }
      if (q.cents == null || q.group === 'excluded') {
        btn(
          box,
          t('alt'),
          () => {
            selected = null;
            atlas.filter = 'all';
            areaFilter();
            filter('total');
            back();
            expand(true);
          },
          'wide alternative',
          'search',
        );
      }
      if (!q.park && document.body.hasAttribute('data-signs'))
        internalLink(
          box,
          tr('Comprobar señal', 'Comprova el senyal'),
          '/senales?tramo=' + s.id + '&lang=' + (ca ? 'ca' : 'es'),
          'actionLink signLink',
        );
      if (q.park) {
        garage(box, s, q);
        return;
      }
      const banner = add(box, 'div', '', 'warning');
      banner.append(icon('info'));
      add(banner, 'strong', d.paused ? t('pause') : t(d.status));
      if (d.status === 'out_of_coverage') {
        add(box, 'p', t('noResults'));
        return;
      }
      for (const a of d.alerts)
        add(
          box,
          'p',
          [t('community'), date(a.date), t('report_' + a.kind), t('reported')].join(' · '),
          'amber',
        );
      add(
        box,
        'p',
        tr(
          'Falta verificar qué reglas se aplican a esta acera durante toda la estancia.',
          'Falta verificar quines regles s’apliquen a aquesta vorera durant tota l’estada.',
        ),
      );
      add(box, 'p', t('safety'), 'hint');
      if (['DUM', 'VR', 'BUS'].includes(s.zone)) {
        let note = tr(
          'Reserva específica. Comprueba los requisitos de uso.',
          'Reserva específica. Comprova els requisits d’ús.',
        );
        if (s.zone === 'DUM')
          note = d.authorized
            ? tr(
                'Reparto declarado. Confirma los requisitos de validación y la duración máxima.',
                'Repartiment declarat. Confirma els requisits de validació i la durada màxima.',
              )
            : tr(
                'No has declarado una operación de reparto autorizada. No des por libre la zona DUM.',
                'No has declarat una operació de repartiment autoritzada. No donis per lliure la zona DUM.',
              );
        add(box, 'p', note);
      }
      if (d.review && !d.alerts.length)
        add(
          box,
          'p',
          tr(
            'Hay una comprobación pendiente en este tramo.',
            'Hi ha una comprovació pendent en aquest tram.',
          ),
          'amber',
        );
      drive(box, s, q);
      if (s.zone === 'AZL' || s.zone === 'VM') calculator(fold(box, t('manual')), params, euro);
      const schedule = fold(box, t('source'), true);
      for (const entry of d.schedules) {
        const meta = d.sources[entry.source];
        const part = add(schedule, 'article');
        official(part, entry.source, meta);
        add(part, 'strong', entry.text || '—');
        add(part, 'small', 'ID ' + (entry.id || '—'));
        const windows = entry.windows;
        if (!windows?.length) add(part, 'p', t(windows ? 'noOverlap' : 'format'));
        else {
          add(part, 'p', t('overlap'));
          for (const [a, b] of windows) add(part, 'small', stamp(a) + ' – ' + b.slice(11));
        }
      }
      const recent = d.issues.find((i) => i.issue === 'dum_text')?.newest_reference;
      if (recent) add(schedule, 'strong', t('latest') + ' · ' + recent);
      add(schedule, 'small', t('notValid'));
      if (d.issues.length) internalLink(schedule, t('compare'), '/discrepancias.html#' + s.id);
      facts(box, [
        [
          t('profile'),
          t(profile.profile) + ' · ' + (profile.badge === 'none' ? t('none') : profile.badge),
        ],
        [t('cost'), total(q)],
        [t('limit'), q.limit ? '≈ ' + q.limit + ' min' : t('unknownLimit')],
        [tr('Capacidad publicada', 'Capacitat publicada'), d.capacity || '—'],
        [t('occupancy'), t('unknownOccupancy')],
        [t('side'), t('unsure')],
      ]);
      const env = d.environment;
      if (env.works.length || env.reservations.length || env.posts.length) {
        const near = fold(box, t('around'), !!env.works.length);
        add(
          near,
          'p',
          tr(
            'La proximidad no acredita el lado ni el alcance de una señal.',
            'La proximitat no acredita la vorera ni l’abast d’un senyal.',
          ),
        );
        for (const w of env.works)
          add(
            near,
            'p',
            [
              tr('Obras', 'Obres'),
              w.name,
              'B10 / ' + w.id,
              date(w.start) + ' – ' + date(w.end),
              distance(w.distance_m),
            ]
              .filter(Boolean)
              .join(' · '),
          );
        for (const r of env.reservations)
          add(
            near,
            'p',
            [
              'B07 / ' + r.id,
              r.category,
              r.schedule,
              distance(r.distance_m),
              'Alta ' + date(r.since),
            ]
              .filter(Boolean)
              .join(' · '),
          );
        for (const p of env.posts)
          for (const signal of p.signals.filter((x) => x.label))
            add(
              near,
              'p',
              [
                'B04 / ' + p.id,
                signal.code,
                signal.label,
                distance(p.distance_m),
                'Alta ' + date(signal.since),
              ].join(' · '),
            );
      }
      const data = fold(box, t('evidence'));
      for (const key of ['B01', 'B02', 'B03', 'B04', 'B07', 'B08', 'B10']) {
        const m = d.sources[key];
        if (!m) continue;
        const part = add(data, 'article');
        official(part, key, m);
        add(
          part,
          'small',
          tr('Datos descargados', 'Dades descarregades') + ' · ' + date(m.retrieved_at),
        );
      }
      add(data, 'small', 'ID ' + s.id + ' · ' + atlas.data.version.slice(0, 12));
      const control = add(box, 'div', '', 'actions');
      if (d.tasks.length)
        internalLink(control, t('check'), '/comunidad?tramo=' + s.id, 'actionLink');
      internalLink(control, t('report'), '/comunidad?aviso=1&tramo=' + s.id, 'actionLink');
      const side = add(control, 'select');
      side.setAttribute('aria-label', t('side'));
      for (const key of ['unsure', 'even', 'odd'])
        side.add(new Option(t('side') + ' · ' + t(key), key));
      btn(
        control,
        t('identify'),
        () => park(s, side.value, { ...d, timing: q.timing }),
        'primary wide',
        'car',
      );
    })
    .catch((e) => {
      if (seq === request) {
        pending.textContent = t(e.message) === e.message ? t('error') : t(e.message);
        btn(box, t('back'), back);
      }
    });
}
el('sources').onclick = () => {
  if (!atlas) return;
  const box = view('sources', t('credits'));
  add(box, 'p', atlas.data.attribution);
  add(
    box,
    'p',
    tr(
      'Los colores identifican zonas municipales. No indican permiso ni plazas disponibles.',
      'Els colors identifiquen zones municipals. No indiquen permís ni places disponibles.',
    ),
  );
  add(
    box,
    'p',
    tr(
      'El callejero y las manzanas son orientativos. Las direcciones sin tramo se sitúan en el centro de la sección de calle.',
      'El viari i les illes són orientatius. Les adreces sense tram se situen al centre de la secció de carrer.',
    ),
  );
  facts(box, [
    ['AREA', atlas.data.period],
    ['DUM', date(atlas.data.observed)],
    [tr('Vía pública', 'Via pública'), date(atlas.data.street_date)],
  ]);
  const meta = atlas.data.graph;
  const anchor = link(box, tr('Callejero municipal', 'Viari municipal'), meta.source_url);
  anchor.target = '_blank';
  anchor.rel = 'noopener noreferrer';
  add(box, 'p', meta.publisher + ' · ' + date(meta.last_modified) + ' · CC BY 4.0');
  const source = atlas.data.parking_source;
  external(box, 'B11 · ' + t('municipal'), source.url);
  add(
    box,
    'p',
    source.publisher +
      ' · CC BY 4.0 · ' +
      tr('Selección de fichas y coordenadas', 'Selecció de fitxes i coordenades'),
  );
  const counts = atlas.data.parking_counts;
  facts(box, [
    [t('P'), counts.public],
    [t('rotation'), counts.rotation],
    [t('entrance'), counts.entries],
    [tr('Tarifas de operador', 'Tarifes d’operador'), counts.prices],
  ]);
  const refs = atlas.data.budget_sources;
  add(box, 'h2', tr('Presupuesto de parking', 'Pressupost de pàrquing'));
  add(
    box,
    'p',
    tr(
      'ParkAgent calcula referencias para turismos hasta 4 h en un mismo día. Confirma la tarifa de rotación en el cartel. Las referencias quedan fuera de la ordenación por precio.',
      'ParkAgent calcula referències per a turismes fins a 4 h en un mateix dia. Confirma la tarifa de rotació al cartell. Les referències queden fora de l’ordenació per preu.',
    ),
  );
  external(box, 'Ajuntament de Barcelona · ' + refs.ceiling.id, refs.ceiling.url);
  external(box, 'Ajuntament de Barcelona · ' + refs.city.id, refs.city.url);
  external(
    box,
    tr('Festivos 2026 y 2027', 'Festius 2026 i 2027'),
    'https://ajuntament.barcelona.cat/calendarifestius/es/',
  );
  internalLink(box, t('compare'), '/discrepancias.html');
};
function simulation() {
  const box = view('simulate', t('simulate'));
  add(box, 'p', t('fiction'), 'warning');
  const picker = add(box, 'select');
  picker.setAttribute('aria-label', t('simulate'));
  const examples = {
    pay: ['pago', '2026-12-14T13:30', '2026-12-14T16:30'],
    night: ['dum', '2026-12-14T21:00', '2026-12-15T09:00'],
    loadingExample: ['dum', '2026-12-15T08:00', '2026-12-15T08:30'],
  };
  for (const k of Object.keys(examples)) picker.add(new Option(t(k), k));
  const dates = add(box, 'div', '', 'dates row');
  const start = add(add(dates, 'label', t('arrival')), 'input'),
    end = add(add(dates, 'label', t('departure')), 'input');
  start.type = end.type = 'datetime-local';
  btn(
    box,
    t(profile.profile) + ' · ' + (profile.badge === 'none' ? t('none') : profile.badge),
    profileDialog,
    'plain',
    profile.profile === 'visitor' ? 'car' : 'van',
  );
  btn(box, t('calculate'), run, 'wide primary');
  const out = add(box, 'div');
  out.setAttribute('aria-live', 'polite');
  let runID = 0;
  function remember() {
    simulationState = [picker.value, start.value, end.value];
  }
  async function run() {
    remember();
    const seq = ++runID;
    out.replaceChildren();
    try {
      const d = await api('simulate', {
        ...profile,
        start: start.value,
        end: end.value,
        example: examples[picker.value][0],
      });
      if (seq !== runID) return;
      add(out, 'h2', t(d.status));
      add(
        out,
        'p',
        t('cost') +
          ' · ' +
          (d.estimated_cost_cents == null
            ? t('unknownCost')
            : new Intl.NumberFormat(ca ? 'ca' : 'es', {
                style: 'currency',
                currency: 'EUR',
              }).format(d.estimated_cost_cents / 100)),
      );
      for (const r of d.intervals) {
        const p = add(out, 'article');
        add(p, 'strong', stamp(r.start) + ' – ' + r.end.slice(11, 16));
        add(p, 'small', t(r.reason));
      }
    } catch (e) {
      fail(e);
    }
  }
  picker.onchange = () => {
    const [, a, b] = examples[picker.value];
    start.value = a;
    end.value = b;
    run();
  };
  start.oninput = end.oninput = () => {
    ++runID;
    out.replaceChildren();
    remember();
  };
  if (simulationState) {
    [picker.value, start.value, end.value] = simulationState;
    run();
  } else picker.onchange();
}
if (!publicView) el('simulate').onclick = simulation;
function park(s, side, d) {
  const end = Date.parse(d.end || d.intervals.at(-1).end);
  if (end <= Date.now()) {
    tell(t('ended'));
    return;
  }
  if (
    parked &&
    !confirm(tr('¿Sustituir el aparcamiento guardado?', 'Vols substituir l’aparcament desat?'))
  )
    return;
  const entrance = d.park?.entrances[entries.get(s.id) ?? 0];
  const rec = {
    id: s.id,
    name: s.name,
    side,
    end,
    version: d.version || d.dataset_version,
    destination: atlas.geographic(atlas.dest),
    coordinates: atlas.geographic(s.point),
    pedestrian: d.park?.pedestrian || null,
    entrance: entrance || null,
    until: stay().end,
    margin: 10,
    change:
      d.timing?.first && Date.parse(d.timing.first.at) > Date.now()
        ? { kind: d.timing.first.kind, at: Date.parse(d.timing.first.at) }
        : null,
    changeNotified: false,
    notified: false,
  };
  if (!save('parked', rec)) {
    tell(t('storage'));
    return;
  }
  parked = rec;
  session();
}
function session() {
  const box = view('session', t('session'));
  if (!parked) {
    add(box, 'p', t('noSession'));
    btn(box, t('back'), back, 'primary');
    return;
  }
  const place = atlas?.byId.get(parked.id);
  add(box, 'h2', parked.name);
  facts(box, [
    ...(parked.side ? [[t('side'), t(parked.side)]] : []),
    [t('until'), stamp(parked.until)],
  ]);
  if (parked.destination) navigation(box, t('walk'), parked.destination, true);
  const car = parked.pedestrian || parked.coordinates || (place && atlas.geographic(place.point));
  if (car) {
    if (parked.id.startsWith('P-') && !parked.pedestrian)
      add(box, 'small', t('noExit') + ' · ' + t('centerOnly'));
    navigation(box, t('returnCar'), car, true);
    navigation(
      fold(box, tr('Volver en coche', 'Torna-hi en cotxe')),
      t('navigate'),
      parked.entrance?.coords || car,
      false,
      parked.entrance && !parked.entrance.coords ? parked.entrance.text : '',
    );
  }
  if (parked.change) {
    const stamp = wall(parked.change.at);
    add(
      box,
      'p',
      t(parked.change.kind + 'Change') + ' · ' + date(stamp) + ' · ' + stamp.slice(11),
      'difference',
    );
  }
  add(box, 'p', t('remaining'));
  add(box, 'strong', '', 'timer').id = 'timer';
  const select = add(add(box, 'label', t('reminder')), 'select');
  for (const i of [5, 10, 15, 30]) select.add(new Option(i + ' min', i));
  select.value = parked.margin;
  select.onchange = () => {
    parked.margin = +select.value;
    parked.notified = false;
    parked.changeNotified = false;
    save('parked', parked);
    tick();
  };
  add(box, 'p', t('local'), 'hint');
  if (parked.end > Date.now()) {
    btn(
      box,
      t('addCalendar'),
      () => {
        const now = Date.now();
        if (parked.end <= now) return tell(t('ended'));
        const a = document.createElement('a');
        a.href = URL.createObjectURL(
          new Blob([calendar(parked, now, ca)], { type: 'text/calendar;charset=utf-8' }),
        );
        a.download = 'ParkAgent.ics';
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 30000);
      },
      'wide calendar',
    );
    add(
      box,
      'small',
      tr(
        'Importa el archivo para recibir avisos con la web cerrada. Borra el evento si cambias de plan.',
        'Importa el fitxer per rebre avisos amb el web tancat. Esborra l’esdeveniment si canvies de plans.',
      ),
    );
    if (
      'Notification' in window &&
      'serviceWorker' in navigator &&
      !document.body.hasAttribute('data-staging')
    ) {
      const toggle = btn(
        box,
        '',
        async () => {
          if (!parked) return;
          const record = parked;
          try {
            if (!record.notify && (await Notification.requestPermission()) !== 'granted')
              return tell(
                tr(
                  'El navegador no ha concedido permiso. Usa el calendario.',
                  'El navegador no ha concedit permís. Fes servir el calendari.',
                ),
              );
            if (parked !== record) return;
            record.notify = !record.notify;
            save('parked', record);
            update();
          } catch {
            tell(t('local'));
          }
        },
        'plain wide',
      );
      function update() {
        toggle.textContent = parked.notify
          ? tr('Desactivar avisos del navegador', 'Desactiva avisos del navegador')
          : tr('Activar avisos del navegador', 'Activa avisos del navegador');
        toggle.setAttribute('aria-pressed', String(!!parked.notify));
      }
      update();
    }
  }
  if (
    place &&
    parked.version === (place.zone === 'P' ? atlas.data.parking_version : atlas.data.version)
  ) {
    if (atlas.paused.includes(place.area)) add(box, 'p', t('pause'), 'warning');
    atlas.focus(place.point);
    atlas.active = place;
    btn(
      box,
      t('view'),
      () => {
        detail(place);
      },
      'wide',
      'map',
    );
  } else add(box, 'p', t('out_of_coverage'));
  btn(
    box,
    t('finish'),
    () => {
      if (!save('parked', null)) {
        tell(t('storage'));
        return;
      }
      parked = null;
      el('toast').hidden = true;
      back();
      tick();
    },
    'primary wide',
  );
  tick();
}
function tick() {
  el('session').classList.toggle('saved', !!parked);
  if (!parked) return;
  const ms = parked.end - Date.now(),
    mins = Math.max(0, Math.ceil(ms / 60000));
  if (el('timer'))
    el('timer').textContent = mins
      ? Math.floor(mins / 60) + ' h ' + (mins % 60) + ' min'
      : t('ended');
  const alert = due(parked, Date.now());
  if (alert) {
    const text = t(alert === 'change' ? 'changeAlert' : ms > 0 ? 'alert' : 'ended');
    parked[alert === 'change' ? 'changeNotified' : 'notified'] = true;
    save('parked', parked);
    tell(text, 0);
    if (
      parked.notify &&
      'Notification' in window &&
      Notification.permission === 'granted' &&
      'serviceWorker' in navigator
    ) {
      navigator.serviceWorker
        .getRegistration()
        .then((reg) =>
          reg?.showNotification('ParkAgent', {
            body: text,
            icon: '/icon-192.png',
            tag: 'parkagent-' + alert,
          }),
        )
        .catch(() => {});
    }
  }
}
window.addEventListener('storage', (e) => {
  if (e.key && e.key !== 'park.parked') return;
  parked = get('parked');
  if (route === 'session') session();
  else tick();
});
el('session').onclick = session;
el('toast').onclick = () => (el('toast').hidden = true);
setInterval(tick, 15000);
if ('serviceWorker' in navigator && !document.body.hasAttribute('data-staging')) {
  navigator.serviceWorker.register('/sw.js').catch(() => {});
  navigator.serviceWorker.addEventListener('message', (e) => {
    if (e.data === 'show-session') session();
  });
}
if (!publicView && /^#(BCN(%3A|:)|\d+)/i.test(location.hash))
  location.replace('/revision' + location.hash);
else boot();
