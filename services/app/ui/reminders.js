// A calendar entry works without a backend, push subscription or location history.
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
    events.unshift(['change', session.change.at, ca ? 'Revisa el senyal' : 'Revisa la señal']);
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
