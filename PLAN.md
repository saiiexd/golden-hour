# Golden Hour: plan

**Question:** which parts of Hyderabad cannot reach a hospital within 10 minutes by road, and where would one new hospital help most?

**Output:** an interactive Three.js map and a short cinematic recording. Glowing waves spread from each hospital along real streets, unreached streets stay dark, then one new hospital closes part of the gap.

**Label every number as** "modelled free-flow drive time to the nearest public or emergency hospital". OSM speeds in India are mostly imputed, and traffic is not modelled.

## Phases

1. **Data: done (review pending)**
   - Hyderabad roads, fetched with a 5 km buffer (23 Dec): 231,919 nodes (139,511 in the study area) and 601,709 edges.
   - Hospital list seeded in `hospitals/hyderabad.csv` (1,090 rows, 68 included).
   - The buffer mattered. Without it, 8.8% of study nodes were more than 10 min away; with it, 4.2%. Half the "gap" was the boundary artefact.
   - [x] Hospital CSV desk-reviewed (DECISIONS D10). Not verified on the ground.
   - **Result (own engine, identical to networkx):** 4.2% of study-area road nodes are more than 10 min from a public or emergency hospital. One greedy new site in the north-east (node 150459) cuts that to 1.7% (3,427 nodes rescued).
2. **Algorithm: done**
   - [x] All 23 tests in `tests/algo` pass, including the real-city comparison: max drive-time difference from networkx is 0.0.
   - [x] `solve hyderabad` (own engine) takes about 19 s: search 0.6 s, greedy 18 s.
3. **Export: done**
   - Interleaved float32 vertices and uint32 segment indices, with times interpolated along each street.
   - Manifest with coverage curves.
4. **Renderer: done**
   - Done: one LineSegments mesh, time-reveal shader, bloom, hospital points, HUD, scrubber, and the add-hospital toggle.
   - [x] Gap streets pulse crimson after 10 min, a "> 10 min" stat with before -> after, and a pulsing ring on the new site.
   - Not done: place-name labels for the gaps. They would need locality names, which are not in the data.
5. **Cinematic: done**
   - [x] `?mode=film`: 24 s, keyframed camera, captions (`web/src/film.js`).
   - [x] `npm run record`: frame-by-frame capture to `out/golden-hour-hyderabad.mp4` (1080p30, H.264).

**MVP (phases 1 to 5 for Hyderabad) is complete.** Buildings, more cities and multiple new sites are stretch goals.
