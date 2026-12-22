"""artkv.py — the ArtKV: where all art lives, and the destination
for all art-related gig work.

Rigel's landings, 2026-12-02: all art lives in an ArtKV, which
exists in the ecosystem drive. Nobody sees the ArtKV itself; what
anyone sees is its PROJECTION, filtered by the link used to reach
it — the link is the whole projection filtered to that artist, or
to a set, or to a library, or to one piece. And the ArtKV is now
the destination for all ART-RELATED gig work: discharged art gigs
deposit here, pass curation, and take library standing.

Grammar (receipt pairs on the ArtKV's own chain):
  piece_deposited   a work arrives, carrying its creator
                    attribution and, when it comes from the Gig
                    Board, its gig and discharge refs — the
                    pipeline joint: gig completion -> deposit ->
                    CURATION -> library standing
  piece_curated     the curation act; only a curated piece has
                    library standing and appears in projections
  piece_adopted     an adoption by a KV; adoption counts are the
                    royalty's measure, derived at query time
  art_refused       a refused act, receipted: piece_exists /
                    unknown_piece / already_curated / not_standing

M-12 grammar (Packet D-8, photo artwork — added 2026-12-12 as the
demonstration chassis extension):
  library_type_designated  a library's designated artwork type,
                    named on the chain; recreations are made in
                    exactly this type
  library_milestones_set   the library's milestone ladder, set on
                    the chain as a design act (the record supplies
                    no ladder values — claim 4 requires the ladder,
                    the library sets it)
  piece_deposited   a photograph deposit additionally carries its
                    source hash and the contributor's attestation
                    of the taking {attestor, vantage,
                    permission_basis}; a photograph deposit with
                    no attestation does not stand
                    (attestation_missing)
  piece_recreated   the deposited photograph recreated in the
                    library's designated type by an image lane,
                    receipted with the source and recreation
                    content hashes
  piece_curated     curation additionally records the gate's
                    three screen outcomes (rights / obscenity /
                    likeness), each with its basis; a failed
                    screen refuses the curation, naming the screen
                    (screen_rights / screen_obscenity /
                    screen_likeness)
  piece_compensated the compensation crossing bound to an
                    adoption: paid by attribution — creator share
                    divided across the work's several attributions,
                    host share, rails share (the destination-act
                    rule: payment binds to the adoption, never to
                    the sharing)
  library_milestone the receipt of a growth crossing: the
                    library's growth measure and the stage it
                    unlocks; the stage in force for any work is
                    DERIVED from the chain at query time (claim
                    12), never stored as a counter
  piece_stitched    at stage >= 2, a standing piece stitched into
                    a standing work; the work's record then carries
                    both attributions, and its adoptions compensate
                    by the several attributions it carries

The libraries ship with their sets named but empty, and every
library view carries the permanent note in the library's own
words: the artwork is community driven, gig work is on the Gig
Board, and an empty set is a standing invitation.
"""
import os

if __package__:
    from .resident import KVAssistantResident
else:  # legacy flat bundle
    from resident import KVAssistantResident

LIBRARIES = ("avatar", "background")
AVATAR_SETS = ("Base Figures", "Starter Wardrobe", "First Activities")
LIBRARY_NOTE = (
    "Artwork here is community driven. Every piece was made by a "
    "member of the community and stands under its creator's name. "
    "Gig work is posted on the Gig Board "
    "(gig-board.stegverse.com). An empty set is a standing "
    "invitation.")
REFUSALS = ("piece_exists", "unknown_piece", "already_curated",
            "not_standing",
            # M-12 refusal classes (Packet D-8 gate and grammar)
            "attestation_missing", "already_recreated",
            "screen_rights", "screen_obscenity", "screen_likeness",
            "stage_insufficient", "library_mismatch")
SCREENS = ("rights", "obscenity", "likeness")


