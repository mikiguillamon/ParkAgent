import test from 'node:test';
import assert from 'node:assert/strict';
import { parkingLabel } from '../services/app/ui/parking-labels.js';
import { markerPosition } from '../services/app/ui/map.js';
import { hasTotal, matchesFilter } from '../services/app/ui/choices.js';

const garage = (quote) => ({ zone: 'P', quote });
const reference = (budget) => garage({ cents: null, cost_state: 'unknown', budget });
const city = { kind: 'city', low: 350, high: 410 };
const record = { kind: 'record', year: '2024', amount: 306 };
const ceiling = { kind: 'ceiling', group: 'BSM', amount: 401 };

test('El intervalo de Barcelona identifica la ciudad y la fecha sin atribuir una tarifa', () => {
  const spot = { ...reference(city), rotation: false };
  assert.deepEqual(parkingLabel(spot, false, 2024), {
    kind: 'city',
    amount: '3,50–4,10\u00a0€',
    caption: 'Rango BCN · 2024',
  });
  assert.equal(parkingLabel(spot, true, 2024).caption, 'Rang BCN · 2024');
  assert.equal(parkingLabel(spot, true).marker, undefined);
  assert.equal(parkingLabel(reference({ ...city, year: 2025 }), true).caption, 'Rang BCN · 2025');
});

test('Una ficha y un máximo conservan su contexto en ambos idiomas y quedan fuera de los totales', () => {
  assert.deepEqual(parkingLabel(reference(record), false), {
    kind: 'record',
    amount: '≈ 3,06\u00a0€',
    caption: 'Estimación · Ficha 2024',
    marker: 'Est. 2024',
  });
  assert.deepEqual(parkingLabel(reference(ceiling), true), {
    kind: 'ceiling',
    amount: '≈ 4,01\u00a0€',
    caption: 'Màx. estimat · BSM',
    marker: 'Màx. BSM',
  });
  assert.equal(parkingLabel(reference(record), true).caption, 'Estimació · Fitxa 2024');
  assert.equal(parkingLabel(reference(ceiling), false).caption, 'Máx. estimado · BSM');
  for (const budget of [city, record, ceiling]) {
    const spot = reference(budget);
    assert.ok(parkingLabel(spot, false, 2024));
    assert.equal(hasTotal(spot), false);
    assert.equal(matchesFilter(spot, 'total'), false);
  }
});

test('Una hora publicada se distingue de una proyección o un importe en revisión', () => {
  const hour = {
    source: 'operator',
    minutes: 60,
    reason: 'publishedHour',
    cost_state: 'ordinary',
    cents: 310,
    hour_cents: 310,
  };
  assert.deepEqual(parkingLabel(garage(hour), false), {
    kind: 'total',
    amount: '3,10\u00a0€',
    caption: 'Hora publicada',
    marker: '1 h',
  });
  assert.deepEqual(parkingLabel(garage({ ...hour, review: true }), true), {
    kind: 'total',
    amount: '≈ 3,10\u00a0€',
    caption: 'Estimat',
    marker: 'Estimat',
  });
  const estimate = garage({ ...hour, minutes: 61, reason: 'perMinute', cents: 321 });
  assert.equal(parkingLabel(estimate, false).marker, 'Estimado');
  assert.equal(parkingLabel(estimate, false).amount, '≈ 3,21\u00a0€');
  assert.equal(parkingLabel(garage({ cents: 1 }), false).amount, '≈ 0,01\u00a0€');
  assert.equal(
    parkingLabel(garage({ cents: Number.MAX_SAFE_INTEGER }), true).amount,
    '≈ 90.071.992.547.409,91\u00a0€',
  );
});

test('No se muestra importe si falta la referencia, hay descarte o los céntimos son inválidos', () => {
  for (const spot of [
    null,
    {},
    { zone: 'P' },
    { ...reference(record), zone: 'VM' },
    { ...reference(record), rotation: false },
    garage({ cents: 400, group: 'excluded' }),
    garage({ cents: 400, cost_state: 'partial' }),
    garage({ cents: 400, budget: record }),
    garage({ budget: city, use: 'prohibited' }),
    garage({ budget: ceiling, exit: false }),
    garage({ budget: record, alerts: [{}] }),
    garage({ budget: city, state: 'conflict' }),
    reference({ kind: 'other', amount: 100 }),
    reference({ ...record, year: '' }),
    reference({ ...record, year: [2024] }),
    reference({ ...ceiling, group: '' }),
    reference({ ...city, high: 300 }),
  ])
    assert.equal(parkingLabel(spot, false), null);
  for (const value of [
    0,
    -1,
    0.1,
    null,
    undefined,
    '120',
    NaN,
    Infinity,
    Number.MAX_SAFE_INTEGER + 1,
  ]) {
    assert.equal(parkingLabel(garage({ cents: value })), null);
    assert.equal(parkingLabel(reference({ ...record, amount: value })), null);
    assert.equal(parkingLabel(reference({ ...city, low: value })), null);
    assert.equal(parkingLabel(reference({ ...city, high: value })), null);
  }
});

test('Un precio junto al destino conserva su ubicación y evita los controles del mapa', () => {
  const dest = [195, 129];
  const toolbar = [[32, 8, 358, 54]];
  const garage = [258, 71];
  const { x, y } = markerPosition(garage, 47, dest, toolbar);
  assert.ok(y < dest[1] && y - 19 > toolbar[0][3]);
  assert.ok(Math.abs(x - garage[0]) < 47 && Math.abs(y - garage[1]) < 19);
  assert.deepEqual(markerPosition(dest, 36, dest, toolbar), { x: 195, y: 154 });
  assert.equal(markerPosition([190, 100], 47, dest, toolbar), null);
  assert.equal(markerPosition([160, 30], 47, dest, toolbar), null);
  assert.deepEqual(markerPosition([98, 192], 47, dest, toolbar), { x: 98, y: 192 });
});
