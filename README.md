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
