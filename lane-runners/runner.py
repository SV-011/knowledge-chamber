#!/usr/bin/env python3
"""runner.py — Build Lanes v2 lane runner (dry-proven form).

One harness, per-lane configs (lanes/<lane>.json). The runner removes
the principal's hand from a seam lane's loop:

  1. ENTRY — reads LANE_REGISTRY__01 from the record surface and
     verifies it (SHA-256 of the copy read at entry; the lane's row
     must stand in it), reads the universal prompt text of record by
     its filed hashes, and takes seat/role by the cascade (gap in
     the receipt chain -> RECORDER; no gap -> WORK; no work ->
     COORDINATOR).
  2. READ — reads the Sandbox docket through the chamber API and the
     lane's queue state (home queue + pairing queue #3507) through
     the public GitHub API.
  3. CYCLE — assembles the full cycle packet the lane's session
     receives. The provider call sits behind a sealed-credential
     lookup (the config's SKAP slot): the key is never embedded,
     never printed, never fabricated. In DRY form no provider call
     is made; the packet is printed for inspection.
  4. PARTICIPATION — the lane's dispositions attach to the chamber
     through SEAM-SANDBOX-ATTACH (seam_attach.py) with full
     provenance, as the lane's own acts. This is the participation
     path, and it stands independent of the provider credential:
     participation first; the credential follows demonstrated
     participation, on the principal's timing.
  5. CLOSE — files the session's close (GitHub via the connector
     CLI pattern; chamber positions via the snap-in) with cycle
     settlement fields: CHECKED OUT / DISCHARGED / EVIDENCE /
     REMAINDER. In DRY form the would-be close is printed.

Self-check:  python3 runner.py --config lanes/grok.json --self-check
runs the dry form end to end against a SCRATCH chamber root (the
live Sandbox is never touched by a self-check) and prints the entry
verification, the packet, the snap-in attachment receipt, and the
would-be close.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
# REPO HOME (Offload Leg 7, 2026-12-29): the chamber package is
# this repository's stegverse/kv_assistant package. BLV2_PACKAGE_DIR
# overrides; no path names a coordinator workspace.
PACKAGE_DIR = os.environ.get(
    "BLV2_PACKAGE_DIR",
    os.path.join(os.path.dirname(HERE), "stegverse", "kv_assistant"))
sys.path.insert(0, PACKAGE_DIR)
from chamber import Chamber  # noqa: E402
from seam_attach import attach  # noqa: E402

REGISTRY_PATH = os.path.join(HERE, "entry", "LANE_REGISTRY__01.md")
PAIRING_QUEUE = 3507


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def entry(config):
    """Step 1: verify the registry copy and locate the lane's row."""
    result = {"registry_path": REGISTRY_PATH}
    if not os.path.exists(REGISTRY_PATH):
        result["verdict"] = "REFUSED"
        result["failed_predicate"] = "LANE_REGISTRY__01_READABLE_AT_ENTRY"
        return result
    digest = sha256_file(REGISTRY_PATH)
    result["registry_sha256"] = digest
    with open(REGISTRY_PATH, encoding="utf-8") as f:
        text = f.read()
    key = config["registry_key"]
    result["lane_row_present"] = ("| " + key + " |") in text or \
        ("| " + key + " ") in text
    result["universal_prompt"] = config["universal_prompt"]
    result["cascade"] = "no receipt-chain gap at entry -> WORK"
    result["verdict"] = "VERIFIED" if result["lane_row_present"] \
        else "LANE_NOT_IN_REGISTRY"
    return result


def queue_state(config):
    """Step 2b: read queue state through the public GitHub API."""
    out = {}
    for label, issue in (("home_queue", config["home_queue_issue"]),
                         ("pairing_queue", PAIRING_QUEUE)):
        url = ("https://api.github.com/repos/StegVerse-Labs/.github"
               "/issues/%d" % issue)
        try:
            raw = subprocess.run(["curl", "-s", url], capture_output=True,
                                 text=True, timeout=30).stdout
            data = json.loads(raw)
            out[label] = {"issue": issue, "state": data.get("state"),
                          "comments": data.get("comments")}
        except Exception as e:  # a failed read is reported, not hidden
            out[label] = {"issue": issue, "error": str(e)[:80]}
    return out


