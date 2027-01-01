// List the modules. Open one to see its functions, or search them all.

(() => {
  const make = (tag, props, ...kids) => {
    const el = Object.assign(document.createElement(tag), props);
    el.append(...kids);
    return el;
  };
  const search = document.querySelector('.search'), none = document.querySelector('.none');
  const nav = document.querySelector('nav'), groups = document.querySelector('.groups');
  const modules = [];

  nav.append(make('a', { href: 'docs.html', textContent: 'Docs' }));
  for (const [title, list] of LIBRARY) {
    const id = title.toLowerCase().replaceAll(' ', '-');
    nav.append(make('a', { href: `#${id}`, textContent: title }));
    const section = make('section', { id }, make('h3', { textContent: title }));
    for (const [name, about, source] of list) {
      const pre = make('pre', {}), lines = source.trim().split('\n');
      const el = make('details', {}, make('summary', {}, make('b', { textContent: name }), make('span', { textContent: about })), pre);
      const entry = { el, pre, lines, name, about, section, shown: null };
      el.addEventListener('toggle', () => { if (el.open && !search.value.trim()) draw(entry, lines, ''); });
      section.append(el);
      modules.push(entry);
    }
    groups.append(section);
  }

  const draw = (entry, lines, query) => {
    const key = `${query}|${lines.length}`;
    if (entry.shown === key) return;
    entry.shown = key;
    entry.pre.replaceChildren(...lines.flatMap((line) => {
      const at = query ? line.toLowerCase().indexOf(query) : -1;
      return at < 0 ? [...paint(line, 'dew'), '\n'] : [
        line.slice(0, at), make('mark', { textContent: line.slice(at, at + query.length) }), line.slice(at + query.length), '\n',
      ];
    }));
  };

  const find = () => {
    const query = search.value.trim().toLowerCase();
    let any = false;
    for (const entry of modules) {
      const hits = query ? entry.lines.filter((line) => line.split('(')[0].toLowerCase().includes(query)) : entry.lines;
      const named = entry.name.includes(query) || entry.about.toLowerCase().includes(query);
      entry.el.hidden = query !== '' && !hits.length && !named;
      any ||= !entry.el.hidden;
      if (query && hits.length) draw(entry, hits, query);
      if (query && !hits.length) { entry.shown = null; entry.pre.replaceChildren(...paint(entry.lines.join('\n'), 'dew')); }
      entry.el.open = query !== '' && hits.length > 0;
    }
    for (const section of groups.children) section.hidden = !section.querySelector('details:not([hidden])');
    none.hidden = any;
  };
  search.addEventListener('input', find);
})();
