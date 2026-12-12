// A calendar entry works without a backend, push subscription or location history.
const actions = {
  ticket: ['Sacar tique', 'Treure tiquet'],
  validate: ['Validar la operación', 'Validar l’operació'],
  move: ['Retirar el vehículo', 'Retirar el vehicle'],
  pay: ['Pagar', 'Pagar'],
  permit: ['Acreditar permiso', 'Acreditar permís'],
  check: ['Revisar la señal', 'Revisar el senyal'],
};

export function actionLabel(action, ca) {
  const phrase = (actions[action.kind] || actions.check)[Number(ca)];
  if (!action.conditional || action.kind === 'check') return phrase;
  return (ca ? 'Confirma si cal ' : 'Confirma si debes ') + phrase.toLowerCase();
}

// Arrival instructions are displayed in the detail. For a parked car we want
// the first upcoming action, excluding arrival and the checkout minute itself.
export function nextAction(quote, arrival, now) {
  const start = Date.parse(quote.timing?.parts?.[0]?.start || arrival);
  const end = Date.parse(quote.end);
  const candidates = [
    quote.first_action,
    quote.deadline,
    ...(quote.timing?.parts || []).map((p) => p.action),
  ].filter((a) => a && Object.hasOwn(actions, a.kind));
  return (
    candidates
      .map((a) => ({ at: Date.parse(a.at), kind: a.kind, conditional: !!a.conditional }))
      .filter((a) => a.at > start && a.at > now && a.at < end)
      .sort((a, b) => a.at - b.at)[0] || null
  );
}

export function due(session, now) {
  const change = session.change;
  if (
    change &&
    !session.changeNotified &&
    change.at < session.end &&
    change.at > now &&
    change.at - now <= session.margin * 60000
  )
    return 'change';
  if (!session.notified && session.end - now <= session.margin * 60000) return 'end';
  return null;
}
const utc = (ms) => new Date(ms).toISOString().replace(/[-:]/g, '').split('.')[0] + 'Z';
export function calendar(session, now, ca) {
  const events = [['end', session.end, ca ? 'Sortida prevista' : 'Salida prevista']];
  if (session.change?.at > now && session.change.at < session.end)
    events.unshift(['change', session.change.at, actionLabel(session.change, ca)]);
  const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//ParkAgent//ES', 'CALSCALE:GREGORIAN'];
  for (const [kind, time, label] of events) {
    if (time <= now) continue;
    lines.push(
      'BEGIN:VEVENT',
      'UID:' + kind + '-' + time + '@parkagent.local',
      'DTSTAMP:' + utc(now),
      'DTSTART:' + utc(time),
      'DTEND:' + utc(time + 60000),
      'SUMMARY:ParkAgent · ' + label,
      'BEGIN:VALARM',
      'ACTION:DISPLAY',
      'DESCRIPTION:ParkAgent · ' + label,
      'TRIGGER:-PT' + Math.min(session.margin, Math.max(0, Math.floor((time - now) / 60000))) + 'M',
      'END:VALARM',
      'END:VEVENT',
    );
  }
  return lines.concat('END:VCALENDAR', '').join('\r\n');
}
