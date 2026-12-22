"""eos_app.py — the EOS app: the inversion of StegWS (Rigel,
2026-12-02, landed with "Let's build this").

StegWS is the human's house: the member holds the vaults and the
Assistant is a feature inside the human's app. This app inverts
the tenancy. EOS is the principal tenant; the Knowledge Chamber's
determinations are the ground floor; matters still open stand as
a visible docket; the home is a rundown derived at query time
from the entity's own receipted acts; and the member's own
vaults appear as cards in EOS's deck.

The receipting boundary (Rigel's question, 2026-12-02, answered
in the build's form): the device scope receipts on each vault's
own chain, exactly as in StegWS — this app READS vault standing
at query time and never writes into a vault. The knowledge scope
receipts on the chamber chain. This app's own chain receipts the
crossings: the asks, and which standing each answer carried. The
whole record stands as a pair (in fact a triple), and this
surface is where all of it is readable at query time.

Answering: an answer is served from a determination or it is
named OPEN with its matter. A question with no kin matter opens
one (ingress is unconditional) and answers OPEN — an unanswered
question is a matter on the docket, never a dead end and never a
fluent guess. Model-backed work that fills positions is lane
work through the lane engine; this surface is the tenancy, the
docket, the rundown, and the ask door.
"""

import json
import os

if __package__:
    from .chamber import Chamber
    from .lane_engine import _norm, _tokens
    from .resident import KVAssistantResident
else:  # legacy flat bundle
    from chamber import Chamber
    from lane_engine import _norm, _tokens
    from resident import KVAssistantResident

PARTIAL_MIN = 0.5


WORKSPACE_TERMS = ("workspace", "stegws")
CONNECT_TERMS = ("connect", "enable", "link")
PUBLIC_PROJECTION_RULE = {"name": "Public projection",
                          "scope": "public", "select": {}}


