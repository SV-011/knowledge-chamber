#!/usr/bin/env python3
"""seam_carriage.py — one full seam carriage, performed from a
lane's own seat out of this repository (F02, Offload Leg 7).

SEAM-SANDBOX-ATTACH (stegverse/kv_assistant/seam_attach.py) is the
mechanism; this runner is its seat form. A seam lane that holds a
filed disposition document runs this from a checkout of this repo:

  1. The chamber root is materialized from the repo-carried filed
     export (chamber-state/assemble.py: segment hashes, whole-file
     hash, replay MATCH — all verified before any act), or an
     existing root is named with --root.
  2. The disposition's bytes are verified against its declared
     SHA-256 by the snap-in itself; a mismatch files nothing.
  3. The position is filed as the authoring lane's own act, with
     full provenance (source id, byte size, SHA-256, carried_by).
     Carriage is mechanical; the party is always the authoring
     lane.
  4. The attachment receipt is written as the PAIRING RECORD
     (--pairing-out): the artifact that is posted to the pairing
     surface, naming the source, the filing verdict, the refusal
     and fallback if the chamber grammar refused, and the chain
     state after the act (entries, terminal anchor, replay
     verdict).

  python3 seam_carriage.py --source <file> --source-id <id>
      --sha256 <hex> --party "<authoring lane>" --matter <id>
      [--fallback-matter <id>] --act-id <id>
      --carried-by "<the lane's own runner>" --pairing-out <file>
      [--root <chamber_root> | --work-root <dir>]

Prints the attachment receipt as JSON; exit 0 when the position
stands filed (named matter or fallback) with replay MATCH.
"""
import argparse
import importlib.util
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
PKG = os.path.join(REPO, "stegverse", "kv_assistant")
sys.path.insert(0, PKG)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(argv=None):
    p = argparse.ArgumentParser(prog="seam_carriage")
    p.add_argument("--root", default=None,
                   help="existing chamber root to file into")
    p.add_argument("--work-root", default=None,
                   help="directory to materialize the repo export "
                        "into (default: a fresh temp directory)")
    p.add_argument("--source", required=True)
    p.add_argument("--source-id", required=True)
    p.add_argument("--sha256", default=None)
    p.add_argument("--party", required=True)
    p.add_argument("--matter", required=True)
    p.add_argument("--fallback-matter", default=None)
    p.add_argument("--act-id", required=True)
    p.add_argument("--carried-by", required=True)
    p.add_argument("--pairing-out", required=True)
    a = p.parse_args(argv)

    root = a.root
    materialized = None
    if root is None:
        assemble = _load("chamber_state_assemble",
                         os.path.join(REPO, "chamber-state",
                                      "assemble.py"))
        work = a.work_root or tempfile.mkdtemp(prefix="seam-root-")
        result = assemble.assemble(work)
        if result["verdict"] != "MATCH":
            print(json.dumps({"verdict": "REFUSED",
                              "reason": "export_does_not_verify",
                              "detail": result}, indent=1))
            return 1
        root = work
        materialized = {"root": work,
                        "whole_file_sha256":
                            result["whole_file_sha256"]}

    chamber_mod = _load("chamber_pkg", os.path.join(PKG, "chamber.py"))
    seam = _load("seam_attach_pkg",
                 os.path.join(PKG, "seam_attach.py"))
    chamber = chamber_mod.Chamber(root)
    receipt = seam.attach(
        chamber, act_id=a.act_id, matter_id=a.matter, party=a.party,
        source_path=a.source, source_id=a.source_id,
        source_sha256=a.sha256, carried_by=a.carried_by,
        fallback_matter_id=a.fallback_matter)
    filed = receipt.get("filing", {}).get("verdict") == "FILED" or \
        receipt.get("fallback_filing", {}).get("verdict") == "FILED"
    pairing = {
        "pairing": "SEAM-SANDBOX-ATTACH carriage record",
        "pairing_surface": "StegVerse-Labs/.github #3507 (pairing queue)",
        "receipt": receipt,
        "chamber_root": root,
        "materialized_from_export": materialized,
    }
    with open(a.pairing_out, "w") as f:
        json.dump(pairing, f, indent=1, sort_keys=True)
    print(json.dumps(receipt, indent=1, sort_keys=True))
    return 0 if filed and receipt.get("replay_verdict") == "MATCH" \
        else 1


if __name__ == "__main__":
    raise SystemExit(main())
