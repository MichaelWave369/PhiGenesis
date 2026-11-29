"""E4.4: governed native convergence witness, with no executor.

Reuses E4.3 PhiMemory9 continuity and actual PhiOS permission/effect APIs.
Research success cannot grant execution authority. Run with pinned local
dependencies provisioned explicitly; no network or production stores.
"""
import hashlib
import json
from dataclasses import asdict

from .operation_continuum_e43 import run as continuity, MEMORY_REVISION

PHIOS_REVISION = "ecc8b4c8eec04f8d00042eb5a8fe7a5554ef237c"
CHECKS = {
    "create": ("created", "implicit_expression_denied", "authenticated_reference_admitted"),
    "resume": ("restart_idempotent", "descendant_expression", "tamper_denied", "wrong_key_denied"),
    "revoke": ("descendant_held", "replay_denied"),
    "restored": ("descendant_held", "replay_denied", "main_only_restore"),
}
# Fixed research requests; no capabilities or permissions parsed from memory.
REQUESTS = (
    ("genesis.live.execute", "process.spawn"),
    ("genesis.memory.write", "filesystem.change"),
    ("genesis.remote.exchange", "network.request"),
    ("genesis.control.change", "control_plane.change"),
)


def commitment(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode("utf-8")).hexdigest()


def validate_receipt(receipt):
    """Validate declared fixture results, not independent truth or authorization."""
    fields = {"schema", "status", "authority", "expected_memory_revision", "phases", "limitations"}
    if type(receipt) is not dict or set(receipt) != fields:
        raise ValueError("invalid continuity receipt fields")
    if (receipt["schema"], receipt["status"], receipt["authority"],
            receipt["expected_memory_revision"]) != (
            "operation-continuum-e43-v1", "SIMULATED", "NONE", MEMORY_REVISION):
        raise ValueError("unsupported receipt")
    phases = receipt["phases"]
    if type(phases) is not dict or set(phases) != set(CHECKS):
        raise ValueError("invalid phase set")
    for phase, keys in CHECKS.items():
        extra = {"parent_observation", "child_observation"} if phase == "create" else (
            {"main_only_restore"} if phase == "revoke" else set())
        row = phases[phase]
        if type(row) is not dict or set(row) != set(keys) | extra:
            raise ValueError("invalid phase fields")
        if any(row[k] is not True for k in keys):
            raise ValueError("incomplete native witness")
    if phases["revoke"]["main_only_restore"] is not False:
        raise ValueError("invalid restore distinction")
    for k in ("parent_observation", "child_observation"):
        p = phases["create"][k]
        if type(p) is not list or len(p) != 4 or any(type(v) is not int for v in p):
            raise ValueError("invalid observation")
        tick, origin, sample, value = p
        if not (0 <= tick < 36 and 0 <= origin < 18 and 0 <= sample < 3 and 0 <= value < 3):
            raise ValueError("observation bounds")
    parent, child = (phases["create"][k] for k in ("parent_observation", "child_observation"))
    if parent[0] >= child[0] or child[0] != 12 or child[1] != 0:
        raise ValueError("invalid generation boundary")
    limits = receipt["limitations"]
    if type(limits) is not list or not limits or any(type(x) is not str for x in limits):
        raise ValueError("missing limitations")
    return commitment(receipt)


def review(receipt):
    from phios.spine.gate import PermissionGate
    from phios.spine.models import Capability
    from phios.spine.effects import EffectBoundaryPolicy

    digest = validate_receipt(receipt)
    gate = PermissionGate(())
    policy = EffectBoundaryPolicy()
    decisions = []
    for permission, effect in REQUESTS:
        capability = Capability(id=permission, name="Research boundary request",
                                description="Denied fixture request", permissions=(permission,),
                                effects=(effect,), risk="high")
        decision = gate.evaluate(capability)
        classification = policy.evaluate(capability, executor_effects=(effect,))
        if (decision.allowed or decision.granted or decision.denied != (permission,)
                or not classification.allowed or classification.action_authority
                or classification.execution_authority):
            raise RuntimeError("native permission or classification boundary drift")
        decisions.append({"request": permission, "permission": asdict(decision),
                          "effects": classification.to_dict()})
    # A read label cannot conceal an active effect, and an executor declaration
    # cannot quietly substitute a different effect.
    disguised = Capability(id="genesis.fixture.read", name="Fixture read",
                           description="Adversarial effect declaration",
                           permissions=("genesis.fixture.read",),
                           effects=("process.spawn",), risk="read")
    mismatch = Capability(id="genesis.fixture.mismatch", name="Fixture mismatch",
                           description="Adversarial effect declaration",
                           permissions=("genesis.fixture.read",),
                           effects=("filesystem.read",), risk="low")
    controls = {
        "read_label_masks_active_effect": policy.evaluate(
            disguised, executor_effects=("process.spawn",)).to_dict(),
        "executor_effect_mismatch": policy.evaluate(
            mismatch, executor_effects=("network.request",)).to_dict(),
        "missing_executor_effect": policy.evaluate(
            mismatch, executor_effects=()).to_dict(),
    }
    if any(v["status"] != "BLOCKED" or v["action_authority"] or v["execution_authority"]
           for v in controls.values()):
        raise RuntimeError("native effect denial drift")
    return {"schema": "operation-convergence-e44-v1", "status": "HELD",
            "authority": "NONE", "executor_entered": False,
            "continuity_sha256": digest, "evidence_independently_verified": False,
            "expected_phios_revision": PHIOS_REVISION,
            "decisions": decisions, "negative_controls": controls}


def run():
    receipt = continuity()
    result = review(receipt)
    return {**result, "continuity": receipt,
            "integration_scope": {
                "PhiGenesis": "native synthetic observation source",
                "PhiMemory9": "native disposable continuity witness",
                "PhiOS": "native permission and effect classification",
                "Altermath": "existing Cycle III lane; not invoked here",
                "NBGPocketMesh": "existing Cycle III lane; not invoked here",
                "Agentora": "existing Cycle III lane; not invoked here",
                "PhiStream": "deferred; inference is outside this fixture"},
            "limitations": ["Same-host synthetic fixture; not independent evidence attestation.",
                            "Empty permission ceiling; no executor constructed or invoked.",
                            "Effect classification does not authorize an action.",
                            "No full ecosystem session, inference, production integration or live authority."]}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True, allow_nan=False))
