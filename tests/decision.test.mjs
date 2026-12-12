import test from 'node:test';
import assert from 'node:assert/strict';
import {
  decision,
  difference,
  freeStay,
  hasTotal,
  matchesFilter,
  picks,
} from '../services/app/ui/choices.js';
import { nextAction, due, calendar } from '../services/app/ui/reminders.js';
import { adjust, overnight } from '../services/app/ui/locations.js';

const zero = {
  cents: 0,
  cost_state: 'verified',
  free_verified: true,
  use: 'compatible_known_rules',
  group: 'check',
};
const candidate = (changes = {}, spot = {}) => ({
  id: 'a',
  walk: 1,
  distance: 45,
  ...spot,
  quote: { ...zero, ...changes },
});

test('Gratis toda la estancia exige prueba económica y de uso. Un tique de 0 € sigue siendo una condición', () => {
  for (const change of [{}, { cost_state: 'simulation' }]) {
    const s = candidate(change);
    assert.equal(freeStay(s), true);
    assert.equal(decision(s), 'freeStay');
    assert.equal(matchesFilter(s, 'verified'), true);
  }
  for (const s of [
    candidate({ use: 'conditional', first_action: { kind: 'ticket', conditional: true } }),
    candidate({ first_action: { kind: 'check', conditional: true } }),
    candidate({ alerts: [{ kind: 'temporary' }] }),
    candidate({ use: 'unknown' }),
    candidate({ use: 'out_of_coverage' }),
    candidate({ use: 'prohibited' }),
    candidate({ cost_state: 'unknown' }),
    candidate({ cost_state: 'ordinary' }),
    candidate({ cost_state: 'partial', known_cents: 0 }),
    candidate({ review: true }),
    candidate({ group: 'excluded' }),
    candidate({ state: 'conflict' }),
    candidate({ free_verified: false }),
    candidate({ budget: { kind: 'record', amount: 0 } }),
    candidate({ cents: null, timing: { state: 'outside', free_hint: true }, fee_cents: 0 }),
    candidate({ cents: -1 }),
    candidate({ cents: 0.1 }),
    candidate({}, { conflict: true }),
    candidate({}, { work: true }),
  ]) {
    assert.equal(matchesFilter(s, 'verified'), false);
    assert.notEqual(decision(s), 'freeStay');
    assert.equal(picks([s]).cheapest, undefined);
    assert.equal(difference(candidate({ cents: 100 }), s), null);
  }
  const ticket = candidate({ use: 'conditional', free_verified: false });
  assert.equal(decision(ticket), 'conditioned');
  assert.equal(hasTotal(ticket), true);
});

test('Se ordena el cero acreditado y se resuelven empates sin restar estimaciones heterogéneas', () => {
  const standard = candidate({ cents: 325, free_verified: false, cost_state: 'ordinary' });
  const farther = candidate({}, { id: 'c', walk: 2, distance: 56 });
  const first = candidate();
  const tie = candidate({}, { id: 'b' });
  const winners = picks([farther, tie, first, standard]);
  assert.equal(winners.cheapest, first);
  assert.equal(winners.best, first);
  assert.equal(difference(standard, first), null);
  assert.equal(difference(candidate({ cents: 250 }), first), 250);
});

test('La hora de Barcelona distingue la noche elegida, el minuto adicional y los dos cambios de hora', () => {
  const end = '2026-12-15T08:00';
  const original = { start: '2026-12-14T22:00', end };
  assert.deepEqual(overnight('', true, '2026-12-14T14:00'), original);
  assert.deepEqual(overnight('', true, '2026-12-14T23:40'), { start: '2026-12-14T23:40', end });
  assert.deepEqual(overnight('2026-12-31T12:15'), {
    start: '2026-12-31T12:15',
    end: '2027-01-01T08:00',
  });
  assert.deepEqual(adjust(original, 1, false), { ...original, end: '2026-12-15T08:01' });
  assert.deepEqual(adjust(original, 15, true), {
    start: '2026-12-14T22:15',
    end: '2026-12-15T08:15',
  });
  assert.throws(() => adjust(original, -600, false), /duration/);
  const overnightChange = { start: '2026-03-29T01:55', end: '2026-03-29T03:25' };
  assert.deepEqual(adjust(overnightChange, 15, true), {
    start: '2026-03-29T03:10',
    end: '2026-03-29T03:40',
  });
  assert.throws(
    () => adjust({ start: '2026-10-25T01:50', end: '2026-10-25T03:10' }, 15, true),
    /dst/,
  );
  assert.throws(
    () => adjust({ start: '2026-03-29T02:10', end: '2026-03-29T03:10' }, 15, true),
    /dst/,
  );
});

