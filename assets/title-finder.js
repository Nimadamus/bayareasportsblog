(() => {
  const box = document.getElementById('title-finder');
  if (!box) return;
  const [team, era] = box.querySelectorAll('select');
  const out = box.querySelector('output');
  function filter() {
    let count = 0;
    for (const li of box.querySelectorAll('li')) {
      li.hidden = !!((team.value && team.value !== li.dataset.team) ||
        (era.value && era.value !== li.dataset.era));
      if (!li.hidden) count++;
    }
    out.textContent = count === 0 ? 'No titles for that selection' :
      count + (count === 1 ? ' championship' : ' championships');
  }
  box.addEventListener('change', filter);
  box.querySelector('button').onclick = () => {
    team.value = era.value = '';
    filter();
  };
  document.getElementById('title-controls').hidden = false;
  filter();
})();
