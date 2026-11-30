# Pots Rubin data audit — November 30, 2026

The supplied database was opened read-only. Analysis was reproduced in a separate in-memory copy with the corrected 0.2.2 code.

## Verified results

- 6,846 stored measurements; 2,810 pass the linker's existing global eligibility cuts.
- 267 measurements have UTC observation dates after the restart: 227 on November 27 and 40 on November 28. These are stored packet detections, not a complete observatory count. They are not all eligible.
- Global eligible filter counts: u 23, g 111, r 579, i 1,791, z 306, y 0.
- 1,646 stored measurements have known Solar System associations. The largest named-object/filter group contains three detections, insufficient for the six-visit discovery criterion. No sensitivity estimate follows.
- Current field: RA 34.492974069194425 degrees, Dec -4.652331088966105 degrees, configured radius 0.5 degree plus the existing 0.5 degree analysis buffer.
- Current-field eligible i detections: 25, nine independent visits, seven UTC-noon nights, 10.0035 days. Each of the 25 detections has a different broker object ID; this is descriptive and does not establish physical identities.
- i-band has 222 distinct time-compatible pairs. None passes the deparallaxed seed motion bound over any tested radius (50–2,500 AU). Across all those tested assumptions the smallest excess beyond the allowed pair displacement is 193.0934 arcseconds. Widening the 0.8 arcsecond residual tolerance to bridge that gap is not justified.
- Current-field eligible z detections: eight, five independent visits, four nights, 7.9621 days. Fails the six-independent-visit gate. None of the current-field eligible i/z detections is post-repair.
- No proposals reproduced. This is a limited sampled-data result, not a planetary exclusion.

## Operational changes

Version 0.2.1 corrected the astrometric error floor and exposed temporal gates. Version 0.2.2 adds time-compatible pair counts and minimum excess over the motion bound. Both numerical and synthetic tests passed. The complete supplied snapshot reproduced the counts and 193.0934 arcsecond result. Production collection schedules are retained.

The supplied historical HTML and JSON both contain November 14 observations and generation times. Current database runs and the repaired report show November 30 generation and observations through November 28. The supplied helpers contain no frozen clock. How the old files were selected or published remains undetermined; generated-report paths and provenance now make verification explicit.

## Next data stage

The sampled stream is useful for operational monitoring, but this snapshot lacks the repeated detections required to validate six-visit recovery. Use the existing full-night historical archive to populate a separate, bounded validation dataset for the same field before changing discovery thresholds or deploying wider searches.

`prepare-archive.py` scans the historical Avro directory, selects original packets within the configured field plus its existing buffer, preserves packet schemas and retains distinct processing epochs. It never changes the source archive. It writes a timestamped selection with coverage evidence and a COMPLETE marker only after all files are read successfully. A 20,000-packet-version cap stops an incomplete run explicitly. The program prints the exact linker command for a separate validation database. The historical archive is expected to end November 15; processing it does not supply post-repair full-night observations. Those will need a new Fink transfer after the archive-based benchmark is established.

A known-object control should be scored separately with its identity withheld during recovery. Known-object packets remain excluded from ordinary unknown-object proposals. Synthetic recovery demonstrates implementation behavior, not measured sensitivity on sky. Physical orbit prediction and independent held-out observations remain necessary for discovery claims.
