/**
 * Battle-tested IDE file tree explorer backed by `@vscode-elements/elements`
 * (`<vscode-tree>`, `<vscode-tree-item>`, `<vscode-icon>`).
 *
 * Uses crisp per-language vector icons with high-contrast light/dark palettes,
 * Fira Sans UI typography, nested folders, per-file diagnostic badges, keyboard
 * navigation, in-place patching (preserving focus & scroll), and hover-revealed
 * rename / delete actions.
 */

import '@vscode-elements/elements/dist/vscode-tree/index.js';
import '@vscode-elements/elements/dist/vscode-tree-item/index.js';
import '@vscode-elements/elements/dist/vscode-icon/index.js';
import type { VscodeTree } from '@vscode-elements/elements/dist/vscode-tree/vscode-tree.js';
import type { VscodeTreeItem } from '@vscode-elements/elements/dist/vscode-tree-item/vscode-tree-item.js';
import { detectFileLanguage } from './polyglot-runtime';

interface FolderNode {
  kind: 'folder';
  name: string;
  fullPath: string;
  children: Map<string, TreeNode>;
}

interface FileNode {
  kind: 'file';
  name: string;
  fullPath: string;
}

type TreeNode = FolderNode | FileNode;

export interface FileExplorerOptions {
  tree: VscodeTree;
  onSelectFile: (path: string) => void;
  onRenameFile: (path: string) => void;
  onDeleteFile: (path: string) => void;
}

export interface FileExplorerController {
  render(state: {
    files: string[];
    activeFile: string;
    countsByFile: Record<string, { errors: number; warnings: number }>;
  }): void;
  expandAll(): void;
  collapseAll(): void;
}

const SVG_NS = 'http://www.w3.org/2000/svg';

function makeSvg(size: number, viewBox: string, innerHtml: string, className: string): SVGSVGElement {
  const svg = document.createElementNS(SVG_NS, 'svg');
  svg.setAttribute('width', String(size));
  svg.setAttribute('height', String(size));
  svg.setAttribute('viewBox', viewBox);
  svg.setAttribute('fill', 'none');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('class', className);
  svg.innerHTML = innerHtml;
  return svg;
}

export function createFileIconSvg(filename: string, size = 15): SVGSVGElement {
  const lang = detectFileLanguage(filename);
  const cls = `shrink-0 ${lang.colorClass}`;

  if (lang.colorClass === 'lang-dew') {
    return makeSvg(
      size,
      '0 0 16 16',
      '<path d="M8 1.6C8 1.6 3.2 7.1 3.2 10.3a4.8 4.8 0 0 0 9.6 0C12.8 7.1 8 1.6 8 1.6Z" fill="currentColor" fill-opacity="0.18" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/><path d="M6 10.5a2 2 0 0 0 2 2" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/>',
      cls,
    );
  }
  if (lang.colorClass === 'lang-rust') {
    return makeSvg(
      size,
      '0 0 16 16',
      '<circle cx="8" cy="8" r="3.4" fill="currentColor" fill-opacity="0.16" stroke="currentColor" stroke-width="1.4"/><path d="M8 1.6v1.9M8 12.5v1.9M1.6 8h1.9M12.5 8h1.9M3.5 3.5l1.3 1.3M11.2 11.2l1.3 1.3M12.5 3.5l-1.3 1.3M4.8 11.2l-1.3 1.3" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>',
      cls,
    );
  }
  if (lang.colorClass === 'lang-c' || lang.colorClass === 'lang-h') {
    const letter = lang.colorClass === 'lang-h' ? 'H' : 'C';
    return makeSvg(
      size,
      '0 0 16 16',
      `<rect x="1.8" y="1.8" width="12.4" height="12.4" rx="2.6" fill="currentColor" fill-opacity="0.15" stroke="currentColor" stroke-width="1.25"/><text x="8" y="11.2" text-anchor="middle" fill="currentColor" font-family="Fira Sans, system-ui, sans-serif" font-size="8.5" font-weight="700">${letter}</text>`,
      cls,
    );
  }
  if (lang.colorClass === 'lang-zig') {
    return makeSvg(
      size,
      '0 0 16 16',
      '<path d="M9.6 1.8 3.6 9h4.2l-1.4 5.2L12.4 7H8.2l1.4-5.2Z" fill="currentColor" fill-opacity="0.2" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/>',
      cls,
    );
  }
  if (lang.colorClass === 'lang-lean') {
    return makeSvg(
      size,
      '0 0 16 16',
      '<path d="M3.2 2.8 8 13.4l4.8-10.6M5 7.4h6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>',
      cls,
    );
  }
  if (lang.colorClass === 'lang-k1') {
    return makeSvg(
      size,
      '0 0 16 16',
      '<path d="M8 1.8 14 8l-6 6.2L2 8 8 1.8Z" fill="currentColor" fill-opacity="0.16" stroke="currentColor" stroke-width="1.35" stroke-linejoin="round"/><circle cx="8" cy="8" r="1.4" fill="currentColor"/>',
      cls,
    );
  }
  return makeSvg(
    size,
    '0 0 16 16',
    '<path d="M4 2h5.2L12.5 5.3V14H4V2Z" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/><path d="M9 2v3.5h3.5" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/>',
    cls,
  );
}

