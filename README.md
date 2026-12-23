# Golden Hour

Which parts of Hyderabad cannot reach a hospital within 10 minutes by road?

The pipeline computes a modelled drive time from every road junction to the nearest hospital. It uses multi-source Dijkstra on the OpenStreetMap road graph. A Three.js page then shows the answer as waves of light spreading from each hospital along real streets. Finally, the page adds the one new hospital that shrinks the gap the most.

> Modelled free-flow drive time to the nearest public or emergency hospital. OSM road speeds in India are mostly imputed; real times with traffic are longer.

[![One new hospital in north-east Hyderabad: rescued streets in teal](docs/poster.png)](docs/golden-hour-hyderabad-720p.mp4)

*Click for the 24 s film (720p). Crimson: streets more than 10 min from a hospital. Teal: streets one new hospital brings within reach.*

## Result (Hyderabad, 23 Dec 2026)

- **Today:** 4.2% of the road network inside the city boundary is more than 10 minutes from the nearest public or emergency hospital (57 hospital sites).
- **With one new hospital:** placed by a greedy search in the north-east, it rescues 3,427 road junctions and cuts that share to 1.7%.
- **Method:**
  - Hospitals within 5 km outside the boundary count, so edge areas are not falsely dark.
  - Drive times come from the project's own heapq Dijkstra, and they match networkx exactly.
  - The hospital list is desk-reviewed (`pipeline/hospitals/hyderabad.csv`).
  - Times are free-flow, with no traffic.

![At 10 minutes: crimson streets are still out of reach](docs/gaps.png)

The full-quality film (1080p) is rendered locally with `npm run record` into `out/` (not tracked: it is over GitHub's file size limit).

## Layout

```
pipeline/                 Python 3.12, uv
  src/goldenhour/
    algo/                 the project's algorithms (adjacency list, heapq Dijkstra, greedy)
    fetch.py              OSM download (roads + hospitals, buffered)
    prepare.py            GraphML -> compact arrays (data/processed/*.npz)
    hospitals.py          reviewed hospital list (hospitals/<slug>.csv)
    reference.py          networkx versions of the algo/ contracts
    solve.py              drive times + greedy new site
    export.py             typed arrays + manifest for the web
  tests/base/             scaffold tests (always green)
  tests/algo/             algorithm tests: hand-worked cases + networkx comparisons
  hospitals/              the reviewed hospital lists (tracked)
  data/                   raw, processed, cache (not tracked)
web/                      Vite + three.js 0.188.0
  src/main.js             scene, camera, bloom, HUD, playback
  src/roads.js            road and hospital shaders
  src/film.js             the scripted 24 s film (pure function of time)
  scripts/record.mjs      frame-by-frame capture -> ffmpeg
  public/data/<slug>/     exported city (not tracked)
```

## Run

All commands start in `pipeline/` unless they say `web/`.

```sh
cd pipeline
uv sync --all-groups

uv run python -m goldenhour fetch hyderabad        # network; only to refresh data
uv run python -m goldenhour prepare hyderabad      # ~2-3 min (reads the 220 MB GraphML)
uv run python -m goldenhour hospitals hyderabad    # seed/refresh the CSV, keeps reviewed rows
uv run python -m goldenhour solve hyderabad        # own engine (~20 s); --engine reference = networkx
uv run python -m goldenhour export hyderabad       # same --engine as solve

uv run pytest tests/base -q                        # scaffold
uv run pytest tests/algo -q                        # algorithms vs networkx

cd ../web
npm install
npm run dev                                        # http://localhost:5173
npm run record                                     # with dev running: renders out/golden-hour-hyderabad.mp4
```

Page options:
- `?t=6` freezes the time at 6 minutes.
- `?mix=1` shows the new hospital.
- `?play=0` stops autoplay.
- `?bloom=0` turns off the glow.
- `?mode=film` plays the scripted film; add `&play=0&ft=12` to freeze it at 12 s.

Plan and status: [PLAN.md](PLAN.md). The reasons behind each choice: [DECISIONS.md](DECISIONS.md).

Road and hospital data © OpenStreetMap contributors (ODbL).
