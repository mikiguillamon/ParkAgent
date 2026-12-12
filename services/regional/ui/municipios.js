import { get, save, icon } from '/text.js';

const el = (id) => document.getElementById(id);
const url = new URL(location.href);
let ca = (url.searchParams.get('lang') ?? get('lang')) === 'ca';
const t = (es, cat) => (ca ? cat : es);
let cities,
  city,
  kind = '',
  limit = 30,
  coords,
  accuracy,
  live,
  timer,
  loading = false;
let selected;
const clean = (s) =>
  s
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
const byName = (a, b) => a.name.localeCompare(b.name, ca ? 'ca' : 'es');
const when = (iso, time = false) =>
  new Date(iso).toLocaleString(ca ? 'ca-ES' : 'es-ES', {
    timeZone: 'Europe/Madrid',
    ...(time ? { timeStyle: 'medium' } : { dateStyle: 'medium' }),
  });
const labels = () => ({
  lot: t('Gratuita según ficha', 'Gratuïta segons fitxa'),
  garage: t('Parking', 'Pàrquing'),
  blue: t('Zona azul', 'Zona blava'),
  green: t('Zona verde', 'Zona verda'),
  pr: t('Intercambio', 'Intercanvi'),
});
function add(parent, tag, text = '', cls = '') {
  const node = document.createElement(tag);
  node.className = cls;
  node.textContent = text;
  parent.append(node);
  return node;
}
function link(box, name, href) {
  const a = add(box, 'a', name);
  a.href = href;
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
}
function toggle(box, label, active, onClick) {
  const btn = add(box, 'button', label);
  btn.setAttribute('aria-pressed', String(active));
  btn.onclick = () => {
    for (const other of box.children) other.setAttribute('aria-pressed', String(other === btn));
    onClick();
  };
}
function locale() {
  const lang = ca ? 'ca' : 'es';
  document.documentElement.lang = lang;
  el('language').replaceChildren(icon('globe'), lang.toUpperCase());
  el('language').setAttribute('aria-label', ca ? 'Castellano' : 'Català');
  el('back').replaceChildren(icon('back'), 'Barcelona');
  el('title').textContent = t('Aparcar en otros municipios', 'Aparca en altres municipis');
  document.title = 'ParkAgent · ' + el('title').textContent;
  el('cities').setAttribute('aria-label', t('Municipio o área', 'Municipi o àrea'));
  el('filters').setAttribute('aria-label', t('Tipo de aparcamiento', 'Tipus d’aparcament'));
  el('more').textContent = t('Mostrar más', 'Mostra’n més');
  el('availableLabel').textContent = t('Con plazas libres', 'Amb places lliures');
  el('refresh').replaceChildren(
    icon('clock'),
    loading ? t('Consultando…', 'Consultant…') : t('Actualizar plazas', 'Actualitza places'),
  );
  el('refresh').disabled = loading;
  el('locate').replaceChildren(icon('locate'), coords ? t('Quitar GPS', 'Treu el GPS') : 'GPS');
  el('locate').setAttribute(
    'aria-label',
    coords ? t('Quitar GPS', 'Treu el GPS') : t('Cerca de mí', 'A prop meu'),
  );
  el('locate').setAttribute('aria-pressed', String(Boolean(coords)));
  el('geo').textContent = coords
    ? t(
        'En línea recta desde el GPS. Precisión de ±',
        'En línia recta des del GPS. Precisió de ±',
      ) +
      Math.ceil(accuracy) +
      ' m.'
    : '';
}
function setCity() {
  const vigo = city.code === 'VGO',
    girona = city.code === 'GIR';
  el('availability').hidden = !vigo;
  el('query').placeholder = girona
    ? t('Calle o parking', 'Carrer o pàrquing')
    : vigo
      ? t('Parking', 'Pàrquing')
      : t('Estación o línea', 'Estació o línia');
  el('query').setAttribute('aria-label', el('query').placeholder);
  el('filters').replaceChildren();
  if (girona) {
    for (const [k, label] of Object.entries({
      '': t('Todas', 'Totes'),
      lot: t('Gratuitas', 'Gratuïtes'),
      blue: t('Azul', 'Blava'),
      green: t('Verde', 'Verda'),
      garage: t('Parkings', 'Pàrquings'),
    }))
      toggle(el('filters'), label, k === kind, () => {
        kind = k;
        reset();
      });
  }
  el('description').textContent = girona
    ? t(
        'El coste indicado en la cartografía puede haber cambiado. Confirma la señal, el horario y el permiso en esa acera.',
        'El cost indicat a la cartografia pot haver canviat. Confirma el senyal, l’horari i el permís en aquella vorera.',
      )
    : vigo
      ? t(
          'Lecturas de los últimos 6 minutos. Las plazas pueden cambiar antes de llegar.',
          'Lectures dels últims 6 minuts. Les places poden canviar abans d’arribar.',
        )
      : t(
          'Aparca y sigue en transporte público. Comprueba los requisitos de validación y la tarifa de cada estación. ',
          'Aparca i continua en transport públic. Comprova els requisits de validació i la tarifa de cada estació. ',
        );
  if (city.conditions_url)
    link(el('description'), t('Condiciones de uso', 'Condicions d’ús'), city.conditions_url);
  const source = el('source');
  source.replaceChildren();
  link(source, city.source, city.url);
  if (city.code !== 'AMB') {
    source.append(' · ');
    link(source, city.license, city.license_url);
  }
  source.append(
    t(' · Adaptado, descarga del ', ' · Adaptat, descàrrega del ') + when(city.retrieved_at),
  );
  render();
}
function reset() {
  limit = 30;
  selected = null;
  render();
}
function distance([x, y]) {
  const rad = Math.PI / 180;
  const [a, b] = coords;
  return (
    12742000 *
    Math.asin(
      Math.sqrt(
        Math.sin(((y - b) * rad) / 2) ** 2 +
          Math.cos(b * rad) * Math.cos(y * rad) * Math.sin(((x - a) * rad) / 2) ** 2,
      ),
    )
  );
}
function directions(body, p) {
  const [x, y] = p.coords;
  if (city.code === 'AMB') link(body, city.license, city.license_url);
  add(body, 'small', city.code + ' · ID ' + p.id + ' · ' + y.toFixed(5) + ', ' + x.toFixed(5));
  add(
    body,
    'p',
    t(
      'Ubicación aproximada. Comprueba el acceso y la señal antes de aparcar.',
      'Punt aproximat. Comprova l’accés i el senyal abans d’aparcar.',
    ),
  );
  const links = add(body, 'div', '', 'directions');
  const to = encodeURIComponent(y + ',' + x);
  link(links, 'Waze', 'https://waze.com/ul?ll=' + to + '&navigate=yes');
  link(
    links,
    'Google Maps',
    'https://www.google.com/maps/dir/?api=1&destination=' +
      to +
      '&travelmode=driving&dir_action=navigate',
  );
  link(
    links,
    t('Mapas de Apple', 'Mapes d’Apple'),
    'https://maps.apple.com/directions?destination=' + to + '&mode=driving',
  );
}
function card(p) {
  const d = add(el('results'), 'details');
  d.name = 'places';
  d.dataset.place = p.id;
  const summary = add(d, 'summary');
  const main = add(summary, 'span');
  const street = ['blue', 'green'].includes(p.kind);
  const title = street ? p.address : city.code === 'GIR' ? p.name.replace(/^(AP|P) +/, '') : p.name;
  add(main, 'strong', title);
  if (!street && p.address && p.address !== title) add(main, 'small', p.address);
  let desc = labels()[p.kind];
  if (p.kind === 'green') desc += t(' · Preferencia residentes', ' · Preferència residents');
  if (p.kind === 'garage' && city.code === 'GIR') desc += t(' · De pago', ' · De pagament');
  if (street) desc += ' · ID ' + p.id;
  add(main, 'small', desc);
  const count = add(summary, 'span', '', 'status');
  if (coords) {
    const m = distance(p.coords);
    add(
      count,
      'b',
      m < 1000
        ? Math.round(m) + ' m'
        : (m / 1000).toLocaleString(ca ? 'ca' : 'es', { maximumFractionDigits: 1 }) + ' km',
    );
  }
  const obs = city.code === 'VGO' && live?.readings[p.id];
  if (obs) {
    add(
      count,
      'b',
      obs.free + ' / ' + obs.total + t(' libres', ' lliures'),
      obs.free ? '' : 'full',
    );
    add(count, 'small', when(obs.observed_at, true));
  } else if (p.capacity) add(count, 'small', t('Capacidad ', 'Capacitat ') + p.capacity);
  else
    add(
      count,
      'small',
      city.code === 'VGO'
        ? t('Sin lectura', 'Sense lectura')
        : t('Sin capacidad publicada', 'Sense capacitat publicada'),
    );
  summary.append(icon('next'));
  const detail = add(d, 'div', '', 'detail');
  directions(detail, p);
  d.open = p.id === selected;
  d.ontoggle = () => {
    if (!d.isConnected) return;
    if (d.open) selected = p.id;
    else if (selected === p.id) selected = null;
  };
}
function render() {
  const words = clean(el('query').value).split(/\s+/).filter(Boolean);
  const vigo = city.code === 'VGO';
  const filtering = vigo && el('available').checked;
  const places = city.places.filter(
    (p) =>
      (!kind || p.kind === kind) &&
      (!filtering || live?.readings[p.id]?.free > 0) &&
      words.every((w) => clean([p.name, p.address, p.id].join(' ')).includes(w)),
  );
  const free = (p) => live?.readings[p.id]?.free ?? -1;
  places.sort(
    (a, b) =>
      (coords ? distance(a.coords) - distance(b.coords) : vigo ? free(b) - free(a) : 0) ||
      byName(a, b),
  );
  el('count').textContent = places.length
    ? places.length +
      (places.length === 1 ? t(' resultado', ' resultat') : t(' resultados', ' resultats')) +
      (coords ? t(' por distancia', ' per distància') : '')
    : t(
        'Sin resultados. Cambia la búsqueda o el filtro.',
        'Sense resultats. Canvia la cerca o el filtre.',
      );
  el('results').replaceChildren();
  places.slice(0, limit).forEach(card);
  el('more').hidden = places.length <= limit;
  if (vigo) {
    const n = Object.keys(live?.readings ?? {}).length;
    el('available').disabled = !n && !filtering;
    el('live').textContent =
      !live || loading
        ? ''
        : live.status === 'failed'
          ? t(
              'No se pudo actualizar. Inténtalo en tres minutos.',
              'No s’ha pogut actualitzar. Torna-ho a provar en tres minuts.',
            )
          : live.status === 'busy'
            ? t(
                'Actualización en curso. Vuelve a probar en unos segundos.',
                'Actualització en curs. Torna-ho a provar en uns segons.',
              )
            : n
              ? n +
                ' / ' +
                city.places.length +
                t(' parkings con lectura reciente.', ' pàrquings amb lectura recent.')
              : t(
                  'Sin lecturas recientes. Actualiza las plazas.',
                  'Sense lectures recents. Actualitza les places.',
                );
  }
}
function expire() {
  clearTimeout(timer);
  if (!live) return;
  let next = Infinity;
  for (const [id, r] of Object.entries(live.readings)) {
    const time = r.until - Date.now();
    if (time <= 0) delete live.readings[id];
    else next = Math.min(next, time);
  }
  if (Number.isFinite(next)) timer = setTimeout(expire, next);
  if (city.code === 'VGO') render();
}
el('refresh').onclick = async () => {
  const start = Date.now();
  loading = true;
  locale();
  try {
    const response = await fetch('/api/municipios?live=vigo', { cache: 'no-store' });
    if (!response.ok) throw Error();
    live = await response.json();
    for (const r of Object.values(live.readings)) {
      // Use the server's age, counting the full round trip against the remaining interval.
      r.until = start + (Date.parse(r.expires_at) - Date.parse(live.now));
    }
  } catch {
    live = { status: 'failed', readings: {} };
  } finally {
    loading = false;
    locale();
    expire();
  }
};
el('locate').onclick = () => {
  if (coords) {
    coords = null;
    locale();
    reset();
    return;
  }
  const problem = () => {
    el('locate').disabled = false;
    el('geo').textContent = t(
      'No se pudo obtener el GPS. Busca por nombre.',
      'No s’ha pogut obtenir el GPS. Cerca per nom.',
    );
  };
  if (!navigator.geolocation) return problem();
  el('locate').disabled = true;
  navigator.geolocation.getCurrentPosition(
    ({ coords: p }) => {
      coords = [p.longitude, p.latitude];
      accuracy = p.accuracy;
      el('locate').disabled = false;
      locale();
      reset();
    },
    problem,
    { timeout: 10000, maximumAge: 0 },
  );
};
el('language').onclick = () => {
  ca = !ca;
  const lang = ca ? 'ca' : 'es';
  save('lang', lang);
  url.searchParams.set('lang', lang);
  history.replaceState(null, '', url);
  locale();
  if (city) setCity();
};
el('query').oninput = reset;
el('available').onchange = reset;
el('more').onclick = () => {
  const start = limit;
  limit += 30;
  render();
  el('results').children[start]?.querySelector('summary').focus();
};
document.addEventListener('visibilitychange', expire);
window.addEventListener('pageshow', expire);
locale();
el('searchBox').prepend(icon('search'));
async function load() {
  try {
    const res = await fetch('/api/municipios');
    if (!res.ok) throw Error();
    cities = (await res.json()).cities;
    city = cities.find((c) => c.code === url.searchParams.get('city')) || cities[0];
    for (const c of cities)
      toggle(el('cities'), c.name, city === c, () => {
        if (c === city) return;
        city = c;
        kind = '';
        limit = 30;
        selected = null;
        el('query').value = '';
        el('available').checked = false;
        url.searchParams.set('city', city.code);
        history.replaceState(null, '', url);
        setCity();
      });
    setCity();
    el('load').hidden = true;
    el('content').hidden = false;
  } catch {
    el('load').textContent = t(
      'No se ha podido cargar el catálogo. Vuelve a abrir la página.',
      'No s’ha pogut carregar el catàleg. Torna a obrir la pàgina.',
    );
  }
}
load();
