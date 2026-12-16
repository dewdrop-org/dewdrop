export function stripInlineMarkdown(text: string): string {
  return text.replace(/`/g, '').replace(/\*\*/g, '');
}

export function formatInlineMarkdown(text: string): string {
  const escaped = text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
  const codeSpans: string[] = [];
  const withPlaceholders = escaped.replace(/`([^`]+)`/g, (_match, inner: string) => {
    const idx = codeSpans.length;
    codeSpans.push(
      `<code class="font-mono text-mono-sm px-1.5 py-0.5 rounded-sm bg-light-surface-container dark:bg-dark-surface-container-high border border-light-outline-hairline dark:border-dark-outline-hairline text-light-on-surface dark:text-dark-on-surface">${inner}</code>`,
    );
    return `\u0000CODE${idx}\u0000`;
  });
  return withPlaceholders
    .replace(
      /\*\*([^*]+)\*\*/g,
      '<strong class="font-semibold text-light-on-surface dark:text-dark-on-surface">$1</strong>',
    )
    .replace(/\*([^*]+)\*/g, '<em>$1</em>')
    .replace(/\u0000CODE(\d+)\u0000/g, (_match, idxStr: string) => codeSpans[Number(idxStr)] ?? '');
}
