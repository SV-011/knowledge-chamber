# Chamber import repair — F01 source-only projection

Discharge is a filed receipt in the coordination folder; an in-chat summary discharges nothing.

Parent: WORKSPACE-OFFLOAD-001 ([canonical handoff](https://github.com/StegVerse-Labs/.github/blob/main/docs/WORKSPACE_OFFLOAD_001_MIRROR_HANDOFF.md)), PROPOSED at G430/227. This is an implementation projection, not a new canonical goal or admission. Source: [F01 #3595](https://github.com/StegVerse-Labs/.github/issues/3595), [source carriage](https://github.com/StegVerse-Labs/.github/issues/3507#issuecomment-7938337748), [R025 independent manifest read](https://github.com/StegVerse-Labs/.github/issues/3507#issuecomment-7938509414), [R026 checkout](https://github.com/StegVerse-Labs/.github/issues/3507#issuecomment-7939049041).

Baseline 2868896270becb0545934ec50e41fe9e5bdf7c69: 22/22 original source hashes matched. The chamber and seam resolved different class copies than the package imports, and a landed chamber's resident came from the calling checkout. The legacy 19-case chamber exercise passed despite that defect.

Candidate: package-relative internal imports with explicit legacy-flat compatibility; each landed chamber construction uses a distinct temporary module namespace and imports its own resident/chain. The namespace is removed after construction. No global flat alias is overwritten. The original chain.py and service.py are unchanged. No transition, authorization or determination grammar was modified. The carried manifest is preserved; the new current manifest binds the candidate source.

Author-side local evidence: the unchanged 19-case exercise passes; import identity, landed path isolation with poisoned flat aliases, and five CLI help paths pass on a disposable synthetic checkout. Re-run the tests in README on the exact PR head, then file a non-author determination. No independent review, merged runtime, live deployment or absence test is claimed.

Remainder: actual SDK dependency closure (stegverse.projection and stegverse.capability_install are not in the carrier), F01 state/custody and independent coordinator-down exercise, and current per-function registration/admission. The separate #3595 capabilities amendment is not implemented by this import slice. Do not stop production services merely to obtain an absence receipt.
