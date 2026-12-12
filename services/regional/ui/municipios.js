import { get, save, icon, translate } from '/text.js';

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
  gpsFailed = false,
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
  el('language').title = el('language').getAttribute('aria-label');
  el('back').replaceChildren(icon('back'), 'Barcelona');
  el('safetyNotice').replaceChildren(icon('info'), translate('safetyNotice', ca));
  el('title').textContent = t('Aparcar en otros municipios', 'Aparca en altres municipis');
  document.title = 'ParkAgent · ' + el('title').textContent;
  if (!el('load').hidden) loadStatus();
  el('cities').setAttribute('aria-label', t('Municipio o área', 'Municipi o àrea'));
  el('filters').setAttribute('aria-label', t('Tipo de aparcamiento', 'Tipus d’aparcament'));
  el('more').textContent = t('Mostrar más', 'Mostra’n més');
  el('reset').textContent = t('Restablecer', 'Restableix');
  el('jump').replaceChildren(icon('up'), t('Volver a buscar', 'Torna a cercar'));
  el('availableLabel').textContent = t('Con plazas libres', 'Amb places lliures');
  el('refresh').replaceChildren(
    icon('clock'),
    loading ? t('Consultando…', 'Consultant…') : t('Actualizar plazas', 'Actualitza places'),
  );
  el('refresh').disabled = loading;
  el('locate').replaceChildren(icon('locate'), coords ? t('Quitar GPS', 'Treu el GPS') : 'GPS');
  el('locate').title = coords
    ? t('Quitar GPS', 'Treu el GPS')
    : t('Cerca de mí con GPS', 'A prop meu amb GPS');
  el('locate').setAttribute('aria-label', el('locate').title);
  el('locate').setAttribute('aria-pressed', String(Boolean(coords)));
  el('geo').textContent = coords
    ? t(
        'En línea recta desde el GPS. Precisión de ±',
        'En línia recta des del GPS. Precisió de ±',
      ) +
      Math.ceil(accuracy) +
      ' m.'
    : el('locate').disabled
      ? t('Buscando tu ubicación…', 'Cercant la teva ubicació…')
      : gpsFailed
        ? t(
            'No se pudo obtener el GPS. Busca por nombre.',
            'No s’ha pogut obtenir el GPS. Cerca per nom.',
          )
        : '';
}
function setCity() {
  const vigo = city.code === 'VGO',
    girona = city.code === 'GIR';
  el('availability').hidden = !vigo;
  el('girona').hidden = !girona;
  gironaLocale();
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
      lot: t('Gratis según ficha', 'Gratis segons fitxa'),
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
        'Comprueba qué zona y horario indica la señal de tu acera.',
        'Comprova quina zona i horari indica el senyal de la teva vorera.',
      )
    : vigo
      ? t(
          'Lecturas de los últimos 6 minutos. Las plazas pueden cambiar antes de llegar. Sin datos de tarifas.',
          'Lectures dels últims 6 minuts. Les places poden canviar abans d’arribar. Sense dades de tarifes.',
        )
      : t(
          'Aparca y sigue en transporte público. Comprueba cómo validar en cada estación.',
          'Aparca i continua en transport públic. Comprova com validar a cada estació.',
        );
  if (city.conditions_url) {
    el('description').append(' ');
    link(
      el('description'),
      girona ? t('Acceso ZBE', 'Accés ZBE') : t('Condiciones de uso', 'Condicions d’ús'),
      city.conditions_url,
    );
  }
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
  showListStart();
}
// Avoid measuring the list on every keystroke. A sticky filter can be used several pages down.
let pastCount = false;
new IntersectionObserver(([entry]) => {
  pastCount = entry.boundingClientRect.top < 0;
}).observe(el('count'));
function showListStart() {
  if (pastCount && getComputedStyle(el('search')).position === 'sticky')
    el('content').scrollIntoView();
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
    p.kind === 'garage'
      ? t(
          'Ubicación aproximada. Comprueba el acceso, la señal y el precio en la entrada.',
          'Punt aproximat. Comprova l’accés, el senyal i el preu a l’entrada.',
        )
      : t(
          'Ubicación aproximada. Comprueba el acceso y la señal antes de aparcar.',
          'Punt aproximat. Comprova l’accés i el senyal abans d’aparcar.',
        ),
  );
  if (city.code === 'GIR' && p.kind === 'lot') {
    add(
      body,
      'p',
      t(
        'El inventario no publica un horario. Comprueba los usos temporales y el límite general de 72 h.',
        'L’inventari no publica cap horari. Comprova els usos temporals i el límit general de 72 h.',
      ),
    );
    link(
      body,
      t('Ordenanza de circulación · art. 15', 'Ordenança de circulació · art. 15'),
      city.traffic_url,
    );
    if (city.restricted.includes(p.id)) {
      add(
        body,
        'p',
        t(
          'La dirección indica una cesión. Falta confirmar el acceso público.',
          'L’adreça indica una cessió. Falta confirmar l’accés públic.',
        ),
      );
      return;
    }
  }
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
  let desc = labels()[p.kind];
  if (city.restricted?.includes(p.id))
    desc = t('Cesión indicada · acceso pendiente', 'Cessió indicada · accés pendent');
  if (p.kind === 'green') desc += t(' · Preferencia residentes', ' · Preferència residents');
  if (p.kind === 'garage' && city.code === 'GIR') desc += t(' · De pago', ' · De pagament');
  if (street) desc += ' · ID ' + p.id;
  if (!street && p.address && p.address !== title) desc = p.address + ' · ' + desc;
  if (city.code !== 'VGO' || !/^parking\s/i.test(title)) add(main, 'small', desc, p.kind);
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
  } else if (p.capacity) {
    const capacity = add(count, 'small', t('Capacidad ', 'Capacitat '));
    add(capacity, 'strong', p.capacity);
  } else
    add(
      count,
      'small',
      city.code === 'VGO'
        ? t('Sin lectura', 'Sense lectura')
        : t('Sin capacidad publicada', 'Sense capacitat publicada'),
    );
  summary.append(icon('next'));
  const detail = add(d, 'div', '', 'detail');
  const prepare = () => {
    if (!detail.hasChildNodes()) directions(detail, p);
  };
  summary.onclick = prepare;
  d.open = p.id === selected;
  if (d.open) prepare();
  d.ontoggle = () => {
    if (!d.isConnected) return;
    if (d.open) {
      selected = p.id;
      prepare();
    } else if (selected === p.id) selected = null;
  };
}
function render(append = false) {
  const words = clean(el('query').value).split(/\s+/).filter(Boolean);
  const vigo = city.code === 'VGO';
  const filtering = vigo && el('available').checked;
  const places = city.places.filter(
    (p) =>
      (!kind || p.kind === kind) &&
      !(kind === 'lot' && city.restricted?.includes(p.id)) &&
      (!filtering || live?.readings[p.id]?.free > 0) &&
      words.every((w) => p.searchText.includes(w)),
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
  const results = el('results');
  const focus = document.activeElement;
  const current = results.contains(focus) && focus.closest('details');
  if (!append) results.replaceChildren();
  places.slice(results.childElementCount, limit).forEach(card);
  el('reset').hidden = !words.length && !kind && !filtering;
  el('more').hidden = places.length <= limit;
  el('jump').hidden = !places.length;
  // A reading can expire while someone is navigating an expanded Vigo result.
  if (current && !append) {
    const next = Array.from(results.children).find(
      (d) => d.dataset.place === current.dataset.place,
    );
    const target = focus.href
      ? Array.from(next?.querySelectorAll('a') ?? []).find((a) => a.href === focus.href)
      : next?.querySelector('summary');
    (target || el('query')).focus();
  }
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
    gpsFailed = true;
    locale();
  };
  if (!navigator.geolocation) return problem();
  el('locate').disabled = true;
  gpsFailed = false;
  locale();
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
let generation = 0;
const clock = (date) =>
  new Intl.DateTimeFormat('sv-SE', {
    timeZone: 'Europe/Madrid',
    dateStyle: 'short',
    timeStyle: 'short',
  })
    .format(date)
    .replace(' ', 'T');
const form = el('gironaForm'),
  summary = el('gironaResult');
const departureError = () =>
  t('La salida debe ser posterior a la llegada.', 'La sortida ha de ser posterior a l’arribada.');
function gironaLocale() {
  el('gironaToggle').replaceChildren(
    icon('clock'),
    t('Consultar horarios y tasas de Girona', 'Consulta horaris i taxes de Girona'),
    icon('next'),
  );
  el('gironaScope').textContent = t(
    'Solo en la calle, para turismos de fuera de Girona con pago móvil. El mapa no asigna horarios por plaza. Comprueba la zona en la señal.',
    'Només al carrer, per a turismes de fora de Girona amb pagament mòbil. El mapa no assigna horaris per plaça. Comprova la zona al senyal.',
  );
  el('gironaArrival').textContent = t('Llegada', 'Arribada');
  el('gironaDeparture').textContent = t('Salida', 'Sortida');
  el('gironaCalc').textContent = t('Calcular', 'Calcula');
  if (el('gironaError').textContent) el('gironaError').textContent = departureError();
  else if (!form.hidden && city.code === 'GIR' && summary.hasChildNodes()) form.requestSubmit();
}
el('gironaToggle').onclick = () => {
  showListStart();
  form.hidden = !form.hidden;
  el('gironaToggle').setAttribute('aria-expanded', String(!form.hidden));
  if (form.hidden) return;
  if (!el('gironaStart').value && !el('gironaEnd').value) {
    el('gironaStart').value = clock(new Date());
    el('gironaEnd').value = clock(new Date(Date.now() + 3600000));
    form.requestSubmit();
  } else if (summary.hasChildNodes()) form.requestSubmit();
};
form.oninput = () => {
  generation++;
  summary.replaceChildren();
  el('gironaError').textContent = '';
  el('gironaEnd').removeAttribute('aria-invalid');
  el('gironaCalc').disabled = false;
};
form.onsubmit = async (e) => {
  e.preventDefault();
  const id = ++generation;
  if (el('gironaEnd').valueAsNumber <= el('gironaStart').valueAsNumber) {
    el('gironaError').textContent = departureError();
    el('gironaEnd').setAttribute('aria-invalid', 'true');
    el('gironaEnd').focus();
    return;
  }
  el('gironaCalc').disabled = true;
  summary.textContent = t('Calculando tasas…', 'Calculant taxes…');
  try {
    const params = new URLSearchParams({
      city: 'GIR',
      start: el('gironaStart').value,
      end: el('gironaEnd').value,
    });
    const result = await fetch('/api/municipios?' + params);
    if (!result.ok) throw Error();
    const q = await result.json();
    if (generation !== id) return;
    summary.replaceChildren();
    if (q.reason !== 'scenario') {
      add(
        summary,
        'p',
        q.reason === 'duration'
          ? t('Supera el límite general de 72 horas.', 'Supera el límit general de 72 hores.')
          : t('Periodo sin revisión vigente.', 'Període sense revisió vigent.'),
      );
    }
    const names = {
      blue: t('Azul general', 'Blava general'),
      blue_narcis: t('Azul · Sant Narcís', 'Blava · Sant Narcís'),
      green_guell: t('Verde · Güell-Devesa', 'Verda · Güell-Devesa'),
      green_pedreres: t('Verde · Pedreres-Vista Alegre', 'Verda · Pedreres-Vista Alegre'),
    };
    for (const [key, r] of Object.entries(q.regimes)) {
      const row = add(summary, 'article');
      add(row, 'strong', names[key]);
      const amount =
        r.fee_cents === null
          ? ''
          : new Intl.NumberFormat(ca ? 'ca-ES' : 'es-ES', {
              style: 'currency',
              currency: 'EUR',
            }).format(r.fee_cents / 100);
      add(
        row,
        'span',
        {
          outside: amount + t(' · sin tique', ' · sense tiquet'),
          ticket: amount + t(' · con tique', ' · amb tiquet'),
          limit: t('Supera 2 h reguladas', 'Supera 2 h regulades'),
          split: t('Varias franjas · total pendiente', 'Diverses franges · total pendent'),
        }[r.reason],
      );
      if (r.periods.length)
        add(
          row,
          'small',
          t('Horario regulado en tu estancia · ', 'Horari regulat en la teva estada · ') +
            r.periods
              .map(
                (p) =>
                  p.start.slice(8, 10) +
                  '/' +
                  p.start.slice(5, 7) +
                  ' ' +
                  p.start.slice(11, 16) +
                  '–' +
                  p.end.slice(11, 16),
              )
              .join(' · '),
        );
    }
    add(
      summary,
      'small',
      t(
        'Tasa para cada zona. Comprueba el permiso y el acceso. Sin plaza garantizada.',
        'Taxa per a cada zona. Comprova el permís i l’accés. Sense plaça garantida.',
      ),
    );
    const links = add(summary, 'small', q.reviewed);
    for (const [key, title] of Object.entries({
      hours: t('Horarios', 'Horaris'),
      rates: t('Tasas', 'Taxes'),
      access: t('Acceso ZBE', 'Accés ZBE'),
      dates: t('Festivos', 'Festius'),
      faq: 'FAQ',
    })) {
      links.append(' · ');
      link(links, title, q.sources[key]);
    }
  } catch {
    if (generation === id)
      summary.textContent = t(
        'No se pudo calcular. Revisa las horas locales y la conexión.',
        'No s’ha pogut calcular. Revisa les hores locals i la connexió.',
      );
  } finally {
    if (generation === id) el('gironaCalc').disabled = false;
  }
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
el('reset').onclick = () => {
  el('query').value = '';
  el('available').checked = false;
  if (kind) el('filters').firstElementChild.click();
  else reset();
  el('query').focus();
};
el('jump').onclick = () => {
  el('content').scrollIntoView();
  el('query').focus({ preventScroll: true });
};
el('more').onclick = () => {
  const start = limit;
  limit += 30;
  render(true);
  el('results').children[start]?.querySelector('summary').focus();
};
document.addEventListener('visibilitychange', expire);
window.addEventListener('pageshow', expire);
locale();
el('searchBox').prepend(icon('search'));
function loadStatus() {
  el('load').textContent = el('retry').hidden
    ? t('Cargando aparcamientos…', 'Carregant aparcaments…')
    : t('No se ha podido cargar el catálogo.', 'No s’ha pogut carregar el catàleg.');
  el('retry').textContent = translate('retry', ca);
}
async function load() {
  const retrying = !el('retry').hidden;
  el('retry').hidden = true;
  loadStatus();
  try {
    const res = await fetch('/api/municipios');
    if (!res.ok) throw Error();
    cities = (await res.json()).cities;
    city = cities.find((c) => c.code === url.searchParams.get('city')) || cities[0];
    el('cities').replaceChildren();
    for (const c of cities) {
      for (const p of c.places) p.searchText = clean([p.name, p.address, p.id].join(' '));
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
        showListStart();
      });
    }
    setCity();
    el('load').hidden = true;
    el('content').hidden = false;
    if (retrying) el('query').focus();
  } catch {
    el('retry').hidden = false;
    loadStatus();
    if (retrying) el('retry').focus();
  }
}
el('retry').onclick = load;
load();
