# CONVERSION NOTE — Build Lanes v2 runner tree (F03, Offload Leg 7)

This tree is the Build Lanes v2 runner, carried from the
coordinator workspace (`~/workspace/build-lanes-v2/`, built
2026-12-16) into its repo home, 2026-12-29. Carried as filed:
`runner.py`, `lanes/` (eight per-lane configs), `entry/
LANE_REGISTRY__01.md` (the registry copy read at entry, as
downloaded 2026-12-16 — the runner hashes the copy it reads on
every run), `ACCESS__REVIEW__AND__REMEDIATION__PLAN__01.md`, and
the tree's own `README.md`.

One conversion change, and only one: `runner.py` resolved the
chamber package from a hardcoded coordinator-workspace path
(`/home/hatch/workspace/sdk-capability-build`). It now resolves
this repository's `stegverse/kv_assistant` package
(`BLV2_PACKAGE_DIR` overrides). No other line changed; the
self-check logs of 2026-12-16 were workspace artifacts and were
not carried — the self-check itself is the carried form, runnable
from this home:

```
python3 lane-runners/runner.py --config lane-runners/lanes/<lane>.json --self-check
```

Standing order of the tree, unchanged: participation precedes the
credential deposit. Configs name SKAP slots only; no key is
embedded, printed, or fabricated anywhere in this tree.
