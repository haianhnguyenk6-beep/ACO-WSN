ACO–WSN — FINAL COURSE PROJECT · 57 SLIDES
1. Extract the ZIP and run START_FOR_ALL.bat. Default mode starts HTTP and opens PowerPoint without certificate/catalog prompts. Synthetic requires Python 3.11–3.14 and NumPy; if Python is missing, saved slides/results open.
2. For Embedded, run SETUP_EMBEDDED_ONCE.bat inside the project folder; approve dependencies and localhost trust only if desired. Later runs reuse trusted TLS.
3. First use: share ONLY Project\Office_Addin\Catalog with your own account (Properties > Sharing > Share). Enter the existing UNC path when asked and confirm registration, or add it manually under File > Options > Trust Center > Trusted Add-in Catalogs, Show in Menu. Do not bypass Office policy; use the browser if blocked.
4. Restart PowerPoint; slide 41 > Home/Insert > Add-ins > Advanced/My Add-ins > Shared Folder > ACO WSN Live EN. Place in the area (0.66,1.89,12.01,4.38 inches); Ctrl+S. One-time insertion on Windows is required; the PPTX does not already contain the registered add-in object. Use F5/Shift+F5. If Office only shows a snapshot or blocks localhost, use Live demo/browser.
5. References: slides 37/42/56; animation 39; video 40; live demo 41. Keep the server window open. Ctrl+C stops servers. No other BAT required. Certificate expires in 90 days; remove only the old certificate from Current User Trusted Root, delete Local_TLS, rerun. Do not bypass TLS errors. Catalog can be removed via Trust Center.
6. Locked Synthetic/short Intel benchmarks unchanged. Lifetime corrected. 15/15 is locked original-policy validation, not all configurations. Windows PowerPoint runtime has not been tested.

REPRODUCTION CHECK — 2026-12-08
V105/V113: 120/120 validation+holdout topologies match; seals unchanged. Historical Intel replay without voltage matches 2400/2400 rows (480 trials x 5 methods). Live measured-voltage replay: 521/2400 rows differ due to the different input. Lifetime holdout: 720/720 rows. Intel factorial: 96/96 rows. Calibration and intermediate historical versions were not rerun.
Linux only; Windows PowerPoint not tested. Slide 40 embeds the MP4; interactive illustration needs START_FOR_ALL. Slide 41 links to localhost live and internal saved results at slide 48. PPTX location is independent, but the backend needs the complete extracted ZIP. Embedded still needs one-time add-in insertion. No Office security bypass.


LIFETIME CORRECTION — 960 runs: 240 development, 720 holdout; 555 changed joint-service round counts. Same protocol/seeds; FND, received packets and energy unchanged. Slide 53: 80.75 / 88.00 / 71.67 rounds. Legacy Word/PDF/slides are historical before this correction; use current 57-slide deck and corrected CSV/HTML. Reproduction/Lifetime_Historical preserves old data.
Benchmark Replay in slide 41 /add-in: choose Intel 48/54 or Synthetic 5×5/7×7, select Benchmark Replay and Greedy/HC settings, then Run. Intel averages 4 seeds 44053–44056; Synthetic uses 44053/61000. Live computed API values match 48/48 rows per language within rounding tolerance.
Windows Office has not been tested; first-time Add-in insertion remains necessary.
