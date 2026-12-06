const form = document.getElementById('assistant-form');
const transcript = document.getElementById('assistant-result');
const question = document.getElementById('assistant-question');
const sendButton = form.querySelector('button[type="submit"]');

function addMessage(text, role) {
  const bubble = document.createElement('div');
  bubble.className = `assistant-message assistant-message--${role}`;
  const label = document.createElement('strong');
  label.textContent = role === 'user' ? 'Vous / You' : 'Assistant';
  const body = document.createElement('p');
  body.textContent = text;
  bubble.append(label, body);
  transcript.appendChild(bubble);
  transcript.scrollTop = transcript.scrollHeight;
  return body;
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const message = question.value.trim();
  if (!message || sendButton.disabled) return;
  const data = new FormData(form);
  data.set('message', message);
  addMessage(message, 'user');
  question.value = '';
  sendButton.disabled = true;
  const reply = addMessage(data.get('language') === 'en' ? 'Searching…' : 'Recherche…', 'assistant');
  try {
    const response = await fetch(form.action, {method: 'POST', body: data, credentials: 'same-origin'});
    const result = await response.json();
    reply.textContent = result.answer || result.error || 'Une erreur est survenue.';
    if (result.url) {
      const link = document.createElement('a');
      link.href = result.url;
      link.textContent = data.get('language') === 'en' ? ' Read the source' : ' Voir la source';
      reply.appendChild(link);
    }
  } catch (_) {
    reply.textContent = data.get('language') === 'en' ? 'The service is unavailable. Please try again.' : 'Le service est indisponible. Réessayez.';
  } finally {
    sendButton.disabled = false;
    transcript.scrollTop = transcript.scrollHeight;
    question.focus();
  }
});
