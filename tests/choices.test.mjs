import test from 'node:test';
import assert from 'node:assert/strict';
import {
  walks,
  picks,
  matchesFilter,
  score,
  nextRadius,
  areaFreePart,
  laterOpening,
  decision,
  difference,
  priceBasis,
  cheap,
} from '../services/app/ui/choices.js';
import { calendar, due } from '../services/app/ui/reminders.js';

test('La tarifa publicada de AREA permite dar el importe sin certificar el permiso', () => {
  const quote = {
    cents: 375,
    reason: 'ordinary',
    cost_state: 'ordinary',
    source: 'OF312',
    rate_basis: 'published',
    condition: 'ticket',
    use: 'conditional',
    timing: { state: 'inside' },
  };
  const spot = { quote, zone: 'VM' };
  for (const zone of ['VM', 'AZL']) {
    assert.equal(priceBasis({ quote, zone }), 'ordinary');
    assert.equal(decision({ quote, zone }), 'paid');
    assert.equal(quote.use, 'conditional');
  }
  for (const fields of [
    { source: 'synthetic' },
    { rate_basis: undefined },
    { rate_basis: 'estimate' },
    { cost_state: 'simulation' },
    { cost_state: 'partial' },
    { use: 'unknown' },
    { condition: 'resident' },
    { timing: { state: 'mixed' } },
    { state: 'conflict' },
    { review: true },
    { group: 'excluded' },
    { alerts: [{ kind: 'schedule' }] },
    { area_check: 'sign' },
    { area_check: 'inventory' },
    { rate_check: 'sign' },
    { rate_check: 'inventory' },
    { budget: { kind: 'record', amount: 375 } },
    { cents: null },
    { cents: 0 },
  ])
    assert.equal(priceBasis({ ...spot, quote: { ...quote, ...fields } }), null);
  for (const fields of [{ work: true }, { conflict: true }, { zone: 'P' }, { zone: 'L' }])
    assert.equal(priceBasis({ ...spot, ...fields }), null);
  for (const rate_check of ['sign', 'inventory']) {
    const pending = { ...spot, quote: { ...quote, cents: 100, rate_check } };
    assert.equal(difference(spot, pending), null);
    assert.equal(picks([pending, spot]).cheapest, spot);
    assert.equal([pending, spot].sort(cheap)[0], spot);
    assert.equal(score({ ...pending, walk: 1 }), Infinity);
  }
});

test('La hora publicada de un parking se distingue de una proyección por minuto', () => {
  const quote = {
    cents: 310,
    hour_cents: 310,
    minutes: 60,
    source: 'operator',
    reason: 'publishedHour',
    cost_state: 'ordinary',
  };
  const check = (fields) => priceBasis({ zone: 'P', quote: { ...quote, ...fields } });
  assert.equal(check({}), 'publishedHour');
  assert.equal(check({ reason: 'perMinute' }), null);
  assert.equal(check({ minutes: 61 }), null);
  assert.equal(check({ cents: 311 }), null);
  assert.equal(check({ review: true }), null);
});

test('Un presupuesto o un descarte nunca gana por precio ni equilibrio', () => {
  const close = { id: '1', walk: 0, distance: 0, quote: { cents: 375 } };
  const cheap = { id: '2', walk: 7, distance: 395, quote: { cents: 300 } };
  const best = { id: '3', walk: 1, distance: 43, quote: { cents: 325 } };
  const garage = {
    id: '4',
    zone: 'P',
    rotation: true,
    walk: 0,
    distance: 5,
    quote: { cents: null, budget: { kind: 'record', amount: 1 } },
  };
  const excluded = { ...cheap, quote: { cents: 0, group: 'excluded' } };
  const unknown = { ...garage, quote: { cents: null, budget: { kind: 'city' } } };
  assert.deepEqual(picks([unknown, excluded, garage, cheap, best, close]), {
    closest: close,
    cheapest: cheap,
    best,
    garage,
  });
  assert.equal(score(best), 340);
  assert.equal(best.quote.cents, 325);
  assert.equal(score({ ...cheap, walk: null }), Infinity);
  assert.equal(matchesFilter(excluded, 'total'), false);
  assert.equal(matchesFilter(garage, 'total'), false);
  assert.equal(matchesFilter({ ...cheap, quote: { cents: 0 } }, 'total'), true);
});

test('El horario y los indicios antiguos no confirman la tasa AREA', () => {
  const s = { quote: { cents: null, timing: { state: 'outside', free_hint: false } } };
  assert.equal(matchesFilter(s, 'free'), false);
  assert.equal(matchesFilter(s, 'outside'), true);
  s.quote.timing.free_hint = true;
  assert.equal(matchesFilter(s, 'free'), false);
  assert.equal(matchesFilter(s, 'total'), false);
  assert.equal(nextRadius(500), 1000);
  assert.equal(nextRadius(1000), undefined);
});

const green = {
  id: '19',
  zone: 'VM',
  distance: 0,
  walk: 0,
  quote: {
    area_free_until: '2026-12-15T08:00:00+01:00',
    timing: { state: 'outside', free_hint: true },
    use: 'unknown',
    cents: null,
    free_verified: false,
    fee_kind: 'outside',
    fee_cents: 0,
    end: '2026-12-15T08:00:00+01:00',
  },
};
const blue = {
  ...green,
  id: '7',
  zone: 'AZL',
  distance: 45,
  walk: 1,
  quote: {
    ...green.quote,
    timing: { state: 'outside', free_hint: false },
    area_free_until: '2026-12-15T09:00:00+01:00',
  },
};

