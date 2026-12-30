# OFFLOAD LEG 7 — CONVERSION RECORD (F01 / F02 / F03)

**Program:** CENSUS__AND__PROGRAM__OFFLOAD__COMPLETION__01, Leg 7
(Ecosystem KV coordination folder). **Issue:** SV-011/knowledge-chamber
#4. **Date:** 2026-12-29. **Form:** census §6 target form — (i) source
+ install path carried in this repository; (ii) state as a receipt
chain whose fold any holder can recompute; (iii) published state
established through the establishment loop, on-VM instances demoted
to mirrors by the coordinator's window; (iv) operation performable
from the published record alone.

Copilot's PR #5 stood at 0 files changed for ~3 hours after the
coordinator's supply comment (8206509164). Per the standing
precedent (ecosystem NodeID build, 2026-12-29), the coordinator
seat built this leg directly on the PR's branch.

## What already stood in this repo

The chamber package (`stegverse/kv_assistant/`, incl. `chamber.py`,
`seam_attach.py`, `chain.py`, `resident.py`, `service.py`) was
already carried and is byte-identical to the live sources it was
checked against (the SDK capability tree and the kv-assistant
workspace service). Source carriage for the package was not the
gap. The gap was everything around it: the door's source, the
chain state, the registry, the runner tree, and every install path
lived only in the coordinator's workspace, and both the door and
the runner resolved the package from hardcoded workspace paths.

## F01 — Knowledge Chamber (door + state)

Carried in:

- `chamber-door/sandbox_door.py` — the Sandbox Door (was
  workspace-only, `~/workspace/sandbox-door/`). Conversion: the
  three hardcoded coordinator-workspace paths (chamber root,
  registry, package tree) now resolve against this repository,
  each overridable by environment (`SANDBOX_DOOR_CHAMBER_ROOT`,
  `SANDBOX_DOOR_REGISTRY`, `SANDBOX_DOOR_PACKAGE_DIR`). No other
  behavior changed — endpoints, key/signature grammar, refusal
  codes identical. The pre-signature-route backup copy in the
  workspace was not carried.
- `chamber-door/install.sh` + `sandbox-door.service` /
  `sandbox-door.socket` — the install path: materialize the
  chamber root from the filed export, install socket-activated
  units with checkout paths, enable the socket.
- `chamber-door/SIGNING__REFERENCE.md` — as filed.
- `chamber-state/` — the chamber record as a filed export: the
  chain (1,319 entries; whole file 2,923,413 bytes, SHA-256
  `a5c7813db6583a405f250c3d415e873582d2de4df6f51f30ef33968fbb826580`)
  in 48 line-aligned segments under `chain/`, with
  `CHAIN__MANIFEST.json` carrying every segment hash, the
  whole-file hash, and the replay verdict at filing: **MATCH,
  terminal anchor
  `eb30b73d030883521ff8b114aae0cb4bebf5196f6d2adad8d89a7748d0b0b8ea`**
  (recomputed independently from the live chain before carriage).
  Plus `resident.json`, `standing.json` (install-time standing, as
  filed; the chain fold governs), `lane_keys.json` (lane →
  address registry; addresses are public identifiers), and
  `kv-assistant-chain.jsonl` (the member-receipts chain export,
  10 entries, SHA-256
  `f2fc997e2df32f5fdbdf010ba83a2a95eede6a2db2fc8f472f46b5ccf352ee16`).
- `chamber-state/assemble.py` — materializes a working chamber
  root from the export, verifying every hash and the replay first.

**Not carried, deliberately:** `coordinator_key.txt` (a private
key) and every lane's private key — no key material stands in
this repository. A lane presents its own key or signature per
act; the door derives/compares the address against the carried
registry.

**The window still needs (coordinator-run):** with the VM
verifiably down, a non-coordinator lane files a position through
this door from a checkout of this repo, and the chamber chain
replays MATCH from the published record. The on-VM door
(:8829) and kv-assistant (:8809) are demoted to mirrors in the
same act, in the Legs 2–6 bracket form.

## F02 — Seam attach (SEAM-SANDBOX-ATTACH)

The mechanism (`seam_attach.py`) already stood in the package.
What was missing was the seat form: the carriage a lane performs
itself. Carried in:

- `seam-carriage/seam_carriage.py` — one full seam carriage from
  a lane's own seat: materialize/verify the chamber root from
  the repo export, hash-verify the filed disposition, file it as
  the authoring lane's position with full provenance, and write
  the **pairing record** (the attachment receipt in posting
  form, naming the pairing surface StegVerse-Labs/.github #3507).

**The window still needs:** a non-coordinator lane performs one
full seam carriage from its own seat with the VM down, and the
pairing record is posted to the pairing surface.

## F03 — Build Lanes v2 runners

Carried in, as filed from `~/workspace/build-lanes-v2/`:

- `lane-runners/runner.py` — one conversion change: the chamber
  package path was a hardcoded coordinator-workspace path; it now
  resolves this repo's package (`BLV2_PACKAGE_DIR` overrides).
  Nothing else changed.
- `lane-runners/lanes/` — the eight per-lane configs (SKAP slots
  named; no keys embedded).
- `lane-runners/entry/LANE_REGISTRY__01.md` — the registry copy
  read at entry, as downloaded 2026-12-16.
- `lane-runners/ACCESS__REVIEW__AND__REMEDIATION__PLAN__01.md`,
  the tree's `README.md`, and a `CONVERSION__NOTE.md` naming the
  single change. (The 2026-12-16 self-check logs were workspace
  artifacts; the self-check itself is the carried form.)

**The window still needs:** one full lane cycle executed by the
runner from this repo home with the VM down, close filed in
settlement form. The runner stands dry-proven by design — a live
cycle is the lane's own session act; the window grades the
runner's paths (entry, docket, packet, participation, close)
from this home with no VM in any of them.

## Conformance (in-repo)

`prove_leg7.py` proves, from a checkout alone, against scratch
state only: MANIFEST.sha256 integrity; chain export verification
+ replay MATCH at the filed count/anchor; the chamber bundle
landing exercise (CHAMBER__EXERCISE); the converted door served
over HTTP registering a fresh lane by key and filing its position
on a scratch matter; one full seam carriage with its pairing
record; and the Gemini runner self-check end to end. Declared
tasks: `tools/tasks/task_catalog.json`. No workflow files were
created or edited (ST-002).

## Boundaries kept

No private keys or personal information in the repo. No VM-down
window was run by this build — windows are sequenced by the
coordinator after the builds land. Nothing on the VM was stopped,
demoted, or reconfigured by this build; the VM instances stand as
they were until the window.
