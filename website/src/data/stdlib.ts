import { buildStdlibDocs } from '../../scripts/generate-stdlib-docs.mjs';

export interface StdlibParam {
  name: string;
  type: string;
  description: string;
}

export interface StdlibFunction {
  id: string;
  name: string;
  namespace: string | null;
  shortName: string;
  typeParams: string[];
  params: StdlibParam[];
  returnType: string;
  returnDescription: string;
  signature: string;
  description: string;
  example: string;
  isUnsafe: boolean;
  isRecursive: boolean;
  externAbi: string | null;
  externSymbol: string | null;
  featureGate: string | null;
  section: string | null;
  line: number;
}

export interface StdlibType {
  id: string;
  name: string;
  kind: 'struct' | 'enum' | 'opaque-enum' | 'type';
  typeParams: string[];
  definition: string;
  description: string;
  line: number;
}

export interface StdlibConst {
  id: string;
  name: string;
  type: string;
  value: string;
  description: string;
  line: number;
}

export interface StdlibModuleDoc {
  name: string;
  slug: string;
  filename: string;
  category: string;
  auto: boolean;
  deps: string[];
  summary: string;
  details: string;
  types: StdlibType[];
  constants: StdlibConst[];
  functions: StdlibFunction[];
}

export interface StdlibDocsBundle {
  generatedFrom: string;
  moduleCount: number;
  totalFunctions: number;
  totalTypes: number;
  totalConstants: number;
  categories: string[];
  modules: StdlibModuleDoc[];
}

export const STDLIB_DOCS = buildStdlibDocs() as StdlibDocsBundle;
export const STDLIB_MODULES: StdlibModuleDoc[] = STDLIB_DOCS.modules;
export const STDLIB_CATEGORIES: string[] = STDLIB_DOCS.categories;

export function getStdlibModule(name: string): StdlibModuleDoc | undefined {
  return STDLIB_MODULES.find((m) => m.name === name);
}

export interface StdlibFunctionGroup {
  id: string;
  title: string;
  subtitle: string;
  isNamespace: boolean;
  functions: StdlibFunction[];
}

/**
 * Group a module's functions cleanly into:
 *   1. Type-namespaced methods (e.g., `HashMap`, `Flags`, `SemVer`, ...)
 *   2. Free / extern functions (preserving source declaration order)
 */
export function groupStdlibFunctions(mod: StdlibModuleDoc): StdlibFunctionGroup[] {
  const nsOrder: string[] = [];
  const nsMap = new Map<string, StdlibFunction[]>();
  const freeFns: StdlibFunction[] = [];

  for (const fn of mod.functions) {
    if (fn.namespace) {
      if (!nsMap.has(fn.namespace)) {
        nsMap.set(fn.namespace, []);
        nsOrder.push(fn.namespace);
      }
      nsMap.get(fn.namespace)!.push(fn);
    } else {
      freeFns.push(fn);
    }
  }

  const groups: StdlibFunctionGroup[] = [];
  const usedIds = new Set<string>();
  const slugify = (s: string) => {
    const base = `group-${s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')}`;
    if (!usedIds.has(base)) {
      usedIds.add(base);
      return base;
    }
    let k = 2;
    while (usedIds.has(`${base}-${k}`)) k++;
    const u = `${base}-${k}`;
    usedIds.add(u);
    return u;
  };

  for (const ns of nsOrder) {
    const fns = nsMap.get(ns)!;
    groups.push({
      id: slugify(ns),
      title: `${ns} methods`,
      subtitle: `${fns.length} method${fns.length === 1 ? '' : 's'} on \`${ns}\``,
      isNamespace: true,
      functions: fns,
    });
  }

  if (freeFns.length > 0) {
    // Check if WASI/Facet extern functions have distinct section labels
    const hasExternSections =
      (mod.name === 'wasi' || mod.name === 'facet') &&
      freeFns.some((f) => Boolean(f.section));
    if (hasExternSections) {
      const secOrder: string[] = [];
      const secMap = new Map<string, StdlibFunction[]>();
      for (const fn of freeFns) {
        const sec = fn.section || 'Host imports';
        if (!secMap.has(sec)) {
          secMap.set(sec, []);
          secOrder.push(sec);
        }
        secMap.get(sec)!.push(fn);
      }
      for (const sec of secOrder) {
        const fns = secMap.get(sec)!;
        groups.push({
          id: slugify(sec),
          title: sec,
          subtitle: `${fns.length} host import${fns.length === 1 ? '' : 's'}`,
          isNamespace: false,
          functions: fns,
        });
      }
    } else {
      groups.push({
        id: 'functions',
        title: nsOrder.length > 0 ? 'Free functions' : 'Functions',
        subtitle: `${freeFns.length} function${freeFns.length === 1 ? '' : 's'}`,
        isNamespace: false,
        functions: freeFns,
      });
    }
  }

  return groups;
}
