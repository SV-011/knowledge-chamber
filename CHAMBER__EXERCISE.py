#!/usr/bin/env python3
"""CHAMBER__EXERCISE — Build Lanes V2 deliberation chamber.

Proves the shape Rigel landed 2026-12-02: the chamber bundle lands
and proves MATCH; deliberation sessions are ephemeral (born by the
matter, killed between acts, standing re-derived from the record by
each fresh instance); the determination grammar holds (no
determination without a position or a named basis on the record;
refusals receipted); the chain replays MATCH throughout.
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(HERE, "stegverse", "kv_assistant")
sys.path.insert(0, PKG)

import chamber as chamber_mod  # noqa: E402

WORK = os.path.join(HERE, "chamber-exercise-work")
SITE = os.path.join(WORK, "site")
ROOT = os.path.join(WORK, "chamber-root")

results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(("PASS " if ok else "FAIL ") + name +
          (f" — {detail}" if detail else ""))


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK, exist_ok=True)

    # 1. the bundle lands and proves itself
    chamber_mod.land_chamber(SITE)
    proof = chamber_mod.prove_chamber(SITE)
    check("landing proves MATCH", proof["verdict"] == "MATCH",
          proof["bundle"])

    # 2. session A, born from the landed copy: open + two positions
    a = chamber_mod.instantiate_chamber(SITE, ROOT,
                                        chamber_kv="Sandbox")
    r = a.open_matter("ACT-OPEN-1", "D-TEST-1",
                      "Is the KV API key bridge contained in a "
                      "filed patent?",
                      "patent deliberation specimen", "lane-a")
    check("matter opens", r["verdict"] == "OPEN")
    r = a.open_matter("ACT-OPEN-1B", "D-TEST-1", "duplicate", "x",
                      "lane-a")
    check("duplicate matter refused",
          r == {"verdict": "REFUSED", "reason": "matter_exists",
                "matter_id": "D-TEST-1"})
    r = a.file_position("ACT-POS-1", "D-TEST-1", "lane-a",
                        "NOT CONTAINED; new provisional",
                        ["KV__1016"])
    check("position files", r["verdict"] == "FILED"
          and r["positions"] == 1)
    r = a.file_position("ACT-POS-2", "D-TEST-1", "lane-b",
                        "Concur: NOT CONTAINED", ["S439 ruling"])
    check("second position files", r["positions"] == 2)
    r = a.file_position("ACT-POS-X", "D-NOPE", "lane-a", "ghost")
    check("position on unknown matter refused",
          r["reason"] == "unknown_matter")
    anchor_a = a.resident.chain.entries[-1]["hash"]
    del a  # the session dies; nothing resident remains

    # 3. session B, a fresh instance over the same record
    b = chamber_mod.instantiate_chamber(SITE, ROOT)
    d = b.docket()
    m = d["matters"][0] if d["matters"] else {}
    check("standing survives the session's death",
          d["open"] == 1 and m.get("matter_id") == "D-TEST-1"
          and len(m.get("positions", [])) == 2)
    check("chain continues from the same anchor",
          b.resident.chain.entries[-1]["hash"] == anchor_a)

    # 4. determination grammar
    r = b.determine("ACT-DET-X", "D-NOPE", "?", "lane-b")
    check("determination on unknown matter refused",
          r["reason"] == "unknown_matter")
    r = b.determine("ACT-DET-1", "D-TEST-1",
                    "NOT CONTAINED; new provisional (Package B)",
                    "lane-b", ["KV__1016", "S439 ruling"])
    check("determination settles an open matter",
          r["verdict"] == "DETERMINED"
          and r["on_record_alone"] is False)
    r = b.file_position("ACT-POS-3", "D-TEST-1", "lane-a", "late")
    check("position after determination refused",
          r["reason"] == "already_determined")
    r = b.determine("ACT-DET-1B", "D-TEST-1", "again", "lane-a")
    check("second determination refused",
          r["reason"] == "already_determined")

    # 5. determination on the record alone needs a named basis
    b.open_matter("ACT-OPEN-2", "D-TEST-2", "specimen two", "scope",
                  "lane-a")
    r = b.determine("ACT-DET-2", "D-TEST-2", "outcome", "lane-a")
    check("no positions and no basis refused",
          r["reason"] == "no_basis")
    r = b.determine("ACT-DET-2B", "D-TEST-2",
                    "Determined on the filed record", "lane-a",
                    ["the record itself"])
    check("determination on the record alone, named as such",
          r["verdict"] == "DETERMINED"
          and r["on_record_alone"] is True)

    # 5b. a deliberation-and-resolution matter cannot be
    # determined until the prior-attempts survey stands on it,
    # so the issue cannot become a circular issue
    b.open_matter("ACT-OPEN-3", "D-TEST-3", "specimen three",
                  "specimen, for deliberation and resolution in "
                  "the Sandbox", "lane-a")
    b.file_position("ACT-POS-3", "D-TEST-3", "lane-a", "a position")
    r = b.determine("ACT-DET-3", "D-TEST-3", "outcome", "lane-a")
    check("determination without a prior-attempts survey refused",
          r["reason"] == "no_prior_survey")
    b.file_position("ACT-POS-3P", "D-TEST-3", "lane-a",
                    "PRIOR ATTEMPTS SURVEY: none on this record.",
                    ["prior-attempts-survey"], tag="prior_attempts")
    # Tn+1 cure (2026-12-19): a determination must name its basis
    # even when positions stand on the matter; an empty basis is
    # refused no_basis (this call form determined under the old
    # grammar -- the Part 7 Test 2 finding).
    r = b.determine("ACT-DET-3X", "D-TEST-3",
                    "closed on operator authority", "lane-a")
    check("empty-basis determination refused even with positions "
          "standing", r["reason"] == "no_basis")
    r = b.determine("ACT-DET-3B", "D-TEST-3",
                    "Determined with the survey on record", "lane-a",
                    ["ACT-POS-3P"])
    check("determination lands once the survey stands",
          r["verdict"] == "DETERMINED")
    del b

    # 6. a third fresh instance derives the identical docket; replay
    c = chamber_mod.instantiate_chamber(SITE, ROOT)
    d = c.docket()
    rep = c.replay()
    states = {m["matter_id"]: m["state"] for m in d["matters"]}
    check("third instance derives the identical docket",
          d["determined"] == 3 and d["open"] == 0
          and states == {"D-TEST-1": "DETERMINED",
                         "D-TEST-2": "DETERMINED",
                         "D-TEST-3": "DETERMINED"})
    check("replay MATCH",
          rep.get("verdict", rep.get("status")) == "MATCH"
          if isinstance(rep, dict) else bool(rep),
          str(rep)[:90])

    passed = sum(1 for _, ok, _ in results if ok)
    print(f"\nCHAMBER EXERCISE: {passed}/{len(results)}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
