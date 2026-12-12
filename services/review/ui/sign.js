import { api, el, notice, showAddress } from './common.js';

const query = new URLSearchParams(location.search);
const ca = query.get('lang') === 'ca';
const tr = (es, cat) => ca ? cat : es;
const simulation = document.body.hasAttribute('data-simulation');
const segment = query.get('tramo') || '';
const path = '/senales?tramo=' + encodeURIComponent(segment) + '&lang=';
el('lang').href = path + tr('ca','es');
el('again').href = path + tr('es','ca');
if (ca) {
  document.documentElement.lang = 'ca';
  document.title = 'ParkAgent · Senyals';
  el('lang').textContent = 'ES';
  el('lang').setAttribute('aria-label','Castellano');
  for (const n of document.querySelectorAll('[data-ca]')) n.textContent = n.dataset.ca;
}
for (const [i, name] of tr(
  ['Lunes','Martes','Miércoles','Jueves','Viernes','Sábado','Domingo'],
  ['Dilluns','Dimarts','Dimecres','Dijous','Divendres','Dissabte','Diumenge']
).entries()) el('day').add(new Option(name, String(i)));

const readerMissing = tr(
  'Tesseract no está disponible. Introduce los datos a mano.',
  'Tesseract no està disponible. Introdueix les dades a mà.'
);
let version;
async function load() {
  const info = await api('sign?tramo=' + encodeURIComponent(segment));
  version = info.version;
  el('back').href = '/?tramo=' + info.segment;
  const place = el('place');
  showAddress(place, info.address);
  place.textContent = [place.textContent, info.area, 'ID ' + info.segment].filter(Boolean).join(' · ');
  el('date').value = el('date').max = info.today;
  el('stationary').checked = simulation;
  if (!info.reader) {
    el('upload').hidden = true;
    el('photoHint').hidden = true;
    el('status').textContent = readerMissing;
  }
  el('check').hidden = false;
}
load().catch(() => {
  el('place').textContent = tr(
    'Selecciona un tramo de calle en el mapa y abre «Comprobar señal».',
    'Selecciona un tram de carrer al mapa i obre «Comprova el senyal».'
  );
});

let suggestions = [], revision = 0, assisted = false;
function showHours() {
  el('times').hidden = el('times').disabled = el('answer').value !== 'hours';
  el('second').hidden = el('second').disabled = !el('split').checked;
}
el('answer').onchange = el('split').onchange = showHours;
el('check').oninput = (e) => {
  if (e.target !== el('reviewed')) el('reviewed').checked = false;
};
function clearImage() {
  ++revision;
  el('preview').width = el('preview').height = 0;
  el('photo').value = el('draft').textContent = el('status').textContent = '';
  for (const id of ['preview','draft','remove','use']) el(id).hidden = true;
  suggestions = [];
  el('send').disabled = false;
}
el('remove').onclick = clearImage;
window.addEventListener('pagehide', clearImage);

