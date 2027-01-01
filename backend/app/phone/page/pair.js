// The page a phone without a key gets (PH1, ADR 0320): the code, for a key in a cookie that no
// script can read.
const form = document.getElementById('form');
const code = document.getElementById('code');
const said = document.getElementById('said');

// Opened from another app (the camera), the browser may hold the key back from the first page:
// asked from here, it sends it.
fetch('/api/health').then(
  (answer) => {
    if (answer.ok) enter();
  },
  () => undefined,
);

function enter() {
  localStorage.setItem('chartlab.phone', '1'); // the app reads it: store/onPhone.ts
  location.replace('/');
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  said.textContent = '';
  const digits = code.value.replace(/\D/g, '');
  if (digits.length !== 8) {
    said.textContent = 'The code has eight digits.';
    return;
  }
  let answer;
  try {
    answer = await fetch('/pair', { method: 'POST', body: digits });
  } catch {
    said.textContent = 'The computer does not answer. Is it on, with ChartLab running?';
    return;
  }
  if (answer.ok) {
    enter();
    return;
  }
  code.value = '';
  code.focus();
  said.textContent =
    'That code does not open ChartLab. It may have ended: press Show a code again on the computer.';
});