test('La sesión usa la primera acción futura, conserva la condición y exporta UTC sin perfil ni ubicación', () => {
  const start = '2026-12-14T19:30:00+01:00';
  const at = '2026-12-15T08:00:00+01:00';
  const now = Date.parse(start);
  const end = '2026-12-15T08:30:00+01:00';
  const q = {
    first_action: { at: start, kind: 'ticket', conditional: true },
    timing: {
      first: { at: '2026-12-14T20:00:00+01:00', kind: 'end' },
      parts: [
        { start, action: { kind: 'ticket', at: start } },
        { action: null },
        { action: { kind: 'ticket', at, conditional: true } },
        { action: { kind: 'move', at: end } },
      ],
    },
    end,
  };
  const change = nextAction(q, start, now);
  assert.deepEqual(change, { at: Date.parse(at), kind: 'ticket', conditional: true });
  assert.equal(nextAction({ ...q, end: at }, start, now), null);
  assert.equal(nextAction(q, start, Date.parse(at)), null);
  const session = {
    change,
    end: Date.parse(end),
    margin: 5,
    id: '99999',
    params: { profile: 'private' },
  };
  assert.equal(due(session, Date.parse(at) - 300001), null);
  assert.equal(due(session, Date.parse(at) - 300000), 'change');
  const es = calendar(session, now, false);
  assert.match(es, /DTSTART:20261215T070000Z/);
  assert.match(es, /DTSTART:20261215T073000Z/);
  assert.match(es, /Confirma si debes sacar tique/);
  assert.match(es, /TRIGGER:-PT5M/);
  assert.doesNotMatch(es, /private|99999|20261214T190000Z/);
  assert.match(calendar(session, now, true), /Confirma si cal treure tiquet/);
});

test('El aviso distingue el máximo orientativo del traslado y no duplica una salida a la misma hora', () => {
  const start = '2026-12-14T10:00:00+01:00';
  const at = '2026-12-14T10:30:00+01:00';
  const after = '2026-12-14T10:31:00+01:00';
  const quote = { deadline: { kind: 'check', at, conditional: true }, end: after };
  assert.deepEqual(nextAction(quote, start, 0), {
    kind: 'check',
    at: Date.parse(at),
    conditional: true,
  });
  assert.equal(nextAction({ ...quote, end: at }, start, 0), null);
});

test('La PWA retira la versión anterior sin borrar otras aplicaciones ni cachear consultas', async () => {
  const { readFile } = await import('node:fs/promises');
  const vm = await import('node:vm');
  const code = await readFile(new URL('../services/app/ui/sw.js', import.meta.url), 'utf8');
  const data = new Map([
    ['parkagent-shell-v8', ['old.js']],
    ['parkagent-shell-v9', ['old.js']],
    ['parkagent-shell-v10', ['old.js']],
    ['parkagent-shell-v11', ['old.js']],
    ['external-app', ['other.js']],
  ]);
  const events = {};
  let active;
  vm.runInNewContext(code, {
    URL,
    self: {
      location: { origin: 'https://example.invalid' },
      addEventListener: (name, fn) => {
        events[name] = fn;
      },
      skipWaiting: async () => {},
      clients: {
        claim: async () => {
          active = true;
        },
      },
    },
    fetch: async () => {
      throw Error('offline');
    },
    caches: {
      open: async (key) => ({
        addAll: async (files) => data.set(key, files),
        match: async (url) => data.get(key).find((entry) => entry === url),
      }),
      keys: async () => Array.from(data.keys()),
      delete: async (key) => data.delete(key),
    },
  });
  const result = {};
  const waitUntil = (pending) => {
    result.pending = pending;
  };
  events.install({ waitUntil });
  await result.pending;
  events.activate({ waitUntil });
  await result.pending;
  assert.equal(active, true);
  assert.equal(data.has('parkagent-shell-v8'), false);
  assert.equal(data.has('parkagent-shell-v9'), false);
  assert.equal(data.has('parkagent-shell-v10'), false);
  assert.equal(data.has('external-app'), true);
  assert.equal(data.has('parkagent-shell-v11'), false);
  const files = data.get('parkagent-shell-v12');
  assert.ok(files.includes('/parking-labels.js'));
  assert.ok(files.includes('/choices.js') && files.includes('/app.js'));
  assert.ok(files.every((url) => !url.startsWith('/api/')));
  for (const [method, path] of [
    ['GET', '/api/city'],
    ['POST', '/api/option'],
    ['GET', '/revision'],
  ]) {
    events.fetch({
      request: { method, url: 'https://example.invalid' + path },
      respondWith: () => assert.fail('Cached ' + path),
    });
  }
  events.fetch({
    request: { method: 'GET', url: 'https://example.invalid/choices.js' },
    respondWith: waitUntil,
  });
  assert.equal(await result.pending, '/choices.js');
});
