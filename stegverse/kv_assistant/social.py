"""Social projections: publication, interaction, and use of a KV's
public posts, derived from the receipt record at query time.

The determinations this module carries (Rigel, 2026-12-01):

- Communications is where a KV's texts, phone, video, and projection
  notifications live. A KV Projection is a social page: other KV users
  interact on it — comments, photos, videos — and each contribution is
  an act in the contributor's own KV referencing the post. Likes,
  shares, DMs: the social feature set, as acts.
- Projection notifications are exactly the acts of other viewers on
  your projections. There is no notification store and nothing polls:
  the notification view is those acts read back from the chains.
- Complete control is the user owning their info. Making anything
  public is for viewing. Any downloading or copying of user content
  happens under an agreement that compensates the owner for that use.
- A projection interaction is the equivalent of a message to the
  owner's SELF from the KV Node Crossing where the projection
  lives, initiated by another healthy node (Rigel, 2026-12-18).
  The node's interaction receipts in the holder's own chain are
  that message, read in the messaging form by crossing_messages();
  notifications() folds both interaction forms through one door.
- All public posts are posted with an expiry. Anything copied or
  downloaded carries the same expiry with it. The receipt chain
  tracks usage and compensates the owner.
- Screenshots are recorded and named in the receipt chain; the owner
  of the screenshotted data may initiate a search for usage.
- Publication of an image goes through the pixel receipt frame (the
  PAT-003 shape): the image is divided into sections, each section
  carries a perceptual hash bound into a receipt chain of sections,
  and the frame manifest is receipted with the post. A converted
  copy — re-encoded, resized, screenshotted — still produces
  sections with the same shape, which a usage search can find.

Everything here is a pure function of the chains plus the caller's
clock reading. Expiry is a term on the post's record, evaluated at
query time; a post whose expiry has passed simply no longer stands,
the same way a projection at a stale anchor still stands but is
known stale. No background process watches anything.

A post is a public projection (GEN 17) over one file act, plus a
public_post act carrying the terms: expiry, copy price, and the
frame manifest when the file is an image.
"""

import hashlib
import io
import json
from datetime import datetime, timezone

try:
    from PIL import Image
except Exception:  # pragma: no cover - environment dependent
    Image = None

if __package__:
    from . import membership as _membership
else:  # legacy SDK flat entry
    import os
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))))
    from stegverse.kv_assistant import membership as _membership
from stegverse import projection as _projection  # SDK dependency, not carried here

INTERACTION_KINDS = ("view", "like", "comment", "share", "screenshot",
                     "copy")
PERSONAL_CLASS = "MyKV"
NON_INTERACTING_CLASSES = ("OrgKV", "CompanyKV")


def kv_class(kv_id):
    return str(kv_id or "").split("-", 1)[0]


def interaction_barred(actor_kv, owner_kv):
    """The class line: an Org or Company KV facing a personal KV.
    Class alone no longer decides (Rigel, 2026-12-01): the
    operative line is AFFILIATION. An org the person belongs to —
    member, administrator, owner, or co-owner, the family KV being
    the proof case — interacts within the relationship. An
    unaffiliated org knocks, and the owner's admission is the
    answer. Paying for data from a public projection stays open
    to every class, affiliated or not."""
    return (kv_class(actor_kv) in NON_INTERACTING_CLASSES
            and kv_class(owner_kv) == PERSONAL_CLASS)


# --------------------------------------------------------- admission --

def admit_org(owner_resident, act_id, org_kv_id):
    """The owner's answer to a knock: this organization is
    admitted to my page. Receipted on the owner's own chain;
    standing derives at query time."""
    owner_kv = _kv_id(owner_resident)
    return owner_resident.submit_act({
        "act_id": act_id, "kind": "projection_admission_grant",
        "summary": f"Admitted to my projections: {org_kv_id}",
        "parties": [owner_kv, org_kv_id], "amount": 0,
        "refs": {"admitted_kv": org_kv_id}})


