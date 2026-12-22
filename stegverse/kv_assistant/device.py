"""Device continuity for a KnowledgeVault — the node, the backup,
the install, the rollback, all as acts in the KV's own record.

Determinations (Rigel, 2026-12-01):

  - The device holds two separable jobs: the node connection to
    StegVerse (standing), and, when the member chooses it, the KV's
    storage location (custody). A healthy node connection means
    something in the install: the install reads the node's standing
    in the record — recognition, continuation of the same node by a
    receipted binding rather than a new identity, and trust weight —
    while ownership proof still happens at the storage location's
    credentials.
  - The backup process signals the KV that the device is backing
    up, and the signal is receipted. A new install after a signaled
    backup is EXPECTED, not required: the expectation stands without
    a timer and owes nothing if no install comes. A device that only
    backed up is undisturbed — the signal changes provenance, not
    standing, and the same device opens its KV as before. An install
    that follows matches the open expectation and is recorded for
    provenance. An install with no backup ahead of it is the
    unmatched case: recorded as such, never refused — ingress is
    unconditional and governance binds after input.
  - Because every backup is an entry, how many times a device has
    been backed up is a count derived from the chain at query time,
    never a separate tally.
  - A rollback to a specific backup is recognizable: the device
    presents the record anchor of the backup it returned to, so the
    KV knows exactly where the device thinks it stands. The rollback
    is receipted as its own act; the record after that backup is
    never rewritten; the device re-anchors to the current head by
    the delta before its next act, and acts already standing from
    after the backup are never applied twice (ingress idempotency).
    A rolled-back device is a stale view with a known anchor — a
    handled case. A view that cannot name its anchor is the defect
    case, and it is named UNKNOWN_ANCHOR here rather than hidden.

Shape: state-transition throughout. Signals are receipted pairs in
the KV's chain (device_install / device_backup / device_rollback);
every view below is derived from the chain at query time. Nothing
polls, nothing keeps a counter, nothing here is a daemon.
"""
import secrets

KINDS = ("device_install", "device_backup", "device_rollback")


def _entries(resident, kind=None, device_id=None):
    out = []
    for e in resident.chain.entries:
        if e.get("side") != "assistant" or e.get("kind") not in KINDS:
            continue
        if kind and e.get("kind") != kind:
            continue
        if device_id and e.get("device_id") != device_id:
            continue
        out.append(e)
    return out


def _head(resident):
    entries = resident.chain.entries
    return entries[-1]["hash"] if entries else "GENESIS"


def _already(resident, kind, act_id):
    for e in _entries(resident, kind):
        if e.get("act_id") == act_id:
            return e
    return None


def _open_expectation(resident, device_id):
    """The latest backup for this device that no install has matched
    yet. An expectation is state, not a timer: it stands until an
    install matches it, and owes nothing if none comes."""
    backups = _entries(resident, "device_backup", device_id)
    if not backups:
        return None
    latest = backups[-1]
    for e in _entries(resident, "device_install", device_id):
        if e.get("matched_backup") == latest["act_id"]:
            return None
    return latest


def _last_known_anchor(resident, device_id):
    anchor = None
    for e in _entries(resident, device_id=device_id):
        if e["kind"] == "device_install" and e.get("device_anchor"):
            anchor = e["device_anchor"]
        elif e["kind"] == "device_backup":
            anchor = e.get("device_anchor")
        elif e["kind"] == "device_rollback" and e.get("restored_anchor"):
            anchor = e["restored_anchor"]
    return anchor


# ------------------------------------------------------------- signals --

def signal_install(resident, device_id, act_id=None, device_anchor=None):
    """An install (or re-install) of the app on a device, receipted.
    The entry records what the install found in the record: whether
    it continues a node that already stood, and whether it matches
    an open backup expectation. Unmatched installs are recorded,
    never refused."""
    act_id = act_id or ("DEV-" + secrets.token_hex(5).upper())
    prior = _already(resident, "device_install", act_id)
    if prior:
        return {"act_id": act_id, "idempotent_replay": True,
                "device": device_view(resident, device_id)}
    exp = _open_expectation(resident, device_id)
    continuation = bool(_entries(resident, "device_install", device_id))
    payload = {"act_id": act_id, "device_id": device_id,
               "device_anchor": device_anchor,
               "matched_backup": exp["act_id"] if exp else None,
               "matched": bool(exp),
               "continuation": continuation,
               "head_at_signal": _head(resident)}
    a, m = resident._append_pair("device_install", payload)
    return {"act_id": act_id, "idempotent_replay": False,
            "matched": bool(exp),
            "matched_backup": exp["act_id"] if exp else None,
            "continuation": continuation,
            "pair": {"assistant": a["hash"], "member": m["hash"]},
            "device": device_view(resident, device_id)}


def signal_backup(resident, device_id, device_anchor, act_id=None):
    """The device signals that it is backing up. The signal is
    receipted and opens an expectation. It changes no standing: a
    device that only backed up opens its KV exactly as before.
    `device_anchor` is the record anchor the backup captures — the
    device's view of the record at backup time."""
    act_id = act_id or ("BAK-" + secrets.token_hex(5).upper())
    prior = _already(resident, "device_backup", act_id)
    if prior:
        return {"act_id": act_id, "idempotent_replay": True,
                "device": device_view(resident, device_id)}
    payload = {"act_id": act_id, "device_id": device_id,
               "device_anchor": device_anchor,
               "head_at_signal": _head(resident)}
    a, m = resident._append_pair("device_backup", payload)
    return {"act_id": act_id, "idempotent_replay": False,
            "opens_expectation": True,
            "pair": {"assistant": a["hash"], "member": m["hash"]},
            "device": device_view(resident, device_id)}


