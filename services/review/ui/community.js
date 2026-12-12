import {
  el,
  api,
  add,
  stamp,
  notice,
  error as showError,
  states,
  answers,
  reports,
  describe,
  sides,
} from './common.js';
import { tr, ca, save, t } from '/text.js';
const days = {
  lunes: 'dilluns',
  martes: 'dimarts',
  miércoles: 'dimecres',
  jueves: 'dijous',
  viernes: 'divendres',
  sábado: 'dissabte',
  domingo: 'diumenge',
};
const day = (d) => tr(d, days[d] || d);
const prompt = tr(
  'Busca una comprobación por calle, barrio o tramo',
  'Cerca una comprovació per carrer, barri o tram',
);
el('prompt').textContent = prompt;
if (ca) {
  document.documentElement.lang = 'ca';
  document.title = 'ParkAgent · Comunitat local';
  for (const item of document.querySelectorAll('[data-ca]'))
    item.firstChild.nodeValue = item.dataset.ca;
  el('query').placeholder = 'Ex. Pau Claris, 166 o 8999';
  Object.assign(answers, {
    hours: 'Indica hores',
    absent: 'Aquest dia no apareix',
    unclear: 'No es pot interpretar',
    missing: 'Falta el senyal',
    temporary: 'Hi ha una restricció temporal',
  });
  Object.assign(reports, {
    temporary: 'Restricció temporal o obres',
    missing: 'Falta el senyal',
    side: 'Costat incorrecte',
    space: 'Plaça inexistent',
    schedule: 'Horari diferent',
    tariff: 'Tarifa diferent',
  });
  Object.assign(states, {
    open: 'Pendent',
    checking: 'En revisió',
    field: 'Al carrer',
    archived: 'Arxivat',
  });
  Object.assign(sides, { even: 'Parells', odd: 'Senars', unknown: 'Vorera sense identificar' });
}
el('lang').textContent = ca ? 'CA' : 'ES';
el('lang').title = ca ? 'Castellano' : 'Català';
el('lang').onclick = () =>
  save('lang', ca ? 'es' : 'ca') ? location.reload() : notice(t('storage'), true);
function error(e) {
  if (!ca) {
    showError(e);
    return;
  }
  const messages = {
    'Comprueba las horas y su orden': 'Comprova les hores i l’ordre',
    'Límite de cinco aportaciones en 24 horas': 'Límit de cinc aportacions en 24 hores',
    'Ya has respondido a esta comprobación': 'Ja has respost aquesta comprovació',
    'La pregunta ha cambiado o ha caducado': 'La pregunta ha canviat o ha caducat',
    'Aportación no disponible': 'Aportació no disponible',
  };
  notice(
    messages[e.message] || 'No s’ha pogut completar l’operació. Revisa les dades i torna-ho a provar.',
    true,
  );
}
let mode = 'tasks',
  selected,
  sequence = 0;