def revoke_admission(owner_resident, act_id, org_kv_id):
    owner_kv = _kv_id(owner_resident)
    return owner_resident.submit_act({
        "act_id": act_id, "kind": "projection_admission_revoke",
        "summary": f"Admission revoked: {org_kv_id}",
        "parties": [owner_kv, org_kv_id], "amount": 0,
        "refs": {"admitted_kv": org_kv_id}})


def _admitted(owner_resident, actor_kv):
    state = False
    for e in _receipts(owner_resident):
        kind = e.get("act_kind") or ""
        refs = e.get("refs") or {}
        if refs.get("admitted_kv") != actor_kv:
            continue
        if kind == "projection_admission_grant":
            state = True
        elif kind == "projection_admission_revoke":
            state = False
    return state


def admitted_orgs(owner_resident):
    out = set()
    for e in _receipts(owner_resident):
        kind = e.get("act_kind") or ""
        refs = e.get("refs") or {}
        kv = refs.get("admitted_kv")
        if not kv:
            continue
        if kind == "projection_admission_grant":
            out.add(kv)
        elif kind == "projection_admission_revoke":
            out.discard(kv)
    return sorted(out)


def knocks(residents, owner_kv_id):
    """Knocks standing at this owner's door: org and company
    interaction attempts that arrived with no affiliation and no
    admission, and whose actor still stands unaffiliated and
    unadmitted. Newest first. Answering one is admit_org."""
    owner_resident = residents.get(owner_kv_id)
    admitted = set(admitted_orgs(owner_resident)) \
        if owner_resident is not None else set()
    out = []
    for actor_kv, resident in residents.items():
        if actor_kv == owner_kv_id:
            continue
        if actor_kv in admitted:
            continue
        if _membership.affiliation_role(residents, actor_kv,
                                        owner_kv_id):
            continue
        for e in _receipts(resident):
            if (e.get("act_kind") or "") != "projection_knock":
                continue
            refs = e.get("refs") or {}
            if refs.get("owner_kv") != owner_kv_id:
                continue
            out.append({
                "actor_kv": actor_kv, "act_id": e.get("act_id"),
                "attempted_kind": refs.get("attempted_kind"),
                "post_act_id": refs.get("post_act_id"),
                "projection_rule_hash":
                    refs.get("projection_rule_hash"),
                "note": refs.get("note"), "ts": e.get("ts")})
    out.sort(key=lambda n: n.get("ts") or "", reverse=True)
    return out


def verify_membership(residents, org_kv, member_kv_id):
    """The membership check, derived from the org's own chain at
    query time: is this KV a member of that org, and in what
    role. The verdict can carry the member chain's depth beside
    it — standing is the shape of a history, not a flag. Offered
    as a paid check; the priced act binds at the crossing, this
    derivation is the evidence it settles on."""
    role = _membership.affiliation_role(residents, org_kv,
                                        member_kv_id)
    depth = None
    member_resident = residents.get(member_kv_id)
    if member_resident is not None:
        depth = len(member_resident.chain.entries)
    return {"org_kv": org_kv, "member_kv": member_kv_id,
            "member": role is not None, "role": role,
            "role_label": _membership.ROLE_LABELS.get(role),
            "member_chain_depth": depth}
FRAME_VERSION = "pixel-receipt-frame/v1"
GRID = (4, 4)
DHASH_BITS = 64
MATCH_THRESHOLD = 6  # hamming distance per 64-bit section hash


def _now():
    return datetime.now(timezone.utc).isoformat()


def _parse(ts):
    return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))


def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _receipts(resident):
    for e in resident.chain.entries:
        if e.get("side") == "assistant" and e.get("kind") == "receipt":
            yield e


def _kv_id(resident):
    return getattr(resident, "kv_id", None)


# ------------------------------------------------------------- frame --

