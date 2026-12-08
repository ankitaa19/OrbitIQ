# Source attribution and reuse notes

Every searchable chunk retains its publisher, source URL, document ID and title. Generated source records also include retrieval date, publication date when the source exposed one, subject domain, coverage domain, and a reuse note. `backend/data/documents/sources.json` is the complete source inventory; the manifest includes excluded candidates and their review outcomes.

## Reuse review applied

- NASA materials are generally not subject to U.S. copyright, but NASA warns that its sites can include third-party copyrighted material and that NASA's permission does not transfer rights to that material. The ingestion pipeline removes image, figure, video, audio, and caption elements; pages that disclose third-party reprints are excluded. See [NASA image and media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/) and [NASA Earth Science FAQ](https://science.nasa.gov/earth/faq/).
- NOAA says nearly all NOAA content is public domain but also cautions that not all website material is NOAA-sourced. The selected SWPC pages are agency informational pages; media and captions are excluded. See [NOAA Education and Outreach FAQ](https://www.noaa.gov/office-education/outreach-communication/faq) and [NWS disclaimer](https://www.weather.gov/index.php/disclaimer).
- ESA pages remain represented only by previously reviewed original summaries. Their page text was not downloaded into the generated corpus because project-level redistribution terms were not established.
- The NASA eClips orbit guide PDF remains represented by its seed summary only. It credits the National Institute of Aerospace as producer, and project-level full-text reuse terms were not cleared. Although the pipeline supports PDF text extraction and page numbers, this Phase 3 expansion added HTML sources only.

These notes document the source selection for this educational project; they are not a blanket grant to reuse every asset on a publisher's website. Recheck the exact page and any marked material before distributing content outside OrbitIQ.

## Reproducible source review

1. Add the actual URL, page title, publisher, subject/category, retrieval date, publication date if available, and page-level reuse note to `backend/data/documents/source_manifest.json`.
2. Check that the URL resolves and that its content matches the title. Record inaccessible or redirected sources as excluded; do not change their status to approved.
3. Review the page and publisher reuse guidance. Keep `allow_ingest` false until the specific source is approved.
4. Set `allow_ingest` to `true` only for suitable sources and run `python scripts/ingest_sources.py` from the repository root.
5. Run `python scripts/validate_data.py`. It checks registry/source metadata, duplicate IDs and normalized content, FAQ source references, and writes the inventory and data quality report.
6. Restart the backend to load the combined corpus and rebuild FAISS if the data fingerprint changed. Run `python scripts/evaluate_domains.py` to record domain retrieval hits and misses.

The loader only serves generated chunks whose document ID, URL, title, publisher, category, coverage domain, and license match an explicitly approved registry entry. Seed summaries remain separate and unchanged.
