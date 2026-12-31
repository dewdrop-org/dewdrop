import type { APIRoute } from 'astro';
import {
  BENCHMARK_DATASETS,
  CLI_BENCHMARKS,
  FORMAL_BENCHMARKS_DETAIL,
  LINKER_BENCHMARKS,
  SELF_VERIFY_STATS,
} from '../../data/benchmarks';

export const GET: APIRoute = () =>
  new Response(
    JSON.stringify({
      datasets: BENCHMARK_DATASETS,
      cli: CLI_BENCHMARKS,
      formal: FORMAL_BENCHMARKS_DETAIL,
      linker: LINKER_BENCHMARKS,
      selfVerify: SELF_VERIFY_STATS,
    }),
    {
      headers: { 'Content-Type': 'application/json; charset=utf-8' },
    },
  );
