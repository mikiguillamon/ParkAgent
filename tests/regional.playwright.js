async (page) => {
  const base = 'http://127.0.0.1:8773';
  const errors = [];
  const fail = (err) => errors.push(err.message);
  const local = (req) => {
    if (!req.url().startsWith(base + '/')) errors.push(req.url());
  };
  const button = (name) => page.getByRole('button', { name, exact: true });
  const assert = (ok, msg) => {
    if (!ok) throw Error(msg);
  };
  const has = async (selector, fragment) => {
    const text = await page.locator(selector).innerText();
    assert(
      text.includes(fragment),
      selector + ' missing ' + fragment + ' in ' + text.slice(0, 100),
    );
  };
  const fit = async () =>
    assert(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
      'regional horizontal overflow',
    );
  const live = base + '/api/municipios?live=vigo';
  let requests = 0;
  // No connection to the municipality. One fresh value, one zero, ten unknowns.
  await page.route(live, (route) => {
    requests++;
    return route.fulfill({
      json: {
        status: 'ok',
        now: '2026-12-12T18:20:00Z',
        readings: {
          4764: {
            free: 13,
            total: 460,
            observed_at: '2026-12-12T18:19:00Z',
            expires_at: '2026-12-12T18:25:00Z',
          },
          4759: {
            free: 0,
            total: 180,
            observed_at: '2026-12-12T18:19:00Z',
            expires_at: '2026-12-12T18:25:00Z',
          },
        },
      },
    });
  });
  page.on('pageerror', fail);
  page.on('request', local);
  try {
    await page.setViewportSize({ width: 1150, height: 840 });
    await page.goto(base + '/municipios?lang=es');
    await page.locator('#content').waitFor({ state: 'visible', timeout: 7000 });
    await has('#count', '8 resultados');
    await has('#safetyNotice', 'Revisa siempre las señales y las tarifas');
    await has('#source', 'Àrea Metropolitana de Barcelona');
    await page.locator('#query').fill('cornella');
    await has('#results', 'Cornellà');
    await page.locator('summary').first().click();
    assert((await page.locator('details[open] .directions a').count()) === 3, 'missing directions');
    assert(
      (await page.locator('details[open] .directions a').first().getAttribute('href')).includes(
        '41.357',
      ),
      'coordinate order',
    );
    await fit();
    await page.screenshot({ path: 'regional-amb.png' });
    await button('Girona').click();
    await has('#count', '378');
    await page.locator('#more').click();
    assert(
      await page
        .locator('#results details:nth-child(31) summary')
        .evaluate((e) => e === document.activeElement),
      'keyboard focus did not move to next page',
    );
    await page.locator('#jump').click();
    assert(await page.locator('#query:focus').count(), 'focus did not return to search');
    await button('Gratis según ficha').click();
    await has('#count', '29');
    await has('#results', 'Gratuita según ficha');
    await page.setViewportSize({ width: 352, height: 780 });
    await page.locator('#gironaToggle').click();
    await has('#gironaScope', 'Solo en la calle');
    await page.locator('#gironaStart').fill('2026-12-12T16:00');
    await page.locator('#gironaEnd').fill('2026-12-12T15:00');
    await page.locator('#gironaCalc').click();
    await has('#gironaError', 'posterior');
    assert(await page.locator('#gironaEnd[aria-invalid=true]:focus').count(), 'invalid departure');
    assert(
      !(await page.locator('#gironaResult article').count()),
      'stale price after invalid date',
    );
    await page.locator('#gironaEnd').fill('2026-12-12T17:00');
    await page.locator('#gironaCalc').click();
    await page.locator('#gironaResult article').first().waitFor();
    await has('#gironaResult article:first-child', '1,20');
    await has('#gironaResult article:nth-child(2)', 'sin tique');
    await fit();
    await page.screenshot({ path: 'girona-horarios.png', fullPage: false });
    await page.locator('#gironaToggle').click();
    await page.locator('#query').fill('43975');
    await has('#count', 'Sin resultados');
    await page.locator('#reset').click();
    await has('#count', '378');
    assert(await page.locator('#query:focus').count(), 'filter reset did not return to search');
    await button('Gratis según ficha').click();
    await page.locator('#query').fill('43975');
    await has('#count', 'Sin resultados');
    await button('Todas').click();
    await page.locator('#results summary').first().click();
    await has('#results', 'cesión');
    assert((await page.locator('#results .directions').count()) === 0, 'restricted lot offered');
    await page.locator('#query').fill('');
    await button('Gratis según ficha').click();
    await button('Català').click();
    await has('#count', '29 resultats');
    await has('#safetyNotice', 'Revisa sempre els senyals i les tarifes');
    await has('#results', 'Gratuïta segons fitxa');
    await fit();
    await page.screenshot({ path: 'regional-girona.png' });
    await page.setViewportSize({ width: 320, height: 640 });
    await fit();
    await button('Vigo').click();
    await has('#count', '12');
    await has('#description', 'Sense dades de tarifes');
    assert(requests === 0, 'automatic refresh');
    await button('Actualitza places').click();
    await page.locator('#live').filter({ hasText: '2 / 12' }).waitFor({ timeout: 5000 });
    await has('#results', '13 / 460 lliures');
    await has('#results', '0 / 180 lliures');
    await fit();
    await page.locator('#available').check();
    await has('#count', '1 ');
    await has('#results', 'Policarpo Sanz');
    assert(requests === 1, 'unexpected refresh');
    await button('Castellano').click();
    await page.route(base + '/api/municipios', (route) => route.fulfill({ status: 503 }), {
      times: 1,
    });
    await page.reload();
    await page.locator('#retry').waitFor();
    await button('Català').click();
    await has('#load', 'No s’ha pogut carregar');
    await page.locator('#retry').click();
    await page.locator('#query:focus').waitFor();
    await has('#count', '12 resultats');
    assert(requests === 1, 'retry triggered automatic live refresh');
    await button('Castellano').click();
    assert(!errors.length, errors.join(', '));
    return 'OK · regional · AMB, Girona, Vigo · ES/CA';
  } finally {
    await page.unroute(live);
    page.off('pageerror', fail);
    page.off('request', local);
  }
}
