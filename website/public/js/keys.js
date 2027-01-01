// "From C, call Zig": two keys pick the languages, and the code below follows.
// Left alone, the second key presses itself and lands on a random language.

(() => {
  const EVERY = 2200, PRESS = 160, HOLD = 10000;
  const call = document.querySelector('.call'), line = call.querySelector('h2');
  const still = matchMedia('(prefers-reduced-motion: reduce)');
  const picked = { main: 2, lib: 1 };
  let holdUntil = 0;

  const show = (side, n) => {
    picked[side] = n;
    const lang = LANGS[n], key = line.querySelector(`[data-side=${side}]`), file = call.querySelector(`.file[data-side=${side}]`);
    key.dataset.lang = file.dataset.lang = lang.name.toLowerCase();
    key.querySelector('span').textContent = lang.name;
    key.setAttribute('aria-label', `${lang.name}, change language`);
    file.querySelector('.name').textContent = `${side === 'main' ? 'main' : 'area'}.${lang.ext}`;
    file.querySelector('pre').replaceChildren(...lang[side].split(/\b(area)\b/).map((text) => (
      text === 'area' ? Object.assign(document.createElement('mark'), { textContent: text }) : text
    )));
    call.querySelector('.run span').textContent = `$ dew run main.${LANGS[picked.main].ext} area.${LANGS[picked.lib].ext}`;
  };

  // A click steps through in order, so every language can be reached, and pauses the shuffle.
  line.addEventListener('click', (e) => {
    const side = e.target.closest('.key')?.dataset.side;
    if (!side) return;
    holdUntil = performance.now() + HOLD;
    show(side, after(picked, side));
  });

  const busy = () => {
    const { top, bottom } = line.getBoundingClientRect();
    return still.matches || document.hidden || performance.now() < holdUntil
      || bottom < 0 || top > innerHeight || line.matches(':hover') || line.querySelector(':focus-visible');
  };

  setInterval(() => {
    if (busy()) return;
    const key = line.querySelector('[data-side=lib]'), open = choices(picked, 'lib');
    key.classList.add('down');
    setTimeout(() => {
      key.classList.remove('down');
      show('lib', open[Math.floor(Math.random() * open.length)]);
    }, PRESS);
  }, EVERY);
})();

// Copy the install command.
(() => {
  const button = document.querySelector('.copy');
  button.addEventListener('click', async () => {
    await navigator.clipboard.writeText(document.querySelector('.command code').textContent);
    button.textContent = 'Copied';
    setTimeout(() => { button.textContent = 'Copy'; }, 2000);
  });
})();
