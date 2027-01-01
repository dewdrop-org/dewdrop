// Colour the code, and give every sample that runs a link into the playground.

(() => {
  const main = document.querySelector('main');

  for (const pre of main.querySelectorAll('pre[data-lang]')) pre.replaceChildren(...paint(pre.textContent, pre.dataset.lang));

  for (const pre of main.querySelectorAll('pre[data-file]')) {
    const name = pre.dataset.file, figure = document.createElement('figure'), title = document.createElement('figcaption');
    title.dataset.lang = langOf(name);
    title.append(Object.assign(document.createElement('span'), { textContent: name }));
    pre.replaceWith(figure);
    figure.append(title, pre);
  }

  const samples = [...main.querySelectorAll('.together'), ...main.querySelectorAll('figure:not(.together figure)')];
  for (const sample of samples) {
    const all = Object.fromEntries([...sample.querySelectorAll('pre')].map((pre) => [pre.dataset.file, `${pre.textContent}\n`]));
    const link = Object.assign(document.createElement('a'), { textContent: 'Run it' });
    pack(all).then((text) => { link.href = `playground.html?run#${text}`; });
    [...sample.querySelectorAll('figcaption')].pop().append(link);
  }
  for (const pre of main.querySelectorAll('pre[data-file]')) pre.replaceChildren(...paint(pre.textContent, langOf(pre.dataset.file)));

  // Underline the section being read.
  const links = new Map([...document.querySelectorAll('nav a[href^="#"]')].map((a) => [a.hash.slice(1), a]));
  const mark = () => {
    const sections = [...main.querySelectorAll('section')];
    const end = innerHeight + scrollY >= document.body.scrollHeight - 2;
    const now = end ? sections.at(-1) : sections.findLast((s) => s.getBoundingClientRect().top < innerHeight / 3) ?? sections[0];
    for (const [id, a] of links) a.toggleAttribute('aria-current', id === now.id);
  };
  addEventListener('scroll', mark, { passive: true });
  mark();
})();
