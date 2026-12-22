"""Build Lanes V2 — the engine for EOS External Queries.

The composition (Rigel, 2026-12-01): if the API bridge is built,
Build Lanes v2.0 becomes the engine for EOS External Queries. The
bridge is the door — a KV-owned API key, tiers governing limits,
spend governed before it happens. EOS is the surface the outside
asker talks to. The lanes are the engine room, because an
external query in this design is not a chatbot call: it is queue
work. A query is received (ingress is unconditional), checked out
by a seat, worked against the record, and discharged with its
evidence — or blocked in the open with the failed predicate
named. A discharge attempted without a checkout books as MOTION,
never as work: cycle settlement is the engine's grammar, not its
paperwork.

The fee is the Pricing of Record full-evaluation price, split
across the branches that did the work — the checking-out seat and
every branch it names — in equal shares that sum exactly, the
WorkSpace split-fee shape. Spend is read at the door before work:
the asker's bridge usage plus this engine's discharged total,
against the window cap the bridge holds for the asker's tier.
Refusals and denials carry a price of zero, stated, and are
receipted like everything else.

Portability: the engine travels the way a suite travels. Its
bundle is four sibling files — this module, resident.py,
chain.py, and service.py (the resident's install hashes its own
apparatus, service and chain, from its own directory, so the
apparatus travels with it) — and it loads its resident from its
own directory by path, never from wherever it was first
imported, so a landed copy stands on its own files. land() copies the bundle and writes its
manifest; prove_landing() recomputes the hashes at the site; a
copy that cannot prove itself is not Build Lanes V2, whatever it
calls itself. The bridge does not travel: it is infrastructure at
the crossing, a door the engine connects to. What travels gains
standing only when its crossings are receipted — here, on the
engine's own chain, which replays like every other record.

The worker is the seat's hands: a callable taking the query, the
asker's KV, and the scope, returning an answer and its evidence.
make_eos_worker binds the standing EOS service as the worker;
the engine neither knows nor grades how the answer was reached —
replay and reconstruction provide receipts for the path, not the
mechanisms at each crossing.
"""

import hashlib
import importlib.util
import json
import os
import shutil
import sys
import urllib.request

FULL_EVAL_MICROUSD = 15000  # Pricing of Record: rails full-eval

# The survey (Rigel, 2026-12-02): the chamber is a working
# memory, and a user query carries the same evaluation as a
# deliberation — before a query settles, the engine folds its
# own record for previous similar queries, which may contain
# full or partial responses. A prior query whose text matches
# is a FULL kin and its discharged answer stands; a prior query
# sharing at least PARTIAL_MIN of its terms is a PARTIAL kin
# the new answer extends; no kin is stated, never left absent.
PARTIAL_MIN = 0.5

BUNDLE_FILES = ("lane_engine.py", "resident.py", "chain.py",
                "service.py")


