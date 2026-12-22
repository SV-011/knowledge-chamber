"""chamber.py — the Knowledge Chamber (Build Lanes V2).

The Knowledge Chamber is where EOS calls home (Rigel, 2026-12-02).
Its purpose is recognizable: it is the lifecycle of a piece of
knowledge. A question that cannot be answered from what stands
determined is an OPEN MATTER; contributions and evidence file against
it as POSITIONS; a DETERMINATION settles it into what is known. EOS
answers from the chamber's determinations and can name what is still
open — an unanswered question is a matter on the docket, never a
dead end. The ecosystem's standing instance is the Sandbox (SV-011);
any KV that installs the capability hosts a chamber of its own.

A chamber is a determination surface, not a runtime. What stands is
the chamber's record: matters opened, positions filed, determinations
made, each as a receipt pair on the chamber KV's chain. A deliberation
session is ephemeral — a Chamber object is born when a matter needs
it, derives every standing from the chain at query time, and can die
the moment its act is receipted. Nothing is held in memory; a fresh
instance over the same root sees the identical docket.

Grammar (state transitions only; governance binds after input):
  matter_opened    opens a matter on the docket
  position_filed   a party's position on an OPEN matter
  determination    settles an OPEN matter; requires named
                   basis_refs in every case (no_basis on an empty
                   basis, with or without positions standing); a
                   basis made only of the matter's own
                   operational-exception positions is refused
                   operational_basis_only (operational authority is
                   not evidence); a determination on the record alone
                   is named as such
  deliberation_refused  a refused act, receipted with its reason:
                   matter_exists / unknown_matter / already_determined
                   / no_basis / operational_basis_only

The chamber bundle is the lane-engine bundle plus this file; it lands
and proves the same way (land_chamber / prove_chamber), and a session
is instantiated FROM the landed copy (instantiate_chamber), so the
chamber that deliberates is the copy that landed.
"""
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import types
import uuid

if __package__:
    from .resident import KVAssistantResident
else:  # legacy flat bundle / direct entry
    from resident import KVAssistantResident

CHAMBER_BUNDLE_FILES = ("lane_engine.py", "resident.py", "chain.py",
                        "service.py", "chamber.py", "ratings.py",
                        "labels.py", "artkv.py", "reviewer.py",
                        "local_lane.py", "eos_app.py")
REFUSALS = ("matter_exists", "unknown_matter", "already_determined",
            "no_basis", "no_prior_survey", "operational_basis_only")

# A matter opened for deliberation and resolution carries this
# marker in its scope. Such a matter cannot be determined until a
# prior-attempts survey stands on it (Rigel, 2026-12-02:
# deliberation and resolution must include previous attempts at
# fixing the same and similar issues, so the issue doesn't become
# a circular issue).
DELIBERATION_MARKER = "deliberation and resolution"


def _file_sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def chamber_bundle_manifest(base_dir=None):
    base = base_dir or os.path.dirname(os.path.abspath(__file__))
    files = {}
    for name in CHAMBER_BUNDLE_FILES:
        p = os.path.join(base, name)
        files[name] = {"sha256": _file_sha(p),
                       "bytes": os.path.getsize(p)}
    return {"bundle": "knowledge-chamber", "files": files}