def signal_rollback(resident, device_id, backup_act_id, act_id=None):
    """The device rolled back to a specific backup. Recognizable
    when the named backup stands in the record for this device: the
    rollback restores the device to that backup's anchor. The record
    itself never rolls back. An unmatched rollback is recorded as
    unmatched, never refused."""
    act_id = act_id or ("RBK-" + secrets.token_hex(5).upper())
    prior = _already(resident, "device_rollback", act_id)
    if prior:
        return {"act_id": act_id, "idempotent_replay": True,
                "device": device_view(resident, device_id)}
    backup = None
    for e in _entries(resident, "device_backup"):
        if e.get("act_id") == backup_act_id:
            backup = e
            break
    matched = bool(backup) and backup.get("device_id") == device_id
    payload = {"act_id": act_id, "device_id": device_id,
               "backup_act_id": backup_act_id,
               "matched": matched,
               "restored_anchor": backup["device_anchor"] if matched
               else None,
               "head_at_signal": _head(resident)}
    a, m = resident._append_pair("device_rollback", payload)
    return {"act_id": act_id, "idempotent_replay": False,
            "matched": matched,
            "restored_anchor": payload["restored_anchor"],
            "pair": {"assistant": a["hash"], "member": m["hash"]},
            "device": device_view(resident, device_id)}


# --------------------------------------------------------------- views --

def _device_entry_hashes(resident, device_id):
    """Both sides of every signal pair this device has landed. A
    device is never stale by its own acts: the delta that makes a
    view stale is what stands in the record that the device neither
    saw nor caused."""
    return {e["hash"] for e in resident.chain.entries
            if e.get("kind") in KINDS
            and e.get("device_id") == device_id}


def reanchor(resident, device_id, presented_anchor=None):
    """The delta between where a device stands and the current head,
    by relative change. FRESH when nothing stands after the device's
    anchor except the device's own signal pairs and the watch's
    recognitions of them; STALE at a named anchor that stands in the
    chain, with the missed transitions listed; UNKNOWN_ANCHOR when
    the presented anchor stands nowhere in the record — the defect
    case, named rather than hidden."""
    anchor = presented_anchor or _last_known_anchor(resident, device_id)
    head = _head(resident)
    if anchor is None:
        return {"state": "UNSEEN", "device_id": device_id}
    if anchor == head:
        return {"state": "FRESH", "device_id": device_id, "anchor": anchor}
    own = _device_entry_hashes(resident, device_id)
    seqs, kinds = [], []
    seen = False
    for e in resident.chain.entries:
        if seen and e["hash"] not in own and e.get("kind") != "watch_event":
            seqs.append(e["seq"])
            kinds.append(e["kind"])
        if e["hash"] == anchor:
            seen = True
    if not seen:
        return {"state": "UNKNOWN_ANCHOR", "device_id": device_id,
                "from_anchor": anchor}
    if not seqs:
        return {"state": "FRESH", "device_id": device_id, "anchor": head}
    return {"state": "STALE", "device_id": device_id,
            "from_anchor": anchor, "to_anchor": head,
            "delta_seqs": seqs, "delta_kinds": kinds}


def device_view(resident, device_id):
    """One device's continuity standing, derived at query time."""
    installs = _entries(resident, "device_install", device_id)
    backups = _entries(resident, "device_backup", device_id)
    rollbacks = _entries(resident, "device_rollback", device_id)
    exp = _open_expectation(resident, device_id)
    last_install = installs[-1] if installs else None
    last_rollback = rollbacks[-1] if rollbacks else None
    return {
        "device_id": device_id,
        "installs": len(installs),
        "backups": len(backups),
        "rollbacks": len(rollbacks),
        "open_expectation": exp["act_id"] if exp else None,
        "last_install": ({"act_id": last_install["act_id"],
                          "matched": last_install.get("matched"),
                          "continuation": last_install.get("continuation"),
                          "ts": last_install.get("ts")}
                         if last_install else None),
        "last_rollback": ({"act_id": last_rollback["act_id"],
                           "backup_act_id":
                               last_rollback.get("backup_act_id"),
                           "matched": last_rollback.get("matched"),
                           "ts": last_rollback.get("ts")}
                          if last_rollback else None),
        "last_known_anchor": _last_known_anchor(resident, device_id),
        "freshness": reanchor(resident, device_id)["state"],
    }


def continuity_view(resident):
    """Every device's continuity standing over this KV, derived at
    query time. Backup counts are counts over the chain — they
    cannot drift from the evidence."""
    device_ids = []
    for e in _entries(resident):
        if e["device_id"] not in device_ids:
            device_ids.append(e["device_id"])
    return {"devices": {d: device_view(resident, d) for d in device_ids},
            "device_count": len(device_ids),
            "total_backups": len(_entries(resident, "device_backup")),
            "total_installs": len(_entries(resident, "device_install")),
            "total_rollbacks": len(_entries(resident, "device_rollback"))}
