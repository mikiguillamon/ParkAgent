import { el, api, add, date } from '/common.js';
import { ca, tr, t, icon, localize, get, save } from './text.js';
import {
  walks,
  balanced,
  cheap,
  areaFree,
  areaFreePart,
  laterOpening,
  hasTotal,
  priceBasis,
  decision,
  difference,
  excluded,
  matchesFilter,
  picks,
  nextRadius,
  walkingWeight,
} from './choices.js';
import { due, calendar, actionLabel, nextAction } from './reminders.js';
import { Atlas } from './map.js';
import { parkingLabel } from './parking-labels.js';
import { calculator } from './calculator.js';
import { wall, addMin, adjust, overnight, routes, coordinateText } from './locations.js';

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
  choicesTimer,
  focusIndex = -1,
  options = [],
  dirty = false;
let profile = get('vehicle') || { profile: 'visitor', badge: 'C', authorized: false };
let parked = get('parked');
let previewId = 0,
  simulationState,
  editingSession,
  editRequest = 0;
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
  tell(problem(err));
}
function problem(err) {
  if (!navigator.onLine) return t('offline');
  return t(['dst', 'duration', 'date', 'stale'].includes(err.message) ? err.message : 'error');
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
function vehicleText(p) {
  return (
    t(p.profile) +
    ' · ' +
    (p.badge === 'none' ? t('none') : p.badge) +
    (p.residence === 'local'
      ? tr(' · Mi zona', ' · La meva zona')
      : p.residence === 'other'
        ? tr(' · Otra zona', ' · Altra zona')
        : '')
  );
}
function summary() {
  const key = profile.profile;
  const label = vehicleText(profile);
  el('vehicle').replaceChildren(icon(key === 'visitor' ? 'car' : 'van'), label);
  const { start, end } = stay();
  const compact = el('compact');
  const labelTime =
    start && end
      ? start.slice(8, 10) +
        '/' +
        start.slice(5, 7) +
        ' · ' +
        start.slice(11) +
        ' – ' +
        (end.slice(0, 10) !== start.slice(0, 10)
          ? end.slice(8, 10) + '/' + end.slice(5, 7) + ' '
          : '') +
        end.slice(11)
      : t('stay');
  compact.replaceChildren(icon('clock'), labelTime, icon('up'));
  compact.setAttribute('aria-label', t('stay') + ' · ' + labelTime);
  el('vehicle').title = t('vehicle');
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
  deliveryFields(profile.profile);
  el('deliveryCar').checked = profile.deliveryCar === 'yes';
  el('loadingGoods').checked = profile.loading ?? profile.authorized;
  el('residence').value = profile.residence || 'none';
  el('authorized').checked = profile.authorized;
  el('badge').value = profile.badge;
  el('height').value = profile.height || '';
  el('remember').checked = !!get('vehicle');
  el('settings').showModal();
}
el('vehicle').onclick = profileDialog;
el('close').onclick = () => el('settings').close();
function deliveryFields(value) {
  for (const id of ['permission', 'deliveryVehicle', 'operation'])
    el(id).hidden = value !== 'delivery';
}
el('profileForm').onchange = (e) => {
  if (e.target.name === 'profile') deliveryFields(e.target.value);
};
el('profileForm').onsubmit = (e) => {
  e.preventDefault();
  const kind = e.target.elements.profile.value;
  profile = {
    profile: kind,
    badge: el('badge').value,
    height: String(el('height').valueAsNumber || ''),
    deliveryCar: kind === 'delivery' && el('deliveryCar').checked ? 'yes' : 'no',
    loading: kind === 'delivery' && el('loadingGoods').checked,
    authorized: kind === 'delivery' && el('authorized').checked,
    residence: el('residence').value,
  };
  if (!save('vehicle', el('remember').checked ? profile : null)) tell(t('storage'));
  el('settings').close();
  summary();
  if (route === 'simulate') simulation();
  else if (route === 'detail') detail(atlas.active);
};
// Optional local times in the fragment stay out of request URLs and saved preferences.
function applyLinkedDates() {
  const fragment = new URLSearchParams(location.hash.slice(1));
  const start = fragment.get('llegada');
  const end = fragment.get('salida');
  if (
    !incoming.has('tramo') ||
    !start ||
    !end ||
    start >= end ||
    addMin(start, 0) !== start ||
    addMin(end, 0) !== end
  )
    return false;
  setDates(start, end);
  return true;
}
if (!applyLinkedDates()) setDates();
window.addEventListener('hashchange', () => {
  if (!applyLinkedDates()) return;
  const target = atlas?.byId.get(incoming.get('tramo'));
  if (!target) return;
  if (choice?.id !== target.id) go(target);
  detail(target);
});
el('arrival').onchange = () => {
  const { start, end } = stay();
  if (start && start >= end) el('departure').value = addMin(start, 60);
  summary();
};
el('departure').onchange = summary;
el('now').onclick = () => setDates();
for (const id of ['tonight', 'tomorrow'])
  el(id).onclick = () => {
    const { start, end } = overnight(stay().start, id === 'tonight');
    setDates(start, end);
  };
for (const b of document.querySelectorAll('[data-shift], [data-end]')) {
  b.onclick = () => {
    const modal = b.form.id === 'changeForm';
    const values = modal
      ? { start: el('editArrival').value, end: el('editDeparture').value }
      : stay();
    try {
      const { start, end } = adjust(
        values,
        Number(b.dataset.shift || b.dataset.end),
        !!b.dataset.shift,
      );
      if (modal) {
        el('editDeparture').value = end;
        el('badTime').textContent = '';
        ++editRequest;
      } else setDates(start, end);
    } catch (e) {
      if (modal) el('badTime').textContent = problem(e);
      else fail(e);
    }
  };
}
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
  el('language').setAttribute(
    'aria-label',
    ca ? 'CA · Canvia a castellà' : 'ES · Cambiar a catalán',
  );
  sizeLabel(el('expand'), document.body.classList.contains('expanded'), 'list', 'reduceList');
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
    if (dirty && document.activeElement === el('query')) showChoices();
  }
  if (route === 'detail' && atlas.active) detail(atlas.active);
  else if (route === 'sources') el('sources').click();
  else if (route === 'session') session();
  else if (route === 'simulate') simulation();
  else if (atlas && !el('rows').hasAttribute('aria-busy')) renderList();
};
el('skipSearch').onclick = () => {
  if (route) back();
  el('query').focus();
};
function config(open) {
  if (open) expand(false);
  document.body.classList.toggle('editing', open);
  el('compact').setAttribute('aria-expanded', String(open));
}
el('compact').onclick = () => config(!document.body.classList.contains('editing'));
el('planning').addEventListener('invalid', () => config(true), true);
function sizeLabel(button, open, enlarge, reduce) {
  button.title = t(open ? reduce : enlarge);
  button.setAttribute('aria-label', button.title);
  button.setAttribute('aria-expanded', String(open));
}
function expand(open) {
  document.body.classList.toggle('expanded', open);
  sizeLabel(el('expand'), open, 'list', 'reduceList');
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
  if (el('quickFree')) updateFilters();
}
for (const b of el('timingFilter').children)
  b.onclick = () => {
    const fromDetail = !!route;
    if (fromDetail) view('');
    filter(b.dataset.mode);
    selected = null;
    if (!atlas) return;
    const resetZone = timingMode === 'free' && !['all', 'AZL', 'VM'].includes(atlas.filter);
    if (fromDetail || resetZone) {
      if (resetZone) atlas.filter = 'all';
      if (fromDetail) atlas.focus(atlas.dest);
      refresh();
      return;
    }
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
function view(mode, heading, zone) {
  if (route !== mode) document.body.classList.remove('fullPanel');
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
    const bar = add(box, 'div', '', 'panelBar');
    const b = btn(bar, t('back'), back, 'plain back', 'back');
    if (zone) add(bar, 'span', t(zone), 'tag ' + zone);
    const resize = btn(
      bar,
      '',
      () => {
        const open = document.body.classList.toggle('fullPanel');
        sizeLabel(resize, open, 'expandPanel', 'reducePanel');
      },
      'resizePanel',
      'up',
    );
    resize.setAttribute('aria-controls', 'panel');
    sizeLabel(resize, document.body.classList.contains('fullPanel'), 'expandPanel', 'reducePanel');
    b.focus({ preventScroll: true });
    if (heading) add(box, 'h1', heading);
  }
  return box;
}
function back() {
  const keyboard =
    el('panel').contains(document.activeElement) &&
    document.activeElement.matches(':focus-visible');
  view('');
  if (atlas) {
    atlas.active = null;
    atlas.focus(atlas.dest);
    atlas.candidates(Number(el('radius').value));
    preview().then(() => {
      if (!route && keyboard && document.activeElement === document.body) {
        const row = el('rows').querySelector('[aria-current=true]');
        (row || el('query')).focus();
      }
    });
  }
}
el('explore').onclick = back;
document.addEventListener('keydown', (event) => {
  if (
    event.key !== 'Escape' ||
    event.defaultPrevented ||
    event.target.matches('input,select') ||
    document.querySelector('dialog[open]')
  )
    return;
  if (route) back();
  else if (document.body.classList.contains('editing')) {
    config(false);
    el('compact').focus();
  } else if (document.body.classList.contains('expanded')) {
    expand(false);
    el('expand').focus();
  }
});
function showChoices() {
  clearTimeout(choicesTimer);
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
  clearTimeout(choicesTimer);
  focusIndex = -1;
  el('choices').hidden = true;
  el('query').setAttribute('aria-expanded', 'false');
  el('query').removeAttribute('aria-activedescendant');
}
el('query').oninput = () => {
  dirty = true;
  if (atlas) showChoices();
};
el('query').onfocus = () => {
  clearTimeout(choicesTimer);
  el('query').select();
  if (dirty && atlas) showChoices();
};
el('query').onblur = () => {
  // Keep the list in place through a tap, without closing a later search.
  if (!el('choices').hidden) choicesTimer = setTimeout(hideChoices, 150);
};
el('query').onkeydown = (e) => {
  if (e.key === 'Escape' && !el('choices').hidden) {
    e.preventDefault();
    hideChoices();
    return;
  }
  if (!['ArrowDown', 'ArrowUp'].includes(e.key)) return;
  e.preventDefault();
  if (el('choices').hidden) showChoices();
  if (!options.length) return;
  const step = e.key === 'ArrowDown' ? 1 : -1;
  if (focusIndex < 0 && step < 0) focusIndex = 0;
  focusIndex = (focusIndex + step + options.length) % options.length;
  const id = 'option' + focusIndex;
  el('query').setAttribute('aria-activedescendant', id);
  for (const b of el('choices').querySelectorAll('[role=option]'))
    b.setAttribute('aria-selected', String(b.id === id));
  el(id).scrollIntoView({ block: 'nearest' });
};
el('planning').onsubmit = (e) => {
  e.preventDefault();
  if (!atlas) {
    tell(t('loading'), 1600);
    return;
  }
  if (!valid()) return;
  if (dirty || focusIndex >= 0) {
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
function go(place, retain = false) {
  if (!atlas) return;
  if (!atlas.inCity(place.point)) {
    tell(t('outsideCity'));
    return;
  }
  if (route) view('');
  if (place.zone === 'L' && atlas.filter !== 'L') {
    atlas.filter = 'L';
    filter('all');
    areaFilter();
  }
  if (!retain) selected = null;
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
  updateFilters();
  el('results').scrollTop = 0;
  el('rail').scrollTop = 0;
  display = 30;
  atlas.active = null;
  atlas.candidates(Number(el('radius').value));
  preview();
}
const euros = ['es-ES', 'ca-ES'].map(
  (locale) => new Intl.NumberFormat(locale, { style: 'currency', currency: 'EUR' }),
);
const euro = (c) => (c == null ? t('noTotal') : euros[ca ? 1 : 0].format(c / 100));
const total = (s) =>
  !hasTotal(s)
    ? t('noTotal')
    : (s.quote.cents === 0 || priceBasis(s) ? '' : '≈ ') + euro(s.quote.cents);
function priceLabel(s) {
  const q = s.quote;
  if (q.synthetic || q.cost_state === 'simulation') return t('simulation');
  if (q.reason === 'ordinary' && priceBasis(s) !== 'ordinary') return t('estimate');
  return t(q.reason) === q.reason ? t('verifySign') : t(q.reason);
}
const priceDifference = (a, b) =>
  priceBasis(a) && priceBasis(b)
    ? tr('Diferencia de ', 'Diferència de ')
    : tr('Diferencia estimada de ', 'Diferència estimada de ');
function firstActionLabel(s) {
  const q = s.quote;
  if (q.first_action.kind === 'ticket' && priceBasis(s) === 'ordinary')
    return tr('Tique si la señal permite aparcar', 'Tiquet si el senyal permet aparcar');
  return actionLabel(q.synthetic ? { ...q.first_action, conditional: false } : q.first_action, ca);
}
function garageAccess(q) {
  if (q.entry && q.exit)
    return tr(
      'Entrada y salida en horario según ficha',
      'Entrada i sortida en horari segons fitxa',
    );
  const known = [];
  if (q.entry != null) known.push(t('arrival') + ' · ' + t(q.entry ? 'open' : 'closed'));
  if (q.exit != null) known.push(t('departure') + ' · ' + t(q.exit ? 'open' : 'closed'));
  return known.join(' · ');
}
const batch = (ids, params = stay()) => ({
  ...params,
  ids,
  version: atlas.data.version,
  parking_version: atlas.data.parking_version,
});
const pricedGroup = 0,
  estimateGroup = 1,
  unknownGroup = 2,
  excludedGroup = 3;
function group(s, byPrice) {
  if (excluded(s.quote)) return excludedGroup;
  if (!byPrice || hasTotal(s) || areaFree(s)) return pricedGroup;
  return ['record', 'ceiling'].includes(s.quote?.budget?.kind) ? estimateGroup : unknownGroup;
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
  const later = laterOpening(usable, cheapest);
  atlas.laterUntil = later?.quote.area_free_until;
  const items = new Map();
  function include(s, label) {
    if (s && !items.has(s)) items.set(s, label);
  }
  if (balance) include(best, t('balance'));
  if (el('sort').value === 'near') include(closest, t('nearest'));
  include(cheapest, later && cheapest === closest ? t('nearest') : t('cheapest'));
  include(later, tr('Más tiempo gratis', 'Més temps gratis'));
  include(closest, t('nearest'));
  include(garage, t('P'));
  atlas.highlights = [...items.keys()].map((s) => s.id);
  if (!items.size || atlas.filter === 'P' || (timingMode === 'free' && items.size === 1)) return;
  const pair = add(box, 'div', '', 'comparePair' + (later ? ' freePair' : ''));
  for (const [s, label] of items) {
    const b = btn(pair, '', () => detail(s), s.zone);
    highlightOnMap(b, s);
    const cost = parkingLabel(s, ca);
    const until = areaFree(s) && s.quote.area_free_until;
    if (later && (s === cheapest || s === later)) {
      b.classList.add('freePick');
      const desc = add(b, 'div', '', 'pickDesc');
      add(desc, 'small', label + ' · ' + t(s.zone));
      add(desc, 'span', s.name);
      add(desc, 'strong', freeText(until));
      const walk = s.walk == null ? distance(s.distance) : walkText(s);
      add(desc, 'small', 'AREA · ' + openingDay(until) + ' · ' + distance(s.distance));
      b.title = walk + ' · ' + t('walkEstimate');
      continue;
    }
    const desc = add(b, 'div', '', 'pickDesc');
    add(desc, 'small', until && label === t('cheapest') ? t('areaFree') : label);
    add(desc, 'span', s.name);
    if (until) add(desc, 'small', freeText(until) + ' · ' + openingDay(until), 'areaUntil');
    const metrics = add(b, 'div', '', 'pickMetric');
    add(
      metrics,
      'strong',
      cost ? cost.amount : until ? 'AREA 0 €' : total(s),
      cost && cost.kind !== 'total' ? 'budgetLabel' : '',
    );
    add(metrics, 'small', s.walk == null ? distance(s.distance) : walkText(s)).title =
      t('walkEstimate');
    if (cost && (cost.kind !== 'total' || !priceBasis(s)))
      add(desc, 'small', cost.caption, 'budgetCaption');
  }
  const delta = closest && cheapest && difference(closest, cheapest);
  if (delta > 0) {
    const extra =
      cheapest.walk != null && closest.walk != null ? cheapest.walk - closest.walk : null;
    const note =
      priceDifference(closest, cheapest) +
      euro(delta) +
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
  add(note, 'strong', timingMode === 'verified' ? t('noFree') : message);
  const defaultScope = atlas.filter === 'all' && timingMode === 'all';
  const has = (test) => atlas.results.some((s) => !excluded(s.quote) && test(s.quote));
  if (timingMode !== 'free' && atlas.results.some(areaFree))
    btn(note, t('areaFree'), () => el('timingFilter').querySelector('[data-mode=free]').click());
  if (timingMode === 'verified' && atlas.data.lots?.length)
    btn(note, t('lotsOffer'), () => el('zoneOptions').querySelector('.L').click(), 'lotsOffer');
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
        atlas.fitRadius(radius);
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
const shortDate = (iso) => iso.slice(8, 10) + '/' + iso.slice(5, 7);
const clock = (iso) => iso.slice(11, 16);
const freeText = (iso) => t('freeUntil') + clock(iso);
const weekdays = ['es', 'ca'].map(
  (locale) => new Intl.DateTimeFormat(locale, { weekday: 'short', timeZone: 'Europe/Madrid' }),
);
const openingDay = (iso) => weekdays[ca ? 1 : 0].format(Date.parse(iso)) + ' ' + shortDate(iso);
const localClock = (iso, ref) =>
  (iso.slice(0, 10) === ref.slice(0, 10) ? '' : shortDate(iso) + ' · ') + clock(iso);
const interval = (from, to) => shortDate(from) + ' · ' + clock(from) + ' – ' + localClock(to, from);

function stateTag(box, s) {
  const name = decision(s);
  // The actual reason is already present in the price block or the list preview.
  if (name === 'noData' && s.zone !== 'L' && s.quote?.reason) return;
  const text =
    name === 'areaFree'
      ? freeText(s.quote.area_free_until)
      : name === 'paid' && s.quote.rate_check
        ? tr('De pago según horario', 'De pagament segons horari')
        : name === 'noData' && s.zone === 'L'
          ? t('verifySign')
          : t(name);
  const mark = add(box, 'span', text, 'status ' + name);
  mark.prepend(
    icon(
      {
        freeStay: 'check',
        paid: 'coin',
        areaFree: 'clock',
        conditioned: 'alert',
        discarded: 'x',
      }[name] || 'info',
    ),
  );
  return mark;
}

function condition(key) {
  if (key === 'outside') return t('outsideUse');
  return key && t(key) !== key ? t(key) : '';
}

function areaCheck(q) {
  const check = q.area_check || q.rate_check;
  if (check === 'sign') return t('checkNearby');
  if (check === 'fiscal') return t('checkTax');
  if (check === 'inventory') return t('checkInventory');
  return '';
}

function feeBlock(box, q) {
  if (q.fee_cents == null || !q.fee_kind || q.area_check) return;
  const label = {
    resident: tr(
      'Si la matrícula está autorizada en esta zona y el día está pendiente de pago.',
      'Si la matrícula està autoritzada en aquesta zona i el dia està pendent de pagament.',
    ),
    outside: tr(
      'Si rige el horario publicado y no hay otra regulación.',
      'Si regeix l’horari publicat i no hi ha cap altra regulació.',
    ),
    dum: tr(
      'Solo para una operación DUM válida. Hay que activarla.',
      'Només per a una operació DUM vàlida. Cal activar-la.',
    ),
    mixed: tr(
      'Si se confirman los usos y tarifas de todas las franjas.',
      'Si es confirmen els usos i les tarifes de totes les franges.',
    ),
  }[q.fee_kind];
  if (!label) return;
  const note = add(box, 'div', '', 'fee');
  add(
    note,
    'strong',
    tr('Tasa AREA condicionada', 'Taxa AREA condicionada') + ' · ' + euro(q.fee_cents),
  );
  add(note, 'small', label);
}

function decisionBlock(box, s, q, params) {
  const summary = add(box, 'div', '', 'decision');
  summary.setAttribute('role', 'status');
  const spot = { ...s, quote: q };
  const first = q.timing?.parts?.[0];
  if (areaFree(spot)) {
    const caution = q.nearby_reservation
      ? tr(
          'Hay una reserva cerca. Comprueba en la señal si afecta a tu plaza. Solo la tasa AREA es gratuita.',
          'Hi ha una reserva a prop. Comprova al senyal si afecta la teva plaça. Només la taxa AREA és gratuïta.',
        )
      : t('freeCheck');
    add(summary, 'small', caution, 'areaCheck');
    return;
  }
  if (q.timing?.state === 'mixed' && areaFreePart(spot, first)) {
    const until = first.area_free_until;
    add(summary, 'strong', freeText(until) + ' · AREA · ' + openingDay(until), 'areaPrefix');
  } else stateTag(summary, spot);
  if (q.cost_state === 'simulation') add(summary, 'small', t('fiction'), 'difference');
  if (q.first_action) {
    const action = q.first_action;
    const label = add(
      summary,
      'strong',
      localClock(action.at, params.start) + ' · ' + firstActionLabel(spot),
      'firstAction',
    );
    label.prepend(icon('clock'));
    label.title = t('firstAction');
  } else if (q.use === 'compatible_known_rules') add(summary, 'strong', t('noAction'));
  const detail = condition(q.condition);
  if (q.park) {
    const access =
      garageAccess(q) || tr('Consulta el horario de acceso', 'Consulta l’horari d’accés');
    const rotation = t(q.park.rotation ? 'rotation' : 'checkRotation');
    add(summary, 'small', access + ' · ' + rotation, 'accessLine');
  }
  const check = areaCheck(q);
  if (check) add(summary, 'small', check, 'difference');
  if (
    detail &&
    !['ticket', 'free'].includes(q.condition) &&
    !(q.condition === 'garage' && q.budget) &&
    !(q.area_check && q.condition === 'outside')
  )
    add(summary, 'small', detail);
  if (q.horizon) {
    const label =
      q.synthetic && q.free_verified
        ? tr('Gratis hasta', 'Gratis fins a')
        : {
            checked: tr('Horario comprobado hasta', 'Horari comprovat fins a'),
            dumLimit: tr('Fin previsto de la operación DUM', 'Fi previst de l’operació DUM'),
            estimateLimit: tr('Límite del cálculo si alargas', 'Límit del càlcul si allargues'),
            start: t('startChange'),
            end: t('endChange'),
          }[q.horizon.kind];
    add(summary, 'small', label + ' · ' + stamp(q.horizon.until), 'horizon');
  }
  if (q.deadline)
    add(
      summary,
      'small',
      (q.deadline.kind === 'move'
        ? tr(
            'Si se confirma el máximo DUM, deja la plaza a las',
            'Si es confirma el màxim DUM, deixa la plaça a les',
          )
        : tr('Comprueba el límite', 'Comprova el límit')) +
        ' · ' +
        localClock(q.deadline.at, params.start),
      'deadline',
    );
  if (q.cents == null && q.known_cents != null) {
    add(
      summary,
      'strong',
      t('subtotal') + (q.known_cents === 0 ? ' · ' : ' ≈ ') + euro(q.known_cents),
      'subtotal',
    );
  }
  const pending = q.timing?.parts?.filter(
    (p) => p.reason === 'ticket' && p.cents == null && p.reference_cents == null,
  );
  if (pending?.length) {
    const minutes = pending.reduce((total, row) => total + row.minutes, 0);
    add(
      summary,
      'small',
      minutes +
        tr(
          ' min en horario regulado sin importe confirmado.',
          ' min en horari regulat sense import confirmat.',
        ),
      'pendingMinutes',
    );
  }
}

function evidenceBlock(box, q, d) {
  if (q.synthetic) {
    const why = fold(box, t('why'));
    why.classList.add('why');
    add(why, 'p', t('fiction'));
    for (const part of q.timing.parts) {
      add(
        why,
        'small',
        interval(part.start, part.end) + ' · ' + (part.evidence?.join(', ') || t('unknownLimit')),
      );
    }
    return;
  }
  const claims = q.evidence || [];
  const schedules = d?.schedules || [];
  if (!claims.length && !schedules.length) return;
  const why = fold(box, t('why'));
  why.classList.add('why');
  for (const item of claims) {
    const row = add(why, 'article');
    const label = item.name + ' · ' + item.locator;
    add(row, 'strong', ca ? item.ca : item.es);
    if (item.url) external(row, label, item.url);
    else add(row, 'small', label);
    add(
      row,
      'small',
      item.id +
        (item.reviewed
          ? ' · ' + tr('Revisión documental', 'Revisió documental') + ' ' + date(item.reviewed)
          : ''),
    );
    if (item.effective_at)
      add(row, 'small', tr('Vigencia desde ', 'Vigència des del ') + date(item.effective_at));
    const affected = q.timing?.parts?.filter((p) => p.evidence?.includes(item.id));
    if (affected?.length && affected.length < q.timing.parts.length)
      add(row, 'small', affected.map((p) => interval(p.start, p.end)).join(' · '));
  }
  for (const entry of schedules) {
    const row = add(why, 'article');
    add(row, 'strong', (entry.text || '—') + ' · ID ' + (entry.id || '—'));
    official(row, entry.source, d.sources[entry.source]);
  }
  if (q.observations) {
    const obs = q.observations;
    add(why, 'small', 'B01/' + obs.B01 + ' · B02/' + obs.B02 + ' · B03/' + obs.B03);
    if (obs.only_inside != null)
      add(
        why,
        'small',
        tr('Indicador «solo en horario»', 'Indicador «només en horari»') + ' · ' + obs.only_inside,
      );
  }
  if (schedules.length) add(why, 'small', t('notValid'));
}

function disagreements(box, d) {
  for (const issue of d.issues || []) {
    if (!['dum_text', 'dum_hours_only'].includes(issue.issue)) continue;
    const text = issue.issue === 'dum_text';
    const saturday =
      text &&
      d.schedules.some((e) =>
        e.windows?.some(([day]) => new Date(day.slice(0, 10) + 'T12:00Z').getUTCDay() === 6),
      ) &&
      d.schedules.some((e) => e.windows?.length === 0);
    const heading = saturday
      ? tr('Las fuentes discrepan sobre el sábado.', 'Les fonts discrepen sobre el dissabte.')
      : text
        ? tr('Los horarios publicados difieren.', 'Els horaris publicats difereixen.')
        : tr(
            'Difiere el indicador «solo en horario».',
            'L’indicador «només en horari» és diferent.',
          );
    const note = add(box, 'div', '', 'conflictData');
    add(note, 'strong', heading);
    for (const ref of [issue.left, issue.right]) {
      const meta = d.sources[ref.source];
      external(note, ref.source + ' · ' + ref.record_id + ' · ' + ref.value, meta.url);
      add(
        note,
        'small',
        (ref.source === 'B08'
          ? tr('Observación', 'Observació')
          : tr('Alta en catálogo', 'Alta al catàleg')) +
          ' · ' +
          date(meta.reference),
      );
    }
    if (issue.newest_reference)
      add(
        note,
        'small',
        t('latest') +
          ' · ' +
          issue.newest_reference +
          tr('. Vigencia sin acreditar.', '. Vigència sense acreditar.'),
      );
  }
}

function timingBlock(box, s, params) {
  const q = s.quote;
  const timing = q.timing;
  if (!timing) return;
  const parts = timing.parts || [];
  const freeParts = parts.filter((p) => areaFreePart(s, p));
  if (
    !freeParts.length &&
    ['mixed', 'outside'].includes(timing.state) &&
    !q.synthetic &&
    q.use !== 'compatible_known_rules' &&
    q.condition !== 'outside'
  )
    add(box, 'p', t('noAssumption'), 'hint');
  if (timing.vh_source) {
    const warning = add(
      box,
      'p',
      tr(
        'Dos horarios distintos en Vall d’Hebron. Comprueba si la regulación se amplía de 20 a 22 h.',
        'Dos horaris diferents a la Vall d’Hebron. Comprova si la regulació s’amplia de 20 a 22 h.',
      ),
      'difference',
    );
    external(warning, ' BSM · 21/05/2025', timing.vh_source.url);
  }
  if (!parts.length) return;
  const track = add(box, 'div', '', 'timing');
  add(
    track,
    'strong',
    timing.first && timing.first.at !== q.first_action?.at
      ? changeText(timing.first)
      : timing.basis === 'reservation'
        ? tr('Horario de reserva', 'Horari de reserva')
        : tr('Horario de tu estancia', 'Horari de l’estada'),
  );
  const line = add(track, 'div', '', 'track');
  line.setAttribute('aria-hidden', 'true');
  const multiDay = params.start.slice(0, 10) !== params.end.slice(0, 10);
  for (const p of parts) {
    const until = freeParts.includes(p) && p.area_free_until;
    const state = p.state + (until ? ' freePart' : '');
    add(line, 'span', '', state).style.flexGrow = String(p.minutes);
    const row = add(track, 'div', '', 'timePart ' + state);
    const time = add(
      row,
      'span',
      multiDay ? interval(p.start, p.end) : clock(p.start) + ' – ' + clock(p.end),
    );
    const dst = p.start.slice(19) !== p.end.slice(19);
    add(
      time,
      'small',
      p.minutes + ' min' + (dst ? ' · UTC' + p.start.slice(19) + ' → ' + p.end.slice(19) : ''),
    );
    const desc = add(
      row,
      'span',
      t({ limit: 'timingLimit', unknown: 'timingUnknown' }[p.state] || p.state),
    );
    const notes = [];
    if (until)
      notes.push('AREA ' + euro(p.fee_cents) + ' · ' + freeText(until) + ' · ' + openingDay(until));
    else if (p.cents != null)
      notes.push((p.cents > 0 && !priceBasis(s) ? '≈ ' : '') + euro(p.cents));
    else if (p.reference_cents != null)
      notes.push(tr('Por separado ≈ ', 'Per separat ≈ ') + euro(p.reference_cents));
    else if (p.fee_cents != null && !q.area_check)
      notes.push(tr('Posible tasa ', 'Possible taxa ') + euro(p.fee_cents));
    if (p.action && (parts.length > 1 || !q.first_action))
      notes.push(actionLabel(q.synthetic ? { ...p.action, conditional: false } : p.action, ca));
    else if (!until && condition(p.reason) && parts.length > 1) notes.push(condition(p.reason));
    if (notes.length) add(desc, 'small', notes.join(' · '));
  }
  if (freeParts.length && !areaFree(s)) add(track, 'small', t('freeCheck'), 'areaCheck');
  if (parts.some((p) => p.reference_cents != null))
    add(
      track,
      'small',
      tr(
        'La estimación por separado requiere confirmar si se puede iniciar una nueva sesión.',
        'L’estimació per separat requereix confirmar si es pot iniciar una nova sessió.',
      ),
    );
}
function highlightOnMap(button, spot) {
  button.onfocus = button.onmouseenter = () => {
    if (route) return;
    atlas.active = spot;
    atlas.paint();
  };
  button.onblur = button.onmouseleave = () => {
    if (!route && atlas.active === spot) {
      atlas.active = null;
      atlas.paint();
    }
  };
}
function renderList() {
  const box = el('rows');
  if (!route) atlas.active = null;
  box.replaceChildren();
  const matches = atlas.results.filter((s) => matchesFilter(s, timingMode));
  const balance = el('sort').value === 'balance';
  const price = el('sort').value !== 'near';
  matches.sort(
    (a, b) =>
      group(a, price) - group(b, price) ||
      (price && group(a, price) === pricedGroup ? (balance ? balanced : cheap)(a, b) : 0) ||
      a.distance - b.distance ||
      a.id.localeCompare(b.id),
  );
  const usable = matches.filter((s) => !excluded(s.quote));
  el('count').textContent =
    usable.length +
    ' ' +
    (usable.length === 1 ? tr('opción', 'opció') : t('results').toLowerCase());
  const priced = usable.filter(hasTotal);
  const free = usable.filter(areaFree);
  const scope = el('scope');
  scope.textContent = t(
    atlas.filter === 'L'
      ? 'lotsNote'
      : timingMode === 'free' || free.length
        ? 'freeScope'
        : 'scope',
  );
  if (priced.some((s) => s.zone !== 'P' && s.quote.cost_state !== 'simulation'))
    add(scope, 'span', t('streetWarning'), 'rateNote');
  if (priced.some((s) => s.quote.cost_state === 'simulation'))
    add(scope, 'span', t('fiction'), 'streetWarning');
  if (timingMode === 'free' || free.length) add(scope, 'span', t('freeSign'), 'streetWarning');
  else if (timingMode === 'outside') add(scope, 'span', t('noAssumption'), 'streetWarning');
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
  const retained = atlas.byId.get(selected);
  if (retained && !matches.some((s) => s.id === selected))
    btn(
      box,
      tr('Selección anterior', 'Selecció anterior') + ' · ' + retained.name,
      () => detail(retained),
      'plain retained',
      'pin',
    );
  recommendations(box, usable, balance);
  if (
    !usable.length ||
    (!priced.length &&
      !free.length &&
      timingMode !== 'outside' &&
      !usable.some((s) => s.quote?.budget))
  )
    fallback(box, usable);
  const city = usable.find((s) => s.quote?.budget?.kind === 'city');

  const selectedIndex = usable.findIndex((s) => s.id === selected);
  const shown = usable.slice(0, Math.max(display, selectedIndex + 1));
  const discarded = matches.slice(usable.length);
  function card(parent, s) {
    const q = s.quote;
    const until = areaFree(s) && q.area_free_until;
    const cost = q?.budget?.kind === 'city' ? null : parkingLabel(s, ca);
    const b = btn(parent, '', () => detail(s), 'result');
    b.dataset.id = s.id;
    b.setAttribute('aria-current', String(s.id === selected));
    const desc = add(b, 'div');
    add(desc, 'strong', s.name);
    if (q?.rate_check || !hasTotal(s) || q.cents <= 0) stateTag(desc, s);
    const info = add(desc, 'small');
    add(info, 'span', t(s.zone), 'ink ' + s.zone);
    const lines = [];
    if (s.zone === 'P') {
      if (s.rotation) lines.push(t('rotation'));
      const access =
        q?.entry && q.exit
          ? tr('En horario según ficha', 'En horari segons fitxa')
          : q && garageAccess(q);
      if (access) lines.push(access);
    } else if (until) lines.push(openingDay(until));
    else if (q?.state) lines.push(t(q.state));
    if (lines.length) info.append(' · ' + lines.join(' · '));
    let reason = q ? priceLabel(s) : '…';
    if (q?.cents != null && s.zone !== 'P')
      reason = t(q.use === 'compatible_known_rules' ? 'compatible_known_rules' : 'verifySign');
    if (
      until ||
      (cost &&
        !q.review &&
        ['noRate', 'unassignedRate', 'publishedHour', 'perMinute'].includes(q.reason))
    )
      reason = '';
    if (q?.needs_loading) reason = condition(q.condition) || t('noDUM');
    if (q?.first_action && q.first_action.kind !== 'check' && !excluded(q))
      reason = localClock(q.first_action.at, stay().start) + ' · ' + firstActionLabel(s);
    else if (q?.timing?.first) reason += ' · ' + changeText(q.timing.first);
    if (q?.alerts) reason = t('reported');
    if (q?.area_check) reason = areaCheck(q);
    if (q?.rate_check)
      reason = t(
        { sign: 'report_sign', fiscal: 'taxReview', inventory: 'inventoryReview' }[q.rate_check],
      );
    if (s.work) reason = t('work') + ' · ' + reason;
    if (q?.review) reason += ' · ' + t('dispute');
    if ((s.conflict || q?.state === 'conflict') && q?.reason !== 'dispute')
      reason = t('dispute') + ' · ' + reason;
    if (reason)
      add(
        desc,
        'small',
        reason,
        'preview' +
          (s.conflict || s.work || q?.alerts || q?.rate_check || excluded(q) ? ' difference' : ''),
      );
    const metrics = add(b, 'span', '', 'metrics');
    if (cost) {
      add(metrics, 'strong', cost.amount, cost.kind === 'total' ? '' : 'budgetLabel');
      add(metrics, 'small', cost.caption, 'costCaption');
    } else if (until || hasTotal(s))
      add(metrics, 'strong', until ? 'AREA 0 €' : total(s), until ? 'areaRate' : '');
    const walk = s.walk != null && s.walk > 0;
    const distanceLabel = add(
      metrics,
      'small',
      distance(s.distance) + (walk ? ' · ' + walkText(s) : ''),
      'walkTime',
    );
    if (walk) distanceLabel.title = t('walkEstimate');
    highlightOnMap(b, s);
  }
  let showCity = !!city;
  for (const s of shown) {
    const current = group(s, price);
    if (previous !== current) {
      if (showCity && atlas.filter === 'P' && (!price || current === unknownGroup)) {
        budgetBlock(box, city, true);
        showCity = false;
      }
      section = add(box, 'section');
      if (price && timingMode !== 'free') {
        let heading = t('unconfirmed');
        if (current === estimateGroup)
          heading = tr('Estimaciones de parking', 'Estimacions de pàrquing');
        if (current === pricedGroup)
          heading =
            t(free.length && !priced.length ? 'areaFree' : 'priceGroup') +
            ' · ' +
            (priced.length + free.length);
        add(section, 'h3', heading, 'groupTitle');
      }
      previous = current;
    }
    card(section, s);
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
  if (showCity) budgetBlock(box, city, true);
  if (discarded.length) {
    const d = fold(box, t('excluded') + ' · ' + discarded.length);
    d.className = 'excluded';
    d.ontoggle = () => {
      if (d.open && d.children.length === 1) discarded.forEach((s) => card(d, s));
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
  if (atlas.active) delete atlas.active.quote;
  if (!params.start || params.start >= params.end) {
    box.removeAttribute('aria-busy');
    box.inert = false;
    box.replaceChildren();
    add(box, 'p', t('duration'), 'empty');
    el('count').textContent = '—';
    return;
  }
  el('count').textContent = tr('Calculando…', 'Calculant…');
  box.setAttribute('aria-busy', 'true');
  box.inert = true;
  try {
    const data = {};
    // Let rapid key presses coalesce before starting the next batch.
    await new Promise((resolve) => setTimeout(resolve, 55));
    if (seq !== previewId) return;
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
    add(box, 'p', problem(e), 'empty');
    btn(
      box,
      t(e.message === 'stale' ? 'reload' : 'retry'),
      e.message === 'stale' ? () => location.reload() : refresh,
      'plain',
    );
  } finally {
    if (seq === previewId) {
      box.inert = false;
      box.removeAttribute('aria-busy');
    }
  }
}
el('sort').onchange = () => {
  el('results').scrollTop = 0;
  if (atlas && !el('rows').hasAttribute('aria-busy')) renderList();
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
const filterDialog = el('filters');
el('openFilters').onclick = () => filterDialog.showModal();
el('closeFilters').onclick = el('showResults').onclick = () => filterDialog.close();
el('clearFilters').onclick = el('resetFilters').onclick = () => {
  el('radius').value = '500';
  filter('all');
  if (atlas) selectZone('all');
};
function selectZone(key) {
  if (route) {
    view('');
    atlas.focus(atlas.dest);
  }
  selected = null;
  atlas.filter = key;
  if (
    key === 'L' ||
    (key === 'P' && timingMode === 'outside') ||
    (timingMode === 'free' && !['all', 'street', 'AZL', 'VM'].includes(key))
  )
    filter('all');
  refresh();
}
function updateFilters() {
  const free = timingMode === 'free';
  const zone = atlas.filter;
  for (const b of document.querySelectorAll('[data-zone]')) {
    const key = b.dataset.zone;
    const quick = b.parentNode.id === 'categories';
    if (quick && key === 'all') b.textContent = free ? tr('Ambas', 'Ambdues') : t('all');
    b.hidden = quick && (free ? ['P', 'street'].includes(key) : ['AZL', 'VM'].includes(key));
    b.setAttribute('aria-pressed', String(key === zone));
  }
  el('quickFree').setAttribute('aria-pressed', String(free));
  el('quickFree').title = free
    ? tr('Quitar filtro de gratuidad', 'Treu el filtre de gratuïtat')
    : t('areaFree');
  const active = [];
  if (zone !== 'all') active.push(t(zone));
  if (timingMode !== 'all')
    active.push(el('timingFilter').querySelector('[data-mode="' + timingMode + '"]').textContent);
  const radius = el('radius');
  if (radius.value !== '500') active.push(radius.selectedOptions[0].textContent);
  const clear = el('clearFilters');
  clear.hidden = !active.length;
  clear.classList.toggle(
    'quickOnly',
    radius.value === '500' &&
      (free
        ? ['all', 'VM', 'AZL'].includes(zone)
        : timingMode === 'all' && ['P', 'street'].includes(zone)),
  );
  clear.replaceChildren(active.join(' · '), icon('x'));
  clear.title = t('clearFilters');
  clear.setAttribute('aria-label', t('clearFilters') + ' · ' + active.join(' · '));
}
function areaFilter() {
  const zones = el('categories'),
    all = el('zoneOptions');
  el('openFilters').disabled = false;
  zones.replaceChildren();
  all.replaceChildren();
  const keys = ['all', 'P', 'street', 'AZL', 'VM'];
  for (const key of keys) {
    const b = btn(
      zones,
      t(key),
      () => {
        if (key === 'all' && timingMode !== 'free') filter('all');
        selectZone(key);
      },
      key,
    );
    b.dataset.zone = key;
  }
  const quick = btn(
    zones,
    t('areaFree'),
    () => {
      const mode = timingMode === 'free' ? 'all' : 'free';
      el('timingFilter')
        .querySelector('[data-mode="' + mode + '"]')
        .click();
    },
    'quickFree',
  );
  quick.id = 'quickFree';
  if (atlas.data.lots?.length) keys.push('L');
  keys.push('DUM', 'VR', 'BUS');
  for (const key of keys) {
    const b = btn(all, t(key), () => selectZone(key), key);
    b.dataset.zone = key;
    if (key === 'L') b.title = t('lotsNote');
  }
  updateFilters();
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
    if (parked) await recheckSession();
    el('plus').onclick = () => atlas.zoom(1.45);
    el('minus').onclick = () => atlas.zoom(1 / 1.45);
    el('target').onclick = () => atlas.focus(atlas.dest);
    el('searchHere').onclick = () => go({ point: atlas.center, name: t('point') }, true);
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
      if (document.activeElement === el('query')) showChoices();
    } else go(start);
    if (previousRoute === 'session' || (incoming.get('sesion') === '1' && parked)) session();
    else if (previousRoute === 'simulate') simulation();
    else if (!dirty && id && id === start.id) detail(start);
    else if (!dirty && id) tell(t('out_of_coverage'));
    tick();
  } catch (e) {
    el('loading').textContent = problem(e);
    btn(el('loading'), t('retry'), () => location.reload());
  }
}
async function restore() {
  if (!document.hidden && atlas) {
    try {
      const coverage = await api('coverage');
      if (
        coverage.version !== atlas.data.version ||
        coverage.parking_version !== atlas.data.parking_version
      ) {
        invalidate('stale');
        return;
      }
      const changed = JSON.stringify(atlas.paused) !== JSON.stringify(coverage.paused);
      atlas.paused = coverage.paused;
      if (parked) await recheckSession();
      if (changed && !route) refresh();
      else if (!route) preview();
      if (route === 'detail' && atlas.active) detail(atlas.active);
      if (changed && route === 'session') session();
    } catch (e) {
      invalidate(navigator.onLine ? 'error' : 'offline');
    }
    tick();
  }
}
function invalidate(message) {
  ++request;
  ++previewId;
  ++recheckId;
  if (parked?.params && parked.end > Date.now()) updateRecord(parked, null, parked.params);
  if (atlas) {
    atlas.results = [];
    atlas.visibleResults = [];
    atlas.active = null;
    atlas.matching = new Set();
    atlas.paint();
    const box = el('rows');
    box.removeAttribute('aria-busy');
    box.inert = false;
    box.replaceChildren();
    el('count').textContent = '—';
    add(box, 'p', t(message), 'empty');
    btn(box, t('reload'), () => location.reload(), 'plain');
    if (route === 'detail') view('');
    if (route === 'session') session();
  }
  tell(t(message), 0);
}
document.addEventListener('visibilitychange', restore);
window.addEventListener('offline', () => invalidate('offline'));
window.addEventListener('online', () => {
  if (!atlas) return location.reload();
  el('toast').hidden = true;
  atlas.candidates(Number(el('radius').value));
  restore();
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
function budgetBlock(box, spot, compact = false) {
  const q = spot.quote;
  const b = q.budget;
  const sources = atlas.data.budget_sources;
  const cost = parkingLabel(spot, ca, sources.city.reference);
  if (!cost) return;
  const city = b.kind === 'city';
  const ceiling = b.kind === 'ceiling';
  const card = city ? add(box, 'div', '', 'budget city') : box;
  const period = q.minutes + ' min';
  const context = city
    ? tr(
        'Referencia general de Barcelona. Cada parking puede cobrar más o menos.',
        'Referència general de Barcelona. Cada pàrquing pot cobrar més o menys.',
      )
    : ceiling
      ? tr(
          'Confirma en la entrada si se aplica el máximo publicado con IVA.',
          'Confirma a l’entrada si s’aplica el màxim publicat amb IVA.',
        )
      : tr(
          'La ficha recoge un precio por minuto. Falta confirmar el vehículo, la modalidad y la vigencia.',
          'La fitxa recull un preu per minut. Cal confirmar el vehicle, la modalitat i la vigència.',
        );
  if (city && !compact) {
    add(card, 'small', cost.caption);
    add(card, 'strong', cost.amount + ' · ' + period);
  }
  if (!compact) add(card, 'p', context);
  const d = fold(
    card,
    compact
      ? cost.caption + ' · ' + period + ' · ' + cost.amount + ' aprox.'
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
  const spot = { ...s, quote: q };
  const cost = q.budget && parkingLabel(spot, ca, atlas.data.budget_sources.city.reference);
  const individual = cost && cost.kind !== 'city';
  const quoteBox = individual ? add(box, 'div', '', 'budget ' + cost.kind) : box;
  const header = add(quoteBox, 'div', '', 'quote');
  const left = add(header, 'span');
  if (areaFree(spot)) {
    add(left, 'strong', freeText(q.area_free_until), 'areaFree');
    add(left, 'small', t('areaFee') + ' · ' + openingDay(q.area_free_until), 'horizon');
  } else {
    if (!hasTotal(spot)) header.classList.add('pendingQuote');
    if (q.budget) {
      if (individual) {
        add(left, 'strong', cost.amount);
        add(left, 'small', cost.caption, 'costCaption');
      }
      add(
        left,
        individual ? 'small' : 'strong',
        tr('Tarifa por confirmar', 'Tarifa per confirmar'),
      );
    } else {
      add(left, 'strong', total(spot));
      add(left, 'small', priceLabel(spot));
    }
  }
  const right = add(header, 'span');
  add(right, 'strong', q.minutes + ' min');
  add(
    right,
    'small',
    distance(s.distance ?? Math.hypot(s.point[0] - atlas.dest[0], s.point[1] - atlas.dest[1])) +
      ' · ' +
      t('straight'),
  );
  if (individual) budgetBlock(quoteBox, spot);
  decisionBlock(box, s, q, stay());
  if (q.cents == null) {
    if (cost?.kind === 'city') budgetBlock(box, spot);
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
  if (!q.park && q.hour_cents == null) return;
  if (!q.park && q.cost_state !== 'simulation') add(box, 'p', t('streetWarning'), 'hint rateNote');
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
    add(d, 'p', q.minutes + ' min × ' + rate + ' ÷ 60 → ' + total(spot));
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
    add(d, 'small', tr('Normativa revisada el ', 'Normativa revisada el ') + date(q.observed));
    if (q.area_checked)
      add(
        d,
        'small',
        tr('Contraste de AREA y festivos del ', 'Contrast de l’AREA i festius del ') +
          date(q.area_checked),
      );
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
  parkControl(box, () => park(s, null, q));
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
  if (p.owner || p.hours)
    facts(box, [
      ...(p.owner ? [[t('owner'), t(p.owner)]] : []),
      ...(p.hours ? [[t('parkingHours'), p.hours]] : []),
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
function editStay(session = null) {
  ++editRequest;
  editingSession = session;
  const params = session?.params || stay();
  el('editArrival').value = params.start;
  el('editDeparture').value = params.end;
  el('badTime').textContent = '';
  el('changeTime').showModal();
}
el('dismiss').onclick = () => el('changeTime').close();
el('changeForm').oninput = () => {
  ++editRequest;
  el('badTime').textContent = '';
};
el('changeForm').onsubmit = async (e) => {
  e.preventDefault();
  const start = el('editArrival').value,
    end = el('editDeparture').value,
    record = editingSession,
    current = record ? atlas.byId.get(record.id) : atlas.active,
    value = { ...(record?.params || profile), start, end },
    seq = ++editRequest;
  try {
    const quote = (await api('option', batch(current.id, value)))[current.id];
    if (seq !== editRequest || !el('changeTime').open) return;
    if (!quote || (record && (record !== parked || quote.version !== record.version)))
      throw Error('stale');
    if (record) {
      if (Date.parse(quote.end) <= Date.now()) {
        el('badTime').textContent = t('ended');
        return;
      }
      if (!updateRecord(record, quote, value)) {
        el('badTime').textContent = t('storage');
        return;
      }
      if (selected === record.id && JSON.stringify(record.params) === JSON.stringify(stay()))
        setDates(start, end);
      el('changeTime').close();
      session();
      return;
    }
    el('changeTime').close();
    setDates(start, end);
    detail(current);
  } catch (e) {
    if (seq === editRequest) el('badTime').textContent = problem(e);
  }
};

function alternatives(box, s, q, params, seq, walking) {
  const panel = add(box, 'div', '', 'scenarios');
  const feedback = add(panel, 'div', '', 'scenarioAnswer');
  feedback.setAttribute('role', 'status');
  let attempt = 0;
  function show(option, quote) {
    feedback.replaceChildren();
    const spot = { ...s, quote };
    const first = quote.timing?.parts?.[0];
    const whole = areaFree(spot);
    const cost = quote.budget && parkingLabel(spot, ca, atlas.data.budget_sources.city.reference);
    const message = whole
      ? t('areaFree')
      : hasTotal(spot)
        ? total(spot)
        : cost?.amount || priceLabel(spot);
    add(feedback, 'strong', interval(option.start, option.end) + ' · ' + message);
    if (cost)
      add(
        feedback,
        'small',
        cost.caption + tr(' · Tarifa por confirmar', ' · Tarifa per confirmar'),
        'costCaption',
      );
    const until = whole
      ? quote.area_free_until
      : quote.timing?.state === 'mixed' && areaFreePart(spot, first) && first.area_free_until;
    if (until)
      add(feedback, 'small', freeText(until) + ' · AREA · ' + openingDay(until), 'areaPrefix');
    const notes = [quote.minutes === q.minutes ? t('sameDuration') : quote.minutes + ' min'];
    if (walking != null) notes.push(walkText({ walk: walking }));
    // Do not subtract prices for different durations or for different evidence.
    const delta = q.minutes === quote.minutes && difference({ ...s, quote: q }, spot);
    if (delta > 0) notes.push(priceDifference({ ...s, quote: q }, spot) + euro(delta));
    add(feedback, 'small', notes.join(' · '));
    if (quote.first_action)
      add(
        feedback,
        'small',
        localClock(quote.first_action.at, option.start) + ' · ' + firstActionLabel(spot),
      );
    if (quote.timing?.first && quote.timing.first.at !== quote.first_action?.at)
      add(feedback, 'small', changeText(quote.timing.first));
    if (quote.use !== 'compatible_known_rules')
      add(
        feedback,
        'small',
        excluded(quote)
          ? t('discarded')
          : areaCheck(quote) || t(until ? 'freeCheck' : 'verifySign'),
      );
    btn(
      feedback,
      t('update'),
      () => {
        setDates(option.start, option.end);
        detail(s);
      },
      'plain',
    );
  }
  function scenario(label, build, cls = '') {
    const button = btn(
      panel,
      label,
      async () => {
        const index = ++attempt;
        feedback.className = 'scenarioAnswer';
        feedback.textContent = tr('Calculando…', 'Calculant…');
        button.disabled = true;
        try {
          const times = build();
          const option = { ...params, ...times };
          const quote = (await api('option', batch(s.id, option)))[s.id];
          if (seq !== request || index !== attempt) return;
          if (!quote) throw Error('stale');
          show(option, quote);
          if (cls === 'extension') feedback.classList.add('extension');
        } catch (e) {
          if (seq === request && index === attempt) feedback.textContent = problem(e);
        } finally {
          button.disabled = false;
        }
      },
      'plain ' + cls,
      'clock',
    );
    panel.insertBefore(button, feedback);
  }
  const first = q.timing?.parts?.[0];
  if (q.timing?.state === 'mixed' && areaFreePart({ ...s, quote: q }, first)) {
    const until = first.area_free_until;
    scenario(
      tr('¿Y si salgo a las ', 'I si surto a les ') + clock(until) + '? · ' + openingDay(until),
      () => ({ end: until.slice(0, 16) }),
      'leaveAtOpening',
    );
  }
  if (q.next_window && q.next_window.cents != null) {
    const { start, end } = q.next_window;
    scenario(
      t('nextWindow') + ' · ' + interval(start, end),
      () => ({ start: start.slice(0, 16), end: end.slice(0, 16) }),
      'nextWindow',
    );
  }
  scenario(t('shiftChoice'), () => adjust(params, 15, true), 'shift');
  if (q.minutes > 15) scenario(t('shortStayChoice'), () => adjust(params, -15, false), 'shorten');
  if (q.minutes <= 7 * 24 * 60 - 30)
    scenario(t('extension'), () => adjust(params, 30, false), 'extension');
}
function accessNotice(box, notice) {
  if (!notice) return;
  const note = add(box, 'div', '', 'conflictData accessNotice');
  add(note, 'strong', tr('Acceso en coche', 'Accés en cotxe'));
  add(note, 'small', ca ? notice.ca : notice.es);
  if (notice.check_at?.length) add(note, 'small', notice.check_at.map(stamp).join(' · '));
  external(note, 'ZBE · ' + tr('Consulta', 'Consulta') + ' ' + date(notice.reviewed), notice.url);
}
function lot(box, s, q) {
  const record = q.lot;
  const note = add(box, 'div', t('lotsNote'), 'warning');
  note.prepend(icon('info'));
  stateTag(box, { ...s, quote: q });
  if (q.reason === 'dispute' || s.work || s.conflict)
    add(box, 'p', s.work ? t('work') : t('dispute'), 'difference');
  if (record.near_area || record.near_reservations || record.works)
    add(
      box,
      'small',
      tr(
        'La proximidad a un tramo regulado, reserva u obra requiere comprobar la acera.',
        'La proximitat a un tram regulat, reserva o obra requereix comprovar la vorera.',
      ),
    );
  accessNotice(box, q.access_notice);
  facts(box, [
    [t('cost'), t('noTotal')],
    [t('stay'), q.minutes + ' min'],
    [t('source'), record.hours || t('unknownLimit')],
    [t('capacity'), record.capacity ?? t('unknownLimit')],
    [t('occupancy'), t('unknownOccupancy')],
    [
      t('straight'),
      distance(s.distance ?? Math.hypot(s.point[0] - atlas.dest[0], s.point[1] - atlas.dest[1])),
    ],
  ]);
  if (s.walk != null) add(box, 'small', walkText(s) + ' · ' + t('walkEstimate'));
  external(box, 'Open Data BCN · B07/' + record.id, record.url);
  add(
    box,
    'small',
    'Ajuntament de Barcelona · B:SM · CC BY 4.0 · ' +
      tr(
        'Selección y cruces espaciales de ParkAgent',
        'Selecció i encreuaments espacials de ParkAgent',
      ),
  );
  if (record.registered)
    add(
      box,
      'small',
      tr('Alta en el inventario', 'Alta a l’inventari') + ' · ' + date(record.registered),
    );
  evidenceBlock(box, q);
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
function detail(s) {
  if (!valid()) {
    back();
    config(true);
    return;
  }
  const box = view('detail', null, s.zone);
  selected = s.id;
  const seq = request;
  atlas.active = { ...s, quote: undefined };
  atlas.focus(s.point);
  add(box, 'h1', s.name);
  if (s.zone !== 'P' && s.area) add(box, 'small', s.area);
  const params = stay();
  if (choice?.name && choice.name !== s.name)
    add(box, 'small', tr('Destino', 'Destinació') + ' · ' + choice.name, 'currentDestination');
  const bar = add(box, 'div', '', 'detailControls');
  const edit = btn(bar, '', () => editStay(), 'summary detailTime', 'clock');
  edit.title = t('update');
  edit.append(interval(params.start, params.end));
  edit.setAttribute(
    'aria-label',
    t('update') + ' · ' + stamp(params.start) + ' – ' + stamp(params.end),
  );
  btn(
    bar,
    vehicleText(params),
    profileDialog,
    'summary detailVehicle',
    params.profile === 'visitor' ? 'car' : 'van',
  );
  const adjustExit = add(box, 'div', '', 'adjustExit');
  add(adjustExit, 'small', t('departure') + ' · ' + clock(params.end));
  for (const delta of [-15, -1, 1, 15]) {
    const b = btn(adjustExit, (delta > 0 ? '+' : '−') + Math.abs(delta) + ' min', () => {
      try {
        const { start, end } = adjust(params, delta, false);
        setDates(start, end);
        detail(s);
        box.querySelector('[data-delta="' + delta + '"]').focus({ preventScroll: true });
      } catch (e) {
        fail(e);
      }
    });
    b.dataset.delta = String(delta);
    b.setAttribute(
      'aria-label',
      t({ '-15': 'shorter', '-1': 'minusMinute', 1: 'plusMinute', 15: 'longer' }[delta]),
    );
  }
  const pending = add(box, 'p', t('loading'));
  const load = ['P', 'L'].includes(s.zone)
    ? api('option', batch(s.id, params)).then((quotes) => ({ q: quotes[s.id] }))
    : api('stay', { ...params, segment: s.id, version: atlas.data.version }).then((d) => ({
        q: d.plan,
        d,
      }));
  load
    .then(({ q, d }) => {
      if (seq !== request) return;
      pending.remove();
      if (!q) {
        add(box, 'p', t(atlas.paused.includes(s.area) ? 'pause' : 'out_of_coverage'), 'warning');
        return;
      }
      atlas.active.quote = q;
      atlas.paint();
      if (s.zone === 'L') {
        lot(box, s, q);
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
      timingBlock(box, atlas.active, params);
      if (!areaFree(atlas.active)) feeBlock(box, q);
      if (d) disagreements(box, d);
      accessNotice(box, q.access_notice);
      evidenceBlock(box, q, d);
      alternatives(box, s, q, params, seq, walking);
      if (!hasTotal({ quote: q })) {
        const searchFree =
          areaFree(atlas.active) || areaFreePart(atlas.active, q.timing?.parts?.[0]);
        btn(
          box,
          searchFree
            ? tr('Ver zonas gratis según horario', 'Veure zones gratis segons horari')
            : t('alt'),
          () => {
            selected = null;
            atlas.filter = 'all';
            areaFilter();
            filter(searchFree ? 'free' : 'total');
            back();
            expand(true);
          },
          'wide alternative',
          'search',
        );
      }
      if (q.synthetic) {
        parkControl(box, () => park(s, null, q));
        return;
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
      const simulated = q.cost_state === 'simulation';
      if (!simulated && (d.paused || d.status !== 'unknown' || d.review || d.alerts.length)) {
        const banner = add(box, 'div', '', 'warning');
        banner.append(icon('info'));
        add(banner, 'strong', d.paused ? t('pause') : t(d.status));
      } else if (!simulated && !areaFree(atlas.active)) {
        add(box, 'p', t('unknown') + '. ' + t('safety'), 'hint');
      }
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
      if (['DUM', 'VR', 'BUS'].includes(s.zone)) {
        let note = tr(
          'Reserva específica. Comprueba los requisitos de uso.',
          'Reserva específica. Comprova els requisits d’ús.',
        );
        if (s.zone === 'DUM')
          note =
            params.deliveryCar === 'yes' && params.loading
              ? t('loadingVehicle')
              : d.authorized && params.loading !== false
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
      const schedule = fold(box, t('source'));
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
        [t('profile'), vehicleText(profile)],
        ...(q.limit ? [[t('limit'), q.limit + ' min']] : []),
        ...(d.capacity ? [[tr('Capacidad publicada', 'Capacitat publicada'), d.capacity]] : []),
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
      parkControl(control, () => park(s, side.value, q));
    })
    .catch((e) => {
      if (seq === request) {
        if (!pending.isConnected) box.append(pending);
        pending.textContent = problem(e);
        btn(
          box,
          t(e.message === 'stale' ? 'reload' : 'retry'),
          e.message === 'stale' ? () => location.reload() : () => detail(s),
        );
      }
    });
}
el('sources').onclick = () => {
  if (!atlas) return;
  const box = view('sources', t('credits'));
  add(box, 'p', atlas.data.attribution);
  if (atlas.data.lots?.length) add(box, 'p', atlas.data.lots.length + ' · ' + t('lotsNote'));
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
function parkControl(box, onSave) {
  add(
    box,
    'small',
    tr(
      'Al guardar, la ubicación, las horas y el perfil quedan en este navegador hasta que termines la sesión.',
      'En desar, la ubicació, les hores i el perfil queden en aquest navegador fins que acabis la sessió.',
    ),
  );
  btn(box, t('identify'), onSave, 'primary wide', 'car');
}
function park(s, side, d) {
  const end = Date.parse(d.end);
  if (!Number.isFinite(end) || end <= Date.now()) {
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
    params: stay(),
    until: stay().end,
    margin: 10,
    outdated: false,
    change: nextAction(d, d.timing?.parts?.[0]?.start, Date.now()),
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
function updateRecord(record, quote, params) {
  const change = quote ? nextAction(quote, quote.timing?.parts?.[0]?.start, Date.now()) : null;
  const end = quote ? Date.parse(quote.end) : record.end;
  const next = {
    ...record,
    params,
    change,
    until: params.end,
    end,
    outdated: !quote,
    changeNotified:
      JSON.stringify(record.change) === JSON.stringify(change) && record.changeNotified,
    notified: record.end === end && record.notified,
  };
  if (JSON.stringify(record) === JSON.stringify(next)) return true;
  if (!save('parked', next)) return false;
  parked = next;
  return true;
}

let recheckId = 0;
async function recheckSession() {
  const record = parked;
  if (!atlas || !record?.params || record.end <= Date.now()) return;
  const seq = ++recheckId;
  const place = atlas.byId.get(record.id);
  let quote;
  try {
    if (
      place &&
      !atlas.paused.includes(place.area) &&
      record.version === (place.zone === 'P' ? atlas.data.parking_version : atlas.data.version)
    ) {
      quote = (await api('option', batch(record.id, record.params)))[record.id];
      if (quote?.version !== record.version) quote = null;
    }
  } catch {
    quote = null;
  }
  if (seq !== recheckId || parked !== record) return;
  if (!updateRecord(record, quote, record.params)) {
    parked.change = null;
    parked.outdated = true;
    tell(t('storage'));
  }
  if (record !== parked && route === 'session') session();
  tick();
}
function session() {
  const box = view('session', t('session'));
  if (!parked) {
    add(box, 'p', t('noSession'));
    btn(box, t('back'), back, 'primary');
    return;
  }
  const place = atlas?.byId.get(parked.id);
  const same =
    place &&
    parked.version === (place.zone === 'P' ? atlas.data.parking_version : atlas.data.version);
  add(box, 'h2', parked.name);
  facts(box, [
    ...(parked.params
      ? [
          [t('profile'), vehicleText(parked.params)],
          [t('arrival'), stamp(parked.params.start)],
        ]
      : []),
    ...(parked.side ? [[t('side'), t(parked.side)]] : []),
    [t('until'), stamp(parked.until)],
  ]);
  if (parked.outdated || !same) add(box, 'p', t('noRefresh'), 'warning');
  else if (parked.change) {
    add(
      box,
      'p',
      actionLabel(parked.change, ca) + ' · ' + stamp(wall(parked.change.at)),
      'difference savedChange',
    );
  }
  if (same && parked.params)
    btn(box, t('reminderEdit'), () => editStay(parked), 'wide editSaved', 'clock');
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
        'Importa el archivo para recibir avisos con la web cerrada. El calendario no se sincroniza. Si cambian las horas o los datos, borra los eventos antiguos y vuelve a importarlo.',
        'Importa el fitxer per rebre avisos amb el web tancat. El calendari no se sincronitza. Si canvien les hores o les dades, esborra els esdeveniments antics i torna’l a importar.',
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
  if (same) {
    if (atlas.paused.includes(place.area)) add(box, 'p', t('pause'), 'warning');
    atlas.focus(place.point);
    atlas.active = place;
    btn(
      box,
      t('view'),
      () => {
        if (parked.params) {
          const { start, end, ...savedProfile } = parked.params;
          profile = savedProfile;
          if (parked.destination)
            go({
              point: atlas.geo(...parked.destination),
              name: coordinateText(parked.destination),
              coords: parked.destination,
            });
          setDates(start, end);
        }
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
    const text =
      alert === 'change'
        ? actionLabel(parked.change, ca) + ' · ' + stamp(wall(parked.change.at))
        : t(ms > 0 ? 'alert' : 'ended');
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
setInterval(() => {
  if (navigator.onLine && !document.hidden && parked) recheckSession();
}, 60000);
if ('serviceWorker' in navigator && !document.body.hasAttribute('data-staging')) {
  if (navigator.serviceWorker.controller)
    navigator.serviceWorker.addEventListener('controllerchange', () => {
      tell(t('updated'), 0);
      btn(el('toast'), t('reload'), () => location.reload());
    });
  navigator.serviceWorker.register('/sw.js').catch(() => {});
  navigator.serviceWorker.addEventListener('message', (e) => {
    if (e.data === 'show-session') session();
  });
}
if (!publicView && /^#(BCN(%3A|:)|\d+)/i.test(location.hash))
  location.replace('/revision' + location.hash);
else boot();
