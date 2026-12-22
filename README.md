# Knowledge Chamber — source carriage

The GEN 02 carrier is pinned at commit `2868896270becb0545934ec50e41fe9e5bdf7c69`. Its original 22-file manifest is retained as `MANIFEST.carriage.sha256`; the current candidate manifest describes the updated source files. No chamber state or custody material is in this repository.

## Local, synthetic checks

From the repository root, using Python 3.10+:

```sh
sha256sum -c MANIFEST.sha256
python3 -B -m unittest discover -s tests -p 'test_import_convention.py' -v
python3 -B CHAMBER__EXERCISE.py
python3 -B -m stegverse.kv_assistant.cli --help
```

The exercise creates and replaces only its own `chamber-exercise-work/` directory. Use a disposable checkout, not a live root. Repository package entrypoints use relative internal imports; existing direct flat entrypoints remain supported. A landed chamber uses its own resident and chain, not the caller's cached modules.

The SDK projection and capability-install modules are not carried here. Their dependency closure, state/custody routing, runtime admission, and operational absence test remain separate. No external host, key, live ledger or automatic execution is supplied.

[Source repair handoff](docs/CHAMBER_IMPORT_REPAIR_MIRROR_HANDOFF.md) · [Canonical parent handoff](https://github.com/StegVerse-Labs/.github/blob/main/docs/WORKSPACE_OFFLOAD_001_MIRROR_HANDOFF.md)

## KV Assistant library offers

Ask about capabilities with `describe_capability(root, "")` to get the list offer. An explicit list request uses `list_capabilities(root)`. Capability names and IDs require an exact match after trimming and lowercasing. This also protects install, remedy and update from an accidental fragment match.

For an unknown name, display the `offer_refresh` returned by `describe_capability` or `update_capability`. Keep its `offer` unchanged. Only an authenticated local owner conversation may call the Python reply function. The caller authenticates the owner and serializes resident writes. Never bind this function directly to generic ingress.

```python
from stegverse.kv_assistant import capabilities as caps

response = caps.describe_capability(resident.root, query)
if "offer_refresh" in response:
    answer = ask_owner(response["offer_refresh"])  # supplied by the host UI
    outcome = caps.answer_library_offer(resident, query, response["offer"], answer)
```

Only boolean true or an explicit “yes” records approval. A changed request, release set, resident or intervening act requires a fresh offer. Replay needs both receipt halves before descriptions appear. The library update grants no installation, visibility or execution rights.

The package publisher supplies `stegverse/kv_assistant/capability_releases.json` as a reviewed list of new descriptions with only `name`, `title` and `description`. This candidate ships an empty list. Tests use temporary catalogs. No remote fetch, signed feed, production owner UI or SDK installer is included.

Run `python3 -B -m unittest discover -s tests -v` for the offer and import regressions. See the [F01 handoff](docs/CHAMBER_IMPORT_REPAIR_MIRROR_HANDOFF.md).
