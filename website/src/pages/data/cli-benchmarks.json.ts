import type { APIRoute } from 'astro';
import { CLI_BENCHMARKS } from '../../data/benchmarks';

export const GET: APIRoute = () =>
  new Response(JSON.stringify(CLI_BENCHMARKS), {
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
  });
