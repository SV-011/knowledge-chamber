# SV-011 / knowledge-chamber

The Knowledge Chamber's repo home: the chamber package, and —
since Offload Leg 7 (2026-12-29) — the chamber door, the chamber
state, the seam carriage, and the Build Lanes v2 runners, all
operating from this repository and the published record.

- `stegverse/kv_assistant/` — the chamber package (chamber,
  resident, chain, seam attach, lane engine, EOS app surface).
  Bundle integrity: `MANIFEST.sha256`.
- `chamber-state/` — the Sandbox chamber chain as a filed,
  hash-verified export (1,319 entries, replay MATCH), the
  resident record, and the lane-address registry. (F01)
- `chamber-door/` — the Sandbox Door: key/signature-gated lane
  filing to the chamber, with its install path. (F01)
- `seam-carriage/` — SEAM-SANDBOX-ATTACH in the form a seam lane
  runs from its own seat, pairing record included. (F02)
- `lane-runners/` — the Build Lanes v2 runner tree: entry
  verification, docket read, packet assembly, snap-in
  participation, settlement-form closes, in dry-proven form. (F03)
- `tools/tasks/task_catalog.json` — the declared tasks (ST-002).
- `prove_leg7.py` — the Leg 7 conformance prover; run it from a
  checkout: `python3 prove_leg7.py`.
- `OFFLOAD__LEG7__CONVERSION__01.md` — the conversion record:
  what was carried, from where, with hashes, and what each
  function's absence window still needs.
