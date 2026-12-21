(() => {
  const button = document.querySelector('.menu-toggle');
  const nav = document.querySelector('#navigation');
  const toggle = open => {
    nav.classList.toggle('open', open);
    button.setAttribute('aria-expanded', String(open));
  };
  button.hidden = false;
  button.addEventListener('click', () => toggle(!nav.classList.contains('open')));
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && nav.classList.contains('open')) {
      toggle(false);
      button.focus();
    }
  });
  const active = [...document.querySelectorAll('aside a')].find(link => location.pathname.startsWith(link.pathname));
  if (active) {
    active.setAttribute('aria-current', 'page');
    if (innerWidth <= 900) active.parentElement.scrollLeft = active.offsetLeft - 16;
  }

  const sky = document.querySelector('.sky');
  if (sky) {
    const condition = sky.dataset.condition;
    if (/rain|storm|drizzle/.test(condition)) sky.classList.add('rainy');
    else if (/overcast|broken|mist|fog|smoke|haze/.test(condition)) sky.classList.add('overcast');
    else if (/clear/.test(condition)) sky.classList.add('clear');
  }

  const motion = matchMedia('(prefers-reduced-motion: no-preference) and (pointer: fine)');
  document.querySelectorAll('[data-depth]').forEach(card => {
    card.addEventListener('pointermove', event => {
      if (!motion.matches) return;
      const bounds = card.getBoundingClientRect();
      const x = (event.clientX - bounds.left) / bounds.width - .5;
      const y = (event.clientY - bounds.top) / bounds.height - .5;
      card.style.transform = 'perspective(1000px) rotateY(' + x * 13 + 'deg) rotateX(' + y * -11 + 'deg)';
    });
    card.addEventListener('pointerleave', () => card.style.removeProperty('transform'));
  });
})();
