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

The package publisher supplies `stegverse/kv_assistant/capability_releases.json` as a reviewed list of new descriptions with only `name`, `title` and `description`. This candidate ships an empty list. Tests use temporary catalogs. The source checkout does not include a remote fetch, signed feed, production owner UI or SDK installer.

Run `python3 -B -m unittest discover -s tests -v` for the offer and import regressions. See the [F01 handoff](docs/CHAMBER_IMPORT_REPAIR_MIRROR_HANDOFF.md).

## F01 offline SDK review

Use a disposable checkout or a fresh extraction of the review ZIP. The ZIP contains the two SDK dependencies. The Git branch carries the builder, input digests and tests. No remote downloads or services run during assembly.

### Review a filed ZIP

Check the ZIP digest against the external settlement before extraction. From the extraction root, use Python 3.10+ with America/Chicago timezone data.

```sh
sha256sum -c MANIFEST.sha256
python3 -I -S -B tests/sdk_integration.py
python3 -B -m unittest discover -s tests -v
python3 -B CHAMBER__EXERCISE.py
```

Expect 36 manifest entries, 12 integration tests, 20 unit tests and 19 exercise cases. The exercise owns the chamber-exercise-work directory. The integration suite creates temporary residents. Its checks cover exact module locations, four installs and restart, a declined install, a projection exchange through SELF and repair after an altered member. It also checks the EOS public card, file cleanup, refused amounts, price consistency, payment replay and interrupted pairs.

### Rebuild from the source branch

Obtain the two reviewed SDK source candidates from the coordination record. Save only `projection.py` and `capability_install.py` in a separate input directory. Use a new output filename. From the trusted checkout run

```sh
sha256sum -c MANIFEST.sha256
python3 -I -S -B tools/assemble_chamber.py ../sdk-inputs ../chamber-review.zip
```

The builder checks 32 source entries plus the two inputs pinned in the script. It never walks a resident directory. It adapts the two SDK modules in the review ZIP only. The original inputs stay unchanged. Both installer reads now close their files automatically. Capability installs and remedies use `capability_standing.json` so the resident retains its own `standing.json`. The full capability inventory comes from replay of `capability_ledger.jsonl`. The separate standing file describes the last transition.

The review build is for synthetic testing. It does not migrate existing roots, restore overwritten views, enable a live service or grant authority. Source-origin confirmation and independent review remain open.

### R030 review boundaries

In package mode, EOS now imports the same projection module as Messaging. The legacy flat entry point keeps its flat import. Opening a card performs no issuance. Missing modules can still produce UNAVAILABLE outside the assembled kit.

The synthetic compensable projection checks use positive integer micro-USD values only. Strings, booleans, floats and nonpositive amounts are invalid. An underpayment produces a refusal at zero and no payment receipt. A previously recorded payment must have consecutive linked assistant and member entries for the same act, rule reference, parties and sufficient amount. The SDK still uses the existing rule-based entitlement model. These tests do not authenticate the owner, settle funds or establish production authorization.
