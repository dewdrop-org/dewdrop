export const SITE = {
  name: 'dewdrop',
  title: 'dewdrop — Systems Programming Language',
  description:
    'Dewdrop is a systems programming language that compiles to static native binaries and WebAssembly with bounded memory and no garbage collector.',
  domain: 'dewdrop.sh',
  url: 'https://dewdrop.sh',
  docsDomain: 'docs.dewdrop.sh',
  docsUrl: 'https://docs.dewdrop.sh',
  version: 'v0.2.0',
  releaseDate: '2026-12-10',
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
    note: 'Installs prebuilt binaries for x86_64, aarch64, and riscv64.',
  },
  {
    id: 'npm',
    label: 'npm',
    command: 'npm install -g @dewlang/cli',
    note: 'Installs the WebAssembly CLI and Node.js API with no native dependencies.',
  },
  {
    id: 'mise',
    label: 'mise',
    command: 'mise use -g github:jtenner/dewdrop',
    note: 'Installs and pins the release archive through mise.',
  },
  {
    id: 'windows',
    label: 'Windows',
    command: 'irm https://dewdrop.sh/install.ps1 | iex',
    note: 'Installs the Windows x86_64 toolchain in PowerShell.',
  },
];

export function docsHref(slug?: string): string {
  if (import.meta.env.DEV) {
    return slug ? `/docs/${slug}` : '/docs';
  }
  return slug ? `${SITE.docsUrl}/${slug}` : SITE.docsUrl;
}

export function docsLocalHref(slug?: string): string {
  if (import.meta.env.DEV) {
    return slug ? `/docs/${slug}` : '/docs';
  }
  return slug ? `/${slug}` : '/';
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
