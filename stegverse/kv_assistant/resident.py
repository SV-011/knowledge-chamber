"""The KV AI Assistant resident — the actual capability, standing form.

GEN 02 of the KV AI Assistant (GEN 01 is the fleet service). The resident
is a state-transition capability: it is installed into a root by a
transition (INSTALL_CAPABILITY, ledgered), it stands there as its record,
and every use is a transition over that record. Nothing about it is a
demonstration: this module is the component the SDK ships.

Carried production grammar (GEN 01, byte-identical files in this package):
  chain.py    — the hash-chained ledger (canon, append, replay).
  service.py  — the production HTTP surface; `serve()` runs its handler
                against this resident's chain.

Capabilities standing in the resident:
  - Ingress: acts are receipted unconditionally and idempotently, with
    follow-ups held as state, readable at query time.
  - Transitions: a follow-up discharges only against evidence; a refused
    discharge is itself receipted.
  - The hop: a manifest states the route (InTr). send_hop delivers a
    manifested act to a peer resident; receive_hop is the destination
    side — it ledgers the payload act AND a hop receipt binding the
    manifest hash, the origin, and the payload pair, then returns the
    result packet. A transfer that does not pass resolves to a manifest
    defect or a hop failure; the hop issues no dispositions.
  - The watch: a standing capability of the resident. After every act
    transition, the watch recognizes the relative change and ledgers its
    recognition as a watch_event in the same ledger, bound to the
    triggering transition. The event is the recognition, produced when
    the transition happens — not a description composed later. Watch
    events are excluded from the watch's own delta domain (no regress);
    no non-watch change, no event.

State on disk (the resident root):
  kv_assistant_chain.jsonl  — the ledger (the resident is this record)
  standing.json             — the install-time projection
  resident.json             — identity (kv_id, capability, generation)
"""
import hashlib, json, os, secrets, sys, threading
from datetime import datetime, date
from zoneinfo import ZoneInfo

if __package__:
    from .chain import Chain
else:  # legacy flat bundle / direct entry
    from chain import Chain  # the carried production chain

TZ = ZoneInfo("America/Chicago")
CAPABILITY = "MyKV AI Assistant"
COMPONENT = "stegverse.kv_assistant"
GENERATION = "GEN 02"
CHAIN_FILE = "kv_assistant_chain.jsonl"


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def _now():
    return datetime.now(TZ).isoformat(timespec="seconds")


def _today():
    return datetime.now(TZ).date()


class ManifestDefect(Exception):
    """The manifested transfer does not pass: the manifest is wrong."""


class HopFailure(Exception):
    """The manifested transfer does not pass: the hop itself failed."""


