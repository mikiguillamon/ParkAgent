async (page) => {
  // A second temporary DB, without the simulated operator catalog or the Mac overlays.
  const base = 'http://127.0.0.1:8773/';
  const errors = [];
  page.on('pageerror', (err) => errors.push(err.message));
  page.on('request', (req) => {
    if (!req.url().startsWith(base)) errors.push(req.url());
  });
  const find = (s) => page.locator(s).first();
  const click = (s) => find(s).click({ timeout: 5000 });
  const visible = (s) => find(s).waitFor({ state: 'visible', timeout: 7500 });
  const ready = () => visible('#rows:not([aria-busy]) .result');
  const assert = (ok, msg) => {
    if (!ok) throw Error(msg);
  };
  const has = async (s, value) => {
    const text = await find(s).innerText();
    assert(text.includes(value), s + ' missing ' + value + ' in ' + text.slice(0, 400));
  };
  const detail = async (id, end = '11:00') => {
    await page.goto(base + '?vista=publica&tramo=' + id);
    await visible('.quote');
    await click('.detailTime');
    await find('#editArrival').fill('2026-12-14T10:00');
    await find('#editDeparture').fill('2026-12-14T' + end);
    await click('#changeForm .primary');
    await find('#changeTime').waitFor({ state: 'hidden' });
    await visible('#panel .providers');
    assert((await page.locator('#panel .providers a').count()) === 3, 'missing directions');
    assert(
      (await page.locator('a[href^="/revision"],a[href^="/comunidad"]').count()) === 0,
      'private links',
    );
  };
  await page.setViewportSize({ width: 1360, height: 860 });
  await page.goto(base + '?vista=publica');
  await ready();
  if ((await find('html').getAttribute('lang')) === 'ca') await click('#language');
  await click('#compact');
  await find('#arrival').fill('2026-12-14T10:00');
  await click('[data-duration="60"]');
  await find('#query').fill('Ali Bei, 42');
  await find('#query').press('Enter');
  await ready();
  await has('.groupTitle', '141');
  await has('#safetyNotice', 'Revisa siempre las señales y las tarifas');
  await has('#scope', 'parquímetro');
  await has('.comparePair .P', 'Estimación · Ficha 2024');
  await has('.comparePair .P .budgetLabel', '3,06');
  await has('#rows > .city', '3,50');
  await has('#rows > .city', '4,10');
  assert((await page.locator('#rows > .city').count()) === 1, 'duplicated city budget');
  await page.screenshot({ path: 'open-list.png' });
  assert(await find('#configuration').isHidden(), 'editor stayed open after search');
  await click('#categories .P');
  await ready();
  assert(!(await find('#rows .number').count()), 'unexpected list numbering');
  await has('#rows', 'Rango BCN · 2024');
  await has('#rows', '≈ 3,06');
  await has('#rows', 'Máx. estimado');
  await has('[data-id="P-93245161339"] .costCaption', 'Estimación · Ficha 2024');
  assert(
    !(await find('.result .metrics').allInnerTexts()).some((t) => t.includes('3,50–4,10')),
    'city range as garage price',
  );
  await click('#categories .all');
  await ready();
  await click('#compact');
  await click('[data-duration="120"]');
  await ready();
  await has('.groupTitle', '89');
  await has('#rows > .city', '8,20');
  await click('#vehicle');
  await click('label:has([value="delivery"]) span');
  await click('#profileForm .primary');
  await ready();
  assert((await page.locator('#rows .metrics strong:not(.muted)').count()) === 0, 'van with price');
  assert(
    (await page.locator('#rows .budget, #rows .budgetLabel').count()) === 0,
    'van with reference',
  );
  await click('#vehicle');
  await find('#deliveryCar').check();
  await click('#profileForm .primary');
  await ready();
  await has('.groupTitle', '89');
  const ordinaryStay = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/stay') &&
      response.request().postDataJSON().segment === '19' &&
      response.request().postDataJSON().start === '2026-12-14T10:00',
  );
  await detail('19');
  await has('.quote', '3,75');
  // The download can be stale when the workflow runs against the original seed.
  const published = (await (await ordinaryStay).json()).plan.rate_basis === 'published';
  await has('.quote', published ? 'Tarifa ordinaria' : 'Estimación');
  for (const selector of ['.quote', '.timing'])
    assert((await find(selector).innerText()).includes('≈') !== published, 'inconsistent amount');
  await has('#panel', 'Permiso sin confirmar');
  await click('#panel details summary');
  await has('#panel', 'OF 3.12');
  await has('#panel', '0,75');
  await has('#panel', '02/02/2026');
  const links = await page
    .locator('#panel .ratePublisher ~ a')
    .evaluateAll((anchors) => anchors.map((a) => a.getBoundingClientRect()));
  assert(links.length === 2 && links[0].bottom <= links[1].top, 'sources run together');
  await page.screenshot({ path: 'open-detail.png' });
  await detail('84');
  await has('.quote', 'Estimación');
  await has('.quote', '≈');
  await has('.decision', 'señal cercana');
  await page.screenshot({ path: 'open-sign-check.png' });
  await detail('7', '11:01');
  await has('.quote', 'Sin total');
  await has('#panel', '60 min');
  await detail('P-93308083222');
  await has('.quote', 'Tarifa por confirmar');
  await has('#panel .ceiling', '4,01');
  await has('#panel .ceiling', 'BSM');
  await click('button.extension');
  await visible('div.extension');
  await has('.scenarioAnswer', '≈ 6,01');
  await has('.scenarioAnswer', 'Máx. estimado');
  await has('.quote', '≈ 4,01');
  await click('.ceiling summary');
  await has('#panel .ceiling', '0,066776');
  await has('#panel .ceiling', '01/09/2026');
  await page.screenshot({ path: 'budget-ceiling.png' });
  await click('details:has(.calculator) summary');
  await find('input[name=amount]').fill('1,50');
  await find('input[name=fraction]').fill('15');
  await click('.calculator button');
  await visible('.calculator strong');
  await has('.calculator strong', '6,00');
  await has('.quote', 'Tarifa por confirmar');
  await has('#panel .ceiling', '4,01');
  await detail('P-93245161339', '12:00');
  await has('#panel .record', '6,12');
  await has('#panel .record', '2024');
  await detail('P-99400388878');
  await has('.decision .accessLine', 'Entrada y salida en horario según ficha');
  await has('.decision .accessLine', 'Rotación sin verificar');
  await has('#panel .city', '4,10');
  await has('#panel .city', '2024');
  await has('.quote', 'Tarifa por confirmar');
  assert(!(await find('.quote').innerText()).includes('€'), 'city range in individual quote');
  await click('#panel .city summary');
  await has('#panel .city', 'Proyección lineal');
  await page.screenshot({ path: 'budget-city.png' });
  await click('#explore');
  await ready();
  await click('#language');
  await ready();
  await page.setViewportSize({ width: 360, height: 800 });
  await detail('7', '10:30');
  await has('#safetyNotice', 'Revisa sempre els senyals i les tarifes');
  await has('.quote', '1,60');
  await has('#panel', 'parquímetre');
  await click('#panel details summary');
  await has('#panel', 'a la baixa');
  assert(
    await page.evaluate(() =>
      ['#rail', '#panel', 'body'].every((s) => {
        const e = document.querySelector(s);
        return e.scrollWidth <= e.clientWidth + 1;
      }),
    ),
    'overflow',
  );
  await page.screenshot({ path: 'open-ca.png' });
  await detail('P-93308083222');
  await has('#panel .ceiling', 'màxim');
  await has('#panel .ceiling', '4,01');
  await page.screenshot({ path: 'budget-ca.png' });
  await detail('P-99400388878', '12:00');
  await has('#panel .city', '8,20');
  await has('#panel .city', 'Referència general');
  assert(
    await page.evaluate(
      () =>
        document.getElementById('panel').scrollWidth <=
        document.getElementById('panel').clientWidth + 1,
    ),
    'budget overflow',
  );
  await detail('19050');
  await has('.quote', 'Sense total');
  await has('#panel', 'Sant Martí');
  assert(!errors.length, 'errors ' + errors.join(', '));
  return 'OK · BCN · public data · ES + CA · street, garage, delivery, limits, seasonal review';
};
