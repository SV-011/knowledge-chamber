"""Membership: who holds what role in a KV, derived from the record.

A membership is a pair of receipted acts on the KV's own chain: a
grant names a member KV and a role; a revoke ends it. Standing is
derived at query time — the latest grant or revoke for a member is
the state, recognized by relative change. Nothing here keeps a
registry; every answer is a reading of the chains as they stand.

The role belongs to the relationship, not to the person (Rigel,
2026-10-29): owner or member of an OrgKV, owner, administrator, or
employee of a CompanyKV. Co-Owner (2026-12-01) stands beside Owner
with symmetric standing — the family KV, where each parent is a
co-owner, is its canonical case. What each role admits is decided
by the KV's own governance; this module records and derives, it
does not admit or refuse.

A holder's role in their own KV is owner by nature and needs no
act; viewer_role states it so a surface can present one rule for
every KV in a switcher: the role in force, in plain words.
"""

ROLES = ("owner", "co_owner", "admin", "member", "employee")
ROLE_LABELS = {"owner": "Owner", "co_owner": "Co-Owner",
               "admin": "Administrator", "member": "Member",
               "employee": "Employee"}


def _receipts(resident):
    for e in resident.chain.entries:
        if e.get("side") == "assistant" and e.get("kind") == "receipt":
            yield e


def _kv_id(resident):
    return getattr(resident, "kv_id", None)


def grant_membership(org_resident, act_id, member_kv_id, role):
    """Receipt a membership grant on the KV's own chain."""
    if role not in ROLES:
        raise ValueError(f"unknown role: {role}")
    org_kv = _kv_id(org_resident)
    return org_resident.submit_act({
        "act_id": act_id, "kind": "membership_grant",
        "summary": f"Membership granted: {member_kv_id} as "
                   f"{ROLE_LABELS[role]}",
        "parties": [org_kv, member_kv_id], "amount": 0,
        "refs": {"member_kv": member_kv_id, "role": role}})


def revoke_membership(org_resident, act_id, member_kv_id):
    """Receipt a membership revocation on the KV's own chain."""
    org_kv = _kv_id(org_resident)
    return org_resident.submit_act({
        "act_id": act_id, "kind": "membership_revoke",
        "summary": f"Membership revoked: {member_kv_id}",
        "parties": [org_kv, member_kv_id], "amount": 0,
        "refs": {"member_kv": member_kv_id}})


def members_of(org_resident):
    """Every current member of this KV and their role, derived
    from its chain at query time: the latest grant or revoke for
    each member is the state."""
    state = {}
    for e in _receipts(org_resident):
        kind = e.get("act_kind") or ""
        refs = e.get("refs") or {}
        member = refs.get("member_kv")
        if not member:
            continue
        if kind == "membership_grant":
            state[member] = refs.get("role")
        elif kind == "membership_revoke":
            state.pop(member, None)
    return state


def role_in(org_resident, member_kv_id):
    """The role member_kv_id currently holds in this KV, or None."""
    return members_of(org_resident).get(member_kv_id)


def affiliations(residents, kv_id):
    """Every KV this KV is affiliated with, and its role there —
    derived across all chains at query time."""
    out = []
    for other_kv, resident in residents.items():
        if other_kv == kv_id:
            continue
        role = role_in(resident, kv_id)
        if role:
            out.append({"kv_id": other_kv, "role": role,
                        "role_label": ROLE_LABELS[role]})
    out.sort(key=lambda a: a["kv_id"])
    return out


def affiliation_role(residents, org_kv, member_kv_id):
    """The role member_kv_id holds in org_kv, or None — the
    affiliation reading other modules build on."""
    resident = residents.get(org_kv)
    if resident is None:
        return None
    return role_in(resident, member_kv_id)


def viewer_role(residents, viewer_kv, target_kv):
    """The role in force for a viewer looking at a KV: owner by
    nature in their own, their membership role in another's, or
    None when they hold no affiliation there."""
    if viewer_kv == target_kv:
        return "owner"
    return affiliation_role(residents, target_kv, viewer_kv)
