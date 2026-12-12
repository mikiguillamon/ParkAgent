import test from 'node:test';
import assert from 'node:assert/strict';
import { walks, picks, matchesFilter, score, nextRadius } from '../services/app/ui/choices.js';
import { calendar, due } from '../services/app/ui/reminders.js';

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

test('El horario y el indicio de gratuidad son distintos', () => {
  const s = { quote: { cents: null, timing: { state: 'outside', free_hint: false } } };
  assert.equal(matchesFilter(s, 'free'), false);
  assert.equal(matchesFilter(s, 'outside'), true);
  s.quote.timing.free_hint = true;
  assert.equal(matchesFilter(s, 'free'), true);
  assert.equal(matchesFilter(s, 'total'), false);
  assert.equal(nextRadius(500), 1000);
  assert.equal(nextRadius(1000), undefined);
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