test('Verde y azul son gratis según horario hasta la reapertura, con permiso por comprobar', () => {
  for (const s of [green, blue]) {
    assert.equal(matchesFilter(s, 'free'), true);
    assert.equal(matchesFilter(s, 'outside'), true);
    assert.equal(matchesFilter(s, 'verified'), false);
    assert.equal(matchesFilter(s, 'total'), false);
    assert.equal(decision(s), 'areaFree');
    assert.equal(score(s), s.walk * 15);
  }
  const paid = { id: '1', distance: 10, walk: 0, quote: { cents: 100 } };
  const verified = {
    id: '2',
    distance: 100,
    walk: 2,
    quote: { cents: 0, free_verified: true, cost_state: 'verified', use: 'compatible_known_rules' },
  };
  const unknown = { ...green, quote: { cents: null } };
  assert.deepEqual([unknown, paid, blue, green, verified].sort(cheap), [
    verified,
    green,
    blue,
    paid,
    unknown,
  ]);
  assert.equal(picks([paid, blue]).cheapest, blue);
  assert.equal(picks([paid, blue]).best, blue);
  assert.equal(picks([paid, blue]).closest, paid);
  assert.equal(difference(paid, blue), null);
  assert.equal(green.quote.cents, null);
});

test('Un minuto más, una excepción o una tasa de otro uso excluyen el filtro gratis', () => {
  const part = { ...green.quote, state: 'outside', reason: 'outside' };
  const mixed = {
    ...green,
    quote: {
      ...green.quote,
      area_free_until: null,
      timing: { state: 'mixed', parts: [part, { state: 'inside', reason: 'ticket' }] },
      first_action: { kind: 'ticket' },
      end: '2026-12-15T08:01:00+01:00',
    },
  };
  assert.equal(areaFreePart(mixed, part), true);
  assert.equal(areaFreePart(mixed, mixed.quote.timing.parts[1]), false);
  assert.equal(areaFreePart(mixed, { ...part, reason: 'onlyInside' }), false);
  const unsafe = [
    { area_free_until: null },
    { area_free_until: 'invalid' },
    { area_free_until: '2026-12-15T09:00' },
    { area_free_until: '2026-12-15T07:59:00+01:00' },
    { area_check: 'sign' },
    { area_check: 'inventory' },
    { fee_kind: 'resident' },
    { fee_kind: 'dum' },
    { fee_kind: 'mixed' },
    { fee_cents: null },
    { fee_cents: 20 },
    { timing: { state: 'mixed' } },
    { state: 'conflict' },
    { first_action: { kind: 'check' } },
    { review: true },
    { alerts: ['works'] },
    { group: 'excluded' },
    { use: 'prohibited' },
    { free_verified: true },
    { cents: 0 },
  ].map((change) => ({ ...green, quote: { ...green.quote, ...change } }));
  for (const s of [
    ...unsafe,
    mixed,
    { ...green, work: true },
    { ...green, conflict: true },
    ...['DUM', 'VR', 'BUS', 'L', 'P'].map((zone) => ({ ...green, zone })),
  ]) {
    assert.equal(matchesFilter(s, 'free'), false);
    assert.notEqual(decision(s), 'areaFree');
    assert.equal(picks([s]).cheapest, undefined);
  }
});

test('La comparación elige la reapertura más tardía y resuelve empates por distancia', () => {
  const second = { ...blue, id: '36', distance: 80 };
  const closed = { ...blue, work: true };
  const weekend = {
    ...green,
    quote: { ...green.quote, area_free_until: '2026-12-17T08:00:00+01:00' },
  };
  assert.equal(laterOpening([green, second, blue], green), blue);
  assert.equal(laterOpening([green, second, blue], blue), undefined);
  assert.equal(laterOpening([green, closed], green), undefined);
  assert.equal(laterOpening([green, weekend, blue], blue), weekend);
  assert.equal(laterOpening([], undefined), undefined);
});

test('Distancia por ejes, extremos compartidos, desvíos y cruces desconectados', () => {
  const roads = [
    {
      pts: [
        [0, 0],
        [150, 0],
      ],
      box: [0, 0, 150, 0],
    },
    {
      pts: [
        [150, 0],
        [150, 100],
      ],
      box: [150, 0, 150, 100],
    },
    {
      pts: [
        [60, -90],
        [60, 90],
      ],
      box: [60, -90, 60, 90],
    },
  ];
  const walk = walks(roads, [0, 0], 500);
  assert.equal(walk([0, 0]), 0);
  assert.equal(walk([75, 0]), 1);
  assert.equal(walk([150, 100]), 4);
  assert.equal(walk([60, 80]), null);
  assert.equal(walk([400, 10]), null);
  assert.equal(walks([], [0, 0], 500)([15, 20]), null);
});

test('El calendario usa UTC sin dirección, incluye cambio y salida y omite avisos vencidos', () => {
  const now = Date.parse('2026-12-14T19:30:00+01:00');
  const session = {
    name: 'Privada',
    margin: 10,
    change: { at: now + 30 * 60000 },
    end: now + 60 * 60000,
  };
  const ics = calendar(session, now, false);
  assert.match(ics, /DTSTART:20261214T190000Z/);
  assert.match(ics, /DTSTART:20261214T193000Z/);
  assert.match(ics, /TRIGGER:-PT10M/);
  assert.doesNotMatch(ics, /Privada/);
  assert.equal(due(session, now), null);
  assert.equal(due(session, now + 20 * 60000), 'change');
  session.changeNotified = true;
  assert.equal(due(session, now + 21 * 60000), null);
  assert.equal(due(session, now + 53 * 60000), 'end');
  session.notified = true;
  assert.equal(due(session, session.end), null);
  assert.equal(calendar(session, now + 31 * 60000, true).split('BEGIN:VEVENT').length, 2);
});