class ArtKV:
    """The ArtKV's session face. The KV is the standing part; a
    session is born by the act that needs it, like everything else
    in this package."""

    def __init__(self, root, kv_id="ArtKV"):
        if os.path.exists(os.path.join(root, "resident.json")):
            self.resident = KVAssistantResident(root)
        else:
            self.resident = KVAssistantResident.install(
                root, kv_id=kv_id)
        self.kv_id = self.resident.kv_id

    # ------------------------------------------------------- folding --
    def _pieces(self):
        pieces = {}
        for e in self.resident.chain.entries:
            if e.get("side") != "assistant":
                continue
            kind = e.get("kind")
            pid = e.get("piece_id")
            if kind == "piece_deposited":
                pieces[pid] = {
                    "piece_id": pid, "artist": e.get("artist"),
                    "attributions": [e.get("artist")],
                    "title": e.get("title"),
                    "library": e.get("library"),
                    "set": e.get("set"),
                    "content_sha256": e.get("content_sha256"),
                    "media_kind": e.get("media_kind"),
                    "source_photo_sha256": e.get(
                        "source_photo_sha256"),
                    "attestation": e.get("attestation"),
                    "declared_provenance": e.get(
                        "declared_provenance"),
                    "recreation": None,
                    "screens": None,
                    "compensation": [],
                    "compensation_total_microusd": 0,
                    "stitched_into": None,
                    "stitched_pieces": [],
                    "gig_ref": e.get("gig_ref"),
                    "state": "DEPOSITED", "adoptions": 0,
                    "adopters": []}
            elif kind == "piece_recreated" and pid in pieces:
                pieces[pid]["recreation"] = {
                    "recreation_sha256": e.get("recreation_sha256"),
                    "designated_type": e.get("designated_type"),
                    "recreated_by": e.get("recreated_by"),
                    "engine": e.get("engine"),
                    "model_hash": e.get("model_hash"),
                    "form": e.get("form")}
            elif kind == "piece_curated" and pid in pieces:
                pieces[pid]["state"] = "STANDING"
                pieces[pid]["curator"] = e.get("curator")
                pieces[pid]["screens"] = e.get("screens")
            elif kind == "piece_adopted" and pid in pieces:
                pieces[pid]["adoptions"] += 1
                pieces[pid]["adopters"].append(e.get("adopter_kv"))
            elif kind == "piece_compensated" and pid in pieces:
                pieces[pid]["compensation"].append({
                    "act_id": e.get("act_id"),
                    "adopter_kv": e.get("adopter_kv"),
                    "amount_microusd": e.get("amount_microusd"),
                    "split": e.get("split")})
                pieces[pid][
                    "compensation_total_microusd"] += e.get(
                        "amount_microusd", 0)
            elif kind == "piece_stitched":
                work = pieces.get(e.get("work_piece_id"))
                new = pieces.get(e.get("new_piece_id"))
                if work is not None and new is not None:
                    for a in new["attributions"]:
                        if a not in work["attributions"]:
                            work["attributions"].append(a)
                    work["stitched_pieces"].append(
                        e.get("new_piece_id"))
                    new["state"] = "STITCHED_INTO"
                    new["stitched_into"] = e.get("work_piece_id")
        return pieces

    def _library_state(self):
        """Designated types, milestone ladders and recorded
        milestone crossings per library, folded from the chain."""
        libs = {}
        for e in self.resident.chain.entries:
            if e.get("side") != "assistant":
                continue
            lib = e.get("library")
            if lib is None:
                continue
            st = libs.setdefault(lib, {
                "designated_type": None, "ladder": [],
                "milestones": []})
            if e.get("kind") == "library_type_designated":
                st["designated_type"] = e.get("designated_type")
            elif e.get("kind") == "library_milestones_set":
                st["ladder"] = e.get("ladder") or []
            elif e.get("kind") == "library_milestone":
                st["milestones"].append({
                    "growth_measure": e.get("growth_measure"),
                    "stage_unlocked": e.get("stage_unlocked")})
        return libs

    def stage(self, library):
        """The stage in force for a library, DERIVED from the chain
        at query time (claim 12): the ladder standing on the chain
        read against the library's growth measure: the count of
        works that have taken standing, a piece stitched into a
        work included — stitching is growth, not withdrawal, so
        the measure never falls when a piece joins a work.
        No stage counter is stored anywhere."""
        ladder = self._library_state().get(library, {}).get(
            "ladder", [])
        standing = sum(1 for p in self._pieces().values()
                       if p["library"] == library
                       and p["state"] in ("STANDING", "STITCHED_INTO"))
        stage = 1
        for rung in ladder:
            if standing >= rung["standing_pieces"]:
                stage = max(stage, rung["stage"])
        return stage

    def stage_view(self):
        """Per-library derived state: designated type, ladder,
        growth measure, recorded crossings, stage in force."""
        libs = self._library_state()
        pieces = self._pieces()
        out = {}
        for lib in LIBRARIES:
            st = libs.get(lib, {"designated_type": None,
                                "ladder": [], "milestones": []})
            out[lib] = {
                "designated_type": st["designated_type"],
                "ladder": st["ladder"],
                "growth_measure": sum(
                    1 for p in pieces.values()
                    if p["library"] == lib
                    and p["state"] in ("STANDING", "STITCHED_INTO")),
                "milestones_recorded": st["milestones"],
                "stage_in_force": self.stage(lib)}
        return out

    def docket(self):
        """The ArtKV's full record, deposited and standing alike,
        derived at query time — including each library's derived
        stage state (claim 12)."""
        return {"kv": self.kv_id,
                "pieces": list(self._pieces().values()),
                "libraries": self.stage_view()}

    # ---------------------------------------------------------- acts --
    def _refuse(self, act_id, piece_id, reason, by, extra=None):
        assert reason in REFUSALS
        payload = {"act_id": act_id, "piece_id": piece_id,
                   "reason": reason, "party": by}
        if extra:
            payload.update(extra)
        self.resident._append_pair("art_refused", payload)
        return {"verdict": "REFUSED", "reason": reason,
                "piece_id": piece_id}

    def designate_type(self, act_id, library, designated_type, by):
        """A library's designated artwork type, named on the chain:
        the type recreations for this library are made in."""
        assert library in LIBRARIES, library
        self.resident._append_pair("library_type_designated", {
            "act_id": act_id, "library": library,
            "designated_type": designated_type, "party": by})
        return {"verdict": "DESIGNATED", "library": library,
                "designated_type": designated_type}

    def set_milestone_ladder(self, act_id, library, ladder, by):
        """The library's milestone ladder, set on the chain as a
        design act: [{stage, standing_pieces}, ...] — the growth
        measure at which each stage unlocks. The record supplies
        no ladder values (ambiguity A-6); the library sets its
        own, here, where any reader can replay it."""
        assert library in LIBRARIES, library
        for rung in ladder:
            assert isinstance(rung["stage"], int) \
                and isinstance(rung["standing_pieces"], int)
        self.resident._append_pair("library_milestones_set", {
            "act_id": act_id, "library": library,
            "ladder": ladder, "party": by})
        return {"verdict": "LADDER_SET", "library": library,
                "ladder": ladder}

    def deposit(self, act_id, piece_id, artist, title, library,
                set_name, content_sha256, gig_ref=None,
                media_kind=None, source_photo_sha256=None,
                attestation=None, declared_provenance=None):
        """A completed work arrives. From the Gig Board, gig_ref
        names the gig and its discharge: the deposit is the
        destination act of the gig pipeline. A photograph deposit
        (media_kind == "photograph") additionally carries the
        source photograph's hash and the contributor's attestation
        of the taking; without the attestation it does not stand
        (Packet D-8, V4)."""
        assert library in LIBRARIES, library
        if piece_id in self._pieces():
            return self._refuse(act_id, piece_id, "piece_exists",
                                artist)
        if media_kind == "photograph" and not attestation:
            return self._refuse(act_id, piece_id,
                                "attestation_missing", artist)
        self.resident._append_pair("piece_deposited", {
            "act_id": act_id, "piece_id": piece_id, "artist": artist,
            "title": title, "library": library, "set": set_name,
            "content_sha256": content_sha256, "gig_ref": gig_ref,
            "media_kind": media_kind,
            "source_photo_sha256": source_photo_sha256,
            "attestation": attestation,
            "declared_provenance": declared_provenance})
        return {"verdict": "DEPOSITED", "piece_id": piece_id}

    def recreate(self, act_id, piece_id, recreated_by,
                 recreation_sha256, designated_type, engine=None,
                 model_hash=None, form=None):
        """The deposited photograph recreated in the library's
        designated type by an image lane, receipted with the
        source and recreation content hashes."""
        p = self._pieces().get(piece_id)
        if p is None:
            return self._refuse(act_id, piece_id, "unknown_piece",
                                recreated_by)
        if p["recreation"] is not None:
            return self._refuse(act_id, piece_id,
                                "already_recreated", recreated_by)
        self.resident._append_pair("piece_recreated", {
            "act_id": act_id, "piece_id": piece_id,
            "recreated_by": recreated_by,
            "source_photo_sha256": p["source_photo_sha256"]
            or p["content_sha256"],
            "recreation_sha256": recreation_sha256,
            "designated_type": designated_type,
            "engine": engine, "model_hash": model_hash,
            "form": form})
        return {"verdict": "RECREATED", "piece_id": piece_id,
                "recreation_sha256": recreation_sha256}

    def curate(self, act_id, piece_id, curator, screens=None):
        """The curation act. When screens are given, each of the
        gate's three screens (rights / obscenity / likeness)
        stands recorded with its outcome and basis; a screen whose
        outcome is "refuse" refuses the curation with the refusal
        naming that screen."""
        p = self._pieces().get(piece_id)
        if p is None:
            return self._refuse(act_id, piece_id, "unknown_piece",
                                curator)
        if p["state"] == "STANDING":
            return self._refuse(act_id, piece_id, "already_curated",
                                curator)
        if screens:
            for name in SCREENS:
                s = screens.get(name)
                if s and s.get("outcome") == "refuse":
                    return self._refuse(
                        act_id, piece_id, "screen_" + name, curator,
                        extra={"screens": screens})
        self.resident._append_pair("piece_curated", {
            "act_id": act_id, "piece_id": piece_id,
            "curator": curator, "screens": screens})
        return {"verdict": "STANDING", "piece_id": piece_id}

    @staticmethod
    def _split(amount_microusd, attributions, host_kv):
        """The compensation split, deterministic: rails 10%, host
        20%, creators 70% divided equally across the work's
        several attributions; the division remainder goes to
        rails. Amounts are integer microUSD."""
        rails = amount_microusd * 10 // 100
        host = amount_microusd * 20 // 100
        creators_total = amount_microusd - rails - host
        n = max(1, len(attributions))
        each = creators_total // n
        rails += creators_total - each * n
        split = [{"party": a, "role": "creator",
                  "amount_microusd": each} for a in attributions]
        split.append({"party": host_kv, "role": "host",
                      "amount_microusd": host})
        split.append({"party": "stegverse-rails", "role": "rails",
                      "amount_microusd": rails})
        return split

    def adopt(self, act_id, piece_id, adopter_kv, compensation=None):
        """An adoption by a KV. With compensation given
        ({amount_microusd, host_kv}), the adoption additionally
        receipts the compensation crossing: payment by the
        work's attribution set, bound to this adoption — the
        destination act — never to any act of sharing."""
        p = self._pieces().get(piece_id)
        if p is None:
            return self._refuse(act_id, piece_id, "unknown_piece",
                                adopter_kv)
        if p["state"] != "STANDING":
            return self._refuse(act_id, piece_id, "not_standing",
                                adopter_kv)
        self.resident._append_pair("piece_adopted", {
            "act_id": act_id, "piece_id": piece_id,
            "adopter_kv": adopter_kv})
        result = {"verdict": "ADOPTED", "piece_id": piece_id,
                  "adoptions": p["adoptions"] + 1}
        if compensation:
            amount = compensation["amount_microusd"]
            split = self._split(amount, p["attributions"],
                                compensation["host_kv"])
            self.resident._append_pair("piece_compensated", {
                "act_id": act_id + ":compensation",
                "piece_id": piece_id, "adopter_kv": adopter_kv,
                "amount_microusd": amount,
                "attributions": list(p["attributions"]),
                "split": split})
            result["compensation"] = {
                "amount_microusd": amount, "split": split}
        return result

    def record_milestone(self, act_id, library, by):
        """Receipt a growth crossing when one has occurred: the
        stage derived from the chain now exceeds the last stage
        recorded for the library. When no crossing has occurred
        nothing is appended — the derivation alone is returned,
        so a milestone act on the chain always marks a real
        crossing."""
        libs = self._library_state()
        recorded = libs.get(library, {}).get("milestones", [])
        last = max([m["stage_unlocked"] for m in recorded],
                   default=1)
        current = self.stage(library)
        if current <= last:
            return {"verdict": "NO_CROSSING", "library": library,
                    "stage_in_force": current}
        growth = sum(1 for p in self._pieces().values()
                     if p["library"] == library
                     and p["state"] in ("STANDING", "STITCHED_INTO"))
        self.resident._append_pair("library_milestone", {
            "act_id": act_id, "library": library,
            "growth_measure": growth, "stage_unlocked": current,
            "party": by})
        return {"verdict": "MILESTONE", "library": library,
                "growth_measure": growth,
                "stage_unlocked": current}

    def stitch(self, act_id, work_piece_id, new_piece_id, by):
        """At stage >= 2, stitch a standing piece into a standing
        work of the same library: the work's record then carries
        both attributions, and the stitched piece stands as part
        of the work it joined."""
        pieces = self._pieces()
        work = pieces.get(work_piece_id)
        new = pieces.get(new_piece_id)
        if work is None:
            return self._refuse(act_id, work_piece_id,
                                "unknown_piece", by)
        if new is None:
            return self._refuse(act_id, new_piece_id,
                                "unknown_piece", by)
        if work["library"] != new["library"]:
            return self._refuse(act_id, new_piece_id,
                                "library_mismatch", by)
        if work["state"] != "STANDING" or new["state"] != "STANDING":
            return self._refuse(act_id, new_piece_id,
                                "not_standing", by)
        if self.stage(work["library"]) < 2:
            return self._refuse(act_id, new_piece_id,
                                "stage_insufficient", by)
        self.resident._append_pair("piece_stitched", {
            "act_id": act_id, "work_piece_id": work_piece_id,
            "new_piece_id": new_piece_id,
            "work_attributions": list(work["attributions"]),
            "new_attributions": list(new["attributions"]),
            "party": by})
        return {"verdict": "STITCHED",
                "work_piece_id": work_piece_id,
                "new_piece_id": new_piece_id,
                "attributions": work["attributions"]
                + [a for a in new["attributions"]
                   if a not in work["attributions"]]}

    # ---------------------------------------------------- projections --
    def view(self, filter_kind=None, filter_value=None):
        """The projection anyone sees: standing pieces only,
        filtered by the link's rule — artist, set, library, or
        piece; no filter is the whole projection. The avatar
        library's named sets appear even while empty, each view
        carrying the library's permanent note."""
        pieces = [p for p in self._pieces().values()
                  if p["state"] == "STANDING"]
        if filter_kind == "artist":
            pieces = [p for p in pieces
                      if p["artist"] == filter_value]
        elif filter_kind == "set":
            pieces = [p for p in pieces
                      if p["set"] == filter_value]
        elif filter_kind == "library":
            pieces = [p for p in pieces
                      if p["library"] == filter_value]
        elif filter_kind == "piece":
            pieces = [p for p in pieces
                      if p["piece_id"] == filter_value]
        elif filter_kind is not None:
            raise ValueError(filter_kind)
        sets = []
        if filter_kind in (None, "library") and (
                filter_value in (None, "avatar")):
            standing_sets = {p["set"] for p in pieces
                             if p["library"] == "avatar"}
            sets = [{"name": s, "empty": s not in standing_sets}
                    for s in AVATAR_SETS]
        return {"kv": self.kv_id,
                "filter": {"kind": filter_kind,
                           "value": filter_value},
                "pieces": pieces, "sets": sets,
                "note": LIBRARY_NOTE}

    def replay(self):
        return self.resident.replay()
