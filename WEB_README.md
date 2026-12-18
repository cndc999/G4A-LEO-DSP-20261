# LEO Doppler Positioning — Academic website

## View
Open `index.html` directly in a browser. It contains the styles, JavaScript, Plotly library and public demo/benchmark data; no backend or CDN is required.

## Integrate into the final Team 4A repository
Copy the three paths below into the corresponding locations at the repository root:
- `index.html`
- `assets/web_template.html`
- `scripts/export_web_data.py`

Do not replace existing source, configurations, agreement or evaluator files.
For GitHub Pages, serve the repository root.

## Rebuild
From the original repository root (with the dependencies installed):
```
python scripts/export_web_data.py
```
The exporter generates five reference demos in a temporary directory, calls the existing baseline and advanced implementations and evaluator, captures diagnostic arrays, and reads the existing benchmark CSV. It rewrites only the generated HTML (and optionally the JSON export). It does not regenerate the private benchmark.

## Provenance
- Public L0–L4 reference configurations: one common receiver, geometry and seed.
- Interactive snapshots: 21 sampled time windows per level, not the full IQ file.
- Benchmark: `artifacts/phase2_map_mc6_2026-12-18.csv`, 100 paired cases, 200 method rows, anonymized benchmark pairs.
- The local cost maps are linearized approximations near the actual fitted solution.
- Private challenge truth/configurations are not embedded.

## Validation
JavaScript syntax checked; all ten sections rendered in headless Chromium, all five noise levels, both algorithm modes, seven metric selectors, and 390px mobile width checked. No JavaScript errors observed. Browser automation disallowed direct file-URL navigation in the test environment, so the actual HTML was loaded into Chromium via set_content.
