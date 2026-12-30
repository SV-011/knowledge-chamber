#!/usr/bin/env python3
"""assemble.py — materialize a chamber root from the filed chain export.

The Sandbox chamber chain is carried in this repository as a filed
export: ordered segments under chain/, named and hashed in
CHAIN__MANIFEST.json. This tool concatenates the segments, verifies
the assembled file byte-exact against the manifest's whole-file
SHA-256, writes a working chamber root (chain file + resident.json),
and replays the chain with the chamber package's own chain module.

  python3 assemble.py --out <root_dir>     materialize + verify + replay
  python3 assemble.py --verify-only        verify + replay, write nothing

Exit 0 only on: every segment hash matches, the whole-file hash
matches, and the replay verdict is MATCH at the manifest's entry
count and terminal anchor. The export is a snapshot; a root
materialized from it is a working copy whose later appends are new
acts on that copy, established back into this home by carriage.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
PKG = os.path.join(REPO, "stegverse", "kv_assistant")


def _load_chain_module():
    spec = importlib.util.spec_from_file_location(
        "kv_chain", os.path.join(PKG, "chain.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def assemble(out_root=None):
    with open(os.path.join(HERE, "CHAIN__MANIFEST.json")) as f:
        manifest = json.load(f)
    blob = bytearray()
    for seg in manifest["segments"]:
        p = os.path.join(HERE, "chain", seg["file"])
        with open(p, "rb") as f:
            data = f.read()
        if len(data) != seg["bytes"] or \
                hashlib.sha256(data).hexdigest() != seg["sha256"]:
            return {"verdict": "SEGMENT_MISMATCH", "segment": seg["file"]}
        blob += data
    if len(blob) != manifest["whole_file_bytes"] or \
            hashlib.sha256(bytes(blob)).hexdigest() != \
            manifest["whole_file_sha256"]:
        return {"verdict": "WHOLE_FILE_MISMATCH"}
    chain_path = None
    if out_root:
        os.makedirs(out_root, exist_ok=True)
        chain_path = os.path.join(out_root, manifest["chain_file"])
        with open(chain_path, "wb") as f:
            f.write(bytes(blob))
        for name in ("resident.json",):
            with open(os.path.join(HERE, name), "rb") as f:
                src = f.read()
            with open(os.path.join(out_root, name), "wb") as f:
                f.write(src)
    else:
        import tempfile
        fd, chain_path = tempfile.mkstemp(suffix=".jsonl")
        with os.fdopen(fd, "wb") as f:
            f.write(bytes(blob))
    chain_mod = _load_chain_module()
    rep = chain_mod.Chain(chain_path).replay()
    ok = rep["verdict"] == "MATCH" \
        and rep["entries"] == manifest["entries"] \
        and rep["terminal_anchor"] == manifest["terminal_anchor"]
    return {"verdict": "MATCH" if ok else "REPLAY_MISMATCH",
            "replay": rep, "root": out_root,
            "whole_file_sha256": manifest["whole_file_sha256"]}


def main():
    p = argparse.ArgumentParser(prog="assemble")
    p.add_argument("--out", default=None,
                   help="chamber root directory to materialize")
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    out = None if a.verify_only else a.out
    if not a.verify_only and not a.out:
        p.error("--out is required unless --verify-only")
    result = assemble(out)
    print(json.dumps(result, indent=1, sort_keys=True))
    return 0 if result["verdict"] == "MATCH" else 1


if __name__ == "__main__":
    raise SystemExit(main())
