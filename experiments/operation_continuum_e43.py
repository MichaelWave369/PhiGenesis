"""E4.3: native PhiMemory9 continuity witness for synthetic Symbiosis evidence.

Run as a module with the pinned PhiMemory9 src on PYTHONPATH. Only new
temporary fixture stores are opened. Child processes receive ephemeral
fixture keys through their environment; no keys or databases are exported.
"""
import argparse
import copy
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
from dataclasses import replace

from .operation_symbiosis_e42 import fixture, graph, simulate, SIZE

MEMORY_REVISION = "d897308cb0af166bda9c897eac6ed03d8958577d"
MODULE = "experiments.operation_continuum_e43"
KEY_ENV = "PHIGENESIS_CONTINUUM_FIXTURE_KEYS"
PARENT, CHILD = "fixture:continuum-parent", "fixture:continuum-child"


def observations():
    trace = simulate(fixture(201, "drift"), graph("tiles", 201),
                     201, "active_local", "inherit", "abundant")
    before = trace["events"][11 * SIZE]
    after = trace["events"][12 * SIZE]
    parent = before["selected"]
    child = next(p for p in after["packets"] if p.tick == 12 and p.origin == 0)
    if parent is None or after["own"] != parent or parent.identity == child.identity:
        raise ValueError("invalid synthetic lineage fixture")
    return parent, child


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def denied(call):
    try:
        call()
    except PermissionError:
        return True
    return False


def phase(stage, root):
    from phimemory9.living_contract import LocalIdentity, MemoryToken, Context
    from phimemory9.living_store import LivingStore
    from phimemory9.living_transport import pack, admit, verify_receipt

    keys = json.loads(os.environ[KEY_ENV])
    owner, sender, receiver = (
        LocalIdentity("fixture:continuum-" + name, bytes.fromhex(keys[name]))
        for name in ("owner", "sender", "receiver"))
    context = Context("demo", "continuum", "research", ("research",))
    transfer = replace(context, destination=receiver.principal_id)
    path, guard = root / "memory.sqlite3", root / "guard.sqlite3"
    exchange = root / "exchange.json"
    if stage == "create":
        parent, child = observations()
        with LivingStore.create(path, guard, owner) as store:
            store.register_identity(sender)
            store.register_identity(receiver)
            policy = store.set_policy(1)
            for gid, observation, parents in ((PARENT, parent, []), (CHILD, child, [PARENT])):
                native = ":".join(map(str, observation.identity))
                # Fact denotes the recorded synthetic observation, not its truth as a rule.
                metadata = dict(gene_id=gid, project="demo", privacy="public",
                                consent="ask_first", repair="clean", confidence="high",
                                claim="fact", source_refs=["fixture:symbiosis:" + native],
                                activate=["research"], suppress=[])
                token = MemoryToken("fixture:token:" + native, "synthetic",
                                    "fixture:symbiosis", native, "fixture:e42")
                store.add_gene(gid, json.dumps(list(observation)), metadata, token, parents=parents)
            held = store.evaluate([CHILD], receiver, context, "express", now=100,
                                  expected_policy=policy)
            require(not held.admitted_ids, "implicit expression")
            store.grant(PARENT, sender, transfer, "transfer", now=100, expires_at=200)
            store.grant(CHILD, receiver, context, "express", now=100, expires_at=200)
            packet = pack(store, [PARENT], sender, receiver, transfer,
                          now=150, expires_at=190, expected_policy=policy)
            receipt = admit(store, packet, sender, receiver, now=151)
            require(verify_receipt(receipt, receiver, packet=packet), "receipt binding")
            require(store.engine.verify()["ok"], "native integrity")
        exchange.write_text(json.dumps({"policy": policy, "packet": packet, "receipt": receipt}),
                            encoding="utf-8")
        return {"created": True, "implicit_expression_denied": True,
                "authenticated_reference_admitted": True,
                "parent_observation": list(parent), "child_observation": list(child)}

    data = json.loads(exchange.read_text(encoding="utf-8"))
    policy, packet, receipt = data["policy"], data["packet"], data["receipt"]

    def expression(store):
        return store.evaluate([CHILD], receiver, context, "express", now=152,
                              expected_policy=policy)

    with LivingStore.open(path, guard, owner) as store:
        if stage == "resume":
            require(admit(store, packet, sender, receiver, now=152) == receipt,
                    "receipt not idempotent after reopen")
            require(verify_receipt(receipt, receiver, packet=packet), "receipt invalid")
            require(expression(store).admitted_ids == (CHILD,), "descendant expression denied")
            altered = copy.deepcopy(packet)
            altered["body"]["purpose"] = "other"
            require(denied(lambda: admit(store, altered, sender, receiver, now=152)),
                    "tampered packet admitted")
            wrong = LocalIdentity(sender.principal_id, secrets.token_bytes(32))
            require(denied(lambda: admit(store, packet, wrong, receiver, now=152)),
                    "wrong key admitted")
            return {"restart_idempotent": True, "descendant_expression": True,
                    "tamper_denied": True, "wrong_key_denied": True}
        if stage == "revoke":
            affected = store.repair(PARENT, "revoke").affected_ids
            require(set(affected) == {PARENT, CHILD}, "ancestral withdrawal not transitive")
        elif stage != "restored":
            raise ValueError("unknown stage")
        require(not expression(store).admitted_ids, "revoked descendant expression")
        require(denied(lambda: admit(store, packet, sender, receiver, now=152)),
                "revoked packet replay admitted")
        require(store.engine.verify()["ok"], "native integrity after withdrawal")
    return {"descendant_held": True, "replay_denied": True,
            "main_only_restore": stage == "restored"}


def run():
    keys = {name: secrets.token_hex(32) for name in ("owner", "sender", "receiver")}
    env = dict(os.environ, **{KEY_ENV: json.dumps(keys)})
    with tempfile.TemporaryDirectory(prefix="continuum-fixture-") as tmp:
        root = Path(tmp)
        def child(stage):
            result = subprocess.run([sys.executable, "-m", MODULE, "--phase", stage,
                                     "--fixture", str(root)], env=env,
                                    capture_output=True, text=True, timeout=60)
            if result.returncode:
                raise RuntimeError(f"fixture phase {stage} failed: {result.stderr}")
            return json.loads(result.stdout)
        created = child("create")
        resumed = child("resume")
        backup = root / "before-revoke.sqlite3"
        shutil.copyfile(root / "memory.sqlite3", backup)
        revoked = child("revoke")
        # Restore only the closed main DB; deliberately retain the native guard.
        shutil.copyfile(backup, root / "memory.sqlite3")
        restored = child("restored")
        return {"schema": "operation-continuum-e43-v1", "status": "SIMULATED",
                "authority": "NONE", "expected_memory_revision": MEMORY_REVISION,
                "phases": {"create": created, "resume": resumed,
                           "revoke": revoked, "restored": restored},
                "limitations": ["Native packet carries metadata references, not memory content.",
                                "Child lineage is an authored relationship between two observations.",
                                "Fresh processes share operator-provisioned fixture keys and host trust.",
                                "No independent witness, coordinated rollback defense or power-loss test.",
                                "No personal database or production authorization."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("create", "resume", "revoke", "restored"))
    parser.add_argument("--fixture", type=Path)
    args = parser.parse_args()
    if args.phase:
        if args.fixture is None or KEY_ENV not in os.environ:
            parser.error("internal fixture phase requires path and provisioned fixture keys")
        result = phase(args.phase, args.fixture)
    else:
        if args.fixture is not None:
            parser.error("standalone run always uses a new temporary fixture")
        result = run()
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
