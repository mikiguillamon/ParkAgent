async (page) => {
  // Playwright CLI. Run in an isolated browser on a local simulation or throwaway DB.
  const base = 'http://127.0.0.1:8772/';
  const errors = [],
    outgoing = [];
  page.on('pageerror', (err) => errors.push(err.message));
  page.on('request', (req) => {
    if (!req.url().startsWith(base)) outgoing.push(req.url());
  });
  const assert = (condition, description) => {
    if (!condition) throw Error(description);
  };
  const find = (s) => page.locator(s);
  const click = async (s) => find(s).first().click({ timeout: 4000 });
  const text = async (s) => find(s).first().innerText({ timeout: 4000 });
  const when = async (s) => find(s).first().waitFor({ state: 'visible', timeout: 10000 });
  const results = async () => when('#rows:not([aria-busy]) .result');
  const fill = async (s, v) => {
    await find(s).fill(v);
    await find(s).blur();
  };
  const lookup = async (value) => {
    await find('#query').fill(value);
    await find('#query').press('Enter');
  };
  const checkWidth = async () => {
    assert(
      await page.evaluate(() =>
        [
          document.documentElement,
          ...document.querySelectorAll('#rail,#results,#planning,#panel'),
        ].every((e) => e.clientWidth === 0 || e.scrollWidth <= e.clientWidth + 1),
      ),
      'horizontal overflow',
    );
  };
  await page.setViewportSize({ width: 1420, height: 900 });
  await page.goto(base);
  await results();
  if ((await find('html').getAttribute('lang')) === 'ca') await click('#language');
  assert(await find('#configuration').isHidden(), 'stay editor should start collapsed');
  await click('#openFilters');
  await click('#zoneOptions .P');
  await find('#radius').selectOption('1000');
  await click('#resetFilters');
  assert((await find('#radius').inputValue()) === '500', 'radius reset');
  assert((await find('#zoneOptions .all').getAttribute('aria-pressed')) === 'true', 'zone reset');
  await click('#showResults');
  await click('#compact');
  await click('#now');
  await results();
  await checkWidth();
  await page.screenshot({ path: 'desktop.png' });
  await click('#query');
  await when('#pasteHelp');
  assert((await text('#pasteHelp')).includes('Waze'), 'missing paste instructions');
  await find('#query').blur();
  await fill('#arrival', '2026-12-14T10:00');
  await click('[data-duration="60"]');
  await results();
  await lookup('Ali Bei, 42');
  await results();
  assert((await text('.comparePair')).includes('€'), 'no prices');
  await click('.comparePair .VM, .comparePair .AZL');
  await when('#panel .providers');
  assert((await text('.quote')).includes('3,30'), 'synthetic ordinary price');
  await click('#panel details summary');
  assert((await text('#panel')).includes('Ejemplo ficticio'), 'missing simulation warning');
  await click('#explore');
  await results();
  await click('.comparePair .P');
  await when('#panel .providers');
  assert((await text('#panel h1')).includes('Nord'), 'wrong first garage');
  const links = async () =>
    find('#panel .providers a').evaluateAll((a) => a.map((x) => decodeURIComponent(x.href)));
  let hrefs = await links();
  assert(
    hrefs.length === 3 && hrefs.every((u) => u.includes('41.394217,2.181495')),
    'wrong Ribes links ' + hrefs,
  );
  await find('#panel select').first().selectOption('1');
  hrefs = await links();
  assert(
    hrefs.every((u) => u.includes('41.395187,2.183197')),
    'wrong Ali Bei links ' + hrefs,
  );
  assert((await text('.quote')).includes('3,10'), 'published hour');
  await click('.detailTime');
  await fill('#editDeparture', '2026-12-14T12:00');
  await click('#changeForm .primary');
  await find('#changeTime').waitFor({ state: 'hidden', timeout: 4500 });
  await when('.quote');
  assert((await text('.quote')).includes('6,15'), 'recalculation');
  assert(
    (await links()).every((u) => u.includes('41.395187,2.183197')),
    'lost selected entry',
  );
  await click('details:has(.calculator) summary');
  await fill('.calculator input[name=amount]', '1,50');
  await fill('.calculator input[name=fraction]', '15');
  await fill('.calculator input[name=cap]', '10');
  await click('.calculator button');
  await when('.calculator strong');
  assert((await text('.calculator strong')).includes('10,00'), 'manual cap');
  assert((await text('.quote')).includes('6,15'), 'manual price leaked');
  await click('#session');
  assert((await text('#panel')).includes('Todavía no'), 'navigation created a session');
  await click('#explore');
  await results();
  assert((await find('#departure').inputValue()) === '2026-12-14T12:00', 'lost dates');
  await click('#categories .P');
  await results();
  await click('[data-id="P-93245161339"]');
  await when('.quote');
  assert((await text('#panel h1')).includes('Companys'), 'plan B');
  await click('#explore');
  await results();
  await click('#categories .all');
  await results();
  await find('#sort').selectOption('near');
  assert((await text('.result .metrics')).includes('0 m'), 'nearest result');
  await find('#sort').selectOption('price');
  await click('#vehicle');
  await click('label:has([value="delivery"]) span');
  await find('#authorized').check();
  await click('#profileForm .primary');
  await results();
  assert((await text('#vehicle')).includes('Reparto'), 'profile');
  await click('#vehicle');
  await find('#deliveryCar').check();
  await fill('#height', '235');
  await click('#profileForm .primary');
  await results();
  await click('#categories .P');
  // The unfiltered exclusions stay visible while the parking comparison is in flight.
  await when('#rows:not([aria-busy]) .excluded');
  if (!(await find('.excluded').evaluate((d) => d.open))) await click('.excluded summary');
  const excludedGarage = '.excluded [data-id="P-93308083222"]';
  await when(excludedGarage);
  const heightWarning = await text(excludedGarage);
  assert(heightWarning.includes('Supera una altura'), 'height · ' + heightWarning);
  await page.goto(base + '?tramo=8999');
  await when('#panel .quote');
  await click('.detailTime');
  await fill('#editArrival', '2026-12-12T10:00');
  await fill('#editDeparture', '2026-12-12T11:00');
  await click('#changeForm .primary');
  await find('#changeTime').waitFor({ state: 'hidden', timeout: 4500 });
  await when('#panel .quote');
  assert((await text('#panel')).includes('Referencia posterior · B08'), '8999');
  await page.screenshot({ path: 'pau.png' });
  await click('#explore');
  await results();
  await lookup('Sagrada Família');
  await results();
  assert((await text('#interpreted')).includes('Barrio'), 'neighborhood');
  await find('#query').fill('41.3877,2.17 / 41.394217,2.181495');
  await find('#query').press('Enter');
  await when('#choices [role=option]');
  assert((await find('#choices [role=option]').count()) === 2, 'multiple candidates');
  // Return to the field before the previous blur's 150 ms click grace period expires.
  await find('#query').evaluate((input) => {
    input.blur();
    input.focus();
  });
  await page.waitForTimeout(200);
  assert(await find('#choices').isVisible(), 'previous blur closed a new search');
  await find('#query').press('ArrowUp');
  assert((await find('#query').getAttribute('aria-activedescendant')) === 'option1', 'last option');
  await find('#query').press('Escape');
  assert(await find('#choices').isHidden(), 'Escape did not dismiss suggestions');
  await find('#query').press('Enter');
  assert(await find('#choices').isVisible(), 'accepted hidden choice after Escape');
  await click('#choices [role=option]');
  await results();
  for (const [query, message] of [
    ['https://maps.app.goo.gl/short', 'enlace'],
    ['40.412,-3.703', 'Barcelona'],
    ['41.3021,2.25', 'Barcelona'],
  ]) {
    await find('#query').fill(query);
    await when('#choices p');
    assert((await text('#choices')).includes(message), query);
  }
  await lookup('https://www.google.com/search?q=Carrer+de+Tuset+24%2C+08006+Barcelona&ludocid=123');
  await results();
  assert(/tuset/i.test(await find('#query').inputValue()), 'business address');
  await lookup('https://waze.com/ul?ll=41.3858%2C2.1771&navigate=yes');
  await results();
  assert((await find('#query').inputValue()).includes('41.385800'), 'Waze pin');
  await click('#compact');
  await click('[data-duration="60"]');
  await results();
  await click('.comparePair .P');
  await when('.quote');
  assert(
    (await text('#panel h1')).includes('Cambó') && (await text('.quote')).includes('2,40'),
    'Synthetic price',
  );
  await page.screenshot({ path: 'cambo.png' });
  await page.setViewportSize({ width: 390, height: 844 });
  const shared = 'https://maps.apple.com/place?coordinate=41.39341,2.18058&name=Negocio';
  await page.goto(base + '?shared=' + encodeURIComponent(shared));
  await results();
  assert(page.url() === base, 'shared URL remains');
  assert((await find('#query').inputValue()).includes('41.393410'), 'share_target');
  await click('#language');
  await results();
  await checkWidth();
  await page.screenshot({ path: 'mobile-ca.png' });
  await click('#compact');
  await click('[data-duration="120"]');
  await click('.vehicle .primary');
  await results();
  await click('.comparePair .P');
  await when('#panel .providers');
  await checkWidth();
  assert((await text('#panel')).includes('Pàrquing'), 'Catalan detail');
  await page.screenshot({ path: 'garage-ca.png' });
  await click('#panel .primary');
  await when('#timer');
  const [calendar] = await Promise.all([
    page.waitForEvent('download', {timeout: 5000}),
    click('#panel .calendar'),
  ]);
  assert(calendar.suggestedFilename() === 'ParkAgent.ics', 'calendar download');
  await calendar.delete();
  const sessionLinks = await links();
  assert(
    sessionLinks.slice(0, 2).every((u) => u.includes('41.393410,2.180580') && u.includes('walking')),
    'walk to destination',
  );
  assert(
    sessionLinks.slice(2, 4).every((u) => u.includes('41.395187,2.183197') && u.includes('walking')),
    'return to car',
  );
  assert(
    sessionLinks.slice(-3).every((u) => u.includes('41.394217,2.181495')),
    'drive back to entrance',
  );
  await click('#panel .primary');
  await results();
  await click('#language');
  await results();
  await page.setViewportSize({ width: 320, height: 680 });
  await checkWidth();
  await page.screenshot({ path: 'narrow.png' });
  await page.goto(base + 'revision#BCN%3AP-92086029366%3Aparking_height_cm');
  await when('#detail article');
  const review = await text('#detail');
  assert(
    review.includes('205') && review.includes('187') && review.includes('Ejemplo'),
    'parking evidence',
  );
  await click('#clear');
  assert((await find('#list .place').count()) === 40, 'inbox page size');
  await click('#next');
  assert((await text('#number')).startsWith('41–'), 'next inbox page');
  await click('#previous');
  assert((await text('#number')).startsWith('1–40'), 'first inbox page');
  await page.goto(base + 'comunidad?aviso=1&tramo=P-93308083222');
  await click('#results button');
  assert(await find('#side').isHidden(), 'parking should not require pavement side');
  await page.goto(base + 'operaciones');
  await when('#parking:not(:empty)');
  assert((await text('#parking')).includes('478'), 'coverage');
  assert((await text('#health')).includes('Aún no'), 'simulation must not import live jobs');
  await page.goto(base + '?vista=publica');
  await results();
  await checkWidth();
  const internal =
    '#pilot,#simulate,a[href^="/revision"],a[href^="/comunidad"],a[href^="/discrepancias"]';
  assert((await find(internal).count()) === 0, 'private navigation in public view');
  await click('.comparePair .P');
  await when('#panel .providers');
  assert((await find(internal).count()) === 0, 'private links in public detail');
  await checkWidth();
  await click('#explore');
  await results();
  await click('#sources');
  await when('#panel h1');
  assert((await find(internal).count()) === 0, 'private links in public credits');
  assert(!errors.length, 'browser errors ' + errors);
  assert(!outgoing.length, 'outgoing requests ' + outgoing);
  return 'OK · ES + CA · desktop and mobile · comparisons, plan B, routes, session, 8999, review, community, coverage · no external requests';
}
