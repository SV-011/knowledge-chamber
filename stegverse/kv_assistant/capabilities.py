"""The capability conversation: what the KV's Assistant answers from.

The form (Rigel, 2026-12-18): the KV install is the most basic. The
Assistant could be the only interface. Asking the Assistant what
capabilities exist is the easiest start; asking what a capability is
gets the answer from the capability's own record; saying install gets
a yes/no, and on yes the install act lands. Same for messaging, same
for projection, same for ANY capability — a capability is a packaged
unit: a record that describes it, an apparatus bound by hash, and an
install transition that receipts it.

This module is that conversation over the existing install machinery
(stegverse.capability_install): the ledger pair in the KV root's
capability_ledger.jsonl, the apparatus copied into the root and bound
by SHA-256, the standing proven by reconstruction. The conversation
adds the chain act beside the ledger pair, so the install stands on
the KV's own chain as well, each record naming the other.

Nothing here polls and nothing is stored as a view: existence and
standing are folded from the records and the ledger at query time.
"""

import hashlib as _hashlib
import json
import os
import re
import sys

if __package__:
    from .resident import Chain, CHAIN_FILE, canon
else:
    sys.path.insert(0, os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))))
    from resident import Chain, CHAIN_FILE, canon


def _installer():
    # The standalone chamber carrier does not ship the SDK installer.
    from stegverse import capability_install
    return capability_install


_PKG = os.path.dirname(os.path.abspath(__file__))
_STEG = os.path.dirname(_PKG)

RECORDS = {
    "stegverse:capability:chamber:v1": {
        "name": "chamber",
        "title": "The Chamber",
        "description": (
            "The Chamber is the KV's determination surface: matters "
            "are opened on the KV's chain, positions are filed by the "
            "parties, and determinations are entered against the "
            "filed positions, every step a receipted act any reader "
            "can replay. Questions a lane cannot settle are carried "
            "to the chamber, never to the owner. A determination "
            "stands on the record it cites, and the chamber's chain "
            "is one chain among the KV's chains, readable at query "
            "time like every other surface."),
        "apparatus": {
            "apparatus/chain.py": os.path.join(_PKG, "chain.py"),
            "apparatus/chamber.py": os.path.join(_PKG, "chamber.py"),
        },
        "bounds": None,
    },
    "stegverse:capability:messaging:v1": {
        "name": "messaging",
        "title": "Messaging",
        "description": (
            "Messaging is how a KV talks. A message is a receipted "
            "act on the KV's own chain: a send and its delivery stand "
            "as a receipt pair, bodies are held off the chain "
            "addressed by the digest the receipt carries, and the "
            "inbox is a derivation, recomputed by replay at query "
            "time — reading is never an act and no message store "
            "exists. Contacts are NodeIDs: another KV's NodeID enters "
            "the book at a crossing, and the KV's own NodeID stands "
            "in its own contacts as SELF. A projection interaction is "
            "a message to SELF from the KV Node Crossing where the "
            "projection lives, initiated by another healthy node, and "
            "it arrives in Messages under SELF carrying a review the "
            "owner owes. Notifications are the same acts read back; "
            "nothing polls."),
        "apparatus": {
            "apparatus/social.py": os.path.join(_PKG, "social.py"),
            "apparatus/membership.py": os.path.join(
                _PKG, "membership.py"),
            "apparatus/content.py": os.path.join(_PKG, "content.py"),
        },
        "bounds": None,
    },
    "stegverse:capability:projection:v1": {
        "name": "projection",
        "title": "Projection",
        "description": (
            "A Projection is the KV's face on a node: content derived "
            "from the KV's receipt pairs by a named rule, never the "
            "record itself. Every projection carries its derivation "
            "with it — the rule, the rule's hash, and the chain "
            "anchor it derives from — so anyone holding it can "
            "recompute what it stands on, and it stands FRESH only "
            "while it replays to the record's terminal hash. "
            "Interacting with the projection is the only way to pass "
            "information into another KV that allows it: the "
            "interaction is receipted into the holder's chain at the "
            "KV Node Crossing where the projection lives. Rules name "
            "the scope: public, private to the owner, scoped to one "
            "named holder, or compensable against a payment pair."),
        "apparatus": {
            "apparatus/projection.py": os.path.join(
                _STEG, "projection.py"),
        },
        "bounds": (
            "The view-side visibility toggle — the owner choosing "
            "whether the projection is visible, and to whom — is "
            "named in the doctrine and not yet built; tonight only "
            "interaction is allowance-gated."),
    },
    "stegverse:capability:tending:v1": {
        "name": "tending",
        "title": "Capability Tending",
        "description": (
            "Tending is the Assistant keeping the capabilities that "
            "stand installed in its KV true. A capability whose "
            "installed apparatus no longer matches its install "
            "record stands DIVERGED, and the remedy is a new "
            "generation: the apparatus of record installed again as "
            "a ledgered transition, never a silent edit. A capability "
            "whose apparatus of record has advanced past the "
            "installed generation stands UPDATE AVAILABLE, and the "
            "update is the same transition carrying the new "
            "generation. The owner can request a remedy or an update "
            "by name, or can tell the Assistant to take care of it: "
            "that toggle is the owner's standing instruction, "
            "receipted on the chain, and while it stands the "
            "Assistant tends at its next act, no clock and no "
            "watcher. Tending maintains what stands; it never "
            "installs a capability the owner has not admitted."),
        "apparatus": {
            "apparatus/capabilities.py": os.path.join(
                _PKG, "capabilities.py"),
            "apparatus/capability_install.py": os.path.join(
                _STEG, "capability_install.py"),
        },
        "bounds": None,
    },
}


