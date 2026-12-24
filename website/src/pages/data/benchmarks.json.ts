import type { APIRoute } from 'astro';
import { BENCHMARK_DATASETS } from '../../data/benchmarks';

export const GET: APIRoute = () =>
  new Response(JSON.stringify(BENCHMARK_DATASETS), {
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
  });
