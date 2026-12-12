async (page) => {
  // Read-only checks on the open inventory. Same script can exercise a deployed origin.
  const base = new URL(page.url()).origin;
  if (
    ![
      'http://127.0.0.1:8773',
      'https://park-stage.mikiguillamon.com',
      'https://park.mikiguillamon.com',
    ].includes(base)
  )
    throw Error('Se necesita el buscador público');
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  const find = (s) => page.locator(s).first();
  const click = (s) => find(s).click({ timeout: 6000 });
  const ready = async (s = '.result') =>
    find('#rows:not([aria-busy]) ' + s).waitFor({ timeout: 12000 });
  const has = async (selector, text) => {
    const value = await find(selector).innerText({ timeout: 6000 });
    if (!value.includes(text))
      throw Error(selector + ' missing ' + text + ' in ' + value.slice(0, 160));
  };
  const id = async (uid, start, end) => {
    await page.goto(base + '/?vista=publica&tramo=' + uid);
    await find('#panel .quote').waitFor();
    if ((await find('html').getAttribute('lang')) === 'ca') {
      await click('#language');
      await find('#panel .quote').waitFor();
    }
    await click('.detailTime');
    await find('#editArrival').fill('2026-12-14T' + start);
    await find('#editDeparture').fill('2026-12-' + (end < start ? '15' : '14') + 'T' + end);
    await click('#changeForm .primary');
    await find('#changeTime').waitFor({ state: 'hidden' });
    await find('.timing').waitFor({ timeout: 10000 });
    if (await page.locator('.signLink,[data-signs],a[href^="/senales"]').count())
      throw Error('Local scan in public');
  };
  const widths = async () => {
    const over = await page.evaluate(() =>
      [
        document.documentElement,
        ...document.querySelectorAll('header,#rail,#panel,#results,#rows,.filterBar'),
      ]
        .filter((el) => el.scrollWidth > el.clientWidth + 1)
        .map((e) => e.id || e.tagName),
    );
    if (over.length) throw Error('Overflow ' + over.join(','));
  };
  await page.setViewportSize({ width: 1360, height: 860 });
  await id('19', '10:00', '12:00');
  await click('button.extension');
  await has('div.extension', 'Supera el límite');
  await click('#explore');
  await ready();
  await has('.comparePair', '6,00');
  await has('.comparePair', '7,50');
  await has('.saving', '1,50');
  await find('#sort').selectOption('balance');
  await has('#scope', '0,15');
  await click('#openFilters');
  await click('[data-mode=total]');
  await click('#showResults');
  await has('#count', '89');
  if (await page.locator('.comparePair .P, #rows .budget').count()) throw Error('Budget as price');
  await page.screenshot({ path: 'balance.png' });
  await page.setViewportSize({ width: 390, height: 844 });
  await id('7', '10:00', '11:01');
  await has('.timing', '11:00');
  await click('.alternative');
  await ready();
  await has('.comparePair', 'min a pie');
  if ((await find('#departure').inputValue()) !== '2026-12-14T11:01') throw Error('Stay changed');
  await widths();
  await click('#expand');
  await widths();
  await id('19', '10:00', '12:01');
  await click('.alternative');
  await ready('.noMatch');
  await click('.moreArea');
  await ready('.noMatch');
  if ((await find('#radius').inputValue()) !== '1000') throw Error('Radius');
  await find('#atlas').waitFor({ state: 'visible', timeout: 3000 });
  await click('#plus');
  await click('#minus');
  await id('19', '19:30', '20:30');
  await has('.timing', '20:00');
  await has('.timing', 'Fuera del horario');
  await page.screenshot({ path: 'transition.png' });
  await id('7', '22:00', '08:00');
  await has('.quote .areaFree', 'Gratis hasta las 09:00');
  await has('.areaCheck', 'reserva cerca');
  await has('.quote .horizon', 'Tasa AREA');
  await has('.quote .horizon', '15/12');
  await id('19', '22:00', '08:00');
  await has('.quote .areaFree', 'Gratis hasta las 08:00');
  await has('.quote .horizon', '15/12');
  await click('#explore');
  await ready();
  await has('.result .metrics strong', 'AREA 0 €');
  await has('.groupTitle', 'Gratis según horario');
  await has('.comparePair', 'Gratis hasta las');
  await click('#quickFree');
  await has('#count', '125 ');
  await has('#scope', 'Permiso sin confirmar');
  await has('.freePair .VM', 'Gratis hasta las 08:00');
  await has('.freePair .AZL', 'Más tiempo gratis');
  await has('.freePair .AZL', 'Gratis hasta las 09:00');
  const visible = await find('.result').evaluate((row) =>
    row.getBoundingClientRect().top + 28 <= document.querySelector('nav').getBoundingClientRect().top,
  );
  if (!visible) throw Error('Comparison hides the first result');
  const zonesVisible = await find('#categories').evaluate((bar) =>
    ['.VM', '.AZL'].every((selector) => {
      const box = bar.querySelector(selector).getBoundingClientRect();
      const bounds = bar.getBoundingClientRect();
      return box.left >= bounds.left && box.right <= bounds.right;
    }),
  );
  if (!zonesVisible) throw Error('Free zones require horizontal scrolling');
  await has('.result .areaFree', 'Gratis hasta las 08:00');
  if (await page.locator('.metrics strong:not(.areaRate), .saving, .freeStay').count())
    throw Error('AREA as confirmed total or saving');
  await widths();
  await page.screenshot({ path: 'night.png' });
  for (const [zone, count, time] of [
    ['AZL', 21, '09:00'],
    ['VM', 104, '08:00'],
    ['all', 125, '08:00'],
  ]) {
    await click('#categories .' + zone);
    await ready();
    await has('#count', count + ' ');
    await has('.result .areaFree', 'Gratis hasta las ' + time);
  }
  await click('#openFilters');
  await click('[data-mode=outside]');
  await click('#showResults');
  await has('#count', '201 ');
  await click('#language');
  await ready();
  await has('#scope', 'Permís');
  await widths();
  await page.setViewportSize({ width: 320, height: 680 });
  await widths();
  for (const [end, count] of [['08:01', 21], ['09:00', 21], ['09:01', 0]]) {
    await id('19', '22:00', end);
    await has('.quote', 'Sin total');
    await has('.areaPrefix', 'Gratis hasta las 08:00');
    await click('.alternative');
    await ready(count ? '.result' : '.noMatch');
    await has('#count', count + ' ');
    if (count) await has('.result .areaFree', 'Gratis hasta las 09:00');
    if ((await find('#departure').inputValue()) !== '2026-12-15T' + end)
      throw Error('Changed departure ' + end);
    await widths();
  }
  await id('6602', '20:15', '21:15');
  await has('#panel', 'Vall d’Hebron');
  await has('.timing', 'Horario por confirmar');
  await widths();
  await click('#regional');
  await find('#cities button').waitFor({ timeout: 10000 });
  await has('#cities', 'Girona');
  await has('#cities', 'Vigo');
  await widths();
  if (errors.length) throw Error(errors.join(', '));
  return 'OK · Alternativas · 89 totales, límite, horario mixto, 125/21/21/0 gratis según horario y 201 fuera de horario, VH, municipios';
}