# Discovery metadata only. Release packaging supplies this file, never a
# chat message or a user-selected path. No executable members are accepted.
_CATALOG = os.path.join(_PKG, "capability_releases.json")
_REFRESH = "capability_library_approval"
_LIST = "I can list the available capabilities. Would you like to see them?"


def _digest(value):
    return _hashlib.sha256(canon(value)).hexdigest()


def _releases():
    with open(_CATALOG, encoding="utf-8") as f:
        rows = json.load(f)
    if not isinstance(rows, list):
        raise ValueError("Expected a list of released descriptions")
    result = {}
    names = {r["name"] for r in RECORDS.values()}
    for row in rows:
        if (not isinstance(row, dict)
                or set(row) != {"name", "title", "description"}
                or any(not isinstance(v, str) or not v.strip()
                       for v in row.values())
                or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", row["name"])
                or row["name"] in names):
            raise ValueError("Invalid or duplicate capability description")
        names.add(row["name"])
        result["stegverse:capability:%s:v1" % row["name"]] = row
    return result


def _snapshot(root, require_pair=None):
    """Replay fresh bytes. Only complete dedicated owner pairs count.
    Ordinary submit_act receipts cannot masquerade as local approval.
    """
    path = os.path.join(root, CHAIN_FILE)
    if not os.path.exists(path) and require_pair is None:
        return None, None, {}
    with open(os.path.join(root, "resident.json"), encoding="utf-8") as f:
        kv = json.load(f)["kv_id"]
    chain = Chain(path)
    proof = chain.replay()
    if proof["verdict"] != "MATCH" or proof["torn_tail"] is not None:
        raise ValueError("Library approval chain needs reconciliation")
    entries = chain.entries
    if (not entries or entries[0].get("kv_id") != kv
            or entries[-1]["hash"] != proof["terminal_anchor"]):
        raise ValueError("Resident identity or chain changed")
    visible = {}
    for a, b in zip(entries, entries[1:]):
        if (a.get("kind") != _REFRESH or b.get("kind") != _REFRESH
                or a.get("side") != "assistant" or b.get("side") != "member"):
            continue
        data = a["approval"]
        if data["anchor"] != a["prev_hash"]:
            # An intervening act invalidated the offer before append.
            continue
        if (data != b["approval"] or data["kv_id"] != kv
                or data["answer"] != "yes"
                or data["release_sha256"] != _digest(data["additions"])):
            raise ValueError("Invalid library approval pair")
        if require_pair == (a["hash"], b["hash"]):
            require_pair = None
        for cid, row in data["additions"].items():
            if cid not in RECORDS:
                visible[cid] = row
    if require_pair is not None:
        raise ValueError("Library approval pair missing or stale")
    return kv, proof["terminal_anchor"], visible


