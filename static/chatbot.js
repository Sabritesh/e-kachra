// static/chatbot.js - FULLY WORKING: Send Button + Enter + Toggle + Q&A
const qa = {
  "what is e-Kachra": "E-Kachra is a platform to responsibly dispose of e-waste. We collect, recycle, and prevent pollution.",
  "how to schedule pickup": "Login → Click 'Book Pickup' → Fill the form → Submit. We’ll contact you!",
  "what’s your goal": "To reduce e-waste in landfills and promote safe recycling across India.",
  "who collects e-waste": "Our verified partners collect from your doorstep. All recyclers follow R2/ISO standards.",
  "how to contact you": "Email: support@eKachra.in | Call: +91 98765 43210",
  "hello": "Hi! I'm your E-Kachra assistant. How can I help?",
  "hi": "Hello! Ready to recycle?",
  "hey": "Hey there! Let's talk e-waste 🌍",
  "thanks": "You're welcome! Let's keep the planet green 🌿",
  "thank you": "Anytime! Go schedule a pickup!",
  "bye": "Bye! Thanks for caring about the environment 👋"
};

const fallback = "Sorry, I don't know that yet. Try asking: 'How to schedule pickup?' or 'What is E-Kachra?'";

document.addEventListener("DOMContentLoaded", () => {
  // Elements
  const floatBtn = document.getElementById("ai-button");
  const panel = document.getElementById("ai-panel");
  const closeBtn = document.getElementById("ai-close");
  const input = document.getElementById("ai-input");
  const sendBtn = document.getElementById("ai-send");
  const messages = document.getElementById("ai-messages");

  // Toggle Panel
  floatBtn.onclick = () => panel.classList.remove("hidden");
  closeBtn.onclick = () => panel.classList.add("hidden");

  // Add Message
  const addMessage = (text, type) => {
    const div = document.createElement("div");
    div.className = `msg ${type}`;
    div.textContent = text;
    messages.appendChild(div);
    messages.scrollTop = messages.scrollHeight;
  };

  // Get Answer
  const getAnswer = (q) => {
    const lower = q.toLowerCase().trim();
    for (const [key, value] of Object.entries(qa)) {
      if (lower.includes(key)) return value;
    }
    return fallback;
  };

  // Send Message Function
  const sendMessage = () => {
    const text = input.value.trim();
    if (!text) return;

    addMessage(text, "user");
    input.value = "";
    input.focus();

    // Typing indicator
    const typing = document.createElement("div");
    typing.className = "msg bot";
    typing.textContent = "typing...";
    typing.id = "typing-indicator";
    messages.appendChild(typing);
    messages.scrollTop = messages.scrollHeight;

    // Bot reply
    setTimeout(() => {
      typing.remove();
      addMessage(getAnswer(text), "bot");
    }, 600 + Math.random() * 500);
  };

  // Event Listeners
  sendBtn.onclick = sendMessage;  // ← THIS FIXES "nothing happens"
  
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  });

  // Welcome Message
  setTimeout(() => {
    addMessage("Hi! I'm your E-Kachra assistant. Ask me anything about recycling or pickups! ♻️", "bot");
  }, 800);
});