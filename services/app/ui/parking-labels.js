import { excluded, hasTotal, priceBasis } from './choices.js';

const euros = ['es-ES', 'ca-ES'].map(
  (locale) => new Intl.NumberFormat(locale, { style: 'currency', currency: 'EUR' }),
);
const positive = (n) => Number.isSafeInteger(n) && n > 0;
const year = (value) =>
  (typeof value === 'string' || Number.isInteger(value)) && /^(?:19|20)\d{2}$/.test(value);

function money(cents, ca) {
  // Decimal input preserves the last cent even for large safe integers.
  const digits = String(cents).padStart(3, '0');
  return euros[ca ? 1 : 0].format(digits.slice(0, -2) + '.' + digits.slice(-2));
}

// Labels only. The server decides which spending scenarios apply to the stay.
export function parkingLabel(s, ca, cityYear) {
  const q = s?.quote;
  if (s?.zone !== 'P' || !q || excluded(q) || q.entry === false || q.exit === false) return null;

  if (hasTotal(s) && q.cents > 0) {
    const basis = priceBasis(s);
    const kind = 'total';
    const amount = (basis ? '' : '≈ ') + money(q.cents, ca);
    if (basis === 'publishedHour')
      return { kind, amount, caption: 'Hora publicada', marker: '1 h' };
    const caption = basis ? 'Total' : ca ? 'Estimat' : 'Estimado';
    return { kind, amount, caption, marker: caption };
  }

  const b = q.budget;
  if (
    !b ||
    q.cents != null ||
    q.alerts?.length ||
    q.review ||
    q.state === 'conflict' ||
    s.conflict ||
    s.work
  )
    return null;
  const { kind } = b;
  if (kind === 'city') {
    if (!positive(b.low) || !positive(b.high) || b.high < b.low) return null;
    const reference = b.year ?? cityYear;
    const range = ca ? 'Rang BCN' : 'Rango BCN';
    return {
      kind,
      amount: money(b.low, ca).replace(/\s*€$/, '') + '–' + money(b.high, ca),
      caption: year(reference) ? range + ' · ' + reference : range,
    };
  }

  if (!positive(b.amount) || s.rotation === false) return null;
  const amount = '≈ ' + money(b.amount, ca);
  if (kind === 'record' && year(b.year))
    return {
      kind,
      amount,
      caption: (ca ? 'Estimació · Fitxa ' : 'Estimación · Ficha ') + b.year,
      marker: 'Est. ' + b.year,
    };
  if (kind === 'ceiling' && typeof b.group === 'string' && b.group.trim())
    return {
      kind,
      amount,
      caption: (ca ? 'Màx. estimat · ' : 'Máx. estimado · ') + b.group,
      marker: (ca ? 'Màx. ' : 'Máx. ') + b.group,
    };
  return null;
}