function choose(row) {
  selected = row;
  notice('');
  el('response').hidden = false;
  el('find').hidden = true;
  el('location').textContent = [
    row.area,
    (row.segment.startsWith('P-') ? t('P') : t('segment')) + ' ' + row.segment,
  ]
    .filter(Boolean)
    .join(' · ');
  el('address').textContent = row.address;
  el('observation').reset();
  const parking = row.segment.startsWith('P-');
  el('side').hidden = document.querySelector('label[for="side"]').hidden = parking;
  if (parking) el('side').value = 'unknown';
  el('question').textContent =
    mode === 'tasks'
      ? tr(
          '¿Qué indica la señal de carga y descarga para el ',
          'Què indica el senyal de càrrega i descàrrega per al ',
        ) +
        day(row.day) +
        '?'
      : tr('¿Qué cambio observas?', 'Quin canvi observes?');
  el('kind').replaceChildren(new Option(tr('Elige una opción', 'Tria una opció'), ''));
  for (const [key, text] of Object.entries(mode === 'tasks' ? answers : reports))
    if (!parking || key !== 'side') el('kind').add(new Option(text, key));
  times();
  el('response').scrollIntoView({ block: 'nearest' });
}
function times() {
  const needed = el('kind').value === 'hours';
  el('times').hidden = !needed;
  el('second').hidden = !el('split').checked;
  for (const id of ['start', 'end', 'start2', 'end2']) {
    el(id).required = needed && (!id.endsWith('2') || el('split').checked);
  }
}
el('kind').onchange = el('split').onchange = times;
el('cancel').onclick = () => {
  el('response').hidden = true;
  el('find').hidden = false;
  notice('');
};
async function search() {
  const seq = ++sequence,
    query = el('query').value.trim(),
    list = el('results');
  list.replaceChildren();
  notice('');
  const rows = await api((mode === 'tasks' ? 'tasks' : 'places') + '?q=' + encodeURIComponent(query));
  if (seq !== sequence) return;
  if (!rows.length)
    add(
      list,
      'p',
      mode === 'tasks'
        ? tr(
            'No hay comprobaciones pendientes para ti en esta zona. Si has visto un cambio, puedes avisar por iniciativa propia.',
            'No hi ha comprovacions pendents per a tu en aquesta zona. Si has vist un canvi, pots avisar per iniciativa pròpia.',
          )
        : tr(
            'No se encontró el tramo. Prueba con la calle sin número o su ID.',
            'No s’ha trobat el tram. Prova amb el carrer sense número o el seu ID.',
          ),
    );
  for (const row of rows) {
    const b = add(list, 'button', '', 'place');
    add(b, 'strong', row.address);
    add(
      b,
      'small',
      [
        row.area,
        (row.segment.startsWith('P-') ? t('P') : t('segment')) + ' ' + row.segment,
        mode === 'tasks' ? tr('Horario del ', 'Horari del ') + day(row.day) : '',
      ]
        .filter(Boolean)
        .join(' · '),
    );
    b.onclick = () => choose(row);
  }
}
el('searchForm').onsubmit = (e) => {
  e.preventDefault();
  search().catch(error);
};
async function receipts() {
  const box = el('receipts');
  box.replaceChildren();
  const rows = await api('mine');
  if (!rows.length)
    add(
      box,
      'p',
      tr(
        'No tienes aportaciones activas en este navegador.',
        'No tens aportacions actives en aquest navegador.',
      ),
      'panel',
    );
  for (const r of rows) {
    const p = add(box, 'article', '', 'panel');
    add(
      p,
      'span',
      r.current_generation === r.generation
        ? states[r.state]
        : tr('Versión anterior', 'Versió anterior'),
      'badge',
    );
    add(p, 'h2', r.address);
    add(
      p,
      'p',
      tr(r.label, r.label === 'Horario' ? 'Horari' : 'Avís') +
        ' · ' +
        describe(r).replace(' y ', tr(' y ', ' i ')),
    );
    add(
      p,
      'small',
      tr('Observación del ', 'Observació del ') +
        stamp(r.observed) +
        ' · Caduca el ' +
        stamp(r.expires),
    );
    const b = add(p, 'button', tr('Retirar aportación', 'Retira l’aportació'), 'subtle');
    b.onclick = async () => {
      if (
        !confirm(
          tr(
            '¿Retirar esta observación del registro local?',
            'Vols retirar aquesta observació del registre local?',
          ),
        )
      )
        return;
      try {
        await api('withdraw', { token: r.token });
        await receipts();
        notice(tr('Aportación retirada.', 'Aportació retirada.'));
      } catch (e) {
        error(e);
      }
    };
  }
}
function tab(key) {
  ++sequence;
  mode = key;
  notice('');
  for (const b of document.querySelectorAll('nav button'))
    b.setAttribute('aria-pressed', String(b.id === key));
  el('response').hidden = true;
  el('find').hidden = mode === 'mine';
  el('receipts').hidden = mode !== 'mine';
  el('prompt').textContent =
    mode === 'tasks' ? prompt : tr('Busca calle, parking o ID', 'Cerca carrer, pàrquing o ID');
  el('results').replaceChildren();
  if (mode === 'mine') receipts().catch(error);
  else if (el('query').value) search().catch(error);
}
for (const button of document.querySelectorAll('nav button')) button.onclick = () => tab(button.id);
el('observation').onsubmit = async (e) => {
  e.preventDefault();
  el('send').disabled = true;
  const base = { side: el('side').value, stationary: el('stopped').checked };
  const value = el('kind').value;
  const hours =
    value === 'hours'
      ? ['start', 'end', 'start2', 'end2'].filter((id) => el(id).required).map((id) => el(id).value)
      : [];
  try {
    if (mode === 'tasks')
      await api('answer', {
        ...base,
        id: selected.id,
        generation: selected.generation,
        answer: value,
        hours,
      });
    else await api('report', { ...base, segment: selected.segment, kind: value });
    tab('mine');
    notice(
      tr(
        'Guardado en este equipo para revisión. La regulación sigue sin confirmar.',
        'Desat en aquest equip per revisar-lo. La regulació segueix sense confirmar.',
      ),
    );
  } catch (e) {
    error(e);
  } finally {
    el('send').disabled = false;
  }
};
const link = new URLSearchParams(location.search);
if (link.has('tramo')) {
  el('query').value = link.get('tramo');
  if (/^(P-)?\d+$/.test(el('query').value)) el('home').href = '/?tramo=' + el('query').value;
  tab(link.has('aviso') ? 'report' : 'tasks');
}
