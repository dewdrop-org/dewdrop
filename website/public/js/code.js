// Shared by the docs and the playground: colour code, and pack files into a link.

const LANG_OF = { rs: 'rust', zig: 'zig', c: 'c', h: 'c', lean: 'lean', k1: 'k1', dew: 'dew' };
const langOf = (name) => LANG_OF[name.split('.').pop()] ?? 'text';

const paint = (() => {
  const words = (list) => `\\b(?:${list.trim().split(/\s+/).join('|')})\\b`;
  const PROOF = words('requires returns invariant decreases prove proof theorem lemma by omega decide assert test');
  const WORD = words(`
    fn pub let var mut const if else while for in return match struct enum type extern export impl trait use mod
    recursive guard panic spawn join local static unsafe def where then do int long char double float void unsigned
    short bool break continue switch case is true false null as bench`);
  const rules = (note) => new RegExp([
    `(?<note>${note})`,
    '(?<text>"(?:\\\\.|[^"\\\\\\n])*")',
    `(?<proof>${PROOF})`,
    `(?<word>${WORD})`,
    '(?<text2>\\b\\d\\w*(?:\\.\\d\\w*)?)',
  ].join('|'), 'g');
  const SLASH = rules('\\/\\/[^\\n]*|\\/\\*[\\s\\S]*?\\*\\/');
  const LEAN = rules('--[^\\n]*|\\/-[\\s\\S]*?-\\/');
  const WAT = /(?<note>;;[^\n]*)|(?<text>"[^"]*")|(?<proof>\b(?:call(?:_indirect)?|return|if|else|end|block|loop|br(?:_if|_table)?)\b)|(?<word>\b(?:module|type|import|export|func|param|result|local|memory|table|data|elem|global|mut)\b(?!\.))|(?<text2>(?<![\w.])-?\d[\w.+-]*)/g;
  const SHELL = /(?<note>#[^\n]*)/g;

  return (code, lang) => {
    const out = [];
    let at = 0;
    for (const hit of code.matchAll({ lean: LEAN, shell: SHELL, wat: WAT }[lang] ?? SLASH)) {
      const kind = Object.keys(hit.groups).find((k) => hit.groups[k] !== undefined).replace(/\d/, '');
      out.push(code.slice(at, hit.index), Object.assign(document.createElement('span'), { className: kind, textContent: hit[0] }));
      at = hit.index + hit[0].length;
    }
    return [...out, code.slice(at)];
  };
})();

// { 'main.c': '…' } to a short string that is safe in a URL, and back.
const through = (bytes, stream) => new Response(new Blob([bytes]).stream().pipeThrough(stream)).arrayBuffer();

const pack = async (files) => {
  const bytes = new Uint8Array(await through(JSON.stringify(files), new CompressionStream('deflate-raw')));
  return btoa(Array.from(bytes, (b) => String.fromCharCode(b)).join('')).replaceAll('+', '-').replaceAll('/', '_').replaceAll('=', '');
};

const unpack = async (text) => {
  const bytes = Uint8Array.from(atob(text.replaceAll('-', '+').replaceAll('_', '/')), (c) => c.charCodeAt(0));
  return JSON.parse(new TextDecoder().decode(await through(bytes, new DecompressionStream('deflate-raw'))));
};
