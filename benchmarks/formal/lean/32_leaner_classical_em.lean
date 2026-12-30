-- Formal Verification Benchmark 32 (Leaner Corpus classical): Classical excluded middle
-- Mirrors Uncharted-Intelligence/leaner tests/corpus.jsonl (`classical`)
theorem em_prop (p : Prop) : p ∨ ¬p := Classical.em p
