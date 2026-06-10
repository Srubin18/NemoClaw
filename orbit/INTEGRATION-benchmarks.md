# Integrating benchmarks.py into report.py

1. `import benchmarks` at the top of report.py; no other dependencies (pure stdlib, no engine import needed).
2. In each opportunity block, render **exactly one** cited line: `claims = benchmarks.get_claims(opp.process.pattern)`, take `claims[0]` (list is pre-sorted SA-first, then newest), skip the block silently if the list is empty.
3. Render it as a visually distinct footnote line, e.g. `Benchmark: <claim>` in smaller/grey type — never inline with the savings math, so readers cannot mistake it for the customer's own numbers.
4. Keep the `[SA benchmark]` / `[Global benchmark]` prefix that `get_claims()` emits — it is the labelling rule, do not strip it.
5. Phrasing rule (hard): never write "businesses like yours", "your peers", or "our clients see" around these lines; allowed framing is "Published benchmark for context:".
6. The claim string already ends with source, year and URL — always render all three; in PDF output make the URL a live hyperlink, never drop it to save space.
7. Do not feed benchmark values into engine.py math (scores, ranges, payback); they are context-only and must never alter computed savings.
8. NEVER-gated patterns (statutory_filing, trust_payments, etc.) get no benchmark line — `get_claims()` already returns `[]` for them.
9. Optionally open the report summary with one line from `benchmarks.get_context_claims()` (e.g. the UNDP SME-GDP fact) under the same phrasing rules.
10. Add a one-line disclaimer in the report footer: "Benchmarks are published industry/public statistics (source and year shown), not data from this business or ORBIT's client base." Check `benchmarks.coverage()` in tests to ensure no automatable pattern is uncovered.