def _load_local_resident():
    """Load resident.py from THIS module's own directory, with
    its chain, isolated from whatever resident or chain the
    importing process already holds — so a landed copy runs on
    its own files, which is what makes the bundle a bundle."""
    here = os.path.dirname(os.path.abspath(__file__))
    saved = {}
    for name in ("chain", "resident"):
        if name in sys.modules:
            saved[name] = sys.modules.pop(name)
    sys.path.insert(0, here)
    try:
        spec = importlib.util.spec_from_file_location(
            "lane_engine_local_resident",
            os.path.join(here, "resident.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.path.remove(here)
        sys.modules.pop("chain", None)
        sys.modules.pop("resident", None)
        sys.modules.update(saved)


_resident_mod = _load_local_resident()


def _sha(text):
    return hashlib.sha256(str(text).encode()).hexdigest()


def _tokens(text):
    return {t for t in "".join(
        c if c.isalnum() else " " for c in str(text).lower()
    ).split() if t}


def _norm(text):
    return " ".join(str(text).lower().split())


def _file_sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


# ------------------------------------------------------- portability --

def bundle_manifest(base_dir=None):
    base = base_dir or os.path.dirname(os.path.abspath(__file__))
    files = {}
    for name in BUNDLE_FILES:
        p = os.path.join(base, name)
        files[name] = {"sha256": _file_sha(p),
                       "bytes": os.path.getsize(p)}
    return {"bundle": "build-lanes-v2", "files": files}


def land(site_dir, base_dir=None):
    """Copy the bundle to a landing site and write its manifest
    there. The site proves itself against this manifest."""
    os.makedirs(site_dir, exist_ok=True)
    base = base_dir or os.path.dirname(os.path.abspath(__file__))
    for name in BUNDLE_FILES:
        shutil.copyfile(os.path.join(base, name),
                        os.path.join(site_dir, name))
    manifest = bundle_manifest(base)
    with open(os.path.join(site_dir, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
    return manifest


def prove_landing(site_dir):
    """Recompute the bundle's hashes at the site against its
    manifest: MATCH, or DRIFT with the differing files named."""
    with open(os.path.join(site_dir, "manifest.json")) as f:
        manifest = json.load(f)
    drift = []
    for name, want in manifest["files"].items():
        p = os.path.join(site_dir, name)
        if not os.path.exists(p) \
                or _file_sha(p) != want["sha256"] \
                or os.path.getsize(p) != want["bytes"]:
            drift.append(name)
    return {"verdict": "MATCH" if not drift else "DRIFT",
            "drift": drift, "bundle": manifest["bundle"]}


def instantiate(site_dir, root, **kw):
    """Instantiate the engine FROM a landed site: the module is
    loaded from the site's own lane_engine.py, so the engine that
    answers is the copy that landed, born by the act that needs
    it, holding no runtime between acts."""
    spec = importlib.util.spec_from_file_location(
        "lane_engine_landed", os.path.join(site_dir,
                                           "lane_engine.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.LaneEngine(root, **kw)


# ------------------------------------------------------------ worker --

def _http_json(url, obj, timeout=120):
    req = urllib.request.Request(
        url, data=json.dumps(obj).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def make_eos_worker(eos_url):
    """The standing EOS service as the engine's worker: a segment
    is opened for the query, the turn is taken, the segment's
    chain is replayed as evidence, and the segment is closed."""
    def worker(query, asker_kv, scope):
        segment = "eq-" + _sha(asker_kv + "|" + query)[:24]
        _http_json(eos_url + "/eos/open", {"segment": segment},
                   timeout=30)
        turn = _http_json(eos_url + "/eos/turn",
                          {"segment": segment, "message": query})
        replay = _http_json(eos_url + "/eos/replay",
                            {"segment": segment}, timeout=60)
        _http_json(eos_url + "/eos/close", {"segment": segment},
                   timeout=60)
        answer = turn.get("answer") or turn.get("response") \
            or turn.get("text") or json.dumps(turn)[:2000]
        return {"answer": answer,
                "evidence": [{"eos_segment": segment,
                              "eos_chain_valid":
                                  replay.get("chain_valid")}]}
    return worker


# ------------------------------------------------------------ engine --

class LaneEngine:
    def __init__(self, root, engine_kv="LaneEngine-V2",
                 bridge=None, worker=None,
                 price_microusd=FULL_EVAL_MICROUSD):
        # The record stands; the session is born by the act. An
        # engine over an existing root OPENS its resident; only
        # a fresh root installs one.
        if os.path.exists(os.path.join(root, "resident.json")):
            self.resident = _resident_mod.KVAssistantResident(root)
        else:
            self.resident = \
                _resident_mod.KVAssistantResident.install(
                    root, engine_kv)
        self.engine_kv = engine_kv
        self.bridge = bridge
        self.worker = worker
        self.price = int(price_microusd)

    # ---------------------------------------------------- readings --

    def _receipts(self):
        for e in self.resident.chain.entries:
            if e.get("side") == "assistant" \
                    and e.get("kind") == "receipt":
                yield e

    def _history(self, query_id):
        out = []
        for e in self._receipts():
            refs = e.get("refs") or {}
            if refs.get("query_id") == query_id \
                    or e.get("act_id") == query_id:
                out.append(e)
        return out

    def state(self, query_id):
        """The query's state, derived from the engine's chain at
        query time: the latest transition is the state."""
        state = "UNKNOWN"
        detail = {}
        for e in self._history(query_id):
            kind = e.get("act_kind") or ""
            refs = e.get("refs") or {}
            if kind == "query_received":
                state = "RECEIVED"
                detail = {"asker_kv": refs.get("asker_kv"),
                          "tier": refs.get("tier"),
                          "price_microusd":
                              refs.get("price_microusd")}
            elif kind == "query_checked_out":
                state = "CHECKED_OUT"
                detail["seat"] = refs.get("seat")
            elif kind == "query_surveyed":
                detail["grounding"] = refs.get("grounding")
                detail["survey_kin"] = len(refs.get("kin") or [])
            elif kind == "query_discharged":
                state = "DISCHARGED"
                detail["answer"] = refs.get("answer")
                detail["fee_split"] = refs.get("fee_split")
            elif kind == "query_blocked":
                state = "BLOCKED"
                detail["failed_predicate"] = \
                    refs.get("failed_predicate")
            elif kind == "query_denied":
                state = "DENIED"
            elif kind == "query_refused":
                state = "REFUSED"
        return {"query_id": query_id, "state": state, **detail}

    def engine_usage(self, asker_kv):
        """What this engine has discharged for an asker, derived
        from its chain at query time."""
        total = 0
        for e in self._receipts():
            if (e.get("act_kind") or "") == "query_discharged":
                refs = e.get("refs") or {}
                if refs.get("asker_kv") == asker_kv:
                    total += int(refs.get("price_microusd") or 0)
        return total

    # --------------------------------------------------------- door --

    def _door(self, bridge_key):
        """Read the bridge's key table the way the bridge itself
        does: the key's hash names the KV; the tier and the
        window cap are the bridge's own readings."""
        if self.bridge is None:
            return None, None
        rec = self.bridge.keys.get(_sha(bridge_key or ""))
        if rec is None:
            return None, None
        kv_id = rec["kv_id"]
        return kv_id, self.bridge.tier_of(kv_id)

    # --------------------------------------------------- transitions --

    def receive(self, query_id, bridge_key, query, scope=None):
        """Ingress: unconditional. The door reading and the
        pre-spend cap check happen here, before any work: an
        unknown key is refused, an over-cap query is denied,
        both receipted at a price of zero, stated."""
        asker_kv, tier = self._door(bridge_key)
        if asker_kv is None:
            self.resident.submit_act({
                "act_id": query_id, "kind": "query_refused",
                "summary": "External query refused: bridge key "
                           "unknown",
                "parties": [self.engine_kv], "amount": 0,
                "refs": {"query_id": query_id,
                         "failure_code": "BRIDGE_KEY_UNKNOWN",
                         "price_microusd": 0}})
            return {"query_id": query_id, "state": "REFUSED",
                    "failure_code": "BRIDGE_KEY_UNKNOWN"}
        spent = self.engine_usage(asker_kv)
        cap = None
        if self.bridge is not None:
            spent += int(self.bridge.usage_total(asker_kv) or 0)
            cap = self.bridge.window_cap(asker_kv)
        if cap is not None and spent + self.price > cap:
            self.resident.submit_act({
                "act_id": query_id, "kind": "query_denied",
                "summary": "External query denied before work: "
                           "window cap exceeded",
                "parties": [self.engine_kv, asker_kv], "amount": 0,
                "refs": {"query_id": query_id,
                         "failure_code": "WINDOW_CAP_EXCEEDED",
                         "window_spent_microusd": spent,
                         "window_cap_microusd": cap,
                         "price_microusd": 0}})
            return {"query_id": query_id, "state": "DENIED",
                    "failure_code": "WINDOW_CAP_EXCEEDED",
                    "window_spent_microusd": spent,
                    "window_cap_microusd": cap}
        self.resident.submit_act({
            "act_id": query_id, "kind": "query_received",
            "summary": f"External query received: {query}",
            "parties": [self.engine_kv, asker_kv], "amount": 0,
            "refs": {"query_id": query_id, "asker_kv": asker_kv,
                     "tier": tier, "query": query,
                     "scope": scope,
                     "price_microusd": self.price}})
        return {"query_id": query_id, "state": "RECEIVED",
                "asker_kv": asker_kv, "tier": tier,
                "price_microusd": self.price}

    def checkout(self, act_id, query_id, seat):
        st = self.state(query_id)
        if st["state"] != "RECEIVED":
            return {"checked_out": False, "state": st["state"]}
        self.resident.submit_act({
            "act_id": act_id, "kind": "query_checked_out",
            "summary": f"Query checked out by {seat}",
            "parties": [self.engine_kv, seat], "amount": 0,
            "refs": {"query_id": query_id, "seat": seat}})
        return {"checked_out": True, "query_id": query_id,
                "seat": seat}

    # ------------------------------------------------------ survey --

    def _prior_discharges(self, exclude_query_id):
        """Every previously discharged query on this engine's
        record, with its question and its answer — the working
        memory a new query is evaluated against."""
        received, discharged = {}, {}
        for e in self._receipts():
            refs = e.get("refs") or {}
            qid = refs.get("query_id")
            if not qid or qid == exclude_query_id:
                continue
            kind = e.get("act_kind") or ""
            if kind == "query_received":
                received[qid] = refs.get("query", "")
            elif kind == "query_discharged":
                discharged[qid] = refs.get("answer")
        return [{"query_id": qid, "question": received.get(qid, ""),
                 "answer": discharged[qid]} for qid in discharged]

    def survey(self, act_id, query_id, seat):
        """The evaluation every query carries (Rigel,
        2026-12-02): fold the record for previous similar
        queries before this one settles. A text-identical prior
        is FULL kin — its answer stands. A prior sharing at
        least PARTIAL_MIN of its terms is PARTIAL kin — the new
        answer extends it. No kin is a stated finding, never an
        absence. Only the checking-out seat surveys."""
        st = self.state(query_id)
        if st["state"] != "CHECKED_OUT" \
                or st.get("seat") != seat:
            return {"surveyed": False, "state": st["state"]}
        hist = self._history(query_id)
        received = next(
            (e for e in hist
             if (e.get("act_kind") or "") == "query_received"),
            None)
        query = ((received.get("refs") or {}).get("query", "")
                 if received else "")
        qtok, qnorm = _tokens(query), _norm(query)
        kin = []
        for p in self._prior_discharges(query_id):
            if _norm(p["question"]) == qnorm and qnorm:
                match = "full"
            else:
                ptok = _tokens(p["question"])
                union = qtok | ptok
                sim = len(qtok & ptok) / len(union) if union else 0
                match = "partial" if sim >= PARTIAL_MIN else None
            if match:
                kin.append({"query_id": p["query_id"],
                            "question": p["question"],
                            "match": match})
        grounding = "standing" if any(
            k["match"] == "full" for k in kin) else (
            "extended" if kin else "new")
        self.resident.submit_act({
            "act_id": act_id, "kind": "query_surveyed",
            "summary": f"Query surveyed against the record by "
                       f"{seat}: grounding {grounding}, "
                       f"{len(kin)} kin",
            "parties": [self.engine_kv, seat], "amount": 0,
            "refs": {"query_id": query_id, "seat": seat,
                     "kin": kin, "grounding": grounding}})
        return {"surveyed": True, "query_id": query_id,
                "grounding": grounding, "kin": kin}

    def discharge(self, act_id, query_id, seat, branches=()):
        """Work the query and settle it. Without a checkout by
        this seat the attempt books as motion and nothing is
        discharged; without the survey it books as motion too —
        a query does not settle unevaluated. A standing answer
        (a FULL kin on the survey) is served from the record
        itself. The worker's failure blocks the query in the
        open, with the predicate named."""
        st = self.state(query_id)
        if st["state"] != "CHECKED_OUT" \
                or st.get("seat") != seat:
            self.resident.submit_act({
                "act_id": act_id, "kind": "query_motion",
                "summary": "Discharge attempted without a "
                           "checkout: motion, not work",
                "parties": [self.engine_kv, seat], "amount": 0,
                "refs": {"query_id": query_id, "seat": seat,
                         "attempted": "discharge"}})
            return {"discharged": False, "motion": True,
                    "state": st["state"]}
        hist = self._history(query_id)
        survey = next(
            (e for e in reversed(hist)
             if (e.get("act_kind") or "") == "query_surveyed"
             and (e.get("refs") or {}).get("seat") == seat),
            None)
        if survey is None:
            self.resident.submit_act({
                "act_id": act_id, "kind": "query_motion",
                "summary": "Discharge attempted without the "
                           "survey: motion, not work",
                "parties": [self.engine_kv, seat], "amount": 0,
                "refs": {"query_id": query_id, "seat": seat,
                         "attempted": "discharge_without_survey"}})
            return {"discharged": False, "motion": True,
                    "reason": "no_survey", "state": st["state"]}
        srefs = survey.get("refs") or {}
        grounding = srefs.get("grounding")
        kin = srefs.get("kin") or []
        received = next(
            (e for e in hist
             if (e.get("act_kind") or "") == "query_received"),
            None)
        refs0 = (received.get("refs") or {}) if received else {}
        query = refs0.get("query", "")
        asker_kv = refs0.get("asker_kv")
        scope = refs0.get("scope")
        if grounding == "standing":
            full = next(k for k in kin if k["match"] == "full")
            prior = next(
                p for p in self._prior_discharges(query_id)
                if p["query_id"] == full["query_id"])
            result = {"answer": prior["answer"],
                      "evidence": [{
                          "standing_answer_from": full["query_id"],
                          "question": full["question"]}]}
        elif self.worker is None:
            return self.block(act_id + "-B", query_id, seat,
                              "NO_WORKER_BOUND",
                              "no worker is bound to this engine")
        else:
            try:
                result = self.worker(query, asker_kv, scope)
            except Exception as exc:  # the worker's failure is data
                return self.block(
                    act_id + "-B", query_id, seat, "WORKER_FAILED",
                    f"{type(exc).__name__}: {exc}")
        shares = [seat] + [b for b in branches if b != seat]
        each = self.price // len(shares)
        fee_split = {s: each for s in shares}
        fee_split[seat] += self.price - each * len(shares)
        self.resident.submit_act({
            "act_id": act_id, "kind": "query_discharged",
            "summary": f"External query discharged by {seat}: "
                       f"{result.get('answer', '')[:120]}",
            "parties": [self.engine_kv, asker_kv] + shares,
            "amount": self.price,
            "refs": {"query_id": query_id, "seat": seat,
                     "branches": shares, "asker_kv": asker_kv,
                     "answer": result.get("answer"),
                     "evidence": result.get("evidence"),
                     "fee_split": fee_split,
                     "grounding": grounding,
                     "survey_kin": [{"query_id": k["query_id"],
                                     "match": k["match"]}
                                    for k in kin],
                     "price_microusd": self.price}})
        return {"discharged": True, "query_id": query_id,
                "answer": result.get("answer"),
                "evidence": result.get("evidence"),
                "fee_split": fee_split,
                "grounding": grounding,
                "price_microusd": self.price}

    def block(self, act_id, query_id, seat, failed_predicate,
              detail):
        self.resident.submit_act({
            "act_id": act_id, "kind": "query_blocked",
            "summary": f"Query blocked: {failed_predicate}",
            "parties": [self.engine_kv, seat], "amount": 0,
            "refs": {"query_id": query_id, "seat": seat,
                     "failed_predicate": failed_predicate,
                     "detail": detail}})
        return {"discharged": False, "blocked": True,
                "query_id": query_id,
                "failed_predicate": failed_predicate}

    def replay(self):
        return self.resident.chain.replay()
