---
name: graphify
description: >
  Query a local Graphify code graph (tree-sitter, code-only, no LLM) instead of
  grepping and reading many files: where a symbol is defined, who calls it, what
  a change affects, which tests cover it. Use in story-flow agents when the
  prompt contains `graph=<path to graph.json>`, or when asked for "graphify".
---

# graphify

[Graphify](https://github.com/Graphify-Labs/graphify) (PyPI `graphifyy`, command `graphify`) turns the repository into a knowledge graph. The story-flow orchestrator builds it **code-only** (local tree-sitter parsing; no model, nothing leaves the machine) outside the repository and passes its path as `graph=<abs path>/graphify-out/graph.json`.

## Check once per session

- No `graph=` in the prompt, or `graphify --version` fails: do not use graphify for the rest of the session. Use `grep`/`glob`/`explore` as before. Never install graphify or build the graph yourself.
- The graph reflects the code at the time it was built. Files changed after that (your own edits, review fixes) are not in it: read them directly.

## Usage

Always pass `--graph <path>` from the prompt. Use names from the code (function, class, module, file path), not sentences.

| Need | Command |
|---|---|
| Where is `X` defined (`file:line`) | `graphify def X --graph <g>` |
| Who calls `X` | `graphify callers X --graph <g>` (`--depth 2` for indirect callers) |
| What `X` calls | `graphify callees X --graph <g>` |
| What depends on `X` (impact of a change) | `graphify affected X --depth 2 --graph <g>` |
| Which files import a module/file | `graphify importers <module or path> --graph <g>` |
| Tests that exercise `X` | `graphify tests X --graph <g>` |
| Symbols in a file, in line order | `graphify outline <path> --graph <g>` |
| How `A` reaches `B` | `graphify path A B --graph <g>` (or `graphify chain A B` for a directed call path) |
| One concept and its neighbours | `graphify explain X --graph <g>` |
| Scoped subgraph for a topic | `graphify query "<keywords>" --budget 1500 --graph <g>` |

Exit codes: `0` answer, `3` several nodes matched (pick one of the printed candidates or use a file path), `4` no match (use another name, or fall back to `grep`).

## Rules

1. Graph first, then read: use the graph to find the exact files and line ranges, then read only those ranges. Confirm anything you rely on in the source before planning or editing; edges tagged `INFERRED` are resolved by graphify, not read from the code.
2. Never read `graph.json`, `GRAPH_REPORT.md`, or `graph.html` directly; they are large. Use the commands above.
3. Read-only: never run `graphify extract`, `update`, `watch`, `install`, `hook`, `label`, `add`, `clone`, `global`, `export`, `save-result`, or any command with `--backend`. Only the orchestrator builds the graph.
4. Keep answers small: `--budget` at most 2000 for `query`; prefer `def`/`callers`/`affected` over `query`.
5. Agent permissions still apply; `graphify` is only allowed for the read commands listed above.
