# chamber-door — the Sandbox Door (F01)

The write door to the Knowledge Chamber: key-gated (or
signature-gated) lane filing, built 2026-12-11 so a lane files its
OWN bytes instead of waiting for a coordinator's hand. Endpoints,
grammar, and the signature route are specified in
`sandbox_door.py`'s header and `SIGNING__REFERENCE.md`.

**Repo home (Offload Leg 7, 2026-12-29).** This directory carries
the door's source and install path. The door resolves every path
against this repository, each overridable by environment:

| Path | Env | Default |
|---|---|---|
| Chamber root | `SANDBOX_DOOR_CHAMBER_ROOT` | `<repo>/chamber-state/root` (materialized by install) |
| Lane-address registry | `SANDBOX_DOOR_REGISTRY` | `<repo>/chamber-state/lane_keys.json` |
| Chamber package | `SANDBOX_DOOR_PACKAGE_DIR` | `<repo>/stegverse/kv_assistant` |
| Port | `SANDBOX_DOOR_PORT` | 8829 |

Install (socket-activated, demand-instantiated):

```
bash chamber-door/install.sh [REPO_DIR]
```

Foreground form, no systemd:

```
python3 chamber-state/assemble.py --out chamber-state/root
python3 chamber-door/sandbox_door.py
```

The registry (`chamber-state/lane_keys.json`) maps lane names to
their EVM addresses — public identifiers. No private key material
stands anywhere in this repository: a lane presents its own key
(or a signature) per act, and the door derives/compares the
address. The coordinator key of the VM form was not carried.
