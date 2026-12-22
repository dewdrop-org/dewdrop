export const SITE = {
  name: 'dewdrop',
  title: 'dewdrop — 100% Self-Hosted, 100% Self-Verified Systems Language',
  description:
    'Dewdrop is a 100% self-hosted, 100% self-verified systems programming language compiling direct-to-SSA across x86-64, AArch64, RISC-V 64, and WebAssembly with bounded region memory, zero GC, and native --prove-strict formal verification across all 363/363 source files.',
  domain: 'dewdrop.sh',
  url: 'https://dewdrop.sh',
  docsDomain: 'docs.dewdrop.sh',
  docsUrl: 'https://docs.dewdrop.sh',
  version: 'v0.5.2',
  releaseDate: '2026-12-21',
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
    note: 'Installs the 100% compiled self-hosted compiler, dew (including dew cc), dewlink, dewbug, dewtest, dewbench, dewfmt, dewdis, and 74 stdlib modules for x86_64, aarch64, and riscv64.',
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
    role: 'Driver, C99 & Prover',
    summary: 'Auto-discovers dew.json, resolves stdlib on demand, compiles C99 via `dew cc`, verifies contracts via `dew prove --prove-strict`, and drives build, run, test, bench, and IR dumps.',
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
    summary: '100% compiled zero-AST streaming formatter (native on Linux, macOS, and Windows; Wasm core inside the VS Code LSP extension).',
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
    title: 'Sliding-Window Source Frontend (Dew + C99)',
    shortTitle: 'Dew + C99 Source',
    badge: 'Zero-Alloc Tokens',
    summary:
      'Reads multi-file Dew packages and C99 translation units (`dew cc` with streaming preprocessor) through two bounded sliding windows with (start, end) byte-offset tokens and rich diagnostics.',
    highlights: [
      'First-class StrView, unary &T checked borrows, b\'x\' byte literals, local visibility, and --prove formal contracts',
      'Native direct-to-SSA C99 frontend (`dew cc`) with streaming preprocessor (`c_pp.dew`) and 11 pure-Dew `libc_*` modules',
      'Unified --target/--os/--profile flags, typed -F #feature flags, and -D compile-time global constants',
    ],
    artifacts: ['scanner.dew', 'lexer.dew', 'c_lexer.dew', 'proof_lower.dew'],
  },
  {
    id: 'ssa-tape',
    step: '02',
    title: 'Direct-to-SSA 7-Word Tape & Proof Kernel',
    shortTitle: 'SSA Tape IR',
    badge: 'Zero AST',
    summary:
      'Lowers Dew and C99 directly into a packed, function-local 7-word SSA tape with parallel OP_DEBUG and proof_side side-tables—never allocating a speculative syntax tree.',
    highlights: [
      'Pure-SSA split: direct-operand OP_MEM_LOAD/STORE, single-row OP_SELECT, and parallel OP_DEBUG side-table',
      'Opt-in --prove / --prove-strict replays flat PROOF_TAPE rows through the trusted linear K_CORE kernel (`proof_check.dew`)',
      'Byte-identical .text between --opt=release and --opt=release --debug-info=full',
    ],
    artifacts: ['scalar_tape.dew', 'ir_opcodes.dew', 'proof_check.dew'],
  },
  {
    id: 'mid-end',
    step: '03',
    title: 'Shared Mid-End, Fact Bridge & VEC_PLAN',
    shortTitle: 'Shared Mid-End',
    badge: '4-ISA Shared',
    summary:
      'Runs TargetProfile-gated pure-SSA optimizations, verified proof-fact promotion, and unified loop vectorization once in the mid-end across x86-64, AArch64, RISC-V 64, and Wasm32.',
    highlights: [
      'Tape IR mem2reg, unified inliner, empty-block threading, and unified VEC_PLAN (AVX2, NEON, RVV 1.0, Wasm v128)',
      'Strictly K_CORE kernel-certified facts (`proof_opt_bridge.dew`) feed Pass D and elide proven bounds/guard checks',
      'CFG liveness & borrow-escape analysis elides last-use OP_OBJECT_COPY allocations',
    ],
    artifacts: ['mem2reg.dew', 'native_ssa_opt.dew', 'proof_opt_bridge.dew', 'VEC_PLAN IR'],
  },
  {
    id: 'backends',
    step: '04',
    title: '4-Phase Backward Emitters & Fast Wasm32',
    shortTitle: '4-ISA Backends',
    badge: 'x64 · ARM64 · RV64 · Wasm',
    summary:
      'All three native ISAs compile through 4-phase backward register-allocating emitters (liveness, Belady MIN, 1-step forwarding, 10^loop_depth spill weighting), alongside an overhauled Wasm32 backend.',
    highlights: [
      'x86_64: AVX2/FMA/BMI (x86-64-v3) default with SIMD constant-pool rematerialization',
      'aarch64: 128-bit NEON auto-vectorization (64-bit IVs, fcvtzs/fcvtzu) for Linux, Android, and Apple Silicon',
      'riscv64: RV64GC + Zba/Zbb bitmanip + opt-in VLEN-agnostic RVV 1.0 (--rvv) + S-mode/OpenSBI kernel support',
      'wasm32: linear-scan local coalescing, hoisted slot probes, memory-0 fast paths (2.9× Node · 4.0× Wago · 7.5× Wasmtime)',
    ],
    artifacts: ['x86_backward.dew', 'aarch64_backward.dew', 'rv64_backward.dew', 'wasm_opt.dew'],
  },
  {
    id: 'link',
    step: '05',
    title: 'Zero-Libc Linking & 100% Compiled CLI',
    shortTitle: 'Static Binary',
    badge: 'Zero Zig · Zero libc',
    summary:
      'dewlink assembles static ELF64, Mach-O, PE, and bare-metal ELF64 executables directly for both Dew and C99 (`dew cc` + pure-Dew libc), with 100% compiled Dew release binaries and zero Python wrappers.',
    highlights: [
      'Static zero-libc Linux executables (Dew and C99) with zero dynamic interpreter or Zig dependency',
      'Executable dead-function elimination and #locality("group") section clustering',
      'Byte-identical 3-stage self-hosted fixed point across native and Wasmtime hosts',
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
