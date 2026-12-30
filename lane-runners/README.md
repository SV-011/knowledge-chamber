# Build Lanes v2 — lane runner tree

Built 2026-12-16 under the principal's direction ("Let's land them all", 23:38 CST; access review expansion, 23:45 CST).

- `runner.py` — one harness for every API-keyed lane: entry (LANE_REGISTRY__01 verified at entry, universal prompt by filed hash, seat/role by the cascade), Sandbox docket read via the chamber API, queue reads via the public GitHub API, cycle packet assembly behind a sealed-credential lookup (SKAP slot per config; keys never embedded, printed, or fabricated), participation through SEAM-SANDBOX-ATTACH, and closes with cycle settlement fields. Dry form only in this build: `python3 runner.py --config lanes/<lane>.json --self-check` runs end to end against a scratch chamber root and prints the packet, the attachment receipt, and the would-be close.
- `lanes/` — per-lane configs: grok (xAI), gemini (Google Agent Platform), codex + chatgpt (OpenAI), kimi (Kimi), mistral (Mistral), deepseek (DeepSeek), claudecode (Anthropic).
- `entry/LANE_REGISTRY__01.md` — the registry copy read at entry (Drive 1V31LTTDEEHDW7DXjDsezjckmgYte9xBv as downloaded 2026-12-16; the runner hashes the copy it reads on every run).
- `self-checks/` — the self-check logs of 2026-12-16: PASS for grok, gemini, codex, chatgpt, kimi, claudecode; entry refusal (LANE_NOT_IN_REGISTRY) for mistral and deepseek, which is the census rule operating as code.
- `ACCESS__REVIEW__AND__REMEDIATION__PLAN__01.md` — the lane-surface access census, the sixteen-gap list in six-field form, the remediation plan, and the seating rule it establishes. Filed in the Ecosystem KV coordination folder as Drive 1CP9S_T3fzj3srzZ6gu6d0x8RvqV5zOB_ and carried as a chamber position in LANE-SILENCE-REMEDY-001.

Ordering, binding on this tree: participation precedes the credential deposit. The snap-in participation path stands first for every seam lane; a provider key's deposit or release is a downstream act on the principal's timing, never the runner's gate.
