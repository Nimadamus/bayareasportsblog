const planner = document.querySelector('.trip-plan');
if (planner) {
  const [departure, travel, margin] = planner.querySelectorAll('input');
  const result = planner.querySelector('output');
  const calculate = () => {
    if (![departure, travel, margin].every(field => field.checkValidity())) {
      result.textContent = 'Enter a departure time and whole minutes from 0 to 180 for each interval.';
      return;
    }
    const minutes = departure.valueAsNumber / 60000 - travel.valueAsNumber - margin.valueAsNumber;
    const clock = (minutes + 1440) % 1440;
    const hour = Math.floor(clock / 60);
    const time = (hour % 12 || 12) + ':' + String(clock % 60).padStart(2, '0');
    result.textContent = 'Leave your seat by ' + time + (hour < 12 ? ' a.m.' : ' p.m.')
      + (minutes < 0 ? ' on the previous day.' : '.');
  };
  planner.addEventListener('input', calculate);
  calculate();
}