function createFolderIconSvg(open: boolean): SVGSVGElement {
  const path = open
    ? '<path d="M1.8 4.2A1.2 1.2 0 0 1 3 3h3.2l1.4 1.5H13a1.2 1.2 0 0 1 1.2 1.2v.6H3.4L2 12.6V4.2Z" fill="currentColor" fill-opacity="0.18" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round"/><path d="M2 12.6 3.5 6.8h10.9l-1.5 5.8a1 1 0 0 1-1 .7H2.8a.9.9 0 0 1-.8-.7Z" fill="currentColor" fill-opacity="0.12" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round"/>'
    : '<path d="M2 4.2A1.2 1.2 0 0 1 3.2 3h3.1l1.4 1.5h5.1A1.2 1.2 0 0 1 14 5.7v6.1A1.2 1.2 0 0 1 12.8 13H3.2A1.2 1.2 0 0 1 2 11.8V4.2Z" fill="currentColor" fill-opacity="0.14" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round"/>';
  return makeSvg(15, '0 0 16 16', path, 'shrink-0 text-light-on-surface-variant dark:text-dark-on-surface-variant');
}

function buildTree(paths: string[]): FolderNode {
  const root: FolderNode = { kind: 'folder', name: '', fullPath: '', children: new Map() };
  for (const raw of paths) {
    const clean = raw.replace(/\\/g, '/').replace(/^\/+/, '');
    const parts = clean.split('/').filter(Boolean);
    let cur = root;
    let acc = '';
    for (let i = 0; i < parts.length; i += 1) {
      const part = parts[i];
      acc = acc ? `${acc}/${part}` : part;
      const isFile = i === parts.length - 1;
      if (isFile) {
        cur.children.set(`f:${part}`, { kind: 'file', name: part, fullPath: acc });
      } else {
        const key = `d:${part}`;
        let sub = cur.children.get(key);
        if (!sub || sub.kind !== 'folder') {
          sub = { kind: 'folder', name: part, fullPath: acc, children: new Map() };
          cur.children.set(key, sub);
        }
        cur = sub;
      }
    }
  }
  return root;
}

function sortChildren(map: Map<string, TreeNode>): TreeNode[] {
  return Array.from(map.values()).sort((a, b) => {
    if (a.kind !== b.kind) return a.kind === 'folder' ? -1 : 1;
    const aMain = /^main\./i.test(a.name) ? 0 : 1;
    const bMain = /^main\./i.test(b.name) ? 0 : 1;
    if (aMain !== bMain) return aMain - bMain;
    return a.name.localeCompare(b.name);
  });
}

