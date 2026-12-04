# Operation Synapse 01 — PhiGenesis session witness R1

An opt-in offline bridge for Cycle III **v1** only, against PhiVital369 baseline c15469f9a08945d25e90e644aa14ac1f8eaede85. No default runtime behavior changes. V2 requires a separate compatibility review.

```sh
node --test tests/cycle3/phivital-witness.test.mjs
node runtime/cycle3/export-phivital.mjs /approved/session external-genesis > witness.json
```

Use the existing session key environment variable and, optionally, a separately trusted PHIGENESIS_EXPECTED_MAC. Never derive that pin from the same untrusted session at export time. The exporter calls the existing authenticated read-only inspect API and emits a JSON sidecar with an adapter envelope at .envelope. Explicit owner registration of the same external entity and native session UUID in PhiVital is required before submitting that envelope to POST /api/v1/adapters using an ingestion-only key. This exporter does not connect to a network, register entities, grant authority, recover work, or submit anything.

One pinned head comparison is represented by a self-reported identity ratio of 1 (one declared check passing); without the pin the observation is null/UNVERIFIED. It is not independent attestation or a general health score. Observation timestamp denotes inspection, not when past work occurred. Journal record count supplies sequence and an opaque digest binds the event identity. Repeated snapshots of the same head are not distinct events; do not repeatedly ingest them or infer liveness. Nine original resource dimensions remain separate in the sidecar; open and uncertain work are never counted as measured. Neither interval progress nor remaining global budget is inferred. No key, lock token, artifact payload, path, or reason text is exported.

Tests use native protocol replay with synthetic journal headers/reservations and explicitly fabricated inspect metadata. They do not establish two actual cold starts, actual interrupted worker recovery, or live PhiVital ingestion. Next: native disposable-session witnesses with v1/v2 qualification, pinned adapter schema validation, external entity registration and loopback ingestion, then interval-based progress with independently measured time and confirmed prefix continuity. Production remains BLOCKED and authority NONE.
