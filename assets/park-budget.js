(() => {
  const panel = document.getElementById('park-budget');
  if (!panel) return;
  const inputs = [...panel.querySelectorAll('input')];
  const output = panel.querySelector('output');
  const usd = new Intl.NumberFormat('en-US', {style:'currency', currency:'USD'});
  const price = cents => usd.format(cents / 100);
  function update() {
    if (!inputs.every(input => input.checkValidity())) {
      output.textContent = 'Enter a whole group size from 1 to 100 and nonnegative prices up to $10,000, with at most two decimal places.';
      return;
    }
    const [people, shared, lawn, seats] = inputs.map((field, i) =>
      i ? Math.round(field.valueAsNumber * 100) : field.valueAsNumber);
    const diff = (seats - lawn) * people;
    const winner = diff > 0 ? 'Lawn' : 'Reserved seating';
    output.textContent = 'Lawn total ' + price(lawn * people + shared)
      + ' / Reserved total ' + price(seats * people + shared) + '. '
      + (diff ? winner + ' saves ' + price(Math.abs(diff)) + ' for your group.' : 'Both options cost the same.');
  }
  panel.addEventListener('input', update);
  update();
})();
