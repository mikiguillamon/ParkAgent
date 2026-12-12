async (page) => {
  // Only run against the ephemeral local test server. No photographs are used.
  const base = new URL(page.url()).origin;
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(base)) throw Error('Se requiere una simulación local');
  const assert = (ok, why) => { if (!ok) throw Error(why); };
  const id = name => page.locator('#' + name);
  const check = () => page.evaluate(() => document.body.hasAttribute('data-simulation') &&
    document.documentElement.scrollWidth <= document.documentElement.clientWidth);
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('request', r => { if (!r.url().startsWith(base + '/')) errors.push('Solicitud externa'); });
  await page.setViewportSize({width:1250,height:940});
  await page.goto(base + '/senales?tramo=8999');
  await id('check').waitFor();
  assert(await check(), 'Servidor no simulado o desbordamiento en escritorio');
  assert((await id('place').innerText()).includes('PAU CLARIS'), 'Tramo');
  const reader = await id('upload').isVisible();
  if (reader) {
    await page.evaluate(() => {
      const c = document.createElement('canvas');
      c.width = 900;
      c.height = 180;
      const ctx = c.getContext('2d');
      ctx.fillStyle = 'white';
      ctx.fillRect(0,0,c.width,c.height);
      ctx.fillStyle = 'black';
      ctx.font = 'bold 82px Arial';
      ctx.fillText('08:00 - 17:00', 60, 120);
      return new Promise(resolve => c.toBlob(blob => {
        const input = document.getElementById('photo');
        const dt = new DataTransfer();
        dt.items.add(new File([blob],'ejemplo.png',{type:'image/png'}));
        input.files = dt.files;
        input.dispatchEvent(new Event('change'));
        resolve();
      }));
    });
    await id('use').waitFor({timeout:14000});
    await id('use').click();
    assert((await id('start').inputValue()) === '08:00' && (await id('end').inputValue()) === '17:00', 'OCR');
  } else {
    await id('answer').selectOption('hours');
    await id('start').fill('08:00');
    await id('end').fill('17:00');
  }
  await id('side').selectOption('even');
  await id('arrow').selectOption('left');
  await id('day').selectOption('5');
  await id('reviewed').check();
  await id('end').fill('18:00');
  assert(!(await id('reviewed').isChecked()),'Cambios sin revisar');
  await page.screenshot({path:'signs-es.png',fullPage:true});
  await id('reviewed').check();
  await id('send').click();
  await id('done').waitFor({timeout:10000});
  assert((await id('comparison').innerText()).includes('difieren'), 'Contraste');
  assert(await id('draft').textContent() === '', 'Texto no descartado');
  await id('detail').click();
  await page.locator('#detail .pair').first().waitFor();
  assert((await id('detail').innerText()).includes('08:00–18:00'), 'Edición no guardada');
  assert((await id('detail').innerText()).includes('B02'), 'Falta origen');
  await page.setViewportSize({width:360,height:800});
  await page.goto(base+'/senales?tramo=19&lang=ca');
  await id('check').waitFor();
  await id('answer').selectOption('hours');
  await id('split').check();
  assert((await id('send').innerText()).includes('Desa'), 'Catalán');
  assert(await check(),'Desbordamiento en móvil');
  await page.screenshot({path:'signs-ca.png',fullPage:true});
  assert(errors.length===0, errors.join(' '));
  return 'OK · Señales · ES + CA · ' + (reader ? 'OCR' : 'manual');
}
