export const SITE = {
  name: 'dewdrop',
  title: 'Dewdrop — One fast direct-to-SSA compiler for Dew, Rust, Zig, C99, Lean 4 & K1',
  description:
    'Zero-AST direct-to-SSA compiler for Dew, Rust, Zig, C99, Lean 4, and K1. Top 500 Rust crates and top 500 Zig libraries compile and test cleanly, with static zero-libc binaries and built-in formal verification.',
  domain: 'dewdrop.sh',
  url: 'https://dewdrop.sh',
  docsDomain: 'docs.dewdrop.sh',
  docsUrl: 'https://docs.dewdrop.sh',
  version: 'v0.8.0',
  releaseDate: '2026-12-29',
  repo: 'jtenner/dewdrop',
  githubUrl: 'https://github.com/jtenner/dewdrop',
  releasesUrl: 'https://github.com/jtenner/dewdrop/releases',
  npmPackage: '@dewlang/cli',
  npmUrl: 'https://www.npmjs.com/package/@dewlang/cli',
  discordUrl: 'https://discord.gg/8UC9CGxBQg',
  kofiUrl: 'https://ko-fi.com/jtenner',
  licenseName: 'MIT',
  licenseUrl: 'https://github.com/jtenner/dewdrop/blob/master/LICENSE',
} as const;

export interface InstallMethod {
  id: 'unix' | 'npm' | 'mise' | 'windows';
  label: string;
  command: string;
  note: string;
}

export const INSTALL_METHODS: InstallMethod[] = [
  {
    id: 'unix',
    label: 'macOS / Linux',
    command: 'curl -fsSL https://dewdrop.sh/install.sh | sh',
    note: 'Static compiler, linker, debugger, formatter, and stdlib for Linux & macOS (x86-64, AArch64, RISC-V 64).',
  },
  {
    id: 'npm',
    label: 'npm',
    command: 'npm install -g @dewlang/cli',
    note: 'Zero-dependency WebAssembly CLI, formatter, and Node.js API.',
  },
  {
    id: 'mise',
    label: 'mise',
    command: 'mise use -g github:jtenner/dewdrop',
    note: 'Installs and pins the latest Dewdrop release via mise.',
  },
  {
    id: 'windows',
    label: 'Windows',
    command: 'irm https://dewdrop.sh/install.ps1 | iex',
    note: 'Native Windows x86-64 toolchain and stdlib via PowerShell.',
  },
];

export interface FrontendShowcase {
  name: string;
  ext: string;
  badge?: string;
  command: string;
  summary: string;
}

export const SUPPORTED_FRONTENDS: FrontendShowcase[] = [
  {
    name: 'Rust',
    ext: '.rs · Cargo',
    badge: 'Top 500 crates pass',
    command: 'dew test --cargo Cargo.toml',
    summary:
      'Zero-AST SSA-tape NLL borrow checker, macro_rules!, FeCtVm build.rs & proc-macros, #repr(rust), and zero-libc runtime.',
  },
  {
    name: 'Zig 0.17.1',
    ext: '.zig',
    badge: 'Top 500 libs pass',
    command: 'dew build -o app main.zig',
    summary:
      'Full comptime & generics direct to SSA — 115/115 Zig behavior tests, 16/16 benchmark suites, and 4-target native/Wasm output.',
  },
  {
    name: 'Dew',
    ext: '.dew',
    badge: '0.98× idiomatic · 0.93× RV64',
    command: 'dew build --prove app.dew',
    summary:
      'Bounded-region systems language with no GC, checked &T borrows, VEC_PLAN SIMD, and first-class formal proofs.',
  },
  {
    name: 'C99',
    ext: '.c',
    command: 'dew cc -O3 -o app main.c',
    summary:
      'Streaming preprocessor, 22 bundled headers, demand-resolved pure-Dew libc (zero host libc on Linux), and --prove-c-ub.',
  },
  {
    name: 'Lean 4',
    ext: '.lean · Lake',
    command: 'dew lean --prove-strict proof.lean',
    summary:
      'Native CIC kernel, elaborator, tactics, MetaM/Qq, .olean/Lake driver (dew lake), and ~1.8 ms proof checking.',
  },
  {
    name: 'K1',
    ext: '.k1',
    command: 'dew build -o app main.k1',
    summary:
      'Direct-to-SSA K1 compiler (84/84 suite1, 20/20 stdlib) with abilities, pattern matching, #repr(k1), and zero-libc Linux.',
  },
];

export const TOOLCHAIN_STRIP = [
  'dew',
  'dewlink',
  'dewbug',
  'dewtest',
  'dewbench',
  'dewfmt',
  'dewdis',
] as const;

export function docsHref(slug?: string): string {
  if (import.meta.env.DEV) {
    return slug ? `/docs/${slug}/` : '/docs/';
  }
  return slug ? `${SITE.docsUrl}/${slug}/` : `${SITE.docsUrl}/`;
}

export function docsLocalHref(slug?: string): string {
  if (import.meta.env.DEV) {
    return slug ? `/docs/${slug}/` : '/docs/';
  }
  return slug ? `/${slug}/` : '/';
}

export function mainHref(path: string): string {
  if (import.meta.env.DEV) {
    return path;
  }
  return path === '/' ? SITE.url : `${SITE.url}${path}`;
}

export interface NavLink {
  label: string;
  href: string;
  key: 'docs' | 'playground' | 'benchmarks' | 'downloads' | 'changelog';
}

export function getNavLinks(isDocsSite = false): NavLink[] {
  return [
    { label: 'Docs', href: isDocsSite ? docsLocalHref() : docsHref(), key: 'docs' },
    { label: 'Playground', href: isDocsSite ? mainHref('/playground') : '/playground', key: 'playground' },
    { label: 'Benchmarks', href: isDocsSite ? mainHref('/benchmarks') : '/benchmarks', key: 'benchmarks' },
    { label: 'Downloads', href: isDocsSite ? mainHref('/downloads') : '/downloads', key: 'downloads' },
    { label: 'Changelog', href: isDocsSite ? mainHref('/changelog') : '/changelog', key: 'changelog' },
  ];
}

export const NAV_LINKS = getNavLinks(false);
