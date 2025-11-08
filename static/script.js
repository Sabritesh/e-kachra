// Floating AI Toggle
document.getElementById('ai-button').addEventListener('click', () => {
  document.getElementById('ai-panel').classList.toggle('hidden');
});
document.getElementById('ai-close').addEventListener('click', () => {
  document.getElementById('ai-panel').classList.add('hidden');
});

// Add Message Function
function addMessage(text, sender) {
  const div = document.createElement('div');
  div.classList.add('msg', sender);
  div.textContent = text;
  document.getElementById('ai-messages').appendChild(div);
  div.scrollIntoView({ behavior: 'smooth' });
}

// Send Message Function
function sendMessage() {
  const input = document.getElementById('ai-input');
  const msg = input.value.trim();
  if (!msg) return;

  addMessage(msg, 'user');
  input.value = '';

}

// Trigger Send on Button Click OR Enter Key
document.getElementById('ai-send').addEventListener('click', sendMessage);
document.getElementById('ai-input').addEventListener('keypress', (e) => {
  if (e.key === 'Enter') {
    sendMessage();
  }
});
