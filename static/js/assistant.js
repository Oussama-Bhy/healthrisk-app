const form = document.getElementById('assistant-form');
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const output = document.getElementById('assistant-result');
  output.textContent = 'Recherche…';
  try {
    const response = await fetch(form.action, {method: 'POST', body: new FormData(form), credentials: 'same-origin'});
    const data = await response.json();
    output.textContent = data.answer || data.error || 'Une erreur est survenue.';
    if (data.url) {
      const link = document.createElement('a');
      link.href = data.url; link.textContent = ' En savoir plus';
      output.appendChild(link);
    }
  } catch (_) { output.textContent = 'Le service est indisponible. Réessayez.'; }
});
