/**
 * Browser terminal output renderer powered by `libghostty` (`ghostty-web`),
 * using Ghostty's real WebAssembly VT100/ANSI parser and Canvas renderer with
 * automatic `FitAddon` resizing and live Dewdrop light/dark theme switching.
 */

import { FitAddon, init as initGhostty, Terminal, type ITheme } from 'ghostty-web';

const DARK_THEME: ITheme = {
  background: '#0D2233',
  foreground: '#EAF4FC',
  cursor: '#FFD54A',
  cursorAccent: '#0D2233',
  selectionBackground: '#234762',
  selectionForeground: '#FFFFFF',
  black: '#1C3B54',
  red: '#FFB4AB',
  green: '#7BDC93',
  yellow: '#FFD54A',
  blue: '#8FD0FF',
  magenta: '#C4A5FF',
  cyan: '#5EE0C1',
  white: '#EAF4FC',
  brightBlack: '#7D9CB5',
  brightRed: '#FF9D6E',
  brightGreen: '#A8EBB8',
  brightYellow: '#FFC93F',
  brightBlue: '#B9E3FF',
  brightMagenta: '#DCCBFF',
  brightCyan: '#9AF0DB',
  brightWhite: '#FFFFFF',
};

const LIGHT_THEME: ITheme = {
  background: '#F7FCFF',
  foreground: '#10283B',
  cursor: '#10283B',
  cursorAccent: '#F7FCFF',
  selectionBackground: '#FFD54A',
  selectionForeground: '#10283B',
  black: '#10283B',
  red: '#B3261E',
  green: '#23784A',
  yellow: '#9A6400',
  blue: '#1A62B5',
  magenta: '#6B3FC0',
  cyan: '#0E7A63',
  white: '#557590',
  brightBlack: '#557590',
  brightRed: '#7A0A0A',
  brightGreen: '#17633F',
  brightYellow: '#A8461A',
  brightBlue: '#1C4A78',
  brightMagenta: '#7046C8',
  brightCyan: '#0E8A6E',
  brightWhite: '#10283B',
};

