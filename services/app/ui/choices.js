// The municipal graph contains road axes, not a pedestrian routing network.
// Distance to the nearest point of a segment is only used for the search radius.
const gap = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const node = (p) => p.join(',');
const pace = 75; // metres / minute
export const walkingWeight = 15; // cents / minute for the optional balanced sort

function snap(edges, point) {
  let nearest;
  for (const edge of edges) {
    const { pts, from, to } = edge;
    if (point[0] < from[0] || point[0] > to[0] || point[1] < from[1] || point[1] > to[1]) continue;
    let along = 0;
    for (let i = 1; i < pts.length; i++) {
      const [x, y] = pts[i - 1],
        dx = pts[i][0] - x,
        dy = pts[i][1] - y;
      const length = Math.hypot(dx, dy);
      if (!length) continue;
      const k = Math.max(
        0,
        Math.min(1, ((point[0] - x) * dx + (point[1] - y) * dy) / (length * length)),
      );
      const offset = gap(point, [x + dx * k, y + dy * k]);
      if (offset <= 45 && (!nearest || offset < nearest.offset))
        nearest = { edge, along: along + length * k, offset };
      along += length;
    }
  }
  return nearest;
}

// Work only in a local window. Never link crossing roads by proximity.
export function walks(roads, dest, radius) {
  const edges = [],
    adj = new Map(),
    costs = new Map();
  function add(a, b, length) {
    if (!adj.has(a)) adj.set(a, []);
    adj.get(a).push([b, length]);
  }
  for (const {
    pts,
    box: [x, y, r, b],
  } of roads) {
    if (
      x > dest[0] + radius + 400 ||
      y > dest[1] + radius + 400 ||
      r < dest[0] - radius - 400 ||
      b < dest[1] - radius - 400
    )
      continue;
    const a = node(pts[0]),
      z = node(pts.at(-1));
    let length = 0;
    for (let i = 1; i < pts.length; i++) length += gap(pts[i - 1], pts[i]);
    if (!length || a === z) continue;
    edges.push({ a, z, length, pts, from: [x - 45, y - 45], to: [r + 45, b + 45] });
    add(a, z, length);
    add(z, a, length);
  }
  const start = snap(edges, dest);
  if (!start) return () => null;
  const queue = [];
  function visit(key, value) {
    if (value >= (costs.get(key) ?? Infinity)) return;
    costs.set(key, value);
    queue.push(key);
  }
  visit(start.edge.a, start.along + start.offset);
  visit(start.edge.z, start.edge.length - start.along + start.offset);
  for (let i = 0; i < queue.length; i++) {
    const key = queue[i];
    for (const [next, length] of adj.get(key)) visit(next, costs.get(key) + length);
  }
  return (point) => {
    if (gap(point, dest) < 1) return 0;
    const target = snap(edges, point);
    if (!target) return null;
    const { edge, along, offset } = target;
    const distance =
      offset +
      Math.min(
        (costs.get(edge.a) ?? Infinity) + along,
        (costs.get(edge.z) ?? Infinity) + edge.length - along,
        edge === start.edge ? Math.abs(along - start.along) + start.offset : Infinity,
      );
    return Number.isFinite(distance) ? Math.ceil(distance / pace) : null;
  };
}

export const excluded = (q) =>
  q?.group === 'excluded' || ['prohibited', 'out_of_coverage'].includes(q?.use);

export const hasTotal = ({ quote: q }) =>
  !excluded(q) &&
  !q?.budget &&
  Number.isSafeInteger(q?.cents) &&
  q.cents >= 0 &&
  !['unknown', 'partial'].includes(q.cost_state);

// A zero on its own describes cost. Eligibility covers the entire request, not
// just the first time slot. Older replies never qualify for the strict filter.
export function freeStay(s) {
  const q = s.quote;
  return (
    hasTotal(s) &&
    q.cents === 0 &&
    q.free_verified === true &&
    q.use === 'compatible_known_rules' &&
    ['verified', 'simulation'].includes(q.cost_state) &&
    !q.first_action &&
    !q.review &&
    !q.alerts?.length &&
    !s.work &&
    !s.conflict &&
    q.state !== 'conflict'
  );
}

export function decision(s) {
  const q = s.quote;
  if (excluded(q)) return 'discarded';
  if (freeStay(s)) return 'freeStay';
  if (hasTotal(s) && q.cents > 0) return 'paid';
  if (q?.use === 'conditional') return 'conditioned';
  if (q?.timing?.free_hint) return 'possibleFree';
  return 'noData';
}

// Ordinary estimates can be compared on the same basis. Never present an
// unresolved zero, a budget or a disputed record as the winning alternative.
export function comparable(s) {
  const q = s.quote;
  return (
    hasTotal(s) &&
    (q.cents === 0
      ? freeStay(s)
      : !s.conflict && !s.work && !q.review && !q.alerts?.length && q.state !== 'conflict')
  );
}

export function difference(a, b) {
  if (!comparable(a) || !comparable(b)) return null;
  if (
    [a, b].some(
      (s) =>
        s.quote.use === 'unknown' ||
        (s.quote.use === 'conditional' && s.quote.condition !== 'ticket'),
    )
  )
    return null;
  if (a.quote.cost_state !== b.quote.cost_state || a.quote.source !== b.quote.source) return null;
  return a.quote.cents - b.quote.cents;
}

export const score = (s) =>
  hasTotal(s) && s.walk != null ? s.quote.cents + walkingWeight * s.walk : Infinity;
const near = (a, b) => a.distance - b.distance || a.id.localeCompare(b.id);
const cheap = (a, b) => a.quote.cents - b.quote.cents || near(a, b);
export const balanced = (a, b) => score(a) - score(b) || cheap(a, b);

export function picks(options) {
  const priced = options.filter(comparable);
  const closest = [...priced].sort(near)[0];
  const cheapest = [...priced].sort(cheap)[0];
  const best = [...priced].filter((s) => s.walk != null).sort(balanced)[0];
  const garage = options.find(
    (s) =>
      s.zone === 'P' &&
      s.rotation &&
      s.quote &&
      !excluded(s.quote) &&
      ((hasTotal(s) && (s.quote.cents > 0 || freeStay(s))) ||
        ['record', 'ceiling'].includes(s.quote.budget?.kind)),
  );
  return { closest, cheapest, best, garage };
}

export function matchesFilter(s, mode) {
  if (mode === 'all') return true;
  if (!s.quote || excluded(s.quote)) return false;
  if (mode === 'total') return hasTotal(s);
  if (mode === 'verified') return freeStay(s);
  if (mode === 'outside') return s.quote.timing?.state === 'outside';
  if (mode === 'free') return !!s.quote.timing?.free_hint;
  return false;
}

export function nextRadius(radius) {
  return [150, 300, 500, 1000].find((v) => v > radius);
}