def _dhash(img):
    """64-bit difference hash of a PIL image."""
    g = img.convert("L").resize((9, 8), Image.LANCZOS)
    px = list(g.getdata())
    bits = 0
    for row in range(8):
        for col in range(8):
            left = px[row * 9 + col]
            right = px[row * 9 + col + 1]
            bits = (bits << 1) | (1 if left > right else 0)
    return bits


def _section_hashes(data):
    """Per-section difference hashes of an image, in grid order.
    Returns (cols, rows, [int hashes]) or None when the bytes are
    not a readable image."""
    if Image is None:
        return None
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception:
        return None
    cols, rows = GRID
    w, h = img.size
    hashes = []
    for r in range(rows):
        for c in range(cols):
            box = (int(c * w / cols), int(r * h / rows),
                   int((c + 1) * w / cols), int((r + 1) * h / rows))
            hashes.append(_dhash(img.crop(box)))
    return cols, rows, hashes


def frame_image(data, act_id):
    """Build the pixel receipt frame manifest for an image: each
    section's perceptual hash bound into a receipt chain of sections,
    seeded by the publication act and the image's own SHA-256.
    Returns None when the bytes are not a readable image."""
    got = _section_hashes(data)
    if got is None:
        return None
    cols, rows, hashes = got
    image_sha = hashlib.sha256(data).hexdigest()
    prev = _sha(f"{FRAME_VERSION}|{act_id}|{image_sha}")
    sections = []
    for i, dh in enumerate(hashes):
        prev = _sha(f"{prev}|{i}|{dh:016x}")
        sections.append({"i": i, "dhash": f"{dh:016x}",
                         "receipt": prev})
    return {"version": FRAME_VERSION, "grid": [cols, rows],
            "image_sha256": image_sha, "sections": sections,
            "frame_head": prev}


def _hamming(a, b):
    return bin(a ^ b).count("1")


def match_frame(data, manifest, threshold=MATCH_THRESHOLD):
    """Search a candidate image for a frame's sections. A converted
    copy keeps most sections within threshold; an unrelated image
    keeps almost none."""
    got = _section_hashes(data)
    if got is None:
        return {"readable": False, "matched_sections": [], "count": 0,
                "total": len(manifest.get("sections", [])),
                "verdict": "UNREADABLE"}
    cols, rows, hashes = got
    want = {(s["i"]): int(s["dhash"], 16)
            for s in manifest.get("sections", [])}
    matched = [i for i, dh in enumerate(hashes)
               if i in want and _hamming(dh, want[i]) <= threshold]
    total = len(want)
    count = len(matched)
    verdict = ("MATCH" if total and count >= (total + 1) // 2
               else "PARTIAL" if count >= 3 else "NO_MATCH")
    return {"readable": True, "matched_sections": matched,
            "count": count, "total": total, "verdict": verdict}


# ------------------------------------------------------------- posts --

def publish_post(resident, act_id, file_act_id, filename, data,
                 expires_at, copy_price_microusd=0, title=None):
    """Publish one of the KV's files as a public post: a public
    projection over the file act, plus a public_post act carrying
    the terms — the expiry every public post is posted with, the
    price a copy under agreement pays, and the pixel receipt frame
    when the file is an image."""
    frame = frame_image(data, act_id) if data else None
    rule = {"name": f"post:{title or filename}", "scope": "public",
            "select": {"act_ids": [file_act_id]},
            "post_act_id": act_id}
    proj = _projection.derive(resident, rule)
    refs = {"projection_rule_hash": proj["rule_hash"], "rule": rule,
            "content_hash": proj["content_hash"],
            "file_act_id": file_act_id, "filename": filename,
            "expires_at": expires_at,
            "copy_price_microusd": int(copy_price_microusd or 0),
            "frame": frame}
    resident.submit_act({
        "act_id": act_id, "kind": "public_post",
        "summary": f"Public post: {title or filename} "
                   f"(expires {expires_at})",
        "parties": [_kv_id(resident)], "amount": 0, "refs": refs})
    return {"post_act_id": act_id, "rule_hash": proj["rule_hash"],
            "content_hash": proj["content_hash"],
            "expires_at": expires_at,
            "copy_price_microusd": int(copy_price_microusd or 0),
            "frame_head": frame["frame_head"] if frame else None,
            "projection": proj}


