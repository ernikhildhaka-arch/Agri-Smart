const bars = [...document.querySelectorAll('.bars [data-count]')];
const peak = Math.max(1, ...bars.map(bar => Number(bar.dataset.count)));
for (const bar of bars) {
  bar.querySelector('i').style.height = (100 * Number(bar.dataset.count) / peak) + '%';
}
document.getElementById('refresh')?.addEventListener('click', () => location.reload());
const evaluate = document.getElementById('evaluate');
evaluate?.form.addEventListener('submit', () => {
  evaluate.disabled = true;
  evaluate.textContent = 'Evaluating…';
});
const active = document.querySelector('.rail [aria-current]');
if (active) {
  const rail = active.closest('.rail');
  if (rail.scrollWidth > rail.clientWidth) rail.scrollLeft = active.offsetLeft - 16;
  if (active.offsetTop > rail.clientHeight) rail.scrollTop = active.offsetTop - rail.clientHeight / 2;
}
