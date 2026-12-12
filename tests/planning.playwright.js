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
  await click('[data-mode=total]');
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
  await id('19', '22:00', '08:00');
  await has('.possible', 'Posible gratuidad');
  await click('#explore');
  await ready();
  await click('[data-mode=free]');
  await has('#count', '108');
  if (await page.locator('.metrics strong:not(.muted)').count()) throw Error('False zero');
  await widths();
  await page.screenshot({ path: 'night.png' });
  await click('[data-mode=outside]');
  await has('#count', '201');
  await click('#language');
  await ready();
  await has('#scope', 'permís');
  await widths();
  await page.setViewportSize({ width: 320, height: 680 });
  await widths();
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
  return 'OK · Alternativas · 89 totales, límite, horario mixto, 108 indicios y 201 fuera de horario, VH, municipios';
}
