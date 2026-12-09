# ACO–WSN

Wireless sensor network deployment with coverage, connectivity and energy objectives. Three ACO strategies (Reactive, Causal Reserve Joint, Causal Efficiency) are evaluated with optional Greedy and Hill Climbing. The VI and EN demos share one source tree and one set of measured Intel Lab inputs. This repository is the refactored source of the 57-slide CORRECTED release; it does not introduce a new scientific policy.

## Run / Chạy chương trình

Requirements: Python 3.11–3.14, NumPy `>=1.26,<3` for Synthetic. On Windows, run `START_FOR_ALL.bat` for Vietnamese or `START_FOR_ALL.bat EN` for English. The launcher builds the selected edition in `.build/` on first use and starts its original one-click presentation. After editing source, explicitly rebuild before launching. HTTP browser demo is the default; optional Office Content Add-in still requires one-time setup and actual insertion on Windows. No private certificate is bundled.

```bash
python -m pip install -r requirements.txt
python tools/build.py --lang both --check
python tools/build.py --lang both --zip
```

The last command produces two independent teaching packages in `dist/`. Unzip a package and run its own `START_FOR_ALL.bat`. `python tools/build.py --lang VI` only materializes files. Close running demos before rebuilding the same edition; `.build` is disposable.

## Source layout / Cấu trúc mã nguồn

| Path | Purpose |
| --- | --- |
| `src/engine/` | Shared application engine and optimization helpers |
| `src/algorithms/` | Named entry modules for Reactive, Reserve Joint and Synthetic |
| `src/audit/` | Audit, benchmark and verification scripts |
| `src/office/` | Shared Add-in, HTTP/HTTPS launcher and UI |
| `src/web/` | Common web assets |
| `src/bootstrap/` | Environment and legacy path preparation |
| `locales/VI`, `locales/EN` | Language-specific dashboard, tests and presentation files |
| `research/locked/` | Exact source snapshots referenced by scientific provenance hashes |
| `research/history/` | Historical policy/simulator/benchmark dependencies; not separate releases |
| `research/evidence/` | Frozen benchmark artifacts and corrected Lifetime results |
| `research/reproduction/` | Reproduction evidence from the corrected release |
| `datasets/` | Shared Intel Lab inputs |
| `tests/` | Shared regression tests |
| `tools/build.py`, `build_map.json` | Deterministic materialization of the legacy-compatible runtime layout |

The readable source names are mapped back to the existing runtime module names on build. This is intentional: the versioned identifiers, historical endpoint paths, metric keys and file names remain part of the research protocol. Do not change `research/locked/`, rewrite historical seals, or delete historical dependencies solely because they appear old. The active code was reformatted without changing its parsed Python AST; comments in hash-locked source are retained. Test and runtime imports resolve in the generated engine tree, not directly from `src/`.

## Review workflow

1. Work on source files in `src/`, `locales/` or the appropriate `research/history/` dependency, not `.build/`.
2. Run `python tools/build.py --lang both --check` after changes. It materializes the original runtime layout, validates seals, runs each language's tests, and regenerates/verifies delivery checksums. It does not regenerate scientific benchmark data.
3. Review differences in source, tests and evidence separately. New research results should be stored separately from locked datasets; never use delivery manifest updates to claim new scientific validation.
4. Run a real demo with `START_FOR_ALL.bat`, and verify the optional Embedded view on Windows PowerPoint if needed.

GitHub Actions checks both languages on Ubuntu. `.build/`, `dist/`, virtual environments and local TLS keys are excluded from Git. The GitHub-ready archive has not been pushed. Before making a public repository, review data redistribution rights, paper references, student names in presentations/reports and ownership/licensing of the code. Historical reports are preserved for provenance; the current 57-slide CORRECTED presentation is authoritative for the corrected Lifetime metrics.
