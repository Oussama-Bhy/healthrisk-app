(() => {
  const factor = document.getElementById('factor');
  const input = document.getElementById('value');
  const hint = document.getElementById('simulation-range');
  if (!factor || !input || !hint) return;
  function updateRange() {
    const option = factor.selectedOptions[0];
    if (!option) return;
    const {min, max, unit} = option.dataset;
    input.min = min;
    input.max = max;
    input.placeholder = `${min} – ${max}${unit ? ` ${unit}` : ''}`;
    hint.textContent = `Valeurs acceptées : ${min} à ${max}${unit ? ` ${unit}` : ''}.`;
  }
  factor.addEventListener('change', updateRange);
  updateRange();
})();