def find_post(resident, rule_hash):
    for e in _receipts(resident):
        if e.get("act_kind") == "public_post" and \
                (e.get("refs") or {}).get("projection_rule_hash") \
                == rule_hash:
            return e
    return None


def _interaction_counts(residents, rule_hash):
    counts = {k: 0 for k in INTERACTION_KINDS}
    if not residents:
        return counts
    for resident in residents.values():
        for e in _receipts(resident):
            kind = e.get("act_kind") or ""
            if not kind.startswith("projection_"):
                continue
            short = kind[len("projection_"):]
            if short not in counts:
                continue
            if (e.get("refs") or {}).get("projection_rule_hash") \
                    == rule_hash:
                counts[short] += 1
    return counts


def post_view(owner_resident, rule_hash, residents=None, now=None):
    """One post's standing at query time: STANDING while its
    projection recomputes and its expiry has not passed, EXPIRED
    once it has, BROKEN when the record no longer recomputes."""
    post = find_post(owner_resident, rule_hash)
    if post is None:
        return None
    refs = post.get("refs") or {}
    proj = _projection.derive(owner_resident, refs["rule"],
                              issue=False)
    stands = proj["content_hash"] == refs.get("content_hash")
    now = now or _now()
    expired = _parse(now) >= _parse(refs["expires_at"])
    state = ("BROKEN" if not stands else
             "EXPIRED" if expired else "STANDING")
    return {"post_act_id": post.get("act_id"),
            "owner_kv": _kv_id(owner_resident),
            "filename": refs.get("filename"),
            "file_act_id": refs.get("file_act_id"),
            "rule_hash": rule_hash,
            "expires_at": refs.get("expires_at"),
            "copy_price_microusd": refs.get("copy_price_microusd", 0),
            "stands": stands, "expired": expired, "state": state,
            "frame_head": (refs.get("frame") or {}).get("frame_head"),
            "interactions": _interaction_counts(residents, rule_hash),
            "posted_ts": post.get("ts")}


def list_posts(owner_resident, residents=None, now=None):
    out = []
    for e in _receipts(owner_resident):
        if e.get("act_kind") == "public_post":
            rule_hash = (e.get("refs") or {}).get(
                "projection_rule_hash")
            view = post_view(owner_resident, rule_hash,
                             residents=residents, now=now)
            if view:
                out.append(view)
    return out


def feed_posts(residents, viewer_kv_id, include_org_company=False):
    """The posts a viewer may see, under the interaction boundary.
    An org or company viewer never sees personal posts on a feed —
    their route to personal data is paying for it through a public
    projection. A personal viewer sees personal posts, and org and
    company posts only when they opt in, from inside their own KV.
    Never intrusive: nothing enters a personal surface uninvited."""
    viewer_class = kv_class(viewer_kv_id)
    out = []
    for kv_id in sorted(residents):
        owner_class = kv_class(kv_id)
        if viewer_class in NON_INTERACTING_CLASSES \
                and owner_class == PERSONAL_CLASS:
            continue
        if viewer_class == PERSONAL_CLASS \
                and owner_class in NON_INTERACTING_CLASSES \
                and not include_org_company:
            continue
        out.extend(list_posts(residents[kv_id], residents=residents))
    return out


# ------------------------------------------------------- interactions --

_SUMMARIES = {
    "view": "Viewed a public post",
    "like": "Liked a public post",
    "comment": "Commented on a public post",
    "share": "Shared a public post",
    "screenshot": "Screenshot of a public post, recorded",
    "dm": "Direct message about a public post",
}


