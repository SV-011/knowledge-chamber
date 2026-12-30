# chamber-state — the chamber record, carried as a filed export (F01)

This directory is the Sandbox chamber's state in its repo-home
form: a receipt chain whose fold any holder can recompute.

- `chain/segment-NNNN.jsonl` — the chamber chain
  (`kv_assistant_chain.jsonl`, 1,319 entries) as ordered filed
  segments, split at line boundaries.
- `CHAIN__MANIFEST.json` — each segment's size and SHA-256, the
  whole-file size and SHA-256, the entry count, the replay verdict
  at filing (MATCH), and the terminal anchor
  (`eb30b73d…`). The manifest is the export's own evidence.
- `assemble.py` — materializes a working chamber root from the
  export (verifying every hash and the replay before writing) or
  verifies in place with `--verify-only`.
- `resident.json` — the chamber KV's resident record (kv_id
  "Sandbox", GEN 02). `standing.json` is the install-time standing
  as filed; the chain fold governs over it.
- `lane_keys.json` — the lane-address registry the Sandbox Door
  verifies against: lane name → EVM address. Addresses are public
  identifiers; no key material stands in this repository.
- `kv-assistant-chain.jsonl` — the KV Assistant member-receipts
  chain (the package's `service.py` state), filed export: 10
  entries, SHA-256
  `f2fc997e2df32f5fdbdf010ba83a2a95eede6a2db2fc8f472f46b5ccf352ee16`.

The export is a snapshot as filed 2026-12-29. Appends after the
snapshot are new acts, established back into this home by
carriage — the same establishment form as every other converted
function in the offload program.
