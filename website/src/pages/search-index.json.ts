import type { APIRoute } from 'astro';
import { getDocsSearchIndex } from '../data/docs';

export const GET: APIRoute = () => {
  const items = getDocsSearchIndex().map((item) => ({
    title: item.title,
    pageTitle: item.pageTitle,
    group: item.group,
    snippet: item.snippet,
    keywords: item.keywords,
    slug: item.slug,
    sectionId: item.sectionId ?? '',
  }));
  return new Response(JSON.stringify(items), {
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
  });
};
