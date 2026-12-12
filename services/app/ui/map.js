import { destinations, within } from './locations.js';
import { areaFree, freeStay, hasTotal, excluded, priceBasis } from './choices.js';
import { ca, tr } from './text.js';
import { parkingLabel } from './parking-labels.js';
export const colors = {
  P: '#344986',
  L: '#465d72',
  VM: '#06805f',
  AZL: '#1672cb',
  DUM: '#ca640c',
  VR: '#7656ad',
  BUS: '#546473',
};
const clean = (s) =>
  s
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
const simplify = (s) =>
  clean(s)
    .split(' ')
    .filter(
      (w) =>
        ![
          'el',
          'del',
          'dels',
          'de',
          'la',
          'les',
          'carrer',
          'calle',
          'c',
          'l',
          'd',
          'passeig',
          'paseo',
          'pg',
          'av',
          'avinguda',
          'avenida',
          'placa',
          'plaza',
          'barcelona',
        ].includes(w),
    )
    .join(' ');
const title = (s) =>
  s
    .toLocaleLowerCase('ca')
    .replace(/(^|[\s'-])\p{L}/gu, (x) => x.toLocaleUpperCase('ca'))
    .replace(/ (De|Del|La|I|Dels|Les|El) /g, (x) => x.toLowerCase());
export function address(raw) {
  if (raw.startsWith('SIMULACIÓN · ')) return raw;
  const s = raw
    .replace(/^\d+\s*\.\s*-?\s*/, '')
    .replace(/,\s*(C|PL|AV|PG|GV|PTGE|RBLA|RDA|TRAV|PÇ|CTRA)\s*$/i, '')
    .trim();
  return title(s.replace(/\s+/g, ' '));
}
function box(points) {
  let left = Infinity,
    top = Infinity,
    right = -Infinity,
    bottom = -Infinity;
  for (const [x, y] of points) {
    left = Math.min(left, x);
    right = Math.max(right, x);
    top = Math.min(top, y);
    bottom = Math.max(bottom, y);
  }
  return [left, top, right, bottom];
}
function visible([x, y, w, h], [l, t, r, b]) {
  return x <= r && w >= l && y <= b && h >= t;
}
// Keep the place inside its label. Only a price at the destination itself
// can sit just below the pin. Omit a colliding label instead of moving it away.
export function markerPosition([x, y], half, [tx, ty], obstacles) {
  const pin = [tx - 19, ty - 46, tx + 19, ty + 2];
  const blocked = [...obstacles, pin];
  const bounds = () => [x - half - 4, y - 22, x + half + 4, y + 22];
  if (visible(pin, bounds())) {
    if (Math.abs(x - tx) >= 27) x = tx + Math.sign(x - tx) * (half + 24);
    else if (y >= ty - 3) y = ty + 25;
    else if (y <= ty - 56) y = ty - 69;
    else return null;
  }
  for (const rect of obstacles) {
    if (!visible(rect, bounds())) continue;
    // At most one small nudge past a control, within the label's height.
    const edge = y > rect[3] ? rect[3] + 23 : rect[1] - 23;
    if (Math.abs(edge - y) > 12) return null;
    y = edge;
    break;
  }
  const box = bounds();
  return blocked.some((rect) => visible(rect, box)) ? null : { x, y };
}
export function mid(line) {
  const a = line[0],
    b = line.at(-1);
  return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
}
function project([x, y], [a, b], [c, d]) {
  const u = c - a,
    v = d - b,
    k = Math.max(0, Math.min(1, ((x - a) * u + (y - b) * v) / (u * u + v * v || 1)));
  return [a + k * u, b + k * v];
}
function distance(s, p) {
  let min = Infinity;
  for (const line of s.lines) {
    for (let i = 1; i < line.length; i++) {
      const [a, b] = project(p, line[i - 1], line[i]);
      min = Math.min(min, Math.hypot(p[0] - a, p[1] - b));
    }
  }
  return min;
}
function trace(ctx, pts) {
  ctx.moveTo(...pts[0]);
  for (let i = 1; i < pts.length; i++) ctx.lineTo(...pts[i]);
}
export class Atlas {
  constructor(canvas, data, pick, move) {
    this.canvas = canvas;
    this.controls = canvas.parentElement.querySelectorAll('.float, .mapinfo');
    this.ctx = canvas.getContext('2d');
    this.data = data;
    this.pick = pick;
    this.move = move;
    this.roads = data.roads
      .map(([name, pts, major, ranges]) => ({
        name,
        pts,
        major,
        ranges,
        box: box(pts),
        key: simplify(name),
      }))
      .sort((a, b) => b.major - a.major);
    this.blocks = data.blocks.map((rings) => ({ rings, box: box(rings[0]) }));
    this.segments = [...data.segments, ...(data.lots || [])].map((s) => {
      const name = address(s.address);
      return { ...s, name, key: simplify(name), box: box(s.lines.flat()), point: mid(s.lines[0]) };
    });
    this.areas = data.areas.map((a) => ({ ...a, key: simplify(a.name), box: box(a.rings.flat()) }));
    this.parks = data.parks.map((s) => {
      const point = this.geo(...s.coords);
      return {
        ...s,
        point,
        box: box([point]),
        key: simplify(s.name),
        addressKey: simplify(s.address),
        lines: [],
      };
    });
    this.byId = new Map([...this.segments, ...this.parks].map((s) => [s.id, s]));
    this.center = this.byId.get('8999')?.point || [0, 0];
    this.dest = this.center;
    this.filter = 'all';
    this.results = [];
    this.paused = [];
    this.scale = this.defaultScale();
    this.active = null;
    this.markers = [];
    this.accuracy = 0;
    this.bind();
    this.resize = new ResizeObserver(() => {
      if (!canvas.clientWidth) return;
      if (!this.zoomed) this.scale = this.defaultScale();
      this.paint();
    });
    this.resize.observe(canvas);
  }
  defaultScale() {
    const { clientWidth, clientHeight } = this.canvas;
    return Math.max(0.28, Math.min(0.84, clientWidth / 800, clientHeight / 900));
  }
  fitRadius(radius) {
    const span = Math.min(this.canvas.clientWidth, this.canvas.clientHeight);
    if (!span) return;
    this.scale = Math.max(0.16, Math.min(this.scale, span / (radius * 2.15)));
    this.zoomed = true;
  }
  inCity(point) {
    return this.areas.some((a) => visible(a.box, [...point, ...point]) && within(point, a.rings));
  }
  geographic([x, y]) {
    return [
      x / this.data.scale[0] + this.data.origin[0],
      y / this.data.scale[1] + this.data.origin[1],
    ];
  }
  lookup(input) {
    const { values, error, linkSeen } = destinations(input);
    this.lookupError = error;
    this.ambiguous = values.length > 1;
    const hits = [];
    for (const v of values) {
      if (v.coords) {
        const point = this.geo(...v.coords);
        if (this.inCity(point)) hits.push({ ...v, point });
        else this.lookupError = 'outsideCity';
      } else {
        let found = this.textHits(v.name);
        if (!found.length) {
          const pieces = v.name
            .split(/[,·|\n]/)
            .map((x) => x.trim())
            .filter(Boolean);
          for (let i = 0; i < pieces.length; i++) {
            const item = pieces[i] + (/^\d{1,4}$/.test(pieces[i + 1]) ? ' ' + pieces[i + 1] : '');
            if (item.length >= 4 && /\d/.test(item)) found.push(...this.textHits(item));
          }
        }
        hits.push(...found);
      }
    }
    if (!hits.length && linkSeen && !this.lookupError) this.lookupError = 'opaque';
    return hits;
  }
  textHits(query) {
    const q = simplify(query),
      hits = [],
      term = query.trim();
    if (!q) return [];
    const num = q.match(/ (\d+)$/)?.[1];
    const words = num ? q.slice(0, -num.length - 1) : q;
    const exact = this.byId.get(term.toUpperCase());
    for (const a of this.areas)
      if (q.length >= 3 && a.key.includes(q))
        hits.push({ name: a.name, point: a.point, neighborhood: true, rank: q === a.key ? 0 : 4 });
    const k = q.replace(/^(parking|parquing|aparcament|aparcamiento) /, '');
    for (const s of this.parks) {
      if (s.key.includes(k) || s.addressKey === k) hits.push({ ...s, rank: s.key === k ? 0 : 3 });
    }
    if (exact) hits.unshift({ ...exact, rank: 0 });
    for (const s of this.segments) {
      if (s.zone === 'L' && this.filter !== 'L') continue;
      if (s !== exact && s.key.includes(q))
        hits.push({
          name: s.name,
          area: s.area,
          id: s.id,
          point: s.point,
          rank: s.key === q ? 1 : s.key.startsWith(q + ' ') ? 3 : 5,
        });
    }
    for (const r of this.roads) {
      if (!r.name || !r.key.includes(words)) continue;
      if (num && !r.ranges.some(([a, b]) => +num >= a && +num <= b)) continue;
      hits.push({
        name: r.name + (num ? ', ' + num : ''),
        point: mid(r.pts),
        rank: r.key === words ? 2 : 4,
      });
    }
    const seen = new Set(),
      out = [];
    for (const h of hits.sort((a, b) => a.rank - b.rank)) {
      const id = h.id || h.name;
      if (!seen.has(id)) {
        seen.add(id);
        out.push(h);
      }
      if (out.length >= 8) break;
    }
    return out;
  }
  geo(lon, lat) {
    return [
      (lon - this.data.origin[0]) * this.data.scale[0],
      (lat - this.data.origin[1]) * this.data.scale[1],
    ];
  }
  candidates(radius) {
    this.radius = radius;
    const [x, y] = this.dest,
      frame = [x - radius, y - radius, x + radius, y + radius];
    this.results = [...this.segments, ...this.parks]
      .filter((s) => this.allowed(s) && visible(s.box, frame))
      .map((s) => ({
        ...s,
        distance:
          s.zone === 'P' ? Math.hypot(s.point[0] - x, s.point[1] - y) : distance(s, this.dest),
      }))
      .filter((s) => s.distance <= radius)
      .sort((a, b) => a.distance - b.distance || Number(a.id) - Number(b.id));
    return this.results;
  }
  allowed(s) {
    if (s.zone === 'L') return this.filter === 'L' && !this.paused.includes(s.area);
    return (
      !this.paused.includes(s.area) &&
      (this.filter === 'all' ||
        (this.filter === 'street' && s.zone !== 'P') ||
        s.zone === this.filter)
    );
  }
  place(point, accuracy = 0) {
    this.dest = point;
    this.accuracy = accuracy;
    this.focus(point);
  }
  focus(point) {
    this.center = point;
    if (this.active && point === this.active.point && point !== this.dest && !this.zoomed) {
      // Allow room for the top of the destination pin in short detail maps.
      const scale = this.defaultScale();
      const mid = this.canvas.clientHeight / 2;
      const pinTop = mid + (this.dest[1] - point[1]) * scale - 48;
      if (pinTop < 0 && mid - pinTop < 2 * mid - 54) {
        this.center = [point[0], point[1] + pinTop / scale];
      }
    }
    this.paint();
    this.move(false);
  }
  zoom(factor, anchor = [this.w / 2, this.h / 2]) {
    this.zoomed = true;
    const before = this.world(...anchor);
    this.scale = Math.max(0.16, Math.min(8, this.scale * factor));
    const after = this.world(...anchor);
    this.pan(before[0] - after[0], before[1] - after[1]);
  }
  pan(dx, dy) {
    this.center = [this.center[0] + dx, this.center[1] + dy];
    this.paint();
    this.move(Math.hypot(this.center[0] - this.dest[0], this.center[1] - this.dest[1]) > 20);
  }
  world(x, y) {
    return [
      this.center[0] + (x - this.w / 2) / this.scale,
      this.center[1] + (y - this.h / 2) / this.scale,
    ];
  }
  pixel([x, y]) {
    return [
      (x - this.center[0]) * this.scale + this.w / 2,
      (y - this.center[1]) * this.scale + this.h / 2,
    ];
  }
  bind() {
    const c = this.canvas,
      points = new Map();
    let dragged = false,
      origin,
      initial = 0;
    const coords = (e) => {
      const r = c.getBoundingClientRect();
      return [e.clientX - r.left, e.clientY - r.top];
    };
    const gap = () => {
      const [a, b] = points.values();
      return Math.hypot(a[0] - b[0], a[1] - b[1]);
    };
    c.onpointerdown = (e) => {
      if (e.button !== 0) return;
      c.setPointerCapture(e.pointerId);
      origin = coords(e);
      points.set(e.pointerId, origin);
      dragged = points.size > 1;
      if (dragged) initial = gap();
    };
    c.onpointermove = (e) => {
      if (!points.has(e.pointerId)) return;
      const p = coords(e),
        old = points.get(e.pointerId);
      if (!dragged && Math.hypot(p[0] - origin[0], p[1] - origin[1]) < 4) return;
      dragged = true;
      points.set(e.pointerId, p);
      if (points.size > 1) {
        let d = gap();
        if (initial > 0) this.zoom(d / initial);
        initial = d;
        return;
      }
      this.pan((old[0] - p[0]) / this.scale, (old[1] - p[1]) / this.scale);
    };
    c.onpointercancel = (e) => points.delete(e.pointerId);
    c.onpointerup = (e) => {
      if (!points.delete(e.pointerId) || dragged) return;
      const [x, y] = coords(e),
        point = this.world(x, y);
      const mark = this.markers.find(
        (m) => Math.abs(m.x - x) <= Math.max(20, m.half + 2) && Math.abs(m.y - y) <= 21,
      );
      if (mark) {
        this.pick(mark.s, point);
        return;
      }
      let best,
        limit = 9 / this.scale;
      for (const s of this.shown) {
        const d = distance(s, point);
        if (d < limit) {
          best = s;
          limit = d;
        }
      }
      this.pick(best, point);
    };
    c.onwheel = (e) => {
      e.preventDefault();
      this.zoom(Math.exp(-Math.max(-160, Math.min(160, e.deltaY)) * 0.0025), coords(e));
    };
    c.onkeydown = (e) => {
      const arrows = {
        ArrowDown: [0, 1],
        ArrowUp: [0, -1],
        ArrowLeft: [-1, 0],
        ArrowRight: [1, 0],
      };
      if (arrows[e.key]) {
        e.preventDefault();
        this.pan(...arrows[e.key].map((x) => (80 * x) / this.scale));
      }
      if (e.key === '+' || e.key === '-') this.zoom(e.key === '+' ? 1.4 : 1 / 1.4);
      if (e.key === 'Enter') this.pick(null, this.center);
    };
  }
  paint() {
    if (this.frame) return;
    this.frame = requestAnimationFrame(() => {
      this.frame = null;
      this.render();
    });
  }
  render() {
    const c = this.canvas,
      ctx = this.ctx,
      w = (this.w = c.clientWidth),
      h = (this.h = c.clientHeight),
      k = this.scale;
    if (!w || !h) return;
    // Reserve the actual controls, including landscape zoom and "search here".
    const origin = c.getBoundingClientRect();
    const obstacles = [[12, h - 48, 113, h]];
    for (const control of this.controls) {
      const rect = control.getBoundingClientRect();
      if (!rect.width || !rect.height) continue;
      obstacles.push([
        rect.left - origin.left,
        rect.top - origin.top,
        rect.right - origin.left,
        rect.bottom - origin.top,
      ]);
    }
    const d = Math.min(devicePixelRatio, 2);
    if (c.width !== Math.round(w * d)) c.width = Math.round(w * d);
    if (c.height !== Math.round(h * d)) c.height = Math.round(h * d);
    ctx.setTransform(d, 0, 0, d, 0, 0);
    const frame = [...this.world(-65, -65), ...this.world(w + 65, h + 65)];
    ctx.fillStyle = '#f3f5ef';
    ctx.fillRect(0, 0, w, h);
    ctx.save();
    ctx.translate(w / 2, h / 2);
    ctx.scale(k, k);
    ctx.translate(-this.center[0], -this.center[1]);
    ctx.lineCap = ctx.lineJoin = 'round';
    const blocks = this.blocks.filter((b) => visible(b.box, frame));
    for (const b of blocks) {
      ctx.beginPath();
      trace(ctx, b.rings[0]);
      ctx.closePath();
      ctx.fillStyle = '#e0e6e1';
      ctx.fill();
      ctx.strokeStyle = '#d3dcd6';
      ctx.lineWidth = 0.8 / k;
      ctx.stroke();
      if (k > 0.38)
        for (const ring of b.rings.slice(1)) {
          ctx.beginPath();
          trace(ctx, ring);
          ctx.fillStyle = '#edf1eb';
          ctx.fill();
          ctx.strokeStyle = '#d9ded6';
          ctx.stroke();
        }
    }
    const roads = this.roads.filter((r) => visible(r.box, frame));
    for (const major of [0, 1]) {
      ctx.beginPath();
      for (const r of roads) if (r.major === major) trace(ctx, r.pts);
      ctx.lineWidth = major ? 25 : 14;
      ctx.strokeStyle = major ? '#fffdf4' : '#fff';
      ctx.stroke();
      if (major) {
        ctx.lineWidth = 3.3;
        ctx.strokeStyle = '#d6e5ce';
        ctx.stroke();
      }
    }
    if (this.radius) {
      ctx.save();
      ctx.beginPath();
      ctx.arc(...this.dest, this.radius, 0, Math.PI * 2);
      ctx.setLineDash([6 / k, 5 / k]);
      ctx.strokeStyle = '#13685385';
      ctx.lineWidth = 1.5 / k;
      ctx.stroke();
      ctx.restore();
    }
    if (this.accuracy) {
      ctx.beginPath();
      ctx.arc(...this.dest, this.accuracy, 0, Math.PI * 2);
      ctx.fillStyle = '#157bae1c';
      ctx.fill();
      ctx.strokeStyle = '#2472a7';
      ctx.lineWidth = 1 / k;
      ctx.stroke();
    }
    this.shown = this.segments.filter(
      (s) =>
        visible(s.box, frame) && this.allowed(s) && (!this.matching || this.matching.has(s.id)),
    );
    for (const zone of Object.keys(colors)) {
      ctx.beginPath();
      for (const s of this.shown) if (s.zone === zone) for (const line of s.lines) trace(ctx, line);
      ctx.lineWidth = k < 0.7 ? 2.4 / k : 5 / k;
      ctx.strokeStyle = '#ffffff';
      ctx.stroke();
      ctx.lineWidth = k < 0.7 ? 1.4 / k : 3.3 / k;
      ctx.strokeStyle = colors[zone];
      ctx.stroke();
    }
    if (this.active && this.active.zone !== 'P' && !this.paused.includes(this.active.area)) {
      ctx.beginPath();
      for (const line of this.active.lines) trace(ctx, line);
      for (const [size, color] of [
        [13, '#fff'],
        [10, '#123d38'],
        [5, colors[this.active.zone]],
      ]) {
        ctx.lineWidth = size / k;
        ctx.strokeStyle = color;
        ctx.stroke();
      }
    }
    ctx.restore();
    const [tx, ty] = this.pixel(this.dest);
    this.markers = [];
    const highlight = new Set(this.highlights || []);
    const laterUntil = this.laterUntil;
    function priority(s) {
      if (highlight.has(s.id)) return 0;
      // If the two recommended markers overlap, keep a nearby alternative
      // with the same later opening in view, without moving any marker.
      if (freeStay(s)) return 1;
      if (areaFree(s)) return s.quote.area_free_until === laterUntil ? 2 : 3;
      if (s.zone === 'P' && ['record', 'ceiling'].includes(s.quote?.budget?.kind)) return 3;
      if (hasTotal(s)) return 4;
      if (s.rotation) return 5;
      return 6;
    }
    // A curb already has a selectable line. Only label it for a price, a time or a selection.
    const ordered = [];
    const detailOnly = this.active && h < 300 && document.body.classList.contains('opened');
    const options = detailOnly ? [] : this.visibleResults || this.results;
    for (const s of options) {
      if (s.id === this.active?.id || !visible(s.box, frame) || excluded(s.quote)) continue;
      if (s.zone === 'P' || hasTotal(s) || areaFree(s)) ordered.push({ s, rank: priority(s) });
    }
    ordered.sort((a, b) => a.rank - b.rank || a.s.distance - b.s.distance);
    if (this.active) ordered.unshift({ s: this.active });
    for (const { s } of ordered) {
      const active = s.id === this.active?.id;
      const until = areaFree(s) ? s.quote.area_free_until : null;
      // The city interval belongs to Barcelona, never to an individual garage pin.
      const cost = s.quote?.budget?.kind === 'city' ? null : parkingLabel(s, ca);
      const featured = active || !!until || hasTotal(s);
      const half = cost ? 47 : until ? 49 : !featured ? 15 : active ? 45 : 36;
      const pos = markerPosition(this.pixel(s.point), half, [tx, ty], obstacles);
      if (!pos) continue;
      const { x, y } = pos;
      if (x < half + 4 || y < 22 || x > w - half - 4 || y > h - 22) continue;
      if (
        this.markers.some((m) => Math.abs(x - m.x) < m.half + half + 16 && Math.abs(y - m.y) < 46)
      )
        continue;
      // Don't repeat the same street fee at every corner.
      if (
        s.zone !== 'P' &&
        this.markers.some(
          (m) =>
            m.s.zone === s.zone &&
            m.until === until &&
            m.s.quote?.cents === s.quote?.cents &&
            Math.hypot(m.x - x, m.y - y) < (w < 600 ? 125 : 200),
        )
      )
        continue;
      this.markers.push({ x, y, s, half, until, cost });
      if (this.markers.length >= (w < 600 ? 4 : 8)) break;
    }
    const labels = [...obstacles, [tx - 20, ty - 45, tx + 20, ty + 5]],
      used = new Map();
    for (const r of roads) {
      if (!r.name || (!r.major && k < 0.26)) continue;
      const a = this.pixel(r.pts[0]),
        b = this.pixel(r.pts.at(-1)),
        [x, y] = this.pixel(mid(r.pts));
      if (x < 18 || x > w - 18 || y < 22 || y > h - 12) continue;
      const last = used.get(r.name);
      if (last && Math.hypot(x - last[0], y - last[1]) < 340) continue;
      const text = r.name.replace(/^Carrer /, k < 0.5 ? '' : 'C. ').replace(/^Avinguda /, 'Av. ');
      let angle = Math.atan2(b[1] - a[1], b[0] - a[0]);
      if (Math.abs(angle) > Math.PI / 2) angle += Math.PI;
      ctx.font = (r.major ? '600 13' : '500 12') + 'px system-ui';
      const length = ctx.measureText(text).width;
      if (length > Math.hypot(b[1] - a[1], b[0] - a[0]) * Math.max(1.15, 0.87 / k)) continue;
      const dx = (Math.abs(Math.cos(angle)) * length) / 2 + 6,
        dy = (Math.abs(Math.sin(angle)) * length) / 2 + 6;
      const rect = [x - dx, y - dy, x + dx, y + dy];
      if (
        labels.some((other) => visible(other, rect)) ||
        this.markers.some((m) => visible([m.x - m.half, m.y - 16, m.x + m.half, m.y + 16], rect))
      )
        continue;
      used.set(r.name, [x, y]);
      labels.push(rect);
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(angle);
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.strokeStyle = '#ffffffed';
      ctx.lineWidth = 3;
      ctx.strokeText(text, 0, 0);
      ctx.fillStyle = r.major ? '#495750' : '#626e69';
      ctx.fillText(text, 0, 0);
      ctx.restore();
    }
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    for (const { x, y, s, half, until, cost } of this.markers) {
      ctx.save();
      ctx.beginPath();
      if (until || cost) ctx.roundRect(x - half, y - 19, half * 2, 38, 10);
      else ctx.roundRect(x - half, y - 15, half * 2, 30, 8);
      ctx.shadowColor = '#17363045';
      ctx.shadowBlur = 6;
      ctx.shadowOffsetY = 3;
      // Keep street colours intact. Darken orange just on text markers.
      ctx.fillStyle =
        s.id === this.active?.id ? '#112e2b' : s.zone === 'DUM' ? '#bc5800' : colors[s.zone];
      ctx.fill();
      ctx.shadowColor = 'transparent';
      ctx.strokeStyle = 'white';
      ctx.lineWidth = 2.5;
      ctx.stroke();
      ctx.fillStyle = 'white';
      ctx.font = 'bold 13px system-ui';
      if (cost) {
        ctx.fillText('P  ' + cost.amount, x, y - 6, half * 2 - 9);
        ctx.font = '550 11px system-ui';
        ctx.fillText(cost.marker, x, y + 8, half * 2 - 9);
        ctx.restore();
        continue;
      }
      if (until) {
        ctx.fillText('Gratis · AREA', x, y - 6, half * 2 - 9);
        ctx.font = '600 11px system-ui';
        const day = until.slice(8, 10) + '/' + until.slice(5, 7);
        ctx.fillText('→ ' + day + ' · ' + until.slice(11, 16), x, y + 7, half * 2 - 9);
        ctx.restore();
        continue;
      }
      const active = s.id === this.active?.id;
      let text = 'P';
      if (excluded(s.quote)) text = tr('Descartado', 'Descartat');
      else if (freeStay(s)) text = '✓ Gratis';
      else if (hasTotal(s) && s.quote.cents === 0)
        text =
          s.quote.first_action?.kind === 'ticket' ? tr('Tique', 'Tiquet') : tr('Revisar', 'Revisa');
      else if (hasTotal(s))
        text =
          (s.zone === 'P' ? 'P ' : '') +
          (priceBasis(s) ? '' : '≈ ') +
          (s.quote.cents / 100).toFixed(2).replace('.', ',') +
          ' €';
      else if (active && s.zone === 'P' && s.quote?.entry && s.quote.exit && !s.quote.alerts)
        text = tr('En horario', 'En horari');
      else if (active)
        text = !s.quote
          ? '…'
          : s.zone === 'L'
            ? tr('Verificar', 'Verifica')
            : s.quote.first_action?.kind === 'ticket'
              ? tr('¿Tique?', 'Tiquet?')
              : s.quote.use === 'conditional'
                ? tr('Condición', 'Condició')
                : tr('Sin total', 'Sense total');
      ctx.fillText(text, x, y + 0.5, half * 2 - 9);
      ctx.restore();
    }
    if (this.entry) {
      const [x, y] = this.pixel(this.entry);
      ctx.beginPath();
      ctx.arc(x, y, 10, 0, Math.PI * 2);
      ctx.fillStyle = '#193831';
      ctx.fill();
      ctx.strokeStyle = '#fff';
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.fillStyle = '#fff';
      ctx.font = 'bold 12px system-ui';
      ctx.fillText('↘', x, y);
    }
    ctx.save();
    ctx.translate(tx, ty);
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.bezierCurveTo(-3, -6, -17, -15, -17, -27);
    ctx.arc(0, -27, 17, Math.PI, 0);
    ctx.bezierCurveTo(17, -15, 3, -6, 0, 0);
    ctx.shadowColor = '#12363055';
    ctx.shadowOffsetY = 4;
    ctx.shadowBlur = 6;
    ctx.fillStyle = '#123d38';
    ctx.fill();
    ctx.shadowColor = 'transparent';
    ctx.strokeStyle = '#fff';
    ctx.lineWidth = 2.5;
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(0, -27, 6.6, 0, Math.PI * 2);
    ctx.fillStyle = '#aceac9';
    ctx.fill();
    ctx.restore();
    const step = [10, 20, 50, 100, 200, 500].find((n) => n * k >= 49) || 500;
    ctx.fillStyle = '#36473f';
    ctx.font = '600 11px system-ui';
    ctx.lineWidth = 3;
    ctx.strokeStyle = 'white';
    ctx.strokeText(step + ' m', 22 + (step * k) / 2, h - 34);
    ctx.fillText(step + ' m', 22 + (step * k) / 2, h - 34);
    ctx.fillRect(22, h - 23, step * k, 2);
  }
}