def interact(actor_resident, act_id, kind, owner_kv, rule_hash,
             post_act_id, note=None, file_act_id=None,
             extra_refs=None, residents=None):
    """Record one viewer's act on a post, in the viewer's own KV.
    A comment's photo or video is the viewer's own file act,
    referenced here — the contribution stands in their KV and
    appears on the post by this reference. A screenshot taken
    inside a KV surface is recorded and named the same way.

    An org or company actor at a personal page is read against
    the affiliation line: if the page's owner holds a role in
    that org, the act records inside the relationship and names
    the role it rode in on; if the owner has admitted the org,
    the act records under that admission; otherwise the attempt
    is receipted in the actor's KV as a knock and held off the
    page until the owner answers. Passing residents enables the
    affiliation reading; without them the class line stands
    alone and every such attempt knocks."""
    if kind not in _SUMMARIES:
        raise ValueError(f"unknown interaction kind: {kind}")
    actor_kv = _kv_id(actor_resident)
    admitted_by = None
    if interaction_barred(actor_kv, owner_kv):
        role = None
        owner_resident = None
        if residents:
            role = _membership.affiliation_role(residents,
                                                actor_kv, owner_kv)
            owner_resident = residents.get(owner_kv)
        if role:
            admitted_by = ("affiliation", role)
        elif owner_resident is not None \
                and _admitted(owner_resident, actor_kv):
            admitted_by = ("owner_admission", None)
        else:
            actor_resident.submit_act({
                "act_id": act_id,
                "kind": "projection_knock",
                "summary": "Knocked on a personal projection: "
                           "no affiliation, awaiting the owner's "
                           "admission",
                "parties": [actor_kv, owner_kv], "amount": 0,
                "refs": {"projection_rule_hash": rule_hash,
                         "post_act_id": post_act_id,
                         "owner_kv": owner_kv,
                         "attempted_kind": kind,
                         "note": note}})
            return {"act_id": act_id, "refused": True,
                    "knocked": True,
                    "reason": "org_company_knock_awaiting_admission"}
    refs = {"projection_rule_hash": rule_hash,
            "post_act_id": post_act_id, "owner_kv": owner_kv,
            "file_act_id": file_act_id, "note": note}
    if admitted_by:
        refs["admitted_by"] = admitted_by[0]
        if admitted_by[1]:
            refs["affiliation_role"] = admitted_by[1]
    if extra_refs:
        refs.update(extra_refs)
    summary = _SUMMARIES[kind]
    if kind == "comment" and note:
        summary = f"Comment on a public post: {note}"
    return actor_resident.submit_act({
        "act_id": act_id, "kind": f"projection_{kind}",
        "summary": summary,
        "parties": [_kv_id(actor_resident), owner_kv], "amount": 0,
        "refs": refs})


def notifications(residents, owner_kv_id):
    """The owner's projection notifications: exactly the acts of
    other viewers on the owner's posts, read from every chain at
    query time, newest first."""
    out = []
    for actor_kv, resident in residents.items():
        if actor_kv == owner_kv_id:
            continue
        for e in _receipts(resident):
            kind = e.get("act_kind") or ""
            if not kind.startswith("projection_"):
                continue
            short = kind[len("projection_"):]
            if short not in INTERACTION_KINDS:
                continue
            refs = e.get("refs") or {}
            if refs.get("owner_kv") != owner_kv_id:
                continue
            out.append({
                "actor_kv": actor_kv, "kind": short,
                "act_id": e.get("act_id"),
                "post_act_id": refs.get("post_act_id"),
                "projection_rule_hash":
                    refs.get("projection_rule_hash"),
                "note": refs.get("note"),
                "file_act_id": refs.get("file_act_id"),
                "summary": e.get("summary"), "ts": e.get("ts")})
    owner_resident = residents.get(owner_kv_id)
    if owner_resident is not None:
        for cm in crossing_messages(owner_resident, owner_kv_id):
            if cm.get("act_form") != "projection_interaction":
                continue
            out.append({
                "actor_kv": cm.get("initiated_by"),
                "kind": cm.get("kind"),
                "act_id": cm.get("act_id"),
                "post_act_id": cm.get("target_act_id"),
                "projection_rule_hash": None,
                "note": cm.get("text"),
                "file_act_id": None,
                "summary": cm.get("summary"),
                "via": "kv_node_crossing",
                "to": "SELF", "from": "KV Node Crossing",
                "crossing": cm.get("crossing"),
                "entry_hash": cm.get("entry_hash"),
                "ts": cm.get("ts")})
    out.sort(key=lambda n: n.get("ts") or "", reverse=True)
    return out


