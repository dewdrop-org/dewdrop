export const SITE = {
  name: 'dewdrop',
  title: 'Dewdrop — A fast, self-hosted systems language',
  description:
    'Dewdrop is a self-hosted systems language compiling directly to native binaries and WebAssembly, with bounded memory regions and built-in formal verification.',
  domain: 'dewdrop.sh',
  url: 'https://dewdrop.sh',
  docsDomain: 'docs.dewdrop.sh',
  docsUrl: 'https://docs.dewdrop.sh',
  version: 'v0.6.0',
  releaseDate: '2026-12-24',
  repo: 'jtenner/dewdrop',
  githubUrl: 'https://github.com/jtenner/dewdrop',
  releasesUrl: 'https://github.com/jtenner/dewdrop/releases',
  npmPackage: '@dewlang/cli',
  npmUrl: 'https://www.npmjs.com/package/@dewlang/cli',
  discordUrl: 'https://discord.gg/8UC9CGxBQg',
  kofiUrl: 'https://ko-fi.com/jtenner',
  licenseName: 'MITNC-1.0 (MIT + NO CLAUDE)',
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
    note: 'Installs the compiler, CLI tools, and standard library for Linux and macOS (x86-64, AArch64, and RISC-V 64).',
  },
  {
    id: 'npm',
    label: 'npm',
    command: 'npm install -g @dewlang/cli',
    note: 'Installs the WebAssembly CLI, formatter, and Node.js API with no native dependencies.',
  },
  {
    id: 'mise',
    label: 'mise',
    command: 'mise use -g github:jtenner/dewdrop',
    note: 'Installs and pins the latest Dewdrop release through mise.',
  },
  {
    id: 'windows',
    label: 'Windows',
    command: 'irm https://dewdrop.sh/install.ps1 | iex',
    note: 'Installs the native Windows x86-64 toolchain and standard library in PowerShell.',
  },
];

export interface ToolchainItem {
  name: string;
  role: string;
  summary: string;
}

export const TOOLCHAIN_ITEMS: ToolchainItem[] = [
  {
    name: 'dew',
    role: 'Compiler & CLI',
    summary: 'Builds, runs, tests, and benchmarks Dew and C99 projects, checks proofs, and resolves standard library modules automatically.',
  },
  {
    name: 'dewlink',
    role: 'Linker',
    summary: 'Built-in linker for Linux, macOS, Windows, and bare-metal binaries with dead-code elimination.',
  },
  {
    name: 'dewbug',
    role: 'Debugger',
    summary: 'Native debugger supporting DWARF, PDB, and editor integration via the Debug Adapter Protocol.',
  },
  {
    name: 'dewtest',
    role: 'Test Runner',
    summary: 'Runs built-in test blocks natively on Linux, macOS, and Windows, or under WASI.',
  },
  {
    name: 'dewbench',
    role: 'Benchmarks',
    summary: 'Runs built-in benchmark blocks with saved baselines, comparisons, and JSON output.',
  },
  {
    name: 'dewfmt',
    role: 'Formatter',
    summary: 'Fast source formatter available as a native binary and inside the VS Code extension.',
  },
  {
    name: 'dewdis',
    role: 'Disassembler',
    summary: 'Disassembles compiled outputs into annotated WebAssembly text or native assembly.',
  },
];

export interface PipelineStage {
  id: string;
  step: string;
  title: string;
  shortTitle: string;
  badge: string;
  summary: string;
  highlights: string[];
  artifacts: string[];
}

export const PIPELINE_STAGES: PipelineStage[] = [
  {
    id: 'source',
    step: '01',
    title: 'Dew & C99 Frontend',
    shortTitle: 'Frontend',
    badge: 'Sliding Windows',
    summary:
      'Reads Dew packages and C99 source files through two fixed-size sliding windows, tracking tokens as byte offsets without building a token tree.',
    highlights: [
      'Compiles multi-file Dew packages and C99 code through the same compiler',
      'Includes a streaming C preprocessor and a bundled C standard library',
      'Handles compile-time flags, feature toggles, and source diagnostics in one pass',
    ],
    artifacts: ['scanner.dew', 'lexer.dew', 'c_lexer.dew', 'proof_lower.dew'],
  },
  {
    id: 'ssa-tape',
    step: '02',
    title: 'Direct-to-SSA Tape',
    shortTitle: 'SSA Tape IR',
    badge: 'Compact IR',
    summary:
      'Lowers source code directly into a flat, function-local SSA tape alongside separate debug and proof tables.',
    highlights: [
      'Stores instructions in a compact fixed-width table to keep memory usage low',
      'Replays proof records through a small standalone linear checker when verification is enabled',
      'Keeps debug metadata separate so adding debug info produces the same machine code',
    ],
    artifacts: ['scalar_tape.dew', 'ir_opcodes.dew', 'proof_check.dew'],
  },
  {
    id: 'mid-end',
    step: '03',
    title: 'Shared Mid-End',
    shortTitle: 'Mid-End',
    badge: '4 Targets',
    summary:
      'Runs SSA optimizations, proof-guided check removal, and auto-vectorization once before handing off to target backends.',
    highlights: [
      'Handles inlining, SSA promotion, and loop vectorization for AVX2, NEON, RVV, and Wasm SIMD',
      'Uses only verified proof facts to eliminate redundant bounds and safety checks',
      'Tracks value lifetimes to avoid unnecessary copies',
    ],
    artifacts: ['mem2reg.dew', 'native_ssa_opt.dew', 'proof_opt_bridge.dew'],
  },
  {
    id: 'backends',
    step: '04',
    title: 'Native & WebAssembly Backends',
    shortTitle: 'Backends',
    badge: '4 Backends',
    summary:
      'Generates machine code for x86-64, AArch64, and RISC-V 64 using backward register-allocating emitters, alongside a dedicated WebAssembly backend.',
    highlights: [
      'x86-64: targets AVX2, FMA, and BMI by default',
      'AArch64: 128-bit NEON vectorization for Linux, Android, and Apple Silicon',
      'RISC-V 64: RV64GC with bitmanip extensions, optional RVV 1.0 vectors, and bare-metal kernel output',
      'WebAssembly: compact locals and fast linear-memory paths for WASI and browsers',
    ],
    artifacts: ['x86_backward.dew', 'aarch64_backward.dew', 'rv64_backward.dew', 'wasm_opt.dew'],
  },
  {
    id: 'link',
    step: '05',
    title: 'Static Linking',
    shortTitle: 'Linking',
    badge: 'Standalone',
    summary:
      'Builds standalone native executables and bare-metal images directly, linking only the runtime code your program uses.',
    highlights: [
      'Produces static Linux executables for both Dew and C99 with no libc dependency',
      'Strips unused functions automatically and supports custom section grouping',
      'Bootstraps itself to a byte-identical binary natively and under Wasmtime',
    ],
    artifacts: ['dewlink', 'runtime/checked/', 'stdlib/libc_*.dew'],
  },
];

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
  key: 'docs' | 'playground' | 'downloads' | 'changelog';
}

export function getNavLinks(isDocsSite = false): NavLink[] {
  return [
    { label: 'Docs', href: isDocsSite ? docsLocalHref() : docsHref(), key: 'docs' },
    { label: 'Playground', href: isDocsSite ? mainHref('/playground') : '/playground', key: 'playground' },
    { label: 'Downloads', href: isDocsSite ? mainHref('/downloads') : '/downloads', key: 'downloads' },
    { label: 'Changelog', href: isDocsSite ? mainHref('/changelog') : '/changelog', key: 'changelog' },
  ];
}

export const NAV_LINKS = getNavLinks(false);