class EOSApp:
    def __init__(self, root, chamber, vaults=(), app_kv="EOSApp",
                 node_probe=None, people=None, withhold_check=None):
        """root: this app's own state dir (its chain + view cursors).
        chamber: a Chamber instance (the knowledge scope).
        vaults: iterable of (kv_id, root, role[, kv_class]) —
        read-only cards.
        node_probe: callable(kv_id) -> {"connected": bool, ...}
        answering whether a StegWS node connection stands for a
        KV. Absent a probe, no connection is ever claimed."""
        self.root = root
        os.makedirs(root, exist_ok=True)
        chain_file = os.path.join(root, "kv_assistant_chain.jsonl")
        if os.path.exists(chain_file):
            self.resident = KVAssistantResident(root)
        else:
            self.resident = KVAssistantResident.install(root, app_kv)
        self.chamber = chamber
        self.vaults = []
        for entry in vaults:
            kv_id, vroot, role = entry[0], entry[1], entry[2]
            kv_class = entry[3] if len(entry) > 3 else (
                kv_id.split("-")[0] if "-" in kv_id else "KV")
            self.vaults.append((kv_id, vroot, role, kv_class))
        self.node_probe = node_probe or (
            lambda kv_id: {"connected": False,
                           "reason": "no_probe_configured"})
        # handle -> kv_id for people the asker can reference in
        # chat. Resolution comes only from this registry; an
        # unknown handle is named unresolved, never invented.
        self.people = dict(people or {})
        # withhold_check: optional callable(matter) -> bool, True
        # when that matter's determination content is withheld
        # (e.g. the EOS filing-status gate for a patent-review
        # matter whose patent stands AWAITING_FILING). Injected
        # by the serving layer so the withholding binds INSIDE
        # ask() itself, not only at the app doors: a direct
        # caller of this library gets the same withholding as a
        # caller through /query or /ask. Absent a check, nothing
        # is withheld (non-public / bench use, as before).
        self.withhold_check = withhold_check
        self._cursor_file = os.path.join(root, "view_cursors.json")

    # ------------------------------------------------------ vaults --

    def vault_cards(self):
        """Each affiliated vault as a card in EOS's deck: standing
        read from the vault's own chain at query time. A vault that
        cannot be read shows UNREACHABLE, never a fabricated state."""
        cards = []
        for kv_id, vroot, role, kv_class in self.vaults:
            card = {"kv_id": kv_id, "role": role,
                    "kv_class": kv_class}
            try:
                res = KVAssistantResident(vroot)
                view = res.state_view()
                chain = view.get("chain", {})
                card.update({
                    "standing": "READABLE",
                    "entries": chain.get("entries"),
                    "terminal_anchor": chain.get("terminal_anchor")})
            except Exception as exc:  # surfaced, not hidden
                card.update({"standing": "UNREACHABLE",
                             "reason": type(exc).__name__})
            cards.append(card)
        return cards

    # ------------------------------------------------------ docket --

    def docket(self):
        return self.chamber.docket()

    # ----------------------------------------------------- rundown --

    def _cursors(self):
        if os.path.exists(self._cursor_file):
            with open(self._cursor_file) as fh:
                return json.load(fh)
        return {}

    def _save_cursor(self, viewer, seq):
        cursors = self._cursors()
        cursors[viewer] = seq
        with open(self._cursor_file, "w") as fh:
            json.dump(cursors, fh, indent=1, sort_keys=True)

    def rundown(self, viewer):
        """What EOS has done since this viewer last looked, derived
        at query time from the chamber's own receipted acts: new
        determinations, new open matters, new positions. The cursor
        is a view marker in app state, not a chain fact — the chain
        is the record; the cursor only says where the viewer last
        stood. First look returns the full standing summary."""
        view = self.chamber.resident.state_view()
        head = view.get("chain", {}).get("entries", 0)
        last = self._cursors().get(viewer)
        docket = self.chamber.docket()
        if last is None:
            self._save_cursor(viewer, head)
            return {"viewer": viewer, "first_look": True,
                    "open": docket["open"],
                    "determined": docket["determined"],
                    "head_seq": head}
        new_determinations, new_open, new_positions = [], [], 0
        for m in docket["matters"]:
            det = m.get("determination") or {}
            if det.get("seq") and det["seq"] > last:
                new_determinations.append({
                    "matter_id": m["matter_id"],
                    "question": m["question"],
                    "outcome": det.get("outcome")})
            if m.get("opened_seq", 0) > last:
                new_open.append({"matter_id": m["matter_id"],
                                 "question": m["question"]})
            for p in m.get("positions", []):
                if p.get("seq", 0) > last:
                    new_positions += 1
        self._save_cursor(viewer, head)
        return {"viewer": viewer, "first_look": False,
                "new_determinations": new_determinations,
                "new_open_matters": new_open,
                "new_positions": new_positions,
                "open": docket["open"],
                "determined": docket["determined"],
                "head_seq": head}

    # ------------------------------------------- references/connect --

    def _resolve_reference(self, question):
        """Resolve a reference to the asker's own vaults from the
        deck itself: a KV named outright, or 'my workspace' /
        StegWS against the WorkSpace-class cards. Returns
        {"status": resolved|ambiguous|unknown, "candidates": [...]}
        or None when the question carries no such reference. EOS
        asks for the KV ID only when the deck cannot answer —
        never as the first move."""
        tokens = _tokens(question)
        lowered = question.lower()
        for kv_id, _root, _role, _cls in self.vaults:
            if kv_id.lower() in lowered:
                return {"status": "resolved",
                        "candidates": [kv_id]}
        if any(t in tokens for t in WORKSPACE_TERMS):
            candidates = [kv_id for kv_id, _r, _ro, cls
                          in self.vaults if cls == "WorkSpace"]
            if len(candidates) == 1:
                return {"status": "resolved",
                        "candidates": candidates}
            if len(candidates) > 1:
                return {"status": "ambiguous",
                        "candidates": candidates}
            return {"status": "unknown", "candidates": []}
        return None

    def _enabled_workspaces(self):
        enabled = set()
        for e in self.resident.chain.entries:
            if e.get("kind") == "workspace_eos_enabled":
                kv = e.get("kv_id")
                if kv:
                    enabled.add(kv)
        return enabled

    def connect_workspace(self, act_id, asker, kv_id):
        """Enable the same EOS from within StegWS for one KV.
        The gate is the StegWS node connection: no connection
        stands, no enablement — the refusal names the missing
        piece. Enablement receipts on both chains: this app's
        (the crossing) and the vault's own (its side of it). It
        is the same EOS — the same chamber record — answering
        through the StegWS door; nothing is copied."""
        if kv_id in self._enabled_workspaces():
            return {"enabled": True, "already": True,
                    "kv_id": kv_id, "standing": "NATIVE",
                    "answer": f"EOS is already enabled inside "
                              f"StegWS for {kv_id}."}
        probe = self.node_probe(kv_id)
        if not probe.get("connected"):
            return {"enabled": False, "kv_id": kv_id,
                    "standing": "NATIVE",
                    "answer": f"No StegWS node connection stands "
                              f"for {kv_id} yet, so EOS cannot be "
                              f"enabled inside the app. The step "
                              f"that creates it: open StegWS and "
                              f"enter, which connects the KV's "
                              f"storage location. Then ask again."}
        self.resident._append_pair("workspace_eos_enabled", {
            "act_id": act_id, "asker": asker, "kv_id": kv_id})
        vault_note = "not_a_resident_root"
        for vid, vroot, _role, _cls in self.vaults:
            if vid == kv_id:
                try:
                    res = KVAssistantResident(vroot)
                    res.submit_act({
                        "act_id": f"{act_id}-inapp",
                        "kind": "eos_enabled",
                        "summary": "EOS enabled inside StegWS for "
                                   "this KV: the same EOS, the "
                                   "same chamber record, through "
                                   "this door",
                        "parties": [kv_id, "EOSApp"], "amount": 0,
                        "refs": {"kv_id": kv_id,
                                 "chamber_kv": self.chamber.kv_id}})
                    vault_note = "receipted"
                except Exception as exc:
                    vault_note = type(exc).__name__
                break
        return {"enabled": True, "kv_id": kv_id,
                "standing": "NATIVE", "vault_side": vault_note,
                "answer": f"Connected. The same EOS now answers "
                          f"from within StegWS for {kv_id}, "
                          f"standing on the same chamber record."}

    # --------------------------------- the external connection --

    def connected_kvs(self):
        """The KVs EOS stands connected to: the general
        connections plus the StegWS enablements. Every one of
        them is a KV the USER already stands connected to — the
        deck is that set, and EOS originates no connection
        beyond it (Rigel, 2026-12-02)."""
        connected = set(self._enabled_workspaces())
        for e in self.resident.chain.entries:
            if e.get("kind") == "eos_connected" and e.get("kv_id"):
                connected.add(e["kv_id"])
        return connected

    def connect(self, act_id, asker, kv_id):
        """EOS's external connection to one KV the user already
        stands connected to. Same gate as the StegWS form (the
        node connection must stand), same dual receipt, widened
        to any class of KV. Once connected, EOS can handle the
        business done from within the apps for that KV, through
        this door (see act_through)."""
        if kv_id in self.connected_kvs():
            return {"connected": True, "already": True,
                    "kv_id": kv_id, "standing": "NATIVE",
                    "answer": f"EOS already stands connected to "
                              f"{kv_id}."}
        known = {v[0] for v in self.vaults}
        if kv_id not in known:
            return {"connected": False, "kv_id": kv_id,
                    "standing": "NATIVE",
                    "answer": f"{kv_id} is not among the KVs "
                              f"you stand connected to, so EOS "
                              f"has no door there."}
        probe = self.node_probe(kv_id)
        if not probe.get("connected"):
            return {"connected": False, "kv_id": kv_id,
                    "standing": "NATIVE",
                    "answer": f"No node connection stands for "
                              f"{kv_id} yet, so EOS cannot "
                              f"connect. The step that creates "
                              f"it is yours in the app; then ask "
                              f"again."}
        self.resident._append_pair("eos_connected", {
            "act_id": act_id, "asker": asker, "kv_id": kv_id})
        vault_note = "not_a_resident_root"
        for vid, vroot, _role, _cls in self.vaults:
            if vid == kv_id:
                try:
                    KVAssistantResident(vroot).submit_act({
                        "act_id": f"{act_id}-inkv",
                        "kind": "eos_connected",
                        "summary": "EOS connected externally to "
                                   "this KV: business for this "
                                   "KV can be handled through "
                                   "EOS, on this record",
                        "parties": [kv_id, "EOSApp"], "amount": 0,
                        "refs": {"kv_id": kv_id,
                                 "chamber_kv": self.chamber.kv_id}})
                    vault_note = "receipted"
                except Exception as exc:
                    vault_note = type(exc).__name__
                break
        return {"connected": True, "kv_id": kv_id,
                "standing": "NATIVE", "vault_side": vault_note,
                "answer": f"Connected. EOS can now handle "
                          f"business for {kv_id} through this "
                          f"connection, on the KV's own record."}

    def act_through(self, act_id, kv_id, act):
        """Handle one piece of app business for a connected KV:
        the act is submitted to the KV's own resident (it
        receipts there, as it would from inside the app) and
        the crossing receipts here. Unconnected KVs refuse,
        fail-closed, with the predicate named. The act's scope
        is whatever the KV's own surface admits — EOS inherits
        the door's scope, never more."""
        if kv_id not in self.connected_kvs():
            return {"handled": False, "kv_id": kv_id,
                    "reason": "not_connected",
                    "answer": f"EOS is not connected to {kv_id}; "
                              f"no business can be handled "
                              f"through a door that does not "
                              f"stand."}
        target = None
        for vid, vroot, _role, _cls in self.vaults:
            if vid == kv_id:
                target = vroot
                break
        if target is None:
            return {"handled": False, "kv_id": kv_id,
                    "reason": "not_in_deck"}
        act = dict(act)
        act["act_id"] = act_id
        verdict = KVAssistantResident(target).submit_act(act)
        self.resident._append_pair("act_through", {
            "act_id": f"{act_id}-crossing", "kv_id": kv_id,
            "handled_act": act_id,
            "act_kind": act.get("kind")})
        return {"handled": True, "kv_id": kv_id,
                "verdict": verdict}

    # ------------------------------------------------ cards --

    def projection_card(self, kv_id):
        """A KV's public projection as a card: derived at query
        time from the KV's own chain, never issued by the
        viewing. Standing is the projection's own verdict —
        FRESH at the head, STALE behind it, BROKEN if it does
        not recompute. This is the card a person's name opens
        in chat: their public face, the same object the KV app
        shows."""
        try:
            if __package__:
                from stegverse.projection import derive, verify
            else:
                from projection import derive, verify
        except ImportError:
            return {"kv_id": kv_id, "standing": "UNAVAILABLE",
                    "reason": "projection_module_not_on_path"}
        for vid, vroot, _role, _cls in self.vaults:
            if vid == kv_id:
                try:
                    res = KVAssistantResident(vroot)
                    proj = derive(res, PUBLIC_PROJECTION_RULE,
                                  issue=False)
                    state = verify(proj, res)
                    return {"kv_id": kv_id, "kind": "projection",
                            "rule_hash": proj["rule_hash"],
                            "anchor": proj["anchor"],
                            "parts": len(proj["parts"]),
                            "standing": state["state"]}
                except Exception as exc:
                    return {"kv_id": kv_id,
                            "standing": "UNREACHABLE",
                            "reason": type(exc).__name__}
        return {"kv_id": kv_id, "standing": "UNKNOWN",
                "reason": "not_in_deck"}

    def open_cards(self, text):
        """Cards open from chat, exactly as they open in the KV
        app (Rigel, 2026-12-02): a friend's handle opens their
        Projection card, a named KV opens its card, 'my
        workspace' opens the workspace card. Several references
        open several cards. A handle the registry does not know
        is named unresolved — no card is invented for it."""
        lowered = text.lower()
        cards, unresolved, seen = [], [], set()

        def add(card):
            key = (card.get("kind"), card.get("kv_id"))
            if key not in seen:
                seen.add(key)
                cards.append(card)

        for kv_id, _r, _ro, _c in self.vaults:
            if kv_id.lower() in lowered:
                add({"kind": "kv", "kv_id": kv_id})
        for handle, kv_id in self.people.items():
            if f"@{handle}" in lowered or handle in _tokens(text):
                add(self.projection_card(kv_id) | {
                    "handle": handle})
        ref = self._resolve_reference(text)
        if ref and ref["status"] == "resolved":
            kv_id = ref["candidates"][0]
            if any(v[0] == kv_id and v[3] == "WorkSpace"
                   for v in self.vaults):
                add({"kind": "kv", "kv_id": kv_id,
                     "via": "workspace_reference"})
        for word in text.split():
            if word.startswith("@"):
                handle = word[1:].strip(".,!?").lower()
                if handle and handle not in self.people:
                    unresolved.append(handle)
        return {"cards": cards, "unresolved": unresolved}

    def _reference_answer(self, act_id, asker, question, ref):
        """Native handling for vault references (Rigel,
        2026-12-02): EOS speaks for its own operation with the
        NATIVE standing — distinct from chamber knowledge."""
        tokens = _tokens(question)
        # "How do I connect..." asks for the explanation and the
        # state; a bare "connect my workspace" is the want. The
        # enablement fires on the want, never on the question
        # about it (Rigel's sequence: handle, resolve, then —
        # if the user wants it connected — check and enable).
        wants_connect = (any(t in tokens for t in CONNECT_TERMS)
                         and "how" not in tokens)
        if ref["status"] == "ambiguous":
            names = ", ".join(ref["candidates"])
            result = {"answer": f"You have more than one "
                                f"workspace here: {names}. Which "
                                f"one do you mean?",
                      "standing": "NATIVE",
                      "resolution": "ambiguous",
                      "candidates": ref["candidates"]}
        elif ref["status"] == "unknown":
            result = {"answer": "I don't have a workspace of "
                                "yours in this deck yet. What is "
                                "its KV ID?",
                      "standing": "NATIVE",
                      "resolution": "unknown", "candidates": []}
        else:
            kv_id = ref["candidates"][0]
            if wants_connect:
                outcome = self.connect_workspace(
                    act_id, asker, kv_id)
                result = {"answer": outcome["answer"],
                          "standing": "NATIVE",
                          "resolution": "resolved",
                          "kv_id": kv_id,
                          "enabled": outcome["enabled"],
                          "vault_side": outcome.get("vault_side"),
                          "already": outcome.get("already", False)}
            else:
                probe = self.node_probe(kv_id)
                if kv_id in self._enabled_workspaces():
                    state = ("it stands connected, and EOS is "
                             "already enabled inside StegWS for "
                             "it")
                elif probe.get("connected"):
                    state = ("a StegWS node connection stands "
                             "for it. Say 'connect my workspace' "
                             "and EOS enables inside StegWS, the "
                             "same EOS on the same record")
                else:
                    state = ("no StegWS node connection stands "
                             "for it yet. Opening StegWS and "
                             "entering connects the KV's storage "
                             "location; after that, 'connect my "
                             "workspace' enables EOS inside it")
                result = {"answer": f"That's {kv_id}: {state}.",
                          "standing": "NATIVE",
                          "resolution": "resolved",
                          "kv_id": kv_id}
        self.resident._append_pair("ask_answered", {
            "act_id": act_id, "asker": asker, "question": question,
            "standing": result["standing"],
            "resolution": result.get("resolution")})
        return result

    # --------------------------------------------------------- ask --

    def _kin(self, question):
        """Survey the docket for kin matters: a normalized-identical
        question is FULL kin; PARTIAL_MIN term overlap is PARTIAL."""
        qnorm, qtok = _norm(question), _tokens(question)
        full, partial = [], []
        for m in self.chamber.docket()["matters"]:
            if _norm(m["question"]) == qnorm and qnorm:
                full.append(m)
                continue
            ptok = _tokens(m["question"])
            union = qtok | ptok
            sim = len(qtok & ptok) / len(union) if union else 0
            if sim >= PARTIAL_MIN:
                partial.append(m)
        return full, partial

    def ask(self, act_id, asker, question, scope="knowledge"):
        """The ask door. The crossing receipts on this app's chain;
        a newly opened matter receipts on the chamber chain. The
        answer carries its standing on its face. A reference to
        the asker's own vaults is handled natively first: the
        app speaks for its own operation (NATIVE), resolving
        from the deck before ever asking for a KV ID."""
        ref = self._resolve_reference(question)
        if ref is not None:
            return self._reference_answer(act_id, asker, question,
                                          ref)
        full, partial = self._kin(question)
        determined = [m for m in full if m["state"] == "DETERMINED"]
        if determined and self.withhold_check is not None \
                and self.withhold_check(determined[0]):
            m = determined[0]
            result = {"answer": "This determination is withheld "
                                "under "
                                "EOS-DOCKET-PATENT-TEXT-EXPOSURE-001: "
                                "its bound patent does not stand "
                                "FILED in the filing-status "
                                "register.",
                      "standing": "WITHHELD",
                      "matter_id": m["matter_id"],
                      "failed_predicate":
                          "determination_withheld_on_public_face:"
                          "EOS-DOCKET-PATENT-TEXT-EXPOSURE-001"}
        elif determined:
            m = determined[0]
            det = m["determination"]
            result = {"answer": det["outcome"],
                      "standing": "DETERMINED",
                      "matter_id": m["matter_id"],
                      "basis_refs": det.get("basis_refs", []),
                      "determined_by": det.get("determined_by")}
        else:
            open_kin = [m for m in full + partial
                        if m["state"] == "OPEN"]
            if open_kin:
                m = open_kin[0]
                result = {
                    "answer": "This stands as an open matter on "
                              "the docket; it is not determined "
                              "yet.",
                    "standing": "OPEN",
                    "matter_id": m["matter_id"],
                    "positions": len(m.get("positions", []))}
            else:
                matter_id = f"MATTER-{act_id}"
                opened = self.chamber.open_matter(
                    f"{act_id}-open", matter_id, question, scope,
                    opened_by=asker)
                result = {
                    "answer": "No determination stands on this. "
                              "It is now an open matter on the "
                              "docket.",
                    "standing": "OPEN",
                    "matter_id": matter_id,
                    "positions": 0,
                    "opened": opened.get("verdict")}
        self.resident._append_pair("ask_answered", {
            "act_id": act_id, "asker": asker, "question": question,
            "standing": result["standing"],
            "matter_id": result["matter_id"]})
        return result

    # ------------------------------------------------------ replay --

    def replay(self):
        def verdict(res):
            out = res.replay()
            if isinstance(out, tuple):
                out = out[1]
            return out
        return {"app": verdict(self.resident),
                "chamber": verdict(self.chamber.resident)}
