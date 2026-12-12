import { el, api, add, stamp, date, notice, error, setupMenu } from '/common.js';
setupMenu();
const reasons = {
  coverage: 'Falta de cobertura',
  incident: 'Incidencia en revisión',
  obsolete: 'Datos obsoletos',
  reviewed: 'Datos revisados',
};
let current;
const counts = (area) => area.count + ' tramos · ' + area.parks + ' fichas';
function state() {
  const enabling = current.paused.includes(el('area').value);
  const area = current.areas[el('area').selectedIndex];
  // Keep the open list comparable and the selected name legible on a phone.
  for (const option of el('area').options) {
    if (option.selected) option.label = option.value;
    else option.removeAttribute('label');
  }
  el('areaInfo').textContent = area ? (enabling ? 'Suspendido · ' : '') + counts(area) : '';
  const select = el('reason');
  select.replaceChildren(new Option('Selecciona el motivo', ''));
  for (const [key, text] of Object.entries(reasons))
    if ((key === 'reviewed') === enabling) select.add(new Option(text, key));
  el('submit').textContent = enabling ? 'Reactivar barrio' : 'Suspender barrio';
  el('submit').disabled = true;
}
function health(job) {
  const box = el('health');
  box.replaceChildren();
  const states = {
    pending: 'Aún no se ha ejecutado la actualización en esta base.',
    running: 'Comprobación en curso',
    activated: 'Nuevo inventario activo',
    unchanged: 'Sin cambios en los datos',
    failed: 'Actualización fallida. Comprueba el último corte activo.',
  };
  add(box, 'strong', states[job.status] || job.status);
  if (!job.started) return;
  if (job.status === 'running' && Date.now() - Date.parse(job.started) > 1800000)
    add(box, 'p', 'El proceso lleva más de 30 minutos. Comprueba si se interrumpió.', 'note');
  add(box, 'p', 'Último intento · ' + stamp(job.started) + (job.weekly ? ' · Completo' : ' · Ordinario'));
  if (job.error) add(box, 'p', job.stage + ' · ' + job.error, 'note');
  for (const [label, field, hours] of [
    ['CSV de AREA, festivos, DUM, zonas y obras', 'success', 36],
    ['Histórico de AREA, señales y reservas', 'weekly_ok', 192],
    ['Parkings B11', job.b11_ok || job.b11_pending ? 'b11_ok' : 'weekly_ok', 192],
  ]) {
    const at = job[field];
    const delayed = !at || Date.now() - Date.parse(at) > hours * 3600000;
    add(box, 'p', label + ' · ' + (at ? stamp(at) : 'Sin verificar') + (delayed ? ' · Pendiente' : ''), delayed ? 'note' : '');
  }
  if (job.b11_pending)
    add(box, 'p', 'B11 no respondió. Se conserva el inventario anterior y se reintentará en el siguiente ciclo.', 'note');
  for (const [code, row] of Object.entries(job.regional || {})) {
    const place = { GIR: 'Girona', VGO: 'Vigo', AMB: 'AMB' }[code] || code;
    if (row.status === 'failed') {
      add(box, 'p', place + ' · ' + row.error + ' Se reintentará en el siguiente ciclo.', 'note');
    } else {
      add(box, 'p', place + ' · ' + stamp(row.retrieved_at) + ' · ' + row.records +
        ' registros y ' + row.changes + ' cambios para revisar.', row.changes ? 'note' : '');
    }
  }
  const checks = job.checks;
  if (checks) {
    const { B01, B02, B03 } = checks.area_rows;
    const changes = Object.values(checks.area_changes).reduce((a, b) => a + b, 0);
    add(box, 'p', 'AREA · ' + B01 + ' filas de tramos, ' + B02 + ' horarios y ' + B03 +
      ' tarifas. Diferencias con los CSV actuales · ' + changes + '.', changes ? 'note' : '');
    if (checks.pending_period)
      add(box, 'p', 'Trimestre pendiente de revisión · ' + checks.pending_period, 'note');
    if (checks.partial_periods?.length)
      add(box, 'p', 'Publicación trimestral incompleta · ' + checks.partial_periods.join(', '), 'note');
    if (checks.affected)
      add(box, 'p', checks.affected + ' tramos con cambios en revisión.', 'note');
    const tax = {
      match: 'El PDF de Hacienda coincide con el revisado.',
      changed: 'Ha cambiado el PDF de Hacienda. Consulta el expediente en Revisión.',
      unavailable: 'No se pudo contrastar el PDF de Hacienda.',
    };
    if (checks.fiscal)
      add(box, 'p', 'Ordenanza 3.12 · ' + tax[checks.fiscal], checks.fiscal === 'match' ? '' : 'note');
    const days = checks.holiday_conflicts;
    add(box, 'p', checks.holidays + ' festivos publicados. ' + (days.length ?
      'Contrasta estas fechas en Revisión · ' + days.map(date).join(', ') : 'Sin diferencias en los años revisados.'), days.length ? 'note' : '');
    add(box, 'p', checks.sign_segments + ' tramos con señales cercanas y ' + checks.lots +
      ' líneas de estacionamiento libre en el inventario.');
  }
  if (job.observed) add(box, 'p', 'Día observado en DUM · ' + date(job.observed));
  if (job.intersections != null)
    add(box, 'p', job.intersections + ' cruces con obras en revisión. El cruce no confirma una prohibición.');
}

