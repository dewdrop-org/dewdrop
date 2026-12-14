export const SITE = {
  name: 'dewdrop',
  title: 'dewdrop — Self-Hosted Systems Programming Language',
  description:
    'Dewdrop is a 100% self-hosted systems programming language compiling direct-to-SSA across x86-64, AArch64, RISC-V 64, and WebAssembly with bounded region memory and zero garbage collection.',
  domain: 'dewdrop.sh',
  url: 'https://dewdrop.sh',
  docsDomain: 'docs.dewdrop.sh',
  docsUrl: 'https://docs.dewdrop.sh',
  version: 'v0.3.2',
  releaseDate: '2026-12-14',
  repo: 'jtenner/dewdrop',
  githubUrl: 'https://github.com/jtenner/dewdrop',
  releasesUrl: 'https://github.com/jtenner/dewdrop/releases',
  npmPackage: '@dewlang/cli',
  npmUrl: 'https://www.npmjs.com/package/@dewlang/cli',
  discordUrl: 'https://discord.gg/8UC9CGxBQg',
  kofiUrl: 'https://ko-fi.com/jtenner',
  licenseName: 'MIT License',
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
    note: 'Installs the self-hosted compiler, dewlink, dewbug, and stdlib for x86_64, aarch64, and riscv64.',
  },
  {
    id: 'npm',
    label: 'npm',
    command: 'npm install -g @dewlang/cli',
    note: 'Installs the WebAssembly CLI, formatter, and Node.js 20+ ESM API with zero native dependencies.',
  },
  {
    id: 'mise',
    label: 'mise',
    command: 'mise use -g github:jtenner/dewdrop',
    note: 'Installs and pins the prebuilt Dewdrop release archive through mise.',
  },
  {
    id: 'windows',
    label: 'Windows',
    command: 'irm https://dewdrop.sh/install.ps1 | iex',
    note: 'Installs the native Windows x86_64 toolchain and stdlib in PowerShell.',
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
    role: 'Driver & CLI',
    summary: 'Auto-discovers dew.json, resolves stdlib modules on demand, and drives build, run, test, bench, and IR dumps.',
  },
  {
    name: 'dewlink',
    role: 'Native Linker',
    summary: 'Self-hosted ELF64, Mach-O, PE, and bare-metal ELF64 linker with on-demand runtime linking and executable DCE.',
  },
  {
    name: 'dewbug',
    role: 'Native Debugger',
    summary: '100% self-hosted DWARF, PDB, and stdio DAP debugger with an embedded SSA tape interpreter.',
  },
  {
    name: 'dewtest',
    role: 'Test Runner',
    summary: 'Executes first-class `test "..." { ... }` blocks across native Linux/macOS/Windows and WASI.',
  },
  {
    name: 'dewbench',
    role: 'Benchmarks',
    summary: 'Runs `bench "..." { ... }` harnesses with black_box barriers, --save baselines, --compare, and --json.',
  },
  {
    name: 'dewfmt',
    role: 'Formatter',
    summary: 'Canonical formatter backed by the same Wasm language core powering the VS Code LSP extension.',
  },
  {
    name: 'dewdis',
    role: 'Disassembler',
    summary: 'Pure-Dew disassembler producing annotated WAT and x86-64, AArch64, and RISC-V 64 assembly.',
  },
  {
    name: 'dewpkg',
    role: 'Package Manager',
    summary: 'Resolves dew.json dependencies, packs source capsules, and writes SHA-256 pinned dew.lock files.',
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
    title: 'Sliding-Window Source Frontend',
    shortTitle: 'Dew Source',
    badge: 'Zero-Alloc Tokens',
    summary:
      'Reads multi-file packages through two bounded sliding windows with (start, end) byte-offset tokens—no token heap, no preprocessor, and no hidden imports.',
    highlights: [
      'First-class StrView zero-copy views, unary &T checked borrows, b\'x\' byte literals, and file-private local visibility',
      'Unified --target/--os/--profile flags, typed -F #feature flags, and -D compile-time global constants',
      'Char literals, b"..." byte arrays, w"..." UTF-16LE literals, and native Array<F64>/Array<F32>',
    ],
    artifacts: ['scanner.dew', 'lexer.dew', 'module.dew'],
  },
  {
    id: 'ssa-tape',
    step: '02',
    title: 'Direct-to-SSA 7-Word Tape',
    shortTitle: 'SSA Tape IR',
    badge: 'Zero AST',
    summary:
      'Lowers source directly into a packed, function-local 7-word SSA tape with block parameters and compressed tape retention—never allocating a speculative syntax tree.',
    highlights: [
      'Unified block parameters + OP_EDGE_MOVE with parallel OP_DEBUG side-table',
      'Byte-identical .text between --opt=release and --opt=release --debug-info=full',
      'Inspectable directly via --dump-ir and fuzz-tested with --tape-ir',
    ],
    artifacts: ['scalar_tape.dew', 'ir_opcodes.dew', 'OP_DEBUG side-table'],
  },
  {
    id: 'mid-end',
    step: '03',
    title: 'Shared Mid-End & VEC_PLAN',
    shortTitle: 'Shared Mid-End',
    badge: '4-ISA Shared',
    summary:
      'Runs TargetProfile-gated SSA optimizations and a unified loop vectorizer once in the mid-end so x86-64, AArch64, RISC-V 64, and Wasm32 all share the same semantic wins.',
    highlights: [
      'Unified VEC_PLAN IR lowers counted loops to AVX2, NEON, RVV 1.0, and 128-bit Wasm SIMD',
      'CFG liveness & borrow-escape analysis elides last-use OP_OBJECT_COPY allocations',
      'Interprocedural return-range facts, hoisted &T entry guards, and tail-call optimization',
    ],
    artifacts: ['native_ssa_opt.dew', 'VEC_PLAN IR', 'TargetProfile'],
  },
  {
    id: 'backends',
    step: '04',
    title: '4-Phase Backward Emitters & Wasm32',
    shortTitle: '4-ISA Backends',
    badge: 'x64 · ARM64 · RV64 · Wasm',
    summary:
      'All three native ISAs compile through 4-phase backward register-allocating emitters (liveness, Belady MIN, 1-step forwarding, 10^loop_depth spill weighting), alongside core & SIMD Wasm32.',
    highlights: [
      'x86_64: AVX2/FMA/BMI (x86-64-v3) default with SIMD constant-pool rematerialization',
      'aarch64: 128-bit NEON auto-vectorization for Linux, Android, and Apple Silicon',
      'riscv64: RV64GC + Zba/Zbb bitmanip + opt-in VLEN-agnostic RVV 1.0 (--rvv) + S-mode/OpenSBI kernel support',
      'wasm32: wasm32-wasi (P1/P2), wasm32-unknown freestanding, and wasm32-js with 128-bit SIMD',
    ],
    artifacts: ['x86_backward.dew', 'aarch64_backward.dew', 'rv64_backward.dew', 'wasm32'],
  },
  {
    id: 'link',
    step: '05',
    title: 'Zero-Libc Linking & Executable DCE',
    shortTitle: 'Static Binary',
    badge: 'Zero Zig · Zero libc',
    summary:
      'dewlink assembles static ELF64, Mach-O, PE, and bare-metal ELF64 executables directly, linking only the freestanding checked-runtime routines your program actually uses.',
    highlights: [
      'Static zero-libc Linux executables with zero dynamic interpreter or Zig dependency',
      'Executable dead-function elimination and #locality("group") section clustering',
      'Byte-identical 3-stage self-hosted fixed point across native and Wasmtime hosts',
    ],
    artifacts: ['dewlink', 'runtime/checked/', 'ELF64 · Mach-O · PE'],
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
