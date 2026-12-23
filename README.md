# Golden Hour

**Which parts of Hyderabad cannot reach a hospital within 10 minutes by road?**

[![tests](https://github.com/saiiexd/golden-hour/actions/workflows/tests.yml/badge.svg)](https://github.com/saiiexd/golden-hour/actions/workflows/tests.yml)
[![demo](https://img.shields.io/badge/live%20demo-GitHub%20Pages-f5b03b)](https://saiiexd.github.io/golden-hour/)
[![code: MIT](https://img.shields.io/badge/code-MIT-blue)](LICENSE)
[![data: ODbL](https://img.shields.io/badge/data-ODbL%20%C2%A9%20OpenStreetMap-7ebc6f)](https://www.openstreetmap.org/copyright)

Golden Hour computes a modelled drive time from every road junction in Hyderabad to its nearest hospital. It runs multi-source Dijkstra on the OpenStreetMap road graph, finds the single new hospital site that brings the most streets within reach, and shows the result as waves of light spreading from each hospital along the real streets.

[![Film still: one new hospital in north-east Hyderabad, with the streets it brings within reach in teal](docs/poster.png)](https://saiiexd.github.io/golden-hour/golden-hour-hyderabad-720p.mp4)

**Live demo:** https://saiiexd.github.io/golden-hour/ (interactive 3D map). **Film (with sound):** [24 s, 720p](https://saiiexd.github.io/golden-hour/golden-hour-hyderabad-720p.mp4), or [play it live in the browser](https://saiiexd.github.io/golden-hour/?mode=film).

## At a glance

- **4.2%** of Hyderabad's road network is more than 10 minutes from the nearest public or emergency hospital.
- **One new hospital**, placed by a greedy search in the north-east, brings 3,427 more junctions within 10 minutes and cuts that share to **1.7%**.
- **Real data at city scale:** 231,919 road junctions and 601,709 road links from OpenStreetMap, plus 57 hospital sites from a reviewed list.
- **Fast:** one search over the whole city takes 0.6 s in plain Python with `heapq`. The greedy search tests 1,350 candidate sites in 18 s.
- **Verified:** on the real city, the project's own Dijkstra gives exactly the same drive times as networkx at every junction, and picks the same new site.
- **A boundary error, caught and fixed:** the first run ignored hospitals just outside the city limit and reported 8.8%, about twice the corrected figure. Hospitals in a 5 km ring outside the boundary now count.

> All times are **modelled free-flow drive times** to the nearest public or emergency hospital. OpenStreetMap road speeds in India are mostly estimated from road type, and traffic is not modelled, so real times are longer. Read the numbers as a comparison between areas, not as ambulance response times.

## How it works

```
OpenStreetMap
   │ fetch      roads + hospitals (study area + 5 km ring)
   ▼
   │ prepare    compact arrays: 231,919 nodes, 601,709 edges, time per edge
   ▼
   │ hospitals  reviewed list: 1,090 OSM features → 68 included → 57 sites
   ▼
   │ solve      multi-source Dijkstra: time from every node to nearest hospital
   │            greedy search: the one new site that rescues the most nodes
   ▼
   │ export     typed arrays + manifest (arrival time per street vertex)
   ▼
   │ renderer   Three.js shader lights each street as the clock passes it
   ▼
   │ record     scripted film, rendered frame by frame into ffmpeg
```

### The algorithms

All three live in [`pipeline/src/goldenhour/algo/`](pipeline/src/goldenhour/algo/). They are plain Python plus `heapq`, with no graph library.

- **Multi-source Dijkstra on the reversed graph.**
  - Every hospital goes into one priority queue at distance 0. A single search then gives each node its distance to the *nearest* hospital. This equals running one search per hospital and taking the minimum, but costs as much as one search: O((V + E) log V).
  - The question is the time *to* a hospital, so the search runs over reversed edges. This keeps one-way streets correct.
- **Bounded Dijkstra.** It searches from one candidate site and stops as soon as the next-closest node is beyond 10 minutes, so it only explores the area that matters.
- **Greedy new site.**
  - Candidates are one road node per 500 m grid cell, taken from areas more than 5 minutes from any hospital (1,350 for Hyderabad).
  - Each candidate scores the number of study-area nodes it would bring from beyond 10 minutes to within 10 minutes.
  - For a single new site this is exact over the candidate set. For several sites, greedy is a heuristic, not an optimum.

[`reference.py`](pipeline/src/goldenhour/reference.py) holds networkx versions of the same functions. They are used only as a test oracle. [`tests/algo`](pipeline/tests/algo/) checks hand-worked cases, then random graphs (with parallel and zero-weight edges), then the full city.

### The renderer

- **Drawing:** every street piece is one line segment carrying its arrival time at each vertex. Inside a street, times are interpolated from its two ends, so the wave moves smoothly along it.
- **Animation:** one time uniform drives the whole thing, so the CPU does no work per frame.
- **Colour:** gold means within 10 minutes. Crimson means still out of reach after 10 minutes. Teal marks the streets the new hospital brings within reach.
- **The film:** it is a pure function of time ([`web/src/film.js`](web/src/film.js)). [`web/scripts/record.mjs`](web/scripts/record.mjs) renders it frame by frame in headless Chromium and pipes the frames to ffmpeg, so the video is smooth however slow the machine is.
- **The soundtrack:** [`web/scripts/score.mjs`](web/scripts/score.mjs) mixes it onto the film from three public-domain clips, timed to the story. A heartbeat speeds up as the clock runs; at 10 minutes the music ducks under a low boom and the heart skips a beat; when the new hospital appears the music lifts and the heartbeat slows. Credits: [`web/audio/CREDITS.md`](web/audio/CREDITS.md).

![At 10 minutes: gold streets are within reach, crimson streets are not](docs/gaps.png)

## Results

| Hyderabad (study area, 139,511 road nodes) | Share beyond 10 min |
|---|---|
| First run: city boundary only, no 5 km ring (earlier, unreviewed hospital list) | 8.8% |
| **All reachable hospitals (5 km ring included)** | **4.2%** |
| **With one new hospital (greedy, north-east)** | **1.7%** |

46 study-area nodes (0.03%) have no legal route to any hospital, most likely because of one-way tagging in the OSM data.

## Limitations

- **Free-flow times:** there is no traffic, and most speeds are estimated from road type. Real times are longer.
- **Roads, not people:** shares count road nodes, not people. A population-weighted version (for example with WorldPop) would be the next step.
- **The hospital list is a modelling choice:** public general hospitals plus hospitals tagged `emergency=yes`, minus specialist places. It was reviewed by name and tag only, not checked on the ground. Every row and the reason for its decision are in [`pipeline/hospitals/hyderabad.csv`](pipeline/hospitals/hyderabad.csv).
- **The new site is a road node chosen by an algorithm,** not a planning recommendation. Land, cost and demand are not considered.

## Quickstart

You need Python 3.12 with [uv](https://docs.astral.sh/uv/), Node 20 or newer, and ffmpeg (only for the film and its soundtrack).

Run the interactive map (the Hyderabad data snapshot is included):

```sh
cd web
npm install
npm run dev                  # http://localhost:5173
```

Rebuild the data from OpenStreetMap:

```sh
cd pipeline
uv sync --all-groups
uv run python -m goldenhour fetch hyderabad       # download roads + hospitals (a few minutes)
uv run python -m goldenhour prepare hyderabad     # GraphML -> compact arrays
uv run python -m goldenhour hospitals hyderabad   # refresh the hospital list; reviewed rows are kept
uv run python -m goldenhour solve hyderabad       # drive times + best new site (~20 s)
uv run python -m goldenhour export hyderabad      # write web/public/data/hyderabad/
uv run pytest -q                                  # 39 tests (one needs the downloaded data)
```

Render the film (keep `npm run dev` running in another terminal):

```sh
cd web
npm run record               # -> out/golden-hour-hyderabad.mp4 (1080p, 30 fps, silent)
npm run score                # add the soundtrack (-16 LUFS); safe to re-run
```

Page options:
- `?t=6` freezes the clock at 6 minutes.
- `?mix=1` shows the new hospital.
- `?mode=film` plays the film; add `&play=0&ft=12` to freeze it at 12 s.
- `?bloom=0` turns off the glow.

## Project structure

```
pipeline/                       Python package `goldenhour`
  src/goldenhour/
    algo/                       adjacency list, multi-source + bounded Dijkstra, greedy site
    fetch.py  prepare.py        OSM download (buffered) and conversion to arrays
    hospitals.py                rule-seeded, reviewable hospital list
    solve.py  export.py         run the algorithms, write renderer data
    reference.py                networkx oracle for the tests
  hospitals/hyderabad.csv       the reviewed hospital list
  tests/                        hand-worked, randomised and real-city tests
web/                            Vite + three.js
  src/main.js  roads.js         scene, shaders, HUD, playback
  src/film.js                   the scripted film
  scripts/record.mjs            frame-by-frame recorder
  scripts/score.mjs             soundtrack mix (heartbeat, boom, music)
  audio/                        public-domain (CC0) clips and their credits
  public/data/hyderabad/        exported data snapshot used by the demo
docs/                           poster, stills and the 720p film
```

Design decisions and their reasons are in [DECISIONS.md](DECISIONS.md). The build log is in [PLAN.md](PLAN.md).

## Licence

The code is under the [MIT](LICENSE) licence. Road and hospital data are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), under the ODbL; files derived from that data are under the ODbL as well (see [DATA_LICENSE.md](DATA_LICENSE.md)). The soundtrack clips are CC0 public domain ([credits](web/audio/CREDITS.md)).