def land_chamber(site_dir, base_dir=None):
    """Copy the chamber bundle to a landing site and write its
    manifest there. The site proves itself against this manifest."""
    os.makedirs(site_dir, exist_ok=True)
    base = base_dir or os.path.dirname(os.path.abspath(__file__))
    for name in CHAMBER_BUNDLE_FILES:
        shutil.copyfile(os.path.join(base, name),
                        os.path.join(site_dir, name))
    manifest = chamber_bundle_manifest(base)
    with open(os.path.join(site_dir, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
    return manifest


def prove_chamber(site_dir):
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


def instantiate_chamber(site_dir, root, **kw):
    """Instantiate the chamber FROM a landed site: the module is
    loaded from the site's own chamber.py, so the chamber that
    deliberates is the copy that landed, born by the act that needs
    it, holding no runtime between acts."""
    # Give the landed directory its own package namespace so relative
    # imports cannot silently resolve resident/chain from the caller.
    # Unique per act; remove only this namespace when construction ends.
    name = "_chamber_landed_" + uuid.uuid4().hex
    package = types.ModuleType(name)
    package.__path__ = [os.path.abspath(site_dir)]
    package.__package__ = name
    sys.modules[name] = package
    try:
        spec = importlib.util.spec_from_file_location(
            name + ".chamber", os.path.join(site_dir, "chamber.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        return mod.Chamber(root, **kw)
    finally:
        for key in tuple(sys.modules):
            if key == name or key.startswith(name + "."):
                sys.modules.pop(key, None)


class Chamber:
    """A deliberation session over a chamber record. The session is
    the ephemeral part; the record is what stands."""

    def __init__(self, root, chamber_kv="Sandbox"):
        if os.path.exists(os.path.join(root, "resident.json")):
            self.resident = KVAssistantResident(root)
        else:
            self.resident = KVAssistantResident.install(
                root, kv_id=chamber_kv)
        self.kv_id = self.resident.kv_id

    # ------------------------------------------------------- folding --
    def _matters(self):
        """Fold the chain (assistant side) into the docket. Standing
        is derived here, at query time, never stored."""
        matters = {}
        for e in self.resident.chain.entries:
            if e.get("side") != "assistant":
                continue
            kind = e.get("kind")
            mid = e.get("matter_id")
            if kind == "matter_opened":
                matters[mid] = {
                    "matter_id": mid, "question": e.get("question"),
                    "scope": e.get("scope"), "opened_by": e.get("opened_by"),
                    "state": "OPEN", "positions": [],
                    "determination": None, "opened_seq": e["seq"]}
            elif kind == "position_filed" and mid in matters:
                matters[mid]["positions"].append({
                    "act_id": e.get("act_id"),
                    "party": e.get("party"), "position": e.get("position"),
                    "refs": e.get("refs", []), "tag": e.get("tag"),
                    "seq": e["seq"]})
            elif kind == "determination" and mid in matters:
                matters[mid]["state"] = "DETERMINED"
                matters[mid]["determination"] = {
                    "outcome": e.get("outcome"),
                    "basis_refs": e.get("basis_refs", []),
                    "determined_by": e.get("determined_by"),
                    "on_record_alone": e.get("on_record_alone", False),
                    "seq": e["seq"]}
        return matters

    def docket(self):
        """The chamber's standing, derived at query time."""
        matters = self._matters()
        return {"chamber_kv": self.kv_id,
                "matters": [matters[k] for k in
                            sorted(matters, key=lambda k:
                                   matters[k]["opened_seq"])],
                "open": sum(1 for m in matters.values()
                            if m["state"] == "OPEN"),
                "determined": sum(1 for m in matters.values()
                                  if m["state"] == "DETERMINED")}

    def matter(self, matter_id):
        return self._matters().get(matter_id)

    # ---------------------------------------------------------- acts --
    def _refuse(self, act_id, matter_id, reason, by):
        assert reason in REFUSALS
        self.resident._append_pair("deliberation_refused", {
            "act_id": act_id, "matter_id": matter_id,
            "reason": reason, "party": by})
        return {"verdict": "REFUSED", "reason": reason,
                "matter_id": matter_id}

    def open_matter(self, act_id, matter_id, question, scope,
                    opened_by):
        if matter_id in self._matters():
            return self._refuse(act_id, matter_id, "matter_exists",
                                opened_by)
        self.resident._append_pair("matter_opened", {
            "act_id": act_id, "matter_id": matter_id,
            "question": question, "scope": scope,
            "opened_by": opened_by})
        return {"verdict": "OPEN", "matter_id": matter_id}

    def file_position(self, act_id, matter_id, party, position,
                      refs=(), tag=None):
        m = self.matter(matter_id)
        if m is None:
            return self._refuse(act_id, matter_id, "unknown_matter",
                                party)
        if m["state"] != "OPEN":
            return self._refuse(act_id, matter_id,
                                "already_determined", party)
        self.resident._append_pair("position_filed", {
            "act_id": act_id, "matter_id": matter_id, "party": party,
            "position": position, "refs": list(refs), "tag": tag})
        return {"verdict": "FILED", "matter_id": matter_id,
                "positions": len(m["positions"]) + 1}

    def determine(self, act_id, matter_id, outcome, determined_by,
                  basis_refs=()):
        m = self.matter(matter_id)
        if m is None:
            return self._refuse(act_id, matter_id, "unknown_matter",
                                determined_by)
        if m["state"] != "OPEN":
            return self._refuse(act_id, matter_id,
                                "already_determined", determined_by)
        if DELIBERATION_MARKER in (m["scope"] or "") and not any(
                p.get("tag") == "prior_attempts"
                for p in m["positions"]):
            return self._refuse(act_id, matter_id, "no_prior_survey",
                                determined_by)
        # Evidence predicate (Tn+1 cure, 2026-12-19, Part 7 Test 2
        # finding): a determination must NAME its basis in every
        # case. An empty basis is refused no_basis whether or not
        # positions stand on the matter -- operational authority
        # alone never moves a state. And a basis made only of this
        # matter's own operational-exception positions is refused
        # operational_basis_only: an operational exception is an act
        # of operational authority, never evidence; citing it as the
        # whole basis would let it silently become an approval.
        if not basis_refs:
            return self._refuse(act_id, matter_id, "no_basis",
                                determined_by)
        by_act = {p.get("act_id"): p for p in m["positions"]}
        resolved = [by_act[r] for r in basis_refs if r in by_act]
        named = [r for r in basis_refs if r not in by_act]
        if resolved and not named and all(
                p.get("tag") == "operational_exception"
                for p in resolved):
            return self._refuse(act_id, matter_id,
                                "operational_basis_only", determined_by)
        on_record_alone = not m["positions"]
        self.resident._append_pair("determination", {
            "act_id": act_id, "matter_id": matter_id,
            "outcome": outcome, "determined_by": determined_by,
            "basis_refs": list(basis_refs),
            "on_record_alone": on_record_alone})
        return {"verdict": "DETERMINED", "matter_id": matter_id,
                "on_record_alone": on_record_alone}

    # -------------------------------------------------------- proofs --
    def replay(self):
        return self.resident.replay()