def _offer(query, kv, anchor, visible):
    additions = {k: v for k, v in _releases().items() if k not in visible}
    return {"kv_id": kv, "anchor": anchor, "request_sha256": _digest(query),
            "release_sha256": _digest(additions),
            "new_names": sorted(v["name"] for v in additions.values())}, additions


def _discovery(root, query):
    q = (query or "").strip().lower()
    if not q:
        return {"offer_list": _LIST}
    kv, anchor, visible = _snapshot(root)
    for cid, row in visible.items():
        if q in (cid, row["name"]):
            return {**row, "found": True, "capability": cid,
                    "discovery_only": True, "updated": False,
                    "note": "This listing does not include an installer."}
    offer, _ = _offer(query, kv, anchor, visible)
    return {"found": False, "query": query,
            "known": sorted(r["name"] for r in {**RECORDS, **visible}.values()),
            "offer_refresh": "I couldn't find that capability. May I update "
                             "the library with any new releases? This won't "
                             "install or enable anything.",
            "offer": offer}


def answer_library_offer(resident, query, offer, answer):
    """Call only from the authenticated local owner conversation.
    No network ingress, automatic tending or installation is involved.
    """
    if answer is not True and not (
            isinstance(answer, str) and answer.strip().lower() == "yes"):
        return {"updated": False, "approved": False}
    kv, anchor, visible = _snapshot(resident.root)
    expected, additions = _offer(query, kv, anchor, visible)
    q = (query or "").strip().lower()
    if (not kv or kv != resident.kv_id or expected != offer or not q
            or _resolve(query)[0] is not None
            or any(q in (cid, row["name"]) for cid, row in visible.items())):
        raise ValueError("Request a fresh library offer")
    approval = {**expected, "answer": "yes", "additions": additions}
    a, b = resident._append_pair(_REFRESH, {"approval": approval})
    # The pair itself is the transition. Never publish a separate view.
    _, _, after = _snapshot(resident.root, (a["hash"], b["hash"]))
    if any(after.get(k) != v for k, v in additions.items()):
        raise ValueError("Library approval readback failed")
    return {"approved": True, "updated": bool(additions),
            "result": "updated" if additions else "no_new_release",
            "pair": {"assistant": a["hash"], "member": b["hash"]},
            "new_names": expected["new_names"]}


def _installed(root):
    try:
        proof = _installer().prove_reconstruction(root)
    except Exception:
        return {}, None
    return proof.get("projection", {}), proof.get("verdict")


def list_capabilities(root, resident=None):
    """What capabilities exist, and which stand installed in this
    KV — folded from the records and the ledger at query time.
    When the owner's take-care-of-it toggle stands and a resident
    is at hand, the Assistant tends first and reports what it did:
    the check rides the ask, never a clock."""
    tended = None
    if resident is not None and auto_remedy_state(resident):
        tended = tend(root, resident)
    installed, verdict = _installed(root)
    out = []
    for cid, rec in RECORDS.items():
        entry = installed.get(cid)
        out.append({
            "capability": cid, "name": rec["name"],
            "title": rec["title"],
            "installed": entry is not None,
            "standing": entry.get("state") if entry else None,
            "ledger_anchor": entry.get("chain_anchor") if entry
            else None})
    for cid, row in _snapshot(root)[2].items():
        out.append({"capability": cid, "name": row["name"], "title": row["title"],
                    "installed": False, "standing": None, "ledger_anchor": None,
                    "discovery_only": True})
    return {"capabilities": out, "offer_list": _LIST,
            "ledger_verdict": verdict,
            "assistant_name": assistant_name(root),
            "tended": tended}


