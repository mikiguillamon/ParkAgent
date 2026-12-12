import { add, api } from '/common.js';
import { tr, t } from './text.js';

// No database, storage, automatic comparison or reuse of a typed tariff.
export function calculator(root, params, euro) {
  const form = add(root, 'form', '', 'calculator');
  add(
    form,
    'p',
    tr(
      'Usa el precio del cartel para tu vehículo. Este cálculo privado no cambia la tarifa ni las demás opciones.',
      'Fes servir el preu del cartell per al teu vehicle. Aquest càlcul privat no canvia la tarifa ni les altres opcions.',
    ),
  );
  const inputs = add(form, 'div', '', 'dates row');
  function field(key, label, value, example, amount = false) {
    const box = add(add(inputs, 'label', label), 'input');
    box.name = key;
    box.placeholder = example;
    box.value = value;
    box.required = key !== 'cap';
    box.inputMode = amount ? 'decimal' : 'numeric';
    box.maxLength = amount ? 11 : 4;
    box.autocomplete = 'off';
  }
  field('amount', tr('€ por fracción', '€ per fracció'), '', '0,051234', true);
  field('fraction', tr('Minutos por fracción', 'Minuts per fracció'), '1', '15');
  field('minimum', tr('Mínimo en min', 'Mínim en min'), '0', '30');
  field('cap', tr('Tope diario en €', 'Topall diari en €'), '', tr('Sin tope', 'Sense topall'), true);
  add(
    form,
    'small',
    tr(
      'Se cobra cada fracción iniciada. Si indicas un tope, cada día se calcula por separado desde medianoche.',
      'Es cobra cada fracció iniciada. Si indiques un topall, cada dia es calcula per separat des de mitjanit.',
    ),
  );
  add(form, 'button', tr('Calcular mi estancia', 'Calcula la meva estada'), 'wide');
  const output = add(form, 'div');
  output.setAttribute('role', 'status');
  let generation = 0;
  form.oninput = () => {
    generation++;
    output.replaceChildren();
  };
  form.onsubmit = async (event) => {
    event.preventDefault();
    form.oninput();
    const id = generation;
    try {
      const answer = await api('calculator', {
        start: params.start,
        end: params.end,
        ...Object.fromEntries(new FormData(form)),
      });
      if (generation !== id) return;
      add(output, 'strong', tr('Mi cálculo', 'El meu càlcul') + ' · ' + euro(answer.cents));
      for (const row of answer.parts) {
        const date = row.start.slice(0, 10).split('-').reverse().join('/');
        add(
          output,
          'small',
          date +
            ' · ' +
            row.minutes +
            ' min · ' +
            row.units +
            ' × ' +
            form.elements.amount.value +
            ' € → ' +
            row.euros.replace('.', ',') +
            ' €',
        );
      }
    } catch (error) {
      if (generation === id)
        output.textContent = t(error.message === 'invalidPrice' ? 'invalidPrice' : 'error');
    }
  };
}