const MAX_RAW_TRANSCRIPT_CHARS = 128 * 1024;
// eslint-disable-next-line no-control-regex
const ANSI_FALLBACK_STRIP_RE = /\x1b(?:\[[0-9;?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[@-Z\\-_])/g;

function normalizeNewlines(text: string): string {
  return text.replace(/\r?\n/g, '\r\n');
}

export interface GhosttyTerminalController {
  clear(): void;
  writeRaw(text: string): void;
  writeln(text?: string): void;
  writeBanner(cmd: string): void;
  writeError(text: string): void;
  writeWarning(text: string): void;
  writeSuccess(text: string): void;
  writeDim(text: string): void;
  fit(): void;
  getPlainText(): string;
  dispose(): void;
}

let ghosttyInitPromise: Promise<void> | null = null;

function ensureGhosttyInit(): Promise<void> {
  if (!ghosttyInitPromise) {
    ghosttyInitPromise = initGhostty().catch((err) => {
      ghosttyInitPromise = null;
      throw err;
    });
  }
  return ghosttyInitPromise;
}

export async function mountGhosttyTerminal(container: HTMLElement): Promise<GhosttyTerminalController> {
  await ensureGhosttyInit();

  const isDark = () => document.documentElement.classList.contains('dark');
  const currentTheme = () => (isDark() ? DARK_THEME : LIGHT_THEME);

  let lastDark = isDark();
  let rawTranscript = '';
  let term: Terminal | null = null;
  let fitAddon: FitAddon | null = null;
  let deferredFitTimer: ReturnType<typeof setTimeout> | null = null;

  const safeFit = () => {
    try {
      if (fitAddon && container.clientWidth > 20 && container.clientHeight > 20) {
        fitAddon.fit();
      }
    } catch {
      // Ignore transient zero-size layout passes
    }
  };

  // Re-fit after 60 ms as well to overcome FitAddon's internal 50 ms debounce lock
  const scheduleFit = () => {
    safeFit();
    if (deferredFitTimer) clearTimeout(deferredFitTimer);
    deferredFitTimer = setTimeout(() => {
      deferredFitTimer = null;
      safeFit();
    }, 65);
  };

  function createTerminalInstance() {
    if (fitAddon) {
      fitAddon.dispose();
      fitAddon = null;
    }
    if (term) {
      term.dispose();
      term = null;
    }
    const theme = currentTheme();
    container.replaceChildren();
    container.style.backgroundColor = theme.background ?? '';

    const nextTerm = new Terminal({
      fontFamily: '"Fira Code", ui-monospace, SFMono-Regular, Menlo, monospace',
      fontSize: 13,
      cursorBlink: false,
      cursorStyle: 'bar',
      scrollback: 2000,
      convertEol: false,
      disableStdin: true,
      theme,
    });
    const nextFit = new FitAddon();
    nextTerm.loadAddon(nextFit);
    nextTerm.open(container);

    // Prevent mobile soft keyboard from popping up when tapping read-only output
    container.setAttribute('inputmode', 'none');
    if (container.getAttribute('contenteditable') === 'true') {
      container.setAttribute('contenteditable', 'false');
    }

    term = nextTerm;
    fitAddon = nextFit;

    // Fit synchronously BEFORE replaying transcript so lines don't prematurely wrap at 80 cols
    safeFit();

    nextTerm.write('\x1b[?25l');
    if (rawTranscript) {
      nextTerm.write(normalizeNewlines(rawTranscript));
    }
    nextFit.observeResize();
    requestAnimationFrame(scheduleFit);
  }

  createTerminalInstance();

  // Re-measure once Fira Code finishes loading
  if (typeof document !== 'undefined' && document.fonts?.ready) {
    document.fonts.ready.then(() => scheduleFit()).catch(() => {});
  }

  const themeObserver = new MutationObserver(() => {
    const nowDark = isDark();
    if (nowDark === lastDark) return;
    lastDark = nowDark;
    createTerminalInstance();
  });
  themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });

  const append = (raw: string) => {
    rawTranscript += raw;
    if (rawTranscript.length > MAX_RAW_TRANSCRIPT_CHARS) {
      rawTranscript = rawTranscript.slice(rawTranscript.length - MAX_RAW_TRANSCRIPT_CHARS);
    }
    term?.write(normalizeNewlines(raw));
  };

  return {
    clear() {
      rawTranscript = '';
      if (term) {
        term.reset();
        term.write('\x1b[?25l');
      }
    },
    writeRaw(text: string) {
      if (!text) return;
      append(text);
    },
    writeln(text = '') {
      append(`${text}\n`);
    },
    writeBanner(cmd: string) {
      append(`\x1b[0m\x1b[?25l\x1b[1;32m$\x1b[0m \x1b[1m${cmd}\x1b[0m\n`);
    },
    writeError(text: string) {
      if (!text) return;
      const lines = text.replace(/\r?\n$/, '').split(/\r?\n/);
      for (const line of lines) {
        append(`\x1b[0m\x1b[?25l\x1b[31m${line}\x1b[0m\n`);
      }
    },
    writeWarning(text: string) {
      if (!text) return;
      const lines = text.replace(/\r?\n$/, '').split(/\r?\n/);
      for (const line of lines) {
        append(`\x1b[0m\x1b[?25l\x1b[33m${line}\x1b[0m\n`);
      }
    },
    writeSuccess(text: string) {
      if (!text) return;
      append(`\x1b[0m\x1b[?25l\x1b[32m${text}\x1b[0m\n`);
    },
    writeDim(text: string) {
      if (!text) return;
      append(`\x1b[0m\x1b[?25l\x1b[90m${text}\x1b[0m\n`);
    },
    fit: scheduleFit,
    getPlainText() {
      // Read rendered lines directly from libghostty's active screen buffer so
      // copied text matches what the user sees (handling \r, clears, and OSC/CSI cleanly).
      try {
        const buf = term?.buffer?.active;
        if (buf && buf.length > 0) {
          const lines: string[] = [];
          for (let y = 0; y < buf.length; y += 1) {
            const line = buf.getLine(y);
            if (line) lines.push(line.translateToString(true));
          }
          while (lines.length > 0 && lines[lines.length - 1] === '') lines.pop();
          if (lines.length > 0) return lines.join('\n');
        }
      } catch {
        // Fallback below
      }
      return rawTranscript.replace(ANSI_FALLBACK_STRIP_RE, '').trim();
    },
    dispose() {
      if (deferredFitTimer) clearTimeout(deferredFitTimer);
      themeObserver.disconnect();
      fitAddon?.dispose();
      term?.dispose();
    },
  };
}
