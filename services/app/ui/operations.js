import { el, api, add, stamp, date, notice, error } from '/common.js';
const reasons = {
  coverage: 'Falta de cobertura',
  incident: 'Incidencia en revisión',
  obsolete: 'Datos obsoletos',
  reviewed: 'Datos revisados',
};
let current;
function state() {
  const enabling = current.paused.includes(el('area').value);
  const select = el('reason');
  select.replaceChildren(new Option('Selecciona el motivo', ''));
  for (const [key, text] of Object.entries(reasons))
    if ((key === 'reviewed') === enabling) select.add(new Option(text, key));
  el('submit').textContent = enabling ? 'Reactivar barrio' : 'Suspender barrio';
  el('submit').disabled = true;
}
function render(data) {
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
        a.area +
          ' · ' +
          a.count +
          ' tramos · ' +
          a.parks +
          ' fichas' +
          (data.paused.includes(a.area) ? ' · Suspendido' : ''),
        a.area,
      ),
    );
  if (before) area.value = before;
  state();
  const p = data.parking;
  el('parking').textContent =
    p.inventory +
    ' fichas B11 · ' +
    p.public +
    ' de acceso general para coches · ' +
    p.rotation +
    ' con indicio de rotación · ' +
    p.entries +
    ' entradas publicadas (' +
    p.located +
    ' con punto de dirección) · ' +
    p.prices +
    ' con tarifa de turismo · ' +
    p.issues +
    ' discrepancias.';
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
el('area').onchange = state;
el('reason').onchange = () => (el('submit').disabled = !el('reason').value);
el('coverage').onsubmit = async (e) => {
  e.preventDefault();
  const area = el('area').value,
    enabled = current.paused.includes(area),
    reason = el('reason').value;
  if (!confirm((enabled ? '¿Reactivar ' : '¿Suspender ') + area + ' en la consulta de aparcamiento?'))
    return;
  el('submit').disabled = true;
  try {
    render(await api('area', { area, enabled, reason }));
    notice(
      area + (enabled ? ' vuelve a aparecer en las búsquedas.' : ' queda fuera de las búsquedas.'),
    );
  } catch (e) {
    error(e);
    api('operations').then(render).catch(error);
  }
};
api('operations').then(render).catch(error);