export function mountFileExplorer(options: FileExplorerOptions): FileExplorerController {
  const { tree } = options;
  tree.expandMode = 'singleClick';
  tree.indent = 14;
  tree.indentGuides = 'onHover';

  const closedFolders = new Set<string>();
  const fileItemMap = new Map<string, { item: VscodeTreeItem; label: HTMLSpanElement; badge: HTMLSpanElement }>();
  let lastFilesKey = '';
  let totalFiles = 0;

  // `@vscode-elements/elements` emits `detail: VscodeTreeItem[]` at runtime
  // (even though its `.d.ts` declares `{ selectedItems }`), so handle both shapes!
  tree.addEventListener('vsc-tree-select', (ev: Event) => {
    const detail = (ev as CustomEvent<unknown>).detail;
    let item: VscodeTreeItem | undefined;
    if (Array.isArray(detail)) {
      item = detail[0] as VscodeTreeItem | undefined;
    } else if (detail && typeof detail === 'object' && 'selectedItems' in detail) {
      const list = (detail as { selectedItems?: VscodeTreeItem[] }).selectedItems;
      item = list?.[0];
    }
    const filePath = item?.dataset?.filePath;
    if (filePath) {
      options.onSelectFile(filePath);
    }
  });

  // Track folder `open` attribute mutations directly (Shadow DOM calls stopPropagation on click)
  const openObserver = new MutationObserver((mutations) => {
    for (const m of mutations) {
      if (m.type === 'attributes' && m.attributeName === 'open' && m.target instanceof HTMLElement) {
        const folderPath = m.target.dataset.folderPath;
        if (!folderPath) continue;
        if (m.target.hasAttribute('open')) closedFolders.delete(folderPath);
        else closedFolders.add(folderPath);
      }
    }
  });
  openObserver.observe(tree, { attributes: true, subtree: true, attributeFilter: ['open'] });

  function createActionIcon(
    name: string,
    label: string,
    onClick: (e: MouseEvent) => void,
  ): HTMLElement {
    const icon = document.createElement('vscode-icon');
    icon.setAttribute('name', name);
    icon.setAttribute('size', '13');
    icon.setAttribute('label', label);
    icon.setAttribute('title', label);
    icon.setAttribute('action-icon', '');
    icon.addEventListener('click', (e) => {
      e.stopPropagation();
      e.preventDefault();
      onClick(e);
    });
    return icon;
  }

  function applyBadge(badge: HTMLSpanElement, counts?: { errors: number; warnings: number }) {
    if (counts && (counts.errors > 0 || counts.warnings > 0)) {
      badge.className =
        counts.errors > 0
          ? 'min-w-[16px] text-center px-1 rounded-full font-mono text-[10px] font-bold bg-light-error/15 dark:bg-dark-error/20 text-light-error dark:text-dark-error'
          : 'min-w-[16px] text-center px-1 rounded-full font-mono text-[10px] font-bold bg-light-secondary/15 dark:bg-dark-secondary/20 text-light-secondary dark:text-dark-secondary';
      badge.textContent = counts.errors > 0 ? String(counts.errors) : String(counts.warnings);
    } else {
      badge.className = 'hidden';
      badge.textContent = '';
    }
  }

  function buildNodeEl(node: TreeNode): VscodeTreeItem {
    const item = document.createElement('vscode-tree-item') as VscodeTreeItem;

    if (node.kind === 'folder') {
      item.branch = true;
      item.open = !closedFolders.has(node.fullPath);
      item.dataset.folderPath = node.fullPath;
      item.title = node.fullPath;

      const closedIcon = createFolderIconSvg(false);
      closedIcon.setAttribute('slot', 'icon-branch');
      const openIcon = createFolderIconSvg(true);
      openIcon.setAttribute('slot', 'icon-branch-opened');
      item.append(closedIcon, openIcon);

      const label = document.createElement('span');
      label.className = 'font-label text-[13px] font-medium truncate';
      label.textContent = node.name;
      item.append(label);

      for (const child of sortChildren(node.children)) {
        item.append(buildNodeEl(child));
      }
      return item;
    }

    const lang = detectFileLanguage(node.fullPath);
    item.dataset.filePath = node.fullPath;
    item.title = node.fullPath;

    const leafIcon = createFileIconSvg(node.name, 15);
    leafIcon.setAttribute('slot', 'icon-leaf');
    item.append(leafIcon);

    const label = document.createElement('span');
    label.className = 'font-label text-[13px] truncate';
    label.textContent = node.name;
    item.append(label);

    const actions = document.createElement('div');
    actions.setAttribute('slot', 'actions');
    actions.className = 'tree-row-actions inline-flex items-center gap-0.5';
    actions.append(
      createActionIcon('edit', `Rename ${node.name}`, () => options.onRenameFile(node.fullPath)),
    );
    if (totalFiles > 1) {
      actions.append(
        createActionIcon('trash', `Delete ${node.name}`, () => options.onDeleteFile(node.fullPath)),
      );
    }
    item.append(actions);

    const dec = document.createElement('div');
    dec.setAttribute('slot', 'decoration');
    dec.className = 'inline-flex items-center gap-1.5 pr-1';

    const badge = document.createElement('span');
    badge.className = 'hidden';
    dec.append(badge);

    const langPill = document.createElement('span');
    langPill.className = `font-mono text-[9.5px] font-bold tracking-tight opacity-85 ${lang.colorClass}`;
    langPill.textContent = lang.shortLabel;
    dec.append(langPill);

    item.append(dec);
    fileItemMap.set(node.fullPath, { item, label, badge });
    return item;
  }

  return {
    render({ files, activeFile, countsByFile }) {
      const sortedKey = [...files].sort().join('\0');
      if (sortedKey !== lastFilesKey) {
        lastFilesKey = sortedKey;
        totalFiles = files.length;
        fileItemMap.clear();
        const root = buildTree(files);
        const frag = document.createDocumentFragment();
        for (const child of sortChildren(root.children)) {
          frag.append(buildNodeEl(child));
        }
        tree.replaceChildren(frag);
      }

      // Patch selection & diagnostic badges in place (preserves focus, scroll, and hover state!)
      for (const [path, rec] of fileItemMap.entries()) {
        const isActive = path === activeFile;
        if (rec.item.selected !== isActive) {
          rec.item.selected = isActive;
        }
        rec.label.className = isActive
          ? 'font-label text-[13px] font-medium truncate'
          : 'font-label text-[13px] truncate';
        applyBadge(rec.badge, countsByFile[path]);
      }
    },
    expandAll() {
      closedFolders.clear();
      tree.expandAll();
    },
    collapseAll() {
      tree.querySelectorAll<VscodeTreeItem>('vscode-tree-item[data-folder-path]').forEach((el) => {
        if (el.dataset.folderPath) closedFolders.add(el.dataset.folderPath);
      });
      tree.collapseAll();
    },
  };
}
