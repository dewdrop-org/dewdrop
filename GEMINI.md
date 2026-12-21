# GEMINI.md

Project-specific instructions for Gemini agents working in the **Dewdrop** repository. Follow these rules in addition to [`AGENTS.md`](AGENTS.md).

---

## Core Engineering Rules

### 1. Dogfood Dewdrop Everywhere
- Use Dewdrop's own compiler, runtime, formal verifier (`--prove`), debugger (`dewbug`), formatter (`dewfmt`), test runner (`dewtest`), and developer tools wherever possible.
- Never route around a limitation in Dewdrop by introducing a parallel external implementation, a second interpreter/semantics, or an outside toolchain.

### 2. Formal Verification Belongs in Dewdrop—Never External Proof Assistants
- Write and verify all formal specifications, invariants, and soundness theorems directly in Dew using Dewdrop's native `--prove` system against the single shared semantics (`self_host/00_schema/eval_semantics.dew`).
- **Do not reach for Lean, Coq/Rocq, Z3, or any other external proof assistant.**
- **Treat expressiveness gaps as Dewdrop bugs:** If Dewdrop's proof syntax, abstract domain, induction/termination engine, or trusted `K_CORE` kernel cannot represent or discharge a valid property natively, treat that as a missing feature or bug in Dewdrop itself—fix or extend Dewdrop's own prover and kernel rather than reaching outside the repo or weakening the proof into a tautology.

### 3. Fail Closed on `[UNDECIDED]` and Strive for True Soundness
- Treat every `[UNDECIDED]` proof outcome strictly as **fail-closed**—never as a passing verdict, never silently silenced with `assume`, and never allowed to drive certified facts or optimizer guard/bounds elision.
- Strive to prove everything is genuinely sound to the best of our ability: close real `K_CORE` soundness holes, eliminate trust leaks between untrusted producer passes (`K_EXT`) and the trusted kernel (`K_CORE`), verify real compiler passes rather than stand-in stubs, and test adversarial counterexamples.

### 4. Debug with `dewbug`—Never `gdb` or `lldb`
- Use Dewdrop's 100% self-hosted debugger (`just dewbug` / `./build/dewbug`) for all debugging tasks (see [`docs/debugging-guide.md`](docs/debugging-guide.md)).
- **Do not use `gdb` or `lldb`.** Always bound interactive debugger and emulator runs with `timeout`.

### 5. No External Tooling (Except Python for Cross-Platform Scripting)
- Do not introduce new external tools, languages, compilers, or dependencies into the repository or its verification gates.
- External scripting is limited to **Python** (via `scripts/dew-python`) strictly where cross-platform build, test, or CI orchestration is required. All user-facing developer tooling must remain 100% compiled Dew.
