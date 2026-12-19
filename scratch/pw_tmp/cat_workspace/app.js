function runDemo() {
  const out = document.getElementById('output');
  const now = new Date().toLocaleTimeString();
  out.textContent = `[${now}] ✓ Fatty CAT IDE Live Preview active!
CAT CLI integrated & running.`;
}
