# Decisions

**D1. City: Hyderabad.** (23 Dec 2026) Chosen over Jalandhar and Chandigarh after a coverage check on all three. The exploratory check (city boundary only, unreviewed hospital list) put 9 to 10% of road nodes beyond 10 min. The final figure, with the 5 km buffer and the reviewed list, is 4.2% (README, Results).

**D2. Hospital definition: public general hospitals plus `emergency=yes`, minus specialist places.** These are the hospitals likely to treat any emergency.
- The list lives in `hospitals/<slug>.csv` with a reason for every row, so it can be reviewed and argued about. It is not a hidden regex.
- Points within 400 m are merged as one campus.

**D3. Direction: run the search on the reversed graph.** The question is the time from a home TO a hospital. Searching outward from the hospitals over reversed edges gives exactly that, and respects one-way streets.

**D4. Study area plus a 5 km buffer.** Roads and hospitals are fetched beyond the boundary, so edge areas are not falsely dark. Statistics count study-area nodes only (`node_in_study`).

**D5. Greedy candidates: one per 500 m grid cell.** Candidates come from study-area nodes farther than half the threshold, taking the node nearest each cell's mean position. This keeps the greedy step at about 1,400 bounded searches, not one per study node (139,511). It is approximate on purpose, and stated as such.

**D6. Statistics count road nodes, not population.** No reliable open population grid at street level was set up yet. A population-weighted version (WorldPop) is a stretch goal.

**D7. Renderer: Vite + three.js 0.188.0, one LineSegments mesh, reveal in the shader.**
- Arrival time is a vertex attribute and a time uniform drives the reveal, so the animation costs no per-frame CPU work.
- Two-way streets are drawn once, and times are interpolated along each street so the wave moves smoothly.
- The shader writes linear colour and OutputPass converts it to sRGB once.

**D8. Generated data stays out of git, except one demo snapshot.** Raw OSM downloads and processed arrays are rebuilt by the pipeline (`fetch` → `export`). The Hyderabad web export (`web/public/data/hyderabad/`, about 9.5 MB) is committed so the live demo and a fresh clone work without running the pipeline. OSM changes over time, so the snapshot carries its fetch date (`generated` in its manifest).

**D9. Own algorithms, networkx only as a test oracle.** `algo/` is plain Python + heapq. `reference.py` (networkx) exists to check it and is never used for the published result. On Hyderabad the two give identical drive times at every node and pick the same new site.

**D10. Hospital list: desk-reviewed on 23 Dec** (names and OSM tags only, not checked on the ground). 85 rows are marked `reviewed=yes`.
- Changes from the automatic rules: Nizamia (a Unani hospital) is excluded; BBR Super Speciality Hospital (Telugu name, emergency=yes) is included.
- Still excluded: the naturopathy centre, the two unnamed rows, and the children's and cardiac hospitals (emergency care for one specialty only).

**D11. Gap emphasis is crimson, not a colour ramp past the threshold.** Past 10 min the story is "out of reach", so those streets pulse in one colour instead of fading through more shades of orange. Interactive playback ends at 2 x the threshold.

**D12. The film is rendered frame by frame.** It is a pure function of time (`web/src/film.js`). `web/scripts/record.mjs` drives headless Chromium with puppeteer-core (no browser download), seeks each frame, takes a screenshot, and pipes it to ffmpeg (H.264, CRF 16). The video is smooth however slow the renderer is, and every run gives the same frames.

**D13. Soundtrack: three public-domain clips, mixed by script.** One music track (no second tonal clip, so nothing clashes in key), a heartbeat and a low boom, all CC0 from Freesound. `web/scripts/score.mjs` places them on the film's timeline and normalises to -16 LUFS, the usual level for web video. The music is the clip's own opening: it builds to a peak right at the 10-minute reveal.

