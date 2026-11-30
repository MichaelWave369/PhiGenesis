# EMET Embodiment E3 — execution coverage witness

Synthetic reference, authority NONE, release BLOCKED. Continues [E2 PhiMemory9](https://github.com/MichaelWave369/PhiMemory9/pull/27) and [EMET adoption tracker](https://github.com/MichaelWave369/XiPhiOmega/issues/19). No session schema change, journal rewrite, provider execution or permission grant.

## Gap and contract

Existing Cycle III v2 continuity uses PocketMesh R11 to check a fresh signed proof for a settled journal prefix. Its documented 31-record demonstration protects 28 records, leaving three local records outside the witness. A valid HMAC chain is not proof that its suffix is complete. E3 adds a separate read-only `executionCoverage` function over native `inspect` and `protectedRead`, not a second witness system. It checks the same authenticated local head before and after the asynchronous proof request, refuses an observed writer lock, and reports protected versus unprotected counts, checkpoint and proof digests, pending reservation versus started uncertain work, abandonment and a digest of local resource accounting. An optional caller-supplied exact head pin must match; it is not retrieved from the journal or used to claim external custody. Even a completely covered observed head is not proof that no newer events ever existed. No retry or automatic repair.

The focused native test uses a deliberately invented Cycle III v2 header and config/source metadata, actual authenticated disk journal, actual semantic replay, actual checkpoint and actual pinned PocketMesh R11 anchor. It does not initialize the full six-stage runtime or execute a worker; dummy config paths are never executed. It exercises native prefix proof, reservation, start, abandonment and uncertain accounting, read-only behavior, invalid external head, unavailable witness, stale policy, suffix rollback with and without pin, head change during witness request and incomplete tail. A rollback to the witness-protected prefix without an external exact head remains a legitimate match to the observed state; this counterexample is intentional and not concealed. No independent administrator, production keys, real execution, power-loss or Windows full-session durability qualification.

## Reproduce (Linux, Node 22+)

```sh
git clone https://github.com/MichaelWave369/NBGPocketMesh.git ../emet-mesh
git -C ../emet-mesh checkout --detach 0687f10970989194d4af554d9b189c7ce8a1ad15
EMET_MESH_ROOT="$(cd ../emet-mesh && pwd)" node --test tests/emet/execution-coverage.test.mjs
```

Dedicated CI checks out this exact native dependency. Existing session and regression workflows remain unchanged. This function assumes the existing trusted host and cooperative quiescent writer contract. Before/after reads are not a lock or a hostile concurrent filesystem defense; transient mutation, a coordinated rollback of both witness and trust, or a dishonest trusted publisher remain outside the guarantee. Next: distinguish declared lineage from common source ancestry; preserve explicit unknowns.
