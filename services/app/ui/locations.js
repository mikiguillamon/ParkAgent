// Coordinates in ParkAgent are [longitude, latitude]. Provider strings use latitude first.
const pair = /(?:^|[^\d.+-])([+-]?\d{1,3}\.\d+)\s*[,; ]\s*([+-]?\d{1,3}\.\d+)(?![.\d])/g;
const local = ([x, y]) =>
  Number.isFinite(x) && Number.isFinite(y) && x > 2.04 && x < 2.267 && y > 41.3 && y < 41.48;
export const coordinateText = ([lon, lat]) => lat.toFixed(6) + ', ' + lon.toFixed(6);
export function within([x, y], rings) {
  let inside = false;
  for (const ring of rings) {
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [u, v] = ring[i],
        [a, b] = ring[j];
      if (v > y !== b > y && x < ((a - u) * (y - v)) / (b - v) + u) inside = !inside;
    }
  }
  return inside;
}
function decode(s) {
  try {
    return decodeURIComponent(s.replace(/\+/g, ' '));
  } catch {
    return '';
  }
}
export function destinations(input) {
  const values = new Map();
  let error = '',
    explicit = false,
    linkSeen = false;
  function point(lat, lon) {
    explicit = true;
    const coords = [Number(lon), Number(lat)];
    if (!local(coords)) {
      error = 'outsideCity';
      return;
    }
    const name = coordinateText(coords);
    values.set(name, { name, coords });
  }
  function place(text) {
    text = text?.trim();
    if (!text) return;
    const pts = [...text.matchAll(pair)];
    if (pts.length) {
      for (const [, lat, lon] of pts) point(lat, lon);
      return;
    }
    if (/^(?:place_id:|ChIJ|loc:|https?:|[-+\d.,;\s]+$)/i.test(text) && !/^\d{1,14}$/.test(text)) {
      error = 'opaque';
      return;
    }
    const name = text
      .replace(/\b08\d{3}\b.*$/i, '')
      .replace(/,?\s*(Barcelona|Spain|España|Espanya)[,\s]*$/i, '')
      .trim()
      .replace(/,$/, '');
    if (name) values.set(name, { name });
  }
  const raw = input.trim();
  if (!raw || raw.length > 4096) return { values: [], error: 'noMatch' };
  const rest = raw
    .replace(/(?:https?:\/\/|(?:waze|comgooglemaps|maps):\/\/)[^\s<>"']+/gi, (part) => {
      linkSeen = true;
      let u;
      try {
        u = new URL(part.replace(/[).]+$/, ''));
      } catch {
        error = 'opaque';
        return ' ';
      }
      const host = u.hostname,
        path = decode(u.pathname),
        p = u.searchParams;
      if (
        u.username ||
        u.password ||
        u.port ||
        !['https:', 'waze:', 'comgooglemaps:', 'maps:'].includes(u.protocol)
      ) {
        error = 'opaque';
        return ' ';
      }
      const google = /^(?:(?:www|maps)\.)?google\.(?:com|es|cat|fr|it|de|co\.uk)$/.test(host);
      const get = (...keys) => {
        for (const key of keys)
          if (p.has(key)) {
            for (const v of p.getAll(key)) place(v);
            return true;
          }
        return false;
      };
      if (host === 'maps.apple.com' || u.protocol === 'maps:') {
        if (!get('destination', 'daddr', 'coordinate', 'll', 'address', 'q')) error = 'opaque';
      } else if (
        ['waze.com', 'www.waze.com', 'ul.waze.com'].includes(host) ||
        u.protocol === 'waze:'
      ) {
        const to = p.get('to');
        if (to?.startsWith('ll.')) place(to.slice(3));
        else if (!get('ll', 'latlng', 'q')) error = 'opaque';
      } else if (google || u.protocol === 'comgooglemaps:') {
        const pins = [...path.matchAll(/!3d(-?\d+(?:\.\d+)?)!4d(-?\d+(?:\.\d+)?)/g)];
        if (!get('destination', 'daddr')) {
          if (pins.length) {
            for (const [, lat, lon] of pins) point(lat, lon);
          } else if (!get('query', 'q', 'destination_address')) {
            const route = path.match(/\/maps\/dir\/(.*)/)?.[1];
            const named = path.match(/\/maps\/(?:place|search)\/([^/]+)/)?.[1];
            if (route)
              for (const step of route.split('/').filter((s) => s && !/^(?:@|data=)/.test(s)))
                place(step);
            else if (named && !named.startsWith('@')) place(named);
            else error = 'opaque';
          }
        }
      } else error = 'opaque';
      return ' ';
    })
    .trim();
  if (!linkSeen) place(raw);
  else if (rest && !explicit && !values.size && (rest.match(pair) || /\b\d{1,4}\b/.test(rest)))
    place(rest);
  pair.lastIndex = 0;
  return { values: [...values.values()], error, linkSeen };
}
export function routes(coords, walking = false, address = '') {
  if (!local(coords)) throw new Error('outsideCity');
  const label = address ? address + ', Barcelona, España' : coordinateText(coords).replace(' ', '');
  const dest = encodeURIComponent(label);
  const mode = walking ? 'walking' : 'driving';
  return {
    ...(walking
      ? {}
      : { Waze: 'https://waze.com/ul?' + (address ? 'q=' : 'll=') + dest + '&navigate=yes' }),
    'Google Maps':
      'https://www.google.com/maps/dir/?api=1&destination=' +
      dest +
      '&travelmode=' +
      mode +
      '&dir_action=navigate',
    Apple: 'https://maps.apple.com/directions?destination=' + dest + '&mode=' + mode,
  };
}

// A duration is elapsed time, not an addition on the wall clock at a DST transition.
const formatter = new Intl.DateTimeFormat('sv-SE', {
  timeZone: 'Europe/Madrid',
  dateStyle: 'short',
  timeStyle: 'short',
});
export const wall = (at = new Date()) => formatter.format(at).replace(' ', 'T');
export function addMin(value, n) {
  const v = Date.parse(value + 'Z');
  if (!Number.isFinite(v)) return '';
  const matches = [1, 2].map((h) => v - h * 3600000).filter((at) => wall(at) === value);
  if (matches.length !== 1) return '';
  return wall(matches[0] + n * 60000);
}

// 08:00 is a convenient editable preset in Barcelona, never a legal deadline.
export function overnight(current, tonight = false, now = wall()) {
  const start = tonight
    ? now.slice(11) < '22:00'
      ? now.slice(0, 10) + 'T22:00'
      : now
    : current || now;
  const nextDate = new Date(Date.parse(start.slice(0, 10) + 'T00:00Z') + 86400000);
  return { start, end: nextDate.toISOString().slice(0, 10) + 'T08:00' };
}

export function adjust({ start, end }, delta, shift) {
  const a = shift ? addMin(start, delta) : start;
  const b = addMin(end, delta);
  if (!a || !b || !addMin(a, 0) || !addMin(b, 0)) throw new Error('dst');
  if (b <= a) throw new Error('duration');
  return { start: a, end: b };
}