def crossing_messages(resident, owner_kv_id, crossing=None):
    """The owner's messages from the KV Node Crossing, derived at
    query time from the owner's own chain. A projection interaction
    is the equivalent of a message to the owner's SELF from the KV
    Node Crossing where the projection lives, initiated by another
    healthy node (Rigel, 2026-12-18): the interaction receipted in
    the holder's chain by the node IS that message, read in the
    messaging form. The holder's projection answers ride the same
    crossing back and read as SELF's replies in the same thread.
    There is no message store and nothing polls: this view is those
    receipts read back, in chain order."""
    if crossing is None:
        crossing = ("https://8374.stegverse.org/node/kv/%s"
                    % str(owner_kv_id).lower())
    entries = list(_receipts(resident))
    answered = {}
    for e in entries:
        if e.get("act_kind") == "projection_answer":
            refs = e.get("refs") or {}
            if refs.get("question_act_id"):
                answered[refs["question_act_id"]] = e.get("act_id")
    out = []
    for e in entries:
        kind = e.get("act_kind") or ""
        refs = e.get("refs") or {}
        if kind == "projection_interaction":
            out.append({
                "act_form": "projection_interaction",
                "to": "SELF", "from": "KV Node Crossing",
                "crossing": crossing,
                "initiated_by": refs.get("actor"),
                "kind": refs.get("interaction_kind"),
                "act_id": e.get("act_id"),
                "target_act_id": refs.get("target_act_id"),
                "text": refs.get("text") or "",
                "summary": e.get("summary"),
                "entry_hash": e.get("hash"), "ts": e.get("ts"),
                "followup_ids": [f.get("fid")
                                 for f in e.get("followups") or []],
                "answered_by": answered.get(e.get("act_id"))})
        elif kind == "projection_answer":
            out.append({
                "act_form": "projection_answer",
                "from": "SELF", "to": "KV Node Crossing",
                "crossing": crossing,
                "initiated_by": refs.get("answerer"),
                "kind": "answer",
                "act_id": e.get("act_id"),
                "question_act_id": refs.get("question_act_id"),
                "target_act_id": refs.get("target_act_id"),
                "text": refs.get("text") or "",
                "summary": e.get("summary"),
                "entry_hash": e.get("hash"), "ts": e.get("ts")})
    return out


# -------------------------------------------------------------- copy --