async function raster(file, seq) {
  if (!/^image\/(jpeg|png|webp|heic|heif)$/.test(file.type) || file.size > 12 * 1024 * 1024) {
    throw Error('format');
  }
  const image = await createImageBitmap(file);
  const c = el('preview');
  try {
    if (seq !== revision) return;
    const scale = Math.min(1, 1600 / Math.max(image.width, image.height));
    c.width = Math.round(image.width * scale);
    c.height = Math.round(image.height * scale);
    const ctx = c.getContext('2d');
    ctx.fillStyle = 'white';
    ctx.fillRect(0, 0, c.width, c.height);
    ctx.drawImage(image, 0, 0, c.width, c.height);
    c.hidden = false;
    const pixels = ctx.getImageData(0, 0, c.width, c.height).data;
    const data = new Uint8Array(4 + pixels.length / 4);
    const header = new DataView(data.buffer);
    header.setUint16(0,c.width);
    header.setUint16(2,c.height);
    for (let i=0; i<pixels.length; i+=4) {
      data[4 + i/4] = Math.round(.299*pixels[i] + .587*pixels[i+1] + .114*pixels[i+2]);
    }
    return data;
  } finally {
    image.close();
  }
}
el('photo').onchange = async () => {
  const file = el('photo').files[0];
  if (!file) return;
  clearImage();
  const seq = revision;
  el('remove').hidden = false;
  el('send').disabled = true;
  el('status').textContent = tr('Leyendo en este equipo…', 'Llegint en aquest equip…');
  try {
    const body = await raster(file,seq);
    if (seq !== revision) return;
    const response = await fetch('/api/sign-ocr', {
      method:'POST', headers:{'Content-Type':'application/octet-stream'}, body
    });
    const data = await response.json();
    if (seq !== revision) return;
    if (!response.ok) throw Error(data.error);
    el('draft').textContent = data.text;
    el('draft').hidden = false;
    suggestions = data.hours;
    el('use').hidden = !suggestions.length;
    const warning = {
      exception:tr('Hay una posible excepción. Revisa todo el texto.', 'Hi ha una possible excepció. Revisa tot el text.'),
      arrows:tr('Aparecen varias flechas. Revisa cada panel por separado.', 'Hi ha diverses fletxes. Revisa cada panell per separat.'),
      days:tr('Podrían ser días diferentes. Separa los horarios.', 'Podrien ser dies diferents. Separa els horaris.'),
      overlap:tr('Las franjas se solapan. Revisa los días y las horas.', 'Les franges se superposen. Revisa els dies i les hores.')
    }[data.warning];
    const arrow = {left:'←', right:'→', both:'↔'}[data.arrow_hint];
    const message = suggestions.length
      ? tr('Borrador. Comprueba las horas y el día.', 'Esborrany. Comprova les hores i el dia.')
      : warning || tr('Revisa el texto y escribe las horas a mano.', 'Revisa el text i escriu les hores a mà.');
    el('status').textContent = message + (arrow
      ? tr(' Posible flecha ', ' Possible fletxa ') + arrow + tr('. Confirma su sentido.', '. Confirma’n el sentit.')
      : '');
  } catch (e) {
    if (seq !== revision) return;
    el('status').textContent = ({
      noReader: readerMissing,
      busy: tr('Otra lectura en curso. Vuelve a intentarlo.', 'Hi ha una altra lectura en curs. Torna-ho a provar.'),
      format: tr('Usa una foto de hasta 12 MB en JPEG o PNG.', 'Utilitza una foto de fins a 12 MB en JPEG o PNG.')
    })[e.message] || tr(
      'No se pudo leer. Prueba otra foto de cerca o introduce los datos a mano.',
      'No s’ha pogut llegir. Prova una altra foto de prop o introdueix les dades a mà.'
    );
  } finally {
    if (seq === revision) el('send').disabled = false;
  }
};
const fields = ['start','end','start2','end2'];
el('use').onclick = () => {
  if (!suggestions.length) return;
  assisted = true;
  el('reviewed').checked = false;
  el('answer').value = 'hours';
  el('split').checked = suggestions.length === 4;
  fields.forEach((name, i) => { el(name).value = suggestions[i] || ''; });
  showHours();
  el('start').focus();
};
el('check').onsubmit = async (e) => {
  e.preventDefault();
  if (el('send').disabled) return;
  notice('');
  const n = el('answer').value === 'hours' ? (el('split').checked ? 4 : 2) : 0;
  const hours = fields.slice(0,n).map(id => el(id).value);
  if (hours.some((v,i) => i > 0 && v <= hours[i-1])) {
    notice(tr('Comprueba el orden de las horas.', 'Comprova l’ordre de les hores.'), true);
    return;
  }
  const body = {segment, version, hours, method: assisted && n ? 'ocr' : 'manual',
    reviewed:el('reviewed').checked, stationary:el('stationary').checked};
  for (const id of ['side','arrow','day','date','answer']) body[id] = el(id).value;
  el('send').disabled = true;
  try {
    const data = await api('sign', body);
    clearImage();
    el('check').reset();
    el('check').hidden = true;
    el('detail').href = '/revision#' + encodeURIComponent(data.id);
    el('comparison').textContent = ({
      same_hours: tr('Coinciden las franjas de ese día.', 'Coincideixen les franges d’aquest dia.'),
      different: tr('Las franjas de ese día difieren.', 'Les franges d’aquest dia difereixen.')
    })[data.comparison] || tr('Falta información para comparar.', 'Falta informació per comparar.');
    el('done').hidden = false;
    el('done').focus();
  } catch(e) {
    el('send').disabled = false;
    notice(e.message === 'stale'
      ? tr('El inventario ha cambiado. Recarga el tramo.', 'L’inventari ha canviat. Torna a carregar el tram.')
      : tr('Comprueba los datos y vuelve a intentarlo.', 'Comprova les dades i torna-ho a provar.'), true);
  }
};
