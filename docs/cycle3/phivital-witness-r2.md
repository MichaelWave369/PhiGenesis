# Operation Synapse 01B — Native witness qualification

Extends the existing Cycle III integration suite rather than constructing a second session runtime. Based on merged R1 (8f53e37389cd82c50fff6378840dff06a130d379). No exporter or authority code changes.

The existing configured native Linux suite now invokes the opt-in exporter in separate Node processes against:
- A completed session, twice with the same separately supplied pin, then unpinned, with incorrect pin and incorrect key controls.
- A real child killed after durable reservation, preserving open work.
- A real child killed after durable start, preserving uncertainty and the stale lock.
- Completed but unrecorded draft database work, preserving SQL uncertainty.

It asserts that journals and relevant database/lock bytes are unchanged, that native denial remains in force, and that the exporter retains self-reported evidence classification. These tests use the existing pinned disposable research dependencies and explicit PHIGENESIS_CYCLE3_CONFIG. The tests are proposed acceptance checks until actual CI executes them.

Run using the native setup in runtime/cycle3/README.md:
```sh
PHIGENESIS_CYCLE3_CONFIG=/absolute/path/to/config.json node --test tests/cycle3/integration.test.mjs
```

Repeat snapshots carry the same observation and evidence IDs but inspection timestamps may differ. Do not submit repeat snapshots as new events. A matching external head pin is one local check, not independent identity attestation. It does not establish current liveness, monotonic continuity across arbitrary head changes, or any permission. Resource units remain separate and no raw artifact or key is exported.

Remaining: actual PhiVital loopback ingestion with owner registration, producer-only credentials, duplicate handling and persisted replay; v2 mapping; interval-based progress and reserves semantics. No production, Windows durability or physical claims. No companion repository changes in this PR.