def _resolve(query):
    q = (query or "").strip().lower()
    for cid, rec in RECORDS.items():
        if q in (rec["name"], cid.lower()):
            return cid, rec
    return None, None


def describe_capability(root, query):
    """What a capability is, answered from its record, with its
    standing in this KV."""
    cid, rec = _resolve(query)
    if rec is None:
        return _discovery(root, query)
    installed, _ = _installed(root)
    entry = installed.get(cid)
    return {"found": True, "capability": cid, "name": rec["name"],
            "title": rec["title"], "description": rec["description"],
            "bounds": rec["bounds"],
            "installed": entry is not None,
            "standing": entry.get("state") if entry else None,
            "apparatus_sha256": entry.get("apparatus_sha256")
            if entry else None}


def ask_install(root, query, answer, resident=None):
    """The install conversation: the owner is asked, the answer is
    yes or no. On yes, the install transition lands — the ledger
    pair via the install machinery, and beside it the install act
    on the KV's own chain, each naming the other. On no, nothing
    is written anywhere."""
    cid, rec = _resolve(query)
    if rec is None:
        return {"found": False, "query": query,
                "known": sorted(r["name"] for r in RECORDS.values())}
    installed, _ = _installed(root)
    if cid in installed:
        return {"found": True, "capability": cid, "name": rec["name"],
                "installed": True, "already": True,
                "standing": installed[cid].get("state")}
    yes = answer is True or str(answer).strip().lower() in (
        "yes", "y", "install")
    if not yes:
        return {"found": True, "capability": cid, "name": rec["name"],
                "installed": False, "answered": answer,
                "note": "the owner answered no; nothing was written"}
    apparatus = {}
    for rel, src in rec["apparatus"].items():
        with open(src, "rb") as f:
            apparatus[rel] = f.read()
    standing = _installer().install_capability(root, cid, apparatus, "NONE")
    chain_act = None
    if resident is not None:
        chain_act = resident.submit_act({
            "act_id": "INSTALL-%s-001" % rec["name"].upper(),
            "kind": "install_capability",
            "summary": "%s capability installed by the owner's yes: "
                       "ledger pair %s / %s" % (
                           rec["title"],
                           standing["install_pair"]["installer"][:16],
                           standing["install_pair"]["resident"][:16]),
            "parties": [resident.kv_id],
            "amount": 0,
            "refs": {"capability": cid,
                     "ledger_install_pair": standing["install_pair"],
                     "apparatus_sha256": standing["apparatus_sha256"],
                     "authority_effect": "NONE"}})
    _, verdict = _installed(root)
    return {"found": True, "capability": cid, "name": rec["name"],
            "installed": True, "already": False,
            "standing": standing, "chain_act": chain_act,
            "ledger_verdict": verdict}