def copy_under_agreement(copier_resident, owner_resident, act_id,
                         rule_hash, now=None):
    """Copy a post's file under agreement. The agreement and the
    copy are receipted in the copier's KV; the payment, when the
    post names a copy price, is receipted in the owner's KV under
    the projection_payment convention. The copy carries the post's
    own expiry — it does not outlive the post. An expired or
    non-standing post refuses, and the refusal is receipted too."""
    owner_kv = _kv_id(owner_resident)
    copier_kv = _kv_id(copier_resident)
    post = find_post(owner_resident, rule_hash)

    def refuse(reason):
        copier_resident.submit_act({
            "act_id": act_id, "kind": "projection_copy_refused",
            "summary": f"Copy refused ({reason})",
            "parties": [copier_kv, owner_kv], "amount": 0,
            "refs": {"projection_rule_hash": rule_hash,
                     "owner_kv": owner_kv, "reason": reason}})
        return {"copied": False, "reason": reason}

    if post is None:
        return refuse("unknown_post")
    view = post_view(owner_resident, rule_hash, now=now)
    if not view["stands"]:
        return refuse("post_not_standing")
    if view["expired"]:
        return refuse("post_expired")
    refs = post.get("refs") or {}
    price = int(refs.get("copy_price_microusd") or 0)
    expires_at = refs.get("expires_at")
    agreement_id = f"{act_id}-AGR"
    copier_resident.submit_act({
        "act_id": agreement_id, "kind": "copy_agreement",
        "summary": "Agreement to copy a public post; the post's "
                   "expiry carries with the copy, and the owner is "
                   "compensated for the use",
        "parties": [copier_kv, owner_kv], "amount": 0,
        "refs": {"projection_rule_hash": rule_hash,
                 "owner_kv": owner_kv, "expires_at": expires_at,
                 "price_microusd": price}})
    payment_id = None
    if price > 0:
        payment_id = f"{act_id}-PAY"
        owner_resident.submit_act({
            "act_id": payment_id, "kind": "projection_payment",
            "summary": "Payment for a copy of a public post under "
                       "agreement",
            "parties": [copier_kv], "amount": price,
            "refs": {"rule_hash": rule_hash, "purpose": "copy",
                     "agreement_act_id": agreement_id,
                     "post_act_id": post.get("act_id")}})
    copier_resident.submit_act({
        "act_id": act_id, "kind": "projection_copy",
        "summary": "Copy of a public post under agreement; "
                   "expires with the post",
        "parties": [copier_kv, owner_kv], "amount": 0,
        "refs": {"projection_rule_hash": rule_hash,
                 "post_act_id": post.get("act_id"),
                 "owner_kv": owner_kv,
                 "file_act_id": refs.get("file_act_id"),
                 "filename": refs.get("filename"),
                 "expires_at": expires_at,
                 "agreement_act_id": agreement_id,
                 "payment_act_id": payment_id,
                 "price_microusd": price}})
    return {"copied": True, "expires_at": expires_at,
            "price_microusd": price, "agreement_act_id": agreement_id,
            "payment_act_id": payment_id}


# ------------------------------------------------------------- usage --

def usage_search(residents, owner_kv_id, image_data=None):
    """The owner's search for usage of their content: every
    receipted use of their posts across the chains — views, likes,
    comments, shares, screenshots, copies — plus, when an image is
    supplied, the framed posts whose pixel receipt shape the image
    still carries, section by section."""
    usages = []
    for actor_kv, resident in residents.items():
        for e in _receipts(resident):
            kind = e.get("act_kind") or ""
            if not kind.startswith("projection_"):
                continue
            short = kind[len("projection_"):]
            if short not in INTERACTION_KINDS:
                continue
            refs = e.get("refs") or {}
            if refs.get("owner_kv") != owner_kv_id:
                continue
            usages.append({
                "actor_kv": actor_kv, "kind": short,
                "act_id": e.get("act_id"),
                "post_act_id": refs.get("post_act_id"),
                "projection_rule_hash":
                    refs.get("projection_rule_hash"),
                "expires_at": refs.get("expires_at"),
                "ts": e.get("ts")})
    usages.sort(key=lambda u: u.get("ts") or "")
    frame_matches = []
    owner = residents.get(owner_kv_id)
    if image_data is not None and owner is not None:
        for e in _receipts(owner):
            if e.get("act_kind") != "public_post":
                continue
            refs = e.get("refs") or {}
            frame = refs.get("frame")
            if not frame:
                continue
            m = match_frame(image_data, frame)
            if m["count"] >= 3:
                frame_matches.append({
                    "post_act_id": e.get("act_id"),
                    "filename": refs.get("filename"),
                    "matched_sections": m["matched_sections"],
                    "count": m["count"], "total": m["total"],
                    "verdict": m["verdict"]})
    return {"usages": usages, "frame_matches": frame_matches}
