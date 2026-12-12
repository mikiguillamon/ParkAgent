async (main) => {
  // Isolate dates, reminders, cached shell and network emulation from the five other journeys.
  const page = await main.context().newPage();
  const open = 'http://127.0.0.1:8773/';
  const demo = 'http://127.0.0.1:8772/';
  const errors = [];
  const metrics = {};
  const assert = (ok, message) => {
    if (!ok) throw Error(message);
  };
  const get = (selector) => page.locator(selector).first();
  const click = (selector) => get(selector).click({ timeout: 5000 });
  const ready = (selector) => get(selector).waitFor({ state: 'visible', timeout: 12000 });
  const rows = () => ready('#rows:not([aria-busy]) .result');
  const has = async (selector, pattern) => {
    const value = await get(selector).innerText({ timeout: 5000 });
    assert(pattern.test(value), selector + ' · ' + String(pattern) + ' · ' + value.slice(0, 320));
  };
  const time = async (start, end) => {
    await click('.detailTime');
    await get('#editArrival').fill(start);
    await get('#editDeparture').fill(end);
    await click('#changeForm .primary');
    await get('#changeTime').waitFor({ state: 'hidden', timeout: 6000 });
    await ready('#panel .timing');
  };
  const load = async (id, server = open) => {
    const url = server + '?vista=publica&tramo=' + id;
    const fragment = url.includes('#') && page.url().split('#')[0] === url.split('#')[0];
    const newStay = fragment && page.waitForResponse((response) =>
      response.url().endsWith('/api/stay') &&
      response.request().postDataJSON().start === new URLSearchParams(url.split('#')[1]).get('llegada'),
    );
    await page.goto(url);
    if (newStay) await newStay;
    await ready('#panel h1');
    if ((await get('html').getAttribute('lang')) !== 'es') await click('#language');
    await ready('#panel .timing');
  };
  const shot = async (name) => {
    await page.evaluate(() => document.fonts.ready);
    const over = await page.evaluate(() =>
      [
        document.documentElement,
        ...document.querySelectorAll(
          'header,#panel,#rail,#results,#rows,.filterBar,.adjustExit,.configuration',
        ),
      ]
        .filter((el) => el.clientWidth && el.scrollWidth > el.clientWidth + 1)
        .map((el) => el.id || el.className),
    );
    assert(!over.length, 'overflow ' + over);
    await page.screenshot({ path: 'stay-' + name + '.png' });
  };
  const start = '2026-12-14T22:00';
  const end = '2026-12-15T08:00';
  const later = '2026-12-15T08:01';
  page.on('pageerror', (err) => errors.push(err.message));
  page.on('request', (req) => {
    if (![open, demo, 'blob:'].some((origin) => req.url().startsWith(origin)))
      errors.push(req.url());
  });
  page.setDefaultTimeout(7500);
  try {
    await page.addInitScript(() => {
      // This page only. Keep the saved parking example in the future after 2026.
      Date.now = () => Date.parse('2026-12-14T20:55:00Z');
    });
    await page.setViewportSize({ width: 390, height: 844 });
    await load('19#llegada=' + start + '&salida=' + end);
    await has('.quote .areaFree', /Gratis hasta las 08:00/);
    await has('.quote .horizon', /Tasa AREA.*15\/12/);
    await has('.timePart.freePart', /AREA 0,00/);
    await has('.decision', /Permiso y plaza sin confirmar/);
    await shot('0800');
    // Keep place, radius and profile when adding just one minute.
    const before = await get('#atlas').boundingBox();
    const begin = Date.now();
    await click('[data-delta="1"]');
    await ready('.firstAction');
    metrics.minuteMs = Date.now() - begin;
    await has('.firstAction', /08:00.*tique/);
    await has('.timing', /1 min/);
    await has('.pendingMinutes', /^1 min/);
    await has('.quote', /Sin total/);
    await has('.decision .areaPrefix', /Gratis hasta las 08:00.*AREA.*15\/12/);
    assert((await page.locator('#panel .areaFree,#panel .freeStay').count()) === 0, 'stale free');
    const after = await get('#atlas').boundingBox();
    assert(JSON.stringify(before) === JSON.stringify(after), 'unstable map');
    await shot('0801');
    await click('button.leaveAtOpening');
    await ready('.scenarioAnswer strong');
    await has('.scenarioAnswer', /Gratis según horario/);
    await has('.scenarioAnswer', /Gratis hasta las 08:00.*AREA/);
    // Let the earlier 08:00 request complete after a new 08:01 request.
    let release, observed;
    const held = new Promise((resolve) => {
      release = resolve;
    });
    const started = new Promise((resolve) => {
      observed = resolve;
    });
    const endpoint = '**/api/stay';
    await page.route(endpoint, async (route) => {
      if (route.request().postDataJSON().end === end) {
        observed();
        await held;
      }
      await route.continue();
    });
    const delayed = page.waitForResponse(
      (r) => r.url().endsWith('/api/stay') && r.request().postDataJSON().end === end,
    );
    await click('[data-delta="-1"]');
    try {
      await Promise.race([started, delayed]);
      await click('[data-delta="1"]');
      await ready('.pendingMinutes');
    } finally {
      release();
    }
    await delayed;
    await page.unroute(endpoint);
    await page.evaluate(
      () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))),
    );
    await has('.pendingMinutes', /^1 min/);
    await click('.why summary');
    await has('.why', /B02/);
    await has('.why', /12\/12\/2026/);
    await click('.detailVehicle');
    await get('#residence').selectOption('local');
    await click('#profileForm .primary');
    await ready('.firstAction');
    await has('.decision', /residente/);
    await click('.detailVehicle');
    await get('#residence').selectOption('none');
    await click('#profileForm .primary');
    await ready('.firstAction');
    await click('#panel .actions .primary');
    await ready('.savedChange');
    await has('.savedChange', /tique.*08:00/);
    await page.context().setOffline(true);
    await ready('#panel .warning');
    assert(!(await page.locator('.savedChange').count()), 'stale action shown while offline');
    await page.context().setOffline(false);
    await ready('.savedChange');
    await click('.editSaved');
    await click('#changeForm [data-end="-1"]');
    await click('#changeForm .primary');
    await get('#changeTime').waitFor({ state: 'hidden' });
    assert((await page.locator('.savedChange').count()) === 0, 'old alert');
    await has('#panel dd:last-child', /08:00/);
    await click('#panel .primary');
    await rows();
    const compare = Date.now();
    await click('#openFilters');
    await click('[data-mode=verified]');
    await click('#showResults');
    await ready('.noMatch');
    metrics.freeFilterMs = Date.now() - compare;
    await has('#count', /^0 /);
    await has('.noMatch', /permiso y coste cero/);
    await shot('no-free');
    await page.locator('.noMatch button').filter({ hasText: 'Gratis según horario' }).click();
    await has('#count', /^125 /);
    assert((await page.locator('.result .freeStay').count()) === 0, 'false free');
    await click('#expand');
    await click('#language');
    await rows();
    await has('[data-mode=free][aria-pressed=true]', /Gratis segons horari/);
    await has('.result', /Gratis fins a les 08:00/);
    await has('#scope', /Permís sense confirmar/);
    await has('#safetyNotice', /Revisa sempre els senyals i les tarifes/);
    assert(!(await get('.result').innerText()).includes('Permís sense confirmar'), 'repeated warning');
    await shot('lista-ca');
    await click('#expand');
    await page.setViewportSize({ width: 360, height: 800 });
    await load('19');
    await time('2026-12-14T19:30', '2026-12-15T08:30');
    const pieces = await page.locator('.timePart > span:first-child small').allInnerTexts();
    assert(pieces.join('|') === '30 min|720 min|30 min', 'wrong pieces ' + pieces);
    await has('.timing', /Por separado/);
    await has('.decision', /1,85/);
    await has('.timePart.freePart', /Gratis hasta las 08:00/);
    assert(!(await page.locator('.decision .areaPrefix').count()), 'starts with a ticket');
    await click('#language');
    await ready('.timing');
    await has('.timing', /Per separat/);
    await has('.timePart.freePart', /Gratis fins a les 08:00/);
    await shot('franjas-ca');
    await load('19#llegada=2026-12-12T10:00&salida=2026-12-12T11:00');
    await has('.quote .areaFree', /Gratis hasta las 08:00/);
    await has('.quote .horizon', /14\/12/);
    await shot('fin-semana');
    await load('13#llegada=2026-12-12T10:00&salida=2026-12-12T11:00');
    await has('.decision', /De pago/);
    assert(!(await page.locator('#panel .areaFree').count()), 'blue Saturday is paid');
    for (const link of [
      '4621#llegada=' + start + '&salida=2026-12-15T07:00',
      '196#llegada=2026-12-12T10:00&salida=2026-12-12T11:00',
    ]) {
      await load(link);
      await has('.decision', /horario de una señal cercana/);
      await click('.why summary');
      await has('.why', /B04/);
      assert(!(await page.locator('#panel .areaFree,#panel .freePart').count()), 'unclear sign');
    }
    await load('8999');
    await time('2026-12-12T10:00', '2026-12-12T11:00');
    await has('.conflictData', /sábado/);
    await shot('sabado');
    await page.goto(open + '?vista=publica&tramo=L-111323');
    await ready('#panel .noData');
    await has('#panel', /Estacionament lliure/);
    await has('#panel', /B07\/111323/);
    assert(
      !(await page.locator('#panel .freeStay,#panel .primary,#panel .providers').count()),
      'B07 became a permission',
    );
    await shot('b07');
    await load('9418');
    assert((await page.locator('.conflictData').count()) === 2, '9418 needs both disagreements');
    await page.setViewportSize({ width: 1360, height: 860 });
    await load('19');
    await time('2026-12-14T10:00', '2026-12-14T12:00');
    await has('.deadline', /12:00/);
    await click('.detailVehicle');
    await get('#badge').selectOption('none');
    await click('#profileForm .primary');
    await ready('.accessNotice');
    await has('.accessNotice', /ZBE/);
    await click('.detailVehicle');
    await get('#badge').selectOption('C');
    await click('#profileForm .primary');
    await ready('.quote');
    assert(!(await page.locator('.accessNotice').count()), 'stale access warning');
    await click('button.shift');
    await ready('.scenarioAnswer strong');
    await has('.scenarioAnswer', /10:15.*12:15.*7,50/);
    await has('.scenarioAnswer', /Misma duración/);
    await click('button.shorten');
    await ready('.scenarioAnswer strong');
    await has('.scenarioAnswer', /11:45.*6,55/);
    await has('.scenarioAnswer', /105 min/);
    await click('.scenarioAnswer button');
    await ready('.quote');
    await has('.quote', /6,55/);
    await click('#explore');
    await rows();
    await get('#query').fill('Ali Bei, 42');
    await get('#query').press('ArrowDown');
    assert(
      (await get('#query').getAttribute('aria-activedescendant')) === 'option0',
      'keyboard suggestion',
    );
    const lookup = Date.now();
    await get('#query').press('Enter');
    await rows();
    metrics.searchMs = Date.now() - lookup;
    await click('#compact');
    await get('#tonight').press('Enter');
    await rows();
    await click('[data-shift="15"]');
    await rows();
    const departure = await get('#departure').inputValue();
    assert(departure.endsWith('08:15'), departure);
    await click('#tomorrow');
    await rows();
    assert((await get('#departure').inputValue()).endsWith('08:00'), 'next morning');
    await click('#compact');
    await click('#sort');
    await get('#sort').press('Escape');
    await get('#atlas').press('ArrowRight');
    await ready('#searchHere');
    await click('#searchHere');
    await rows();
    await shot('zona');
    // Simulate network loss and reconnection without consulting external services.
    await page.context().setOffline(true);
    await ready('#rows .empty');
    await has('#rows', /Sin conexión/);
    await shot('offline');
    await page.context().setOffline(false);
    await rows();
    await page.evaluate(() => navigator.serviceWorker.ready.then(() => true));
    const shell = await page.evaluate(async () => {
      const current = (await caches.keys()).find((key) => key.startsWith('parkagent-shell-'));
      if (!current) return [];
      return (await (await caches.open(current)).keys()).map((req) => new URL(req.url).pathname);
    });
    assert(
      shell.includes('/choices.js') && !shell.some((url) => url.includes('/api/')),
      'data cached',
    );
    await page.setViewportSize({ width: 390, height: 844 });
    await load('99999001', demo);
    await time(start, end);
    await has('.decision', /Gratis toda la estancia/);
    await has('.quote', /0,00/);
    await shot('sim-gratis');
    await click('#explore');
    await rows();
    await click('#openFilters');
    await click('[data-mode=verified]');
    await click('#showResults');
    await has('#count', /^1 /);
    await click('[data-id="99999001"]');
    await ready('.decision');
    await click('[data-delta="1"]');
    await ready('.firstAction');
    await has('.firstAction', /08:00.*Retirar/);
    await has('.decision', /Descartado/);
    assert((await page.locator('#panel a').count()) === 0, 'invented source or directions');
    await shot('sim-bus');
    await load('99999002', demo);
    await time(start, later);
    await has('.decision', /Condicionado/);
    await has('.decision', /tique/);
    await has('.quote', /0,00/);
    await shot('sim-tique');
    await click('#explore');
    await rows();
    await click('#openFilters');
    await click('[data-mode=verified]');
    await click('#showResults');
    await has('#count', /^0 /);
    assert(!errors.length, errors.join(', '));
    return (
      'OK · Decisión · 08:00/08:01 · sesiones · B02/B08 · uso y coste separados · ' +
      JSON.stringify(metrics)
    );
  } finally {
    await page.context().setOffline(false);
    await page.close();
  }
}
