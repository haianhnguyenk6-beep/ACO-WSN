# ACO–WSN

Wireless sensor network deployment with coverage, connectivity and energy objectives. Three ACO strategies (Reactive, Causal Reserve Joint, Causal Efficiency) are evaluated with optional Greedy and Hill Climbing. The VI and EN demos share one source tree and one set of measured Intel Lab inputs. This repository is the refactored source of the 57-slide CORRECTED release; it does not introduce a new scientific policy.

## Run / Chạy chương trình

Requirements: Python 3.11–3.14, NumPy `>=1.26,<3` for Synthetic. On Windows, run `START_FOR_ALL.bat` for Vietnamese or `START_FOR_ALL.bat EN` for English. The launcher checks the selected edition's source fingerprint and rebuilds `.build/` automatically when inputs change. If Python or the build is unavailable, it opens the source presentation (PDF fallback). HTTP browser demo is the default; optional Office Content Add-in still requires one-time setup and actual insertion on Windows. No private certificate is bundled.

```bash
python -m pip install -r requirements.txt
python tools/build.py --lang both --check
python tools/build.py --lang both --zip
```

The last command verifies each edition before publishing its teaching ZIP in `dist/`. Only declared package files are archived; local certificates, virtual environments and build backups are excluded. Unzip a package and run its own `START_FOR_ALL.bat`. `python tools/build.py --lang VI` only materializes files. Close running demos before rebuilding the same edition. Previous builds are retained in `.build/<language>/.previous-*` for recovery; local TLS and the virtual environment are copied to the new build at the same path. A separately saved `Presentation_<language>_Embedded.pptx` is carried over only when the source presentation and Add-in manifest are byte-identical. If either changes, the saved deck remains in the previous private build; review or reinsert the Add-in into the new slide. Local edited originals are always backed up, not automatically carried over. Keep these backups private and remove them manually when no longer needed.

## Benchmark replay / Tái lập bảng số liệu

On slide 41, select Benchmark replay in the live panel. The server fixes Intel to 48/54 motes, four seeds 44053–44056, 24 rounds, PDR 0.12, radius 4 m and measured voltage. Synthetic uses seed 44053 (5×5) or 61000 (7×7), aggregate_matched / surge / single_relay. The server checks SHA-256 of bundled Intel inputs and the saved reference CSV, computes results from the engine, and compares nine displayed metrics for the selected configuration (within 0.005001 rounding tolerance). A changed input or mismatched result returns HTTP 409 instead of claiming a verified replay. Single run remains exploratory. Its Intel voltage selector supports Auto (previous default), Historical (ignore the voltage file), and Measured (reject missing voltage data). The historical setting reproduces the no-voltage engine condition but does not automatically execute the full historical validation/holdout protocol. Benchmark Replay always requires measured voltage and frozen inputs. Intel gzip processing bounds individual lines and total decompressed size; manual imports are limited to 230 MB raw, automatic processing to 235 MB raw. CSV exports record the replay flag, voltage mode and reference SHA-256.

The local Office/browser API rejects cross-origin requests and admits one non-health API operation at a time per server process. This is a local demo guard, not full authentication or a production security guarantee.

## PowerPoint Embedded acceptance (Windows)

The distributed 57-slide PPTX is the original presentation with the video and browser link, NOT an already-inserted Office Content Add-in. In the extracted VI/EN package, use the language's `SETUP_EMBEDDED_ONCE.bat` and follow the local certificate and Trusted Catalog prompts. Share only the `Office_Addin/Catalog` folder with your own account; never share `Local_TLS`. Restart PowerPoint after catalog registration. On slide 41 choose Home > Add-ins > Advanced > Shared Folder and select ACO WSN Live VI or EN. Save As `Presentation_VI_Embedded.pptx` (in Bai_Lam) or `Presentation_EN_Embedded.pptx` (in Project), preserving the original slide deck.

The launcher will open this separate copy only when its slide 41 references the matching Add-in ID and the local trusted HTTPS endpoint is ready. Run `Office_Addin/VERIFY_EMBEDDED.bat` to check that saved deck without entering a command. The verifier does not certify Office runtime behavior. Test the saved copy in PowerPoint Slide Show, switch ACO and routing rounds, run Synthetic 7×7 Replay, and compare the nine metrics. If the catalog is blocked by institutional policy or the WebView fails, use the original browser demo. Do not disable Office security controls. Microsoft setup reference: https://learn.microsoft.com/en-us/office/dev/add-ins/testing/create-a-network-shared-folder-catalog-for-task-pane-and-content-add-ins

Synthetic routing snapshots are optional observations of the original simulator at the end of each round. The original policies and locked source remain unchanged. The browser release test compares SVG edges and node roles to API snapshots. HTTPS read-only dashboard access includes research views; imports and downloads that modify local datasets still require the HTTP mode.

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

GitHub Actions checks both languages on Ubuntu and Windows, including build-lifecycle regression tests. Windows CI does not exercise Microsoft PowerPoint Slide Show. `.build/`, `dist/`, virtual environments and local TLS keys are excluded from Git. This repository is published on GitHub. Review data redistribution rights, paper references, student names in presentations/reports and ownership/licensing of the code. Historical reports are preserved for provenance; the current 57-slide CORRECTED presentation is authoritative for the corrected Lifetime metrics.

## PowerPoint 2016 on Windows

For interactive content on slide 41, select **Slide Show > Set Up Slide Show >
Browsed by an individual (window)**. Clear **Use Presenter View** and **Loop
continuously**. On slide 41 only, clear both advance options. Save the separate
Embedded copy. On the tested Office 2016 MSI installation, full screen could
display a static preview. Use the browser button if controls do not respond.

Keep both catalog paths registered. If Shared Folder disappears, show only
the catalog needed for insertion in the menu and restart PowerPoint. The
saved deck still needs its catalog share and matching HTTPS backend. Never
distribute Local_TLS. A new extraction needs its own local setup. Place the
matching Embedded copy next to the original presentation.

Extract the entire ZIP into a writable local NTFS folder. Run START_FOR_ALL.bat
as the normal user. The engine creates directory junctions inside the extracted
tree. A restricted sandbox can deny this even when ordinary Windows execution
works. Check the extraction location and permissions before considering elevation.
Install the dependencies in requirements-embedded.txt for the Python interpreter
used by the launcher. Verify Synthetic availability as well as the health endpoint.
