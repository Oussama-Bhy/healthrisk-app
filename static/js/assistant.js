const form = document.getElementById('assistant-form');
const transcript = document.getElementById('assistant-result');
const question = document.getElementById('assistant-question');
const sendButton = form.querySelector('button[type="submit"]');
const conversation = [];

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
  data.set('history', JSON.stringify(conversation.slice(-6)));
  addMessage(message, 'user');
  question.value = '';
  sendButton.disabled = true;
  const reply = addMessage('Recherche / Searching…', 'assistant');
  try {
    const response = await fetch(form.action, {method: 'POST', body: data, credentials: 'same-origin'});
    const result = await response.json();
    reply.textContent = result.answer || result.error || 'Une erreur est survenue.';
    if (result.answer) {
      conversation.push({role: 'user', content: message}, {role: 'assistant', content: result.answer});
    }
    if (result.url) {
      const link = document.createElement('a');
      link.href = result.url;
      link.textContent = result.language === 'en' ? ' Read the source' : ' Voir la source';
      reply.appendChild(link);
    }
  } catch (_) {
    reply.textContent = 'Service indisponible / Service unavailable. Réessayez / Please try again.';
  } finally {
    sendButton.disabled = false;
    transcript.scrollTop = transcript.scrollHeight;
    question.focus();
  }
});