function render(data) {
  health(data.updates);
  el('coverage').querySelector('fieldset').disabled = false;
  const area = el('area'),
    before = area.value;
  current = data;
  el('version').textContent = 'Barcelona · Corte ' + data.imports[0].version.slice(0, 12);
  el('paused').textContent = data.paused.length
    ? 'En suspensión · ' + data.paused.join(', ')
    : 'Ningún barrio suspendido.';
  area.replaceChildren();
  for (const a of data.areas)
    area.add(
      new Option(
        a.area + (data.paused.includes(a.area) ? ' · Suspendido' : '') + ' · ' + counts(a),
        a.area,
      ),
    );
  if (before && data.areas.some((a) => a.area === before)) area.value = before;
  state();
  const p = data.parking;
  const inventory = el('parking');
  inventory.replaceChildren();
  for (const [value, label] of [
    [p.inventory, 'fichas B11'],
    [p.public, 'de acceso general para coches'],
    [p.rotation, 'con indicio de rotación'],
    [p.entries, 'entradas publicadas (' + p.located + ' con punto de dirección)'],
    [p.prices, 'con tarifa de turismo'],
    [p.issues, 'discrepancias'],
  ]) {
    const item = add(inventory, 'li');
    add(item, 'strong', value);
    add(item, 'span', label);
  }
  const h = el('history');
  h.replaceChildren();
  if (!data.history.length) add(h, 'p', 'Aún no se han modificado los barrios.');
  for (const row of data.history) {
    const p = add(h, 'p');
    add(p, 'strong', row.area + ' · ' + (row.enabled ? 'Reactivado' : 'Suspendido'));
    add(p, 'small', stamp(row.at) + ' · ' + reasons[row.reason] + ' · ' + row.version.slice(0, 12));
  }
  const imports = el('imports');
  imports.replaceChildren();
  for (const row of data.imports) {
    const details = add(imports, 'details');
    add(details, 'summary', row.version.slice(0, 12) + ' · Importado el ' + stamp(row.recorded));
    add(
      details,
      'p',
      'Observación DUM · ' + date(row.observed) + ' · Descarga · ' + stamp(row.retrieved),
    );
    add(details, 'small', 'Versión · ' + row.version);
    add(details, 'small', 'Huella del inventario · ' + row.digest);
  }
}
el('area').onchange = () => {
  state();
  notice('');
};
el('reason').onchange = () => (el('submit').disabled = !el('reason').value);
el('coverage').onsubmit = async (e) => {
  e.preventDefault();
  if (el('submit').matches(':disabled')) return;
  const area = el('area').value,
    enabled = current.paused.includes(area),
    reason = el('reason').value;
  if (!confirm((enabled ? '¿Reactivar ' : '¿Suspender ') + area + ' en la consulta de aparcamiento?'))
    return;
  el('coverage').querySelector('fieldset').disabled = true;
  try {
    render(await api('area', { area, enabled, reason }));
    notice(
      area + (enabled ? ' vuelve a aparecer en las búsquedas.' : ' queda fuera de las búsquedas.'),
    );
  } catch (e) {
    error(e);
    reload();
  }
};
async function reload() {
  try {
    render(await api('operations'));
  } catch {
    el('health').textContent = 'No se pudo consultar la cobertura. ';
    add(el('health'), 'button', 'Reintentar').onclick = () => {
      el('health').textContent = 'Cargando el estado de las fuentes…';
      reload();
    };
  }
}
reload();
