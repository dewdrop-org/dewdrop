export const SITE = {
  name: 'dewdrop',
  title: 'dewdrop — Self-Hosted Systems Programming Language',
  description:
    'Fast, memory-safe systems programming language compiling to static native binaries and WebAssembly with zero garbage collection.',
  domain: 'dewdrop.sh',
  url: 'https://dewdrop.sh',
  version: 'v0.1.0',
  releaseDate: '2026-12-08',
  repo: 'jtenner/dewdrop',
  githubUrl: 'https://github.com/jtenner/dewdrop',
  releasesUrl: 'https://github.com/jtenner/dewdrop/releases',
  npmPackage: '@dewlang/cli',
  npmUrl: 'https://www.npmjs.com/package/@dewlang/cli',
  discordUrl: 'https://discord.gg/8UC9CGxBQg',
  kofiUrl: 'https://ko-fi.com/jtenner',
  licenseName: 'Dewdrop Attribution License 1.0',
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
    note: 'Prebuilt static binaries for x86_64, aarch64, and riscv64.',
  },
  {
    id: 'npm',
    label: 'npm',
    command: 'npm install -g @dewlang/cli',
    note: 'Zero-dependency WebAssembly CLI & Node.js API.',
  },
  {
    id: 'mise',
    label: 'mise',
    command: 'mise use -g github:jtenner/dewdrop',
    note: 'Pinned release archives managed by mise.',
  },
  {
    id: 'windows',
    label: 'Windows',
    command: 'irm https://dewdrop.sh/install.ps1 | iex',
    note: 'PowerShell installer for Windows x86_64.',
  },
];

export const NAV_LINKS = [
  { label: 'Docs', href: '/docs' },
  { label: 'Playground', href: '/playground' },
  { label: 'Downloads', href: '/downloads' },
  { label: 'Changelog', href: '/changelog' },
] as const;
