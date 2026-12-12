import test from 'node:test';
import assert from 'node:assert/strict';
import { addMin, destinations, routes, within } from '../services/app/ui/locations.js';
const coordinates = [2.181495, 41.394217];
const ll = '41.394217,2.181495';
const encoded = encodeURIComponent(ll);

test('Every driving provider targets the selected car entrance and can be pasted back', () => {
  const links = routes(coordinates);
  assert.deepEqual(Object.keys(links), ['Waze', 'Google Maps', 'Apple']);
  for (const [name, link] of Object.entries(links)) {
    const u = new URL(link);
    assert.equal(u.protocol, 'https:');
    assert.equal(u.searchParams.get(name === 'Waze' ? 'll' : 'destination'), ll);
    assert.deepEqual(destinations(link).values[0].coords, coordinates);
  }
  assert.match(links.Waze, /navigate=yes/);
  assert.match(links.Apple, /mode=driving/);
  assert.match(links['Google Maps'], /travelmode=driving/);
  const onFoot = routes([2.172, 41.39], true);
  assert.equal(onFoot.Waze, undefined);
  for (const link of Object.values(onFoot)) {
    assert.equal(new URL(link).searchParams.get('destination'), '41.390000,2.172000');
    assert.match(link, /walking/);
  }
  assert.throws(() => routes([41.3, 2.181]));
});
test('Text entrance goes to a published address instead of an unrelated point', () => {
  for (const link of Object.values(routes(coordinates, false, 'C/ de Prova, 123'))) {
    assert.match(decodeURIComponent(link), /Prova, 123, Barcelona/);
    assert.doesNotMatch(link, /2\.181495/);
  }
});
test('Shared pin takes precedence over viewport, referrer, origin and tracking', () => {
  for (const value of [
    ll,
    'Estació Barcelona Nord · ' + ll,
    'https://www.google.es/maps/place/Negocio/@41.375,2.195,17z/data=!4m2!3d41.394217!4d2.181495?utm_content=ads',
    'https://maps.google.com/?q=' + encoded,
    'https://maps.apple.com/place?coordinate=' + encoded + '&name=Negocio',
    'https://maps.apple.com/?saddr=41.37,2.15&daddr=' + encoded,
    'https://www.waze.com/live-map/directions?to=ll.' + encoded,
    'waze://?ll=' + encoded,
    'https://www.google.com/maps/dir/?api=1&origin=41.3,2.4&destination=' + encoded,
  ]) {
    const hits = destinations(value).values;
    assert.equal(hits.length, 1, value);
    assert.deepEqual(hits[0].coords, coordinates, value);
  }
});
test('Business address, multiple destinations and rejected coordinates', () => {
  const business = destinations(
    'https://www.google.com/search?q=Carrer+de+Tuset+24%2C+08006+Barcelona&ludocid=123',
  );
  assert.equal(business.values[0].name, 'Carrer de Tuset 24');
  assert.equal(destinations(ll + ' / 41.40001,2.1803').values.length, 2);
  assert.equal(
    destinations('https://maps.apple.com/?daddr=' + encoded + '&daddr=41.391,2.172').values.length,
    2,
  );
  for (const link of ['41.31,-3.45', '2.181495,41.394217', '99.0,999.0']) {
    assert.equal(destinations(link).error, 'outsideCity');
  }
  assert.ok(
    within(
      [1, 1],
      [
        [
          [0, 0],
          [0, 2],
          [2, 2],
          [2, 0],
        ],
      ],
    ),
  );
  assert.ok(
    !within(
      [3, 3],
      [
        [
          [0, 0],
          [0, 2],
          [2, 2],
          [2, 0],
        ],
      ],
    ),
  );
});
test('Opaque, untrusted or center-only URLs are not destinations', () => {
  for (const link of [
    'https://maps.app.goo.gl/short',
    'https://share.google/abc',
    'https://g.page/abc',
    'https://www.google.com/maps/@41.39,2.17,17z',
    'https://maps.apple.com/?auid=123',
    'https://www.google.com/maps/place/?cid=123',
    'https://waze.com@invalid.com/?ll=' + encoded,
    'https://maps.apple.com.example.org/?q=' + encoded,
    'http://127.0.0.1/?q=' + encoded,
    'https://www.google.com/maps/search/?query=place_id:123',
  ]) {
    assert.deepEqual(destinations(link).values, [], link);
  }
});
test('Clock presets measure elapsed time across both DST transitions', () => {
  assert.equal(addMin('2026-03-29T01:30', 60), '2026-03-29T03:30');
  assert.equal(addMin('2026-10-25T01:30', 180), '2026-10-25T03:30');
  assert.equal(addMin('2026-10-25T02:30', 30), '');
  assert.equal(addMin('2026-03-29T02:30', 30), '');
});