class KVAssistantResident:
    def __init__(self, root):
        self.root = root
        with open(os.path.join(root, "resident.json")) as f:
            self.identity = json.load(f)
        self.kv_id = self.identity["kv_id"]
        self.chain = Chain(os.path.join(root, CHAIN_FILE))
        self._watch_seq = 0
        self._watch_anchor = "GENESIS"
        seen_watch = False
        for e in self.chain.entries:
            if e.get("kind") == "watch_event":
                seen_watch = True
                if e.get("delta_seqs"):
                    self._watch_seq = max(e["delta_seqs"])
                self._watch_anchor = e["to_anchor"]
        if not seen_watch and self.chain.entries:
            # baseline at load: history before the watch stood is not a delta
            self._watch_seq = self.chain.entries[-1]["seq"]
            self._watch_anchor = self.chain.entries[-1]["hash"]

    # ---------------------------------------------------------- install --
    @classmethod
    def install(cls, root, kv_id=None):
        """Installation is a transition: it ledgers INSTALL_CAPABILITY and
        leaves the capability standing in the root. Returns the resident."""
        os.makedirs(root, exist_ok=True)
        chain_path = os.path.join(root, CHAIN_FILE)
        if os.path.exists(chain_path) and os.path.getsize(chain_path) > 0:
            raise FileExistsError(f"resident already installed at {root}")
        kv_id = kv_id or ("KV-" + secrets.token_hex(4).upper())
        identity = {"capability": CAPABILITY, "component": COMPONENT,
                    "generation": GENERATION, "kv_id": kv_id}
        with open(os.path.join(root, "resident.json"), "w") as f:
            json.dump(identity, f, indent=2, sort_keys=True)
        chain = Chain(chain_path)
        source_dir = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(source_dir, "service.py"), "rb") as service_file:
            svc_hash = hashlib.sha256(service_file.read()).hexdigest()
        with open(os.path.join(source_dir, "chain.py"), "rb") as chain_file:
            chain_hash = hashlib.sha256(chain_file.read()).hexdigest()
        base = {"kind": "install_capability", "ts": _now(),
                "capability": CAPABILITY, "component": COMPONENT,
                "generation": GENERATION, "kv_id": kv_id,
                "apparatus_sha256": {"service.py": svc_hash, "chain.py": chain_hash}}
        a = chain.append({**base, "side": "assistant"})
        m = chain.append({**base, "side": "member"})
        standing = {**identity, "state": "INSTALLED",
                    "install_pair": {"assistant": a["hash"], "member": m["hash"]},
                    "chain_anchor": m["hash"], "entries": 2}
        with open(os.path.join(root, "standing.json"), "w") as f:
            json.dump(standing, f, indent=2, sort_keys=True)
        return cls(root)

    # ------------------------------------------------------------ watch --
    def _recognize(self, trigger_hash):
        """The watch: recognize the relative change since the last watch
        event and ledger the recognition as the event. Delta domain =
        non-watch entries only. Returns the event entry or None."""
        delta = [e for e in self.chain.entries
                 if e["seq"] > self._watch_seq and e.get("kind") != "watch_event"]
        if not delta:
            return None
        ev = self.chain.append({
            "kind": "watch_event", "side": "watch", "ts": _now(),
            "trigger": trigger_hash,
            "from_anchor": self._watch_anchor,
            "to_anchor": self.chain.entries[-1]["hash"],
            "delta_seqs": [e["seq"] for e in delta],
            "delta_kinds": [e["kind"] for e in delta],
            "delta_hashes": [e["hash"] for e in delta]})
        self._watch_seq = max(e["seq"] for e in delta)
        self._watch_anchor = ev["to_anchor"]
        return ev

    # --------------------------------------------------------- internal --
    def _append_pair(self, kind, payload):
        base = {"kind": kind, "ts": _now(), **payload}
        a = self.chain.append({**base, "side": "assistant"})
        m = self.chain.append({**base, "side": "member"})
        self._recognize(a["hash"])
        return a, m

    def _fold(self):
        receipts, followups = {}, {}
        for e in self.chain.entries:
            if e.get("side") != "assistant":
                continue
            if e["kind"] in ("receipt", "intr_hop"):
                receipts[e["act_id"]] = e
                for fu in e.get("followups", []):
                    followups[fu["fid"]] = {**fu, "act_id": e["act_id"], "status": "OPEN"}
            elif e["kind"] == "followup_discharge" and e["fid"] in followups:
                followups[e["fid"]]["status"] = "DISCHARGED"
                followups[e["fid"]]["discharged_ref"] = e.get("evidence_ref")
        return receipts, followups

    @staticmethod
    def _due_view(fu):
        v = dict(fu)
        if fu["kind"] == "date" and fu.get("due_date"):
            d = date.fromisoformat(fu["due_date"])
            v["days_until"] = (d - _today()).days
            v["due_state"] = "OVERDUE" if v["days_until"] < 0 else (
                "DUE_TODAY" if v["days_until"] == 0 else "UPCOMING")
        else:
            v["due_state"] = "ON_TRANSITION" if fu["kind"] == "transition" else "AWAITING_ACT"
        return v

    # ---------------------------------------------------------- ingress --
    def submit_act(self, act):
        """Unconditional, idempotent ingress (the GEN 01 grammar)."""
        receipts, followups = self._fold()
        act_id = act.get("act_id")
        if not act_id:
            raise ValueError("act_id required")
        if act_id in receipts:
            return {"act_id": act_id, "idempotent_replay": True, "receipt": receipts[act_id]}
        fus = []
        for fu in act.get("followups", []):
            fid = "FU-%06d-%s" % (len(followups) + len(fus) + 1, secrets.token_hex(4).upper())
            fus.append({"fid": fid, "label": fu["label"], "kind": fu["kind"],
                        "due_date": fu.get("due_date"), "condition": fu.get("condition")})
        payload = {"act_id": act_id, "act_kind": act.get("kind"),
                   "summary": act.get("summary"), "parties": act.get("parties"),
                   "amount": act.get("amount"), "refs": act.get("refs", {}),
                   "followups": fus}
        a, m = self._append_pair("receipt", payload)
        return {"act_id": act_id, "idempotent_replay": False,
                "pair": {"assistant": a["hash"], "member": m["hash"]}, "followups": fus}

    def discharge(self, fid, evidence_ref):
        _, followups = self._fold()
        fu = followups.get(fid)
        if not fu or fu["status"] != "OPEN":
            self._append_pair("followup_discharge_refused",
                              {"fid": fid, "reason": "not_open"})
            return {"fid": fid, "status": "REFUSED", "reason": "not_open"}
        a, m = self._append_pair("followup_discharge",
                                 {"fid": fid, "act_id": fu["act_id"],
                                  "evidence_ref": evidence_ref})
        return {"fid": fid, "status": "DISCHARGED",
                "pair": {"assistant": a["hash"], "member": m["hash"]}}

    # -------------------------------------------------------------- hop --
    def receive_hop(self, manifest, act):
        """Destination side. The route must resolve to THIS resident;
        the payload act and the hop receipt are ledgered here."""
        route = manifest.get("route", {})
        if route.get("to") != self.kv_id:
            raise ManifestDefect(
                f"route.to {route.get('to')!r} does not resolve to this resident {self.kv_id!r}")
        if manifest.get("act_id") != act.get("act_id"):
            raise ManifestDefect("manifest act_id does not match the carried act")
        h_m = hashlib.sha256(canon(manifest)).hexdigest()
        act = {**act, "refs": {**act.get("refs", {}),
                               "intr_manifest_sha256": h_m,
                               "intr_origin": route.get("from"),
                               "hop_id": manifest.get("hop_id")}}
        payload = self.submit_act(act)
        hop_id = manifest.get("hop_id")
        a, m = self._append_pair("intr_hop", {
            "act_id": hop_id, "summary": "InTr hop receipt: manifested transfer "
            "arrived and was ledgered at destination",
            "refs": {"manifest_sha256": h_m, "origin": route.get("from"),
                     "payload_act": act["act_id"], "payload_pair": payload.get("pair")}})
        _, rep = self.replay()
        return {"hop_id": hop_id, "payload": payload,
                "hop_pair": {"assistant": a["hash"], "member": m["hash"]},
                "destination": self.kv_id, "destination_anchor": rep["terminal_anchor"]}

    def send_hop(self, peer, act, profile="kv-assistant-ingress/v1", dest_kv_id=None):
        """Origin side. `peer` is another KVAssistantResident (in-process
        carrier) or a base URL of a standing resident (HTTP carrier, with
        dest_kv_id stated — a manifest states its route). The transfer
        either passes or raises ManifestDefect / HopFailure; on a pass,
        the return is ledgered here."""
        hop_id = "HOP-" + secrets.token_hex(4).upper()
        manifest = {"schema": "stegverse.intr-transfer-manifest/v0.1",
                    "route": {"from": self.kv_id,
                              "to": dest_kv_id or getattr(peer, "kv_id", None)},
                    "act_id": act.get("act_id"), "profile": profile, "hop_id": hop_id}
        if not manifest["route"]["to"]:
            raise ManifestDefect("manifest does not state a destination")
        if isinstance(peer, KVAssistantResident):
            manifest["route"]["to"] = peer.kv_id
            try:
                result = peer.receive_hop(manifest, act)
            except ManifestDefect:
                raise
            except Exception as e:
                raise HopFailure(str(e))
        else:
            result = self._send_hop_http(peer, manifest, act)
        a, m = self._append_pair("intr_hop_return", {
            "act_id": hop_id + "-RETURN", "summary": "Hop result returned to origin",
            "refs": {"manifest_sha256": hashlib.sha256(canon(manifest)).hexdigest(),
                     "destination_pair": result["payload"].get("pair"),
                     "hop_pair": result["hop_pair"],
                     "destination_anchor": result["destination_anchor"]}})
        return {"manifest": manifest, "result": result,
                "return_pair": {"assistant": a["hash"], "member": m["hash"]}}

    def _send_hop_http(self, base_url, manifest, act):
        import urllib.request, urllib.error
        body = json.dumps({"manifest": manifest, "act": act}).encode()
        req = urllib.request.Request(base_url.rstrip("/") + "/hop", data=body,
                                     method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")
            if e.code == 422:
                raise ManifestDefect(detail)
            raise HopFailure(f"HTTP {e.code}: {detail}")
        except Exception as e:
            raise HopFailure(str(e))

    # ------------------------------------------------------------ views --
    def open_view(self):
        _, followups = self._fold()
        open_fu = [self._due_view(f) for f in followups.values() if f["status"] == "OPEN"]
        open_fu.sort(key=lambda f: (f.get("due_date") or "9999", f["fid"]))
        return {"open_followups": open_fu, "count": len(open_fu), "as_of": _now()}

    def state_view(self):
        receipts, followups = self._fold()
        open_fu = [self._due_view(f) for f in followups.values() if f["status"] == "OPEN"]
        return {"receipts": len(receipts),
                "followups_open": len(open_fu),
                "followups_discharged": sum(1 for f in followups.values()
                                             if f["status"] == "DISCHARGED"),
                "watch_events": sum(1 for e in self.chain.entries
                                    if e.get("kind") == "watch_event"),
                "chain": self.chain.replay(), "as_of": _now()}

    def replay(self):
        return None, self.chain.replay()

    # ------------------------------------------------------------ serve --
    def serve(self, port=8809):
        """Stand the resident up over HTTP: the production GEN 01 surface
        (service.py, carried byte-identical) bound to this resident's
        chain, plus POST /hop for manifested transfers."""
        import importlib.util
        pkg_dir = os.path.dirname(os.path.abspath(__file__))
        if "chain" not in sys.modules:
            spec_c = importlib.util.spec_from_file_location(
                "chain", os.path.join(pkg_dir, "chain.py"))
            mod_c = importlib.util.module_from_spec(spec_c)
            spec_c.loader.exec_module(mod_c)
            sys.modules["chain"] = mod_c
        os.environ["KVA_STATE"] = self.root  # the surface's state IS this root
        spec = importlib.util.spec_from_file_location(
            "kva_service_surface", os.path.join(pkg_dir, "service.py"))
        svc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(svc)
        svc.chain = self.chain  # the surface serves THIS resident's ledger
        resident = self
        from http.server import HTTPServer
        import re as _re

        class H(svc.H):
            def _send(self, code, obj):
                # The watch is part of the transition, not an afterthought:
                # on any POST, recognition is ledgered BEFORE the response
                # leaves, so the event and the answer describe one state.
                if self.command == "POST" and resident.chain.entries:
                    resident._recognize(resident.chain.entries[-1]["hash"])
                return super()._send(code, obj)

            def do_POST(self):
                if self.path == "/hop":
                    b = self._body()
                    try:
                        result = resident.receive_hop(b.get("manifest", {}),
                                                      b.get("act", {}))
                    except ManifestDefect as e:
                        return self._send(422, {"error": "manifest_defect",
                                                "detail": str(e)})
                    except Exception as e:
                        return self._send(500, {"error": "hop_failure",
                                                "detail": str(e)})
                    return self._send(201, result)
                return super().do_POST()
        srv = HTTPServer(("127.0.0.1", port), H)
        return srv