def assistant_name(root):
    """The Assistant's name: given by the KV's owner at install and
    carried in the identity from then on. None until the owner
    gives it."""
    path = os.path.join(root, "identity.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f).get("assistant_name")


def name_assistant(resident, name):
    """The owner's naming act: receipted on the KV's chain and
    carried in the identity the Assistant answers from."""
    root = resident.root
    path = os.path.join(root, "identity.json")
    identity = {}
    if os.path.exists(path):
        with open(path) as f:
            identity = json.load(f)
    identity["assistant_name"] = name
    with open(path, "w") as f:
        json.dump(identity, f, indent=2, sort_keys=True)
    act = resident.submit_act({
        "act_id": "ASSISTANT-NAMED-001",
        "kind": "record",
        "summary": "The owner named this KV's Assistant: %s" % name,
        "parties": [resident.kv_id],
        "amount": 0,
        "refs": {"act": "assistant_named", "assistant_name": name}})
    return {"assistant_name": name, "chain_act": act}


# ------------------------------------------------------------- tending --

def _sha_file(path):
    if not os.path.exists(path):
        return None
    with open(path, "rb") as f:
        return _hashlib.sha256(f.read()).hexdigest()


def evaluate_capability(root, cid):
    """One capability's tending state, from three hash sets: the
    install record's, the root's files as they stand, and the
    apparatus of record's. OK when all three agree; DIVERGED when
    an installed member is missing or no longer matches its
    record; UPDATE_AVAILABLE when the installed members stand
    true but the apparatus of record has advanced past them."""
    rec = RECORDS[cid]
    installed, _ = _installed(root)
    entry = installed.get(cid)
    if entry is None:
        return {"capability": cid, "name": rec["name"],
                "state": "NOT_INSTALLED"}
    recorded = entry.get("apparatus_sha256") or {}
    divergent, update = [], []
    for rel, src in rec["apparatus"].items():
        want = recorded.get(rel)
        have = _sha_file(os.path.join(root, rel))
        source = _sha_file(src)
        if have is None:
            divergent.append({"member": rel, "reason": "MISSING",
                              "recorded": want, "source": source})
        elif want is not None and have != want:
            divergent.append({"member": rel,
                              "reason": "HASH_MISMATCH",
                              "recorded": want, "standing": have,
                              "source": source})
        elif source is not None and want is not None \
                and source != want:
            update.append({"member": rel, "recorded": want,
                           "source": source})
    state = "DIVERGED" if divergent else (
        "UPDATE_AVAILABLE" if update else "OK")
    return {"capability": cid, "name": rec["name"], "state": state,
            "divergent": divergent, "update_available": update,
            "ledger_anchor": entry.get("chain_anchor")}


def _apply_transition(root, cid, rec, reason, resident):
    """The remedy/update transition: the apparatus of record is
    copied in and ledgered as an update_capability pair, the
    standing rewritten from the new pair, and beside it the act
    on the KV's own chain naming the pair and the reason. A cure
    is a new generation, never a silent edit."""
    _ci = _installer()
    Chain = _ci._load_chain_class()
    chain = Chain(os.path.join(root, _ci.LEDGER))
    transitions = sum(
        1 for e in chain.entries
        if e.get("capability") == cid and e.get("side") == "resident")
    apparatus, hashes = {}, {}
    for rel, src in rec["apparatus"].items():
        with open(src, "rb") as f:
            apparatus[rel] = f.read()
        hashes[rel] = _hashlib.sha256(apparatus[rel]).hexdigest()
    for rel, data in sorted(apparatus.items()):
        dest = os.path.join(root, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(data)
    prior, _ = _installed(root)
    base = {"kind": "update_capability", "ts": _ci._now(),
            "capability": cid, "apparatus_sha256": hashes,
            "authority_effect": "NONE", "reason": reason,
            "supersedes": (prior.get(cid) or {}).get("chain_anchor")}
    a = chain.append({**base, "side": "installer"})
    m = chain.append({**base, "side": "resident"})
    standing = {"capability": cid, "state": "INSTALLED",
                "install_pair": {"installer": a["hash"],
                                 "resident": m["hash"]},
                "apparatus_sha256": hashes,
                "authority_effect": "NONE",
                "chain_anchor": m["hash"],
                "last_transition": "update_capability",
                "reason": reason}
    with open(os.path.join(root, _ci.STANDING), "w") as f:
        json.dump(standing, f, indent=2, sort_keys=True)
    chain_act = None
    if resident is not None:
        chain_act = resident.submit_act({
            "act_id": "%s-%s-%03d" % (
                reason, rec["name"].upper(), transitions + 1),
            "kind": "update_capability",
            "summary": "%s: %s capability carried to a new "
                       "generation by tending (ledger pair %s / %s)"
                       % (reason, rec["title"], a["hash"][:16],
                          m["hash"][:16]),
            "parties": [resident.kv_id],
            "amount": 0,
            "refs": {"capability": cid, "reason": reason,
                     "ledger_update_pair": {
                         "installer": a["hash"],
                         "resident": m["hash"]},
                     "apparatus_sha256": hashes,
                     "supersedes": base["supersedes"]}})
    return {"capability": cid, "name": rec["name"], "reason": reason,
            "standing": standing, "chain_act": chain_act}


def remedy_capability(root, query, resident=None):
    """Manual remedy, at the owner's request: cure a DIVERGED
    capability with a new generation. Anything else is answered
    with its exact state and nothing is written."""
    cid, rec = _resolve(query)
    if rec is None:
        return {"found": False, "query": query,
                "known": sorted(r["name"] for r in RECORDS.values())}
    ev = evaluate_capability(root, cid)
    if ev["state"] != "DIVERGED":
        return {"found": True, "capability": cid, "name": rec["name"],
                "remedied": False, "state": ev["state"],
                "note": "remedy cures a divergence; this capability "
                        "stands %s" % ev["state"]}
    out = _apply_transition(root, cid, rec, "REMEDY", resident)
    out.update({"found": True, "remedied": True,
                "divergent": ev["divergent"]})
    return out


def update_capability(root, query, resident=None):
    """Manual update, at the owner's request: carry a capability
    whose apparatus of record has advanced to its new generation.
    A diverged capability is answered as a remedy's work, not an
    update's."""
    cid, rec = _resolve(query)
    if rec is None:
        return _discovery(root, query)
    ev = evaluate_capability(root, cid)
    if ev["state"] != "UPDATE_AVAILABLE":
        return {"found": True, "capability": cid, "name": rec["name"],
                "updated": False, "state": ev["state"],
                "note": "no newer generation stands" if
                        ev["state"] == "OK" else
                        "this capability stands %s" % ev["state"]}
    out = _apply_transition(root, cid, rec, "UPDATE", resident)
    out.update({"found": True, "updated": True,
                "advanced": ev["update_available"]})
    return out


def tend(root, resident=None):
    """Take care of it: evaluate every installed capability and
    land the transition each one needs — a remedy for a
    divergence, an update for an advanced generation. A
    capability that was never admitted is left alone: tending
    maintains what stands, it does not install."""
    report = []
    for cid in RECORDS:
        ev = evaluate_capability(root, cid)
        if ev["state"] == "DIVERGED":
            r = _apply_transition(root, cid, RECORDS[cid],
                                  "REMEDY", resident)
            report.append({"name": ev["name"], "action": "REMEDY",
                           "divergent": ev["divergent"],
                           "chain_act": (r["chain_act"] or {})
                           .get("act_id")})
        elif ev["state"] == "UPDATE_AVAILABLE":
            r = _apply_transition(root, cid, RECORDS[cid],
                                  "UPDATE", resident)
            report.append({"name": ev["name"], "action": "UPDATE",
                           "advanced": ev["update_available"],
                           "chain_act": (r["chain_act"] or {})
                           .get("act_id")})
        else:
            report.append({"name": ev["name"], "action": "NONE",
                           "state": ev["state"]})
    return report


def auto_remedy_state(resident):
    """The take-care-of-it toggle, derived from the chain at query
    time: the latest toggle act governs. No store, no clock."""
    state = False
    for e in resident.chain.entries:
        refs = e.get("refs") or {}
        if e.get("side") == "assistant" \
                and refs.get("act") == "auto_remedy_toggle":
            state = bool(refs.get("auto_remedy"))
    return state


def set_auto_remedy(resident, on):
    """The owner's standing instruction, receipted on the chain:
    tell the Assistant to take care of it, or to stop. While it
    stands on, the Assistant tends at its next act."""
    act = resident.submit_act({
        "act_id": "AUTO-REMEDY-%s-%03d" % (
            "ON" if on else "OFF",
            sum(1 for e in resident.chain.entries
                if (e.get("refs") or {}).get("act")
                == "auto_remedy_toggle"
                and e.get("side") == "assistant") + 1),
        "kind": "record",
        "summary": "The owner told the Assistant to take care of "
                   "it: auto-remedy %s" % ("ON" if on else "OFF"),
        "parties": [resident.kv_id],
        "amount": 0,
        "refs": {"act": "auto_remedy_toggle", "auto_remedy": bool(on)}})
    return {"auto_remedy": bool(on), "chain_act": act}