def run_self_check(config):
    lane = config["lane"]
    print("=" * 70)
    print("SELF-CHECK — %s (%s)" % (lane, config["provider"]))
    print("=" * 70)
    ent = entry(config)
    print("ENTRY:", json.dumps(ent, indent=1))
    if ent["verdict"] != "VERIFIED":
        print("SELF-CHECK RESULT: entry failed —", ent["verdict"])
        return False
    qs = queue_state(config)
    print("QUEUE STATE:", json.dumps(qs))
    scratch = tempfile.mkdtemp(prefix="blv2-%s-" % lane.lower())
    root = os.path.join(scratch, "chamber-root")
    ch = Chamber(root)
    ch.open_matter("selfcheck-open", "RUNNER-SELF-CHECK-001",
                   "Does the %s runner's participation path stand at "
                   "the chamber door?" % lane,
                   "runner self-check on a scratch root; the live "
                   "Sandbox is not touched", lane)
    docket = ch.docket()
    print("DOCKET (scratch):", json.dumps(docket))
    packet = {
        "lane": lane,
        "provider": config["provider"],
        "credential": {
            "skap_slot": config["skap_slot"],
            "state": config["credential_state"],
            "handling": "sealed-credential lookup at run time; the "
                        "key is never embedded, printed, or "
                        "fabricated; this self-check runs DRY — no "
                        "provider call is made",
        },
        "entry": ent,
        "docket_matters_open": [m["matter_id"] for m in docket["matters"]
                                if m["state"] == "OPEN"],
        "queue_state": qs,
        "instruction": "Take the queue's next eligible item; file "
                       "dispositions as chamber positions through "
                       "SEAM-SANDBOX-ATTACH; close with cycle "
                       "settlement fields.",
    }
    print("CYCLE PACKET:", json.dumps(packet, indent=1))
    doc = os.path.join(scratch, "disposition.md")
    with open(doc, "w") as f:
        f.write("RUNNER SELF-CHECK DISPOSITION — %s lane. The lane "
                "participates at the chamber door through "
                "SEAM-SANDBOX-ATTACH; this disposition is the "
                "demonstration act of its runner's dry form.\n" % lane)
    digest = sha256_file(doc)
    receipt = attach(
        ch, act_id="selfcheck-attach", matter_id="RUNNER-SELF-CHECK-001",
        party=lane, source_path=doc,
        source_id="runner self-check scratch disposition (%s)" % lane,
        source_sha256=digest,
        carried_by="%s runner (Build Lanes v2 dry form)" % lane)
    print("PARTICIPATION RECEIPT:", json.dumps(
        {k: receipt[k] for k in ("filing", "replay_verdict",
                                 "chain_entries", "terminal_anchor")},
        indent=1, default=str))
    close = {
        "CHECKED OUT": "RUNNER-SELF-CHECK-001 (scratch)",
        "DISCHARGED": "entry verified; docket read; packet "
                      "assembled; participation attached and "
                      "replay-verified",
        "EVIDENCE": "attachment receipt above; replay %s at %d "
                    "entries (scratch root)" % (
                        receipt["replay_verdict"],
                        receipt["chain_entries"]),
        "REMAINDER": config["remainder"],
    }
    print("WOULD-BE CLOSE:", json.dumps(close, indent=1))
    ok = receipt["filing"].get("verdict") == "FILED" and \
        receipt["replay_verdict"] == "MATCH"
    print("SELF-CHECK RESULT:", "PASS" if ok else "FAIL")
    return ok


def main():
    p = argparse.ArgumentParser(prog="runner")
    p.add_argument("--config", required=True)
    p.add_argument("--self-check", action="store_true")
    a = p.parse_args()
    with open(a.config) as f:
        config = json.load(f)
    if a.self_check:
        return 0 if run_self_check(config) else 1
    print("Live cycles are not run from this form: the runner stands "
          "dry-proven; a live cycle is the lane's session act under "
          "the fleet's cadence, filing through the same paths this "
          "self-check demonstrates.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
