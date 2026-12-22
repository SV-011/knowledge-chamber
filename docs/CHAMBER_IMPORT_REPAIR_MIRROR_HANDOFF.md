# Chamber import repair — F01 source-only projection

Discharge is a filed receipt in the coordination folder; an in-chat summary discharges nothing.

Parent: WORKSPACE-OFFLOAD-001 ([canonical handoff](https://github.com/StegVerse-Labs/.github/blob/main/docs/WORKSPACE_OFFLOAD_001_MIRROR_HANDOFF.md)), PROPOSED at G430/227. This is an implementation projection, not a new canonical goal or admission. Source: [F01 #3595](https://github.com/StegVerse-Labs/.github/issues/3595), [source carriage](https://github.com/StegVerse-Labs/.github/issues/3507#issuecomment-7938337748), [R025 independent manifest read](https://github.com/StegVerse-Labs/.github/issues/3507#issuecomment-7938509414), [R026 checkout](https://github.com/StegVerse-Labs/.github/issues/3507#issuecomment-7939049041).

Baseline 2868896270becb0545934ec50e41fe9e5bdf7c69: 22/22 original source hashes matched. The chamber and seam resolved different class copies than the package imports, and a landed chamber's resident came from the calling checkout. The legacy 19-case chamber exercise passed despite that defect.

Candidate: package-relative internal imports with explicit legacy-flat compatibility; each landed chamber construction uses a distinct temporary module namespace and imports its own resident/chain. The namespace is removed after construction. No global flat alias is overwritten. The original chain.py and service.py are unchanged. No transition, authorization or determination grammar was modified. The carried manifest is preserved; the new current manifest binds the candidate source.

Author-side local evidence: the unchanged 19-case exercise passes; import identity, landed path isolation with poisoned flat aliases, and five CLI help paths pass on a disposable synthetic checkout. Re-run the tests in README on the exact PR head, then file a non-author determination. No independent review, merged runtime, live deployment or absence test is claimed.

Remainder: actual SDK dependency closure (stegverse.projection and stegverse.capability_install are not in the carrier), F01 state/custody and independent coordinator-down exercise, and current per-function registration/admission. The separate #3595 capabilities amendment is not implemented by this import slice. Do not stop production services merely to obtain an absence receipt.

## CODEX-R028 · library conversation

[Checkout](https://github.com/StegVerse-Labs/.github/issues/3507#issuecomment-7950580474) for [the F01 amendment](https://github.com/StegVerse-Labs/.github/issues/3595#issuecomment-7935936113). This source proposal builds on [import draft #1](https://github.com/SV-011/knowledge-chamber/pull/1) at 235fa3c347b0ede1e767753bec3e962ef0f099a9. G430 parent WORKSPACE-OFFLOAD-001 remains PROPOSED. No registry claim or fence.

The general inquiry offers a list. Both missing-name paths offer a local metadata refresh. A dedicated approval pair binds the resident, prior anchor, request digest and exact release contents. Readback folds complete pairs only. An unrelated receipt cannot trigger refresh. No published descriptions are invented. Discovery can run without the SDK installer. Built-in operations now require exact names or IDs, so review any callers relying on fragments.

Author tests used synthetic KV roots. Re-run the README commands and examine the release packaging and owner boundary independently. A production UI must supply authenticated answers and serialize writes. SDK delivery, approved releases, custody, registration and the coordinator-down exercise remain open. No live approval or absence credit.

## CODEX-R029 · isolated SDK assembly

[Checkout](https://github.com/StegVerse-Labs/.github/issues/3507#issuecomment-7957070828) under WORKSPACE-OFFLOAD-001, G430 PROPOSED, for [F01](https://github.com/StegVerse-Labs/.github/issues/3595) and [R60 G-1](https://github.com/StegVerse-Labs/.github/issues/3507#issuecomment-7950594100). Source base b93176be807f5185b73c2c6936159b104ea814bf. Preserve the existing PRs and their review boundaries.

The base failed the social import and installer lookup. Two source candidates located in the coordination folder restored both in a disposable checkout. With both unmodified, four synthetic installs each returned RECONSTRUCTED while the original resident standing file was overwritten. Both systems wrote the same filename. The R029 generated installer changed this one filename. Original files stay untouched. The input digests are in tools/assemble_chamber.py. The R029 generated installer had SHA-256 00237432bbca2fff6114a5c5713c4123e74618dec378d77faf514613895ba125.

The [README](../README.md) gives separate instructions for the source tree and the assembled ZIP. The ZIP is the runnable review artifact. The branch alone still needs both pinned SDK inputs for integration. No chamber state, authority material or user records are assembly inputs. Check the ZIP and all tests independently before considering integration.

CC-A withdrew the chamber portions of its previous static review. A non-author lane outside that exclusion must review both earlier source heads and this change. The carrier still owns SDK provenance and original workspace-manifest attestation. Live operation, registration, an authenticated owner conversation and the independent coordinator-down test remain open. No deployment or migration.

## CODEX-R030 · follow-up to Gemini S1425

[Checkout](https://github.com/StegVerse-Labs/.github/issues/3507#issuecomment-7964052647) under WORKSPACE-OFFLOAD-001, G430 PROPOSED. [Gemini S1425](https://drive.google.com/open?id=1bPsYyXBjM0sKWEPovwGxYLlxE7tnJOiw) reported 14 bounded static checks on the earlier evidence, including the mirror. Its scope excluded execution. Keep that finding attached to 40a457f56ed022d6218ebd6e9e945b5e94e5f9f6 and the R029 ZIP.

The R029 package reproduced F-R029-1 through F-R029-3. EOS degraded to UNAVAILABLE, input reads emitted ResourceWarning, negative prices passed and a refused short payment still wrote a payment pair. R030 corrects the package import and file lifetime, screens prices and amounts, and requires both linked halves of an existing payment. The builder now pins the two updated carrier modules explicitly alongside the unchanged R028 checks. The SDK inputs are unchanged. See README for the synthetic replay commands and interface changes.

The independent S1424 and S1425 static evidence applies only to the prior objects. Request a fresh non-author run of the new ZIP. Source provenance, runtime admission, production owner authentication, operational absence and base-first integration remain outstanding. No live KV was opened or migrated.
