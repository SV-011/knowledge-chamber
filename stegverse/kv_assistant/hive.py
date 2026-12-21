"""Lane Hive derivation, first form (SPEC__LANE__HIVE__01).

The hive is a derivation, not a workspace: this module reads four inputs at
query time (KV projections, the work queue, the Sandbox docket, monitored
surfaces) and folds them into a four-section diff. It stores nothing, writes
nothing to any chain, and keeps no state between runs. Its only product is
the state document a run chooses to file.

Collectors return pins (each input's head, exactly) alongside the folded
data, so a filed state is recomputable from its pins. A collector that
cannot read its input returns the failed predicate in place of the data;
the derive step carries it onto the face of the state rather than
substituting an assumption.
"""

import json
import os
import subprocess
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stegverse.kv_assistant.chamber import Chamber  # noqa: E402
from stegverse.kv_assistant.resident import KVAssistantResident  # noqa: E402

LANES = [
    "Claude", "Coordination", "CODEX", "ChatGPT", "Gemini", "ClaudeCode",
    "ClaudeChat", "Vibe", "Perplexity", "Kimi", "MicrosoftCopilot", "Grok",
    "Mistral",
]

# Party strings in the chamber record encode authorship and carriage in
# their text. Normalization reads the string's opening, which is where the
# record puts the author; a carried position names its author first and its
# carrier after. This is a reading of the record's own grammar, stated on
# the face of every state the module produces.
_PARTY_RULES = [
    ("ClaudeCode", ("ClaudeCode", "CC-A", "CC-B", "Claude Code",
                    "Claude Chat (CC-B)", "ClaudeCode CC-A",
                    "ClaudeCode CC-B")),
    ("CODEX", ("CODEX",)),
    ("ChatGPT", ("ChatGPT",)),
    ("Gemini", ("Gemini", "GEMINI")),
    ("Vibe", ("Vibe", "Mistral (Vibe)")),
    ("Perplexity", ("Perplexity",)),
    ("Kimi", ("Kimi", "KIMI")),
    ("Grok", ("Grok", "GROK")),
    ("Claude", ("Claude", "CLAUDE", "claude-lane", "Muse")),
    ("Coordination", ("COORDINATION", "coordinator seat (record)",
                      "coordinator (", "coordinator seat (proposer")),
    ("Principal", ("Rigel",)),
]


def lane_of_party(party):
    for lane, prefixes in _PARTY_RULES:
        for prefix in prefixes:
            if party.startswith(prefix):
                return lane
    return None


def lane_of_text(text):
    """Attribution inside a determination's determined_by string, whose
    grammar differs from a position party string (it may open with a
    carriage marker). Substring read, in the same priority order."""
    if not text:
        return None
    for marker, lane in (("CC-A", "ClaudeCode"), ("CC-B", "ClaudeCode"),
                         ("ClaudeCode", "ClaudeCode"), ("CODEX", "CODEX"),
                         ("ChatGPT", "ChatGPT"), ("Gemini", "Gemini"),
                         ("Vibe", "Vibe"), ("Perplexity", "Perplexity"),
                         ("Kimi", "Kimi"), ("Grok", "Grok"),
                         ("Claude", "Claude")):
        if marker in text:
            return lane
    return None


def subseat_of_party(party):
    if "CC-A" in party:
        return "CC-A"
    if "CC-B" in party:
        return "CC-B"
    return None


# ------------------------------------------------------------- chamber --

def collect_chamber(root):
    ch = Chamber(root)
    _, verdict = ch.replay()
    docket = ch.docket()
    matters = []
    determinations = []
    lane_latest = {}
    lane_matters = {lane: set() for lane in LANES}
    for m in docket["matters"]:
        parties = {}
        for p in m["positions"]:
            lane = lane_of_party(p["party"])
            if lane in LANES:
                lane_matters[lane].add(m["matter_id"])
                if lane not in lane_latest or p["seq"] > lane_latest[lane][0]:
                    lane_latest[lane] = (p["seq"], m["matter_id"])
                sub = subseat_of_party(p["party"])
                key = (lane, sub)
                parties[key] = max(parties.get(key, 0), p["seq"])
            parties.setdefault(("party", p["party"]), p["seq"])
        det = m.get("determination")
        if det:
            determinations.append({
                "matter_id": m["matter_id"],
                "seq": det.get("seq"),
                "determined_by": det.get("determined_by"),
                "determined_lane": lane_of_text(det.get("determined_by") or ""),
            })
        matters.append({
            "matter_id": m["matter_id"],
            "state": m["state"],
            "opened_by": m["opened_by"],
            "opened_seq": m.get("opened_seq"),
            "positions": len(m["positions"]),
            "lanes_holding": sorted({lane_of_party(p["party"])
                                     for p in m["positions"]} - {None}),
        })
    determinations.sort(key=lambda d: d["seq"] or 0)
    lane_det_latest = {}
    for d in determinations:
        lane = d["determined_lane"]
        if lane in LANES and (lane not in lane_det_latest
                              or (d["seq"] or 0) > lane_det_latest[lane][0]):
            lane_det_latest[lane] = (d["seq"], d["matter_id"])
    return {
        "pin": {"entries": verdict["entries"],
                "terminal_anchor": verdict["terminal_anchor"],
                "replay_verdict": verdict["verdict"]},
        "matters": matters,
        "determinations": determinations,
        "lane_latest": {k: {"seq": v[0], "matter_id": v[1]}
                        for k, v in lane_latest.items()},
        "lane_det_latest": {k: {"seq": v[0], "matter_id": v[1]}
                            for k, v in lane_det_latest.items()},
        "lane_matters": {k: sorted(v) for k, v in lane_matters.items()},
        "open_matters": [m for m in matters if m["state"] == "OPEN"],
    }


# ---------------------------------------------------------- projections --

def _fold_resident(root):
    r = KVAssistantResident(root)
    state = r.state_view()
    openv = r.open_view()
    return {
        "kv_id": r.kv_id,
        "chain_entries": state["chain"]["entries"],
        "terminal_anchor": state["chain"]["terminal_anchor"],
        "chain_verdict": state["chain"]["verdict"],
        "receipts": state["receipts"],
        "followups_open": state["followups_open"],
        "followups_discharged": state["followups_discharged"],
        "open_followups": [
            {"fid": fu["fid"], "kind": fu["kind"], "label": fu["label"],
             "condition": fu["condition"], "status": fu["status"],
             "due_state": fu["due_state"]}
            for fu in openv["open_followups"]
        ],
    }


def collect_projections(local_kv_root, suite_inputs_dir, suite_census):
    """Per lane: DERIVED (resident fold), SUITE_GRADE (suite stands, no
    resident chain reachable), or UNEXERCISED with the missing input."""
    out = {}
    census = suite_census.get("lane_suites", {})
    for lane in LANES:
        if lane == "Claude" and local_kv_root:
            try:
                fold = _fold_resident(local_kv_root)
                out[lane] = {"grade": "DERIVED", "source": "local resident root",
                             **fold}
                continue
            except Exception as e:  # noqa: BLE001
                out[lane] = {"grade": "UNEXERCISED",
                             "missing_input": f"local resident fold failed: {e}"}
                continue
        sub = os.path.join(suite_inputs_dir, lane.lower())
        if os.path.isfile(os.path.join(sub, "kv_assistant_chain.jsonl")):
            try:
                fold = _fold_resident(sub)
                out[lane] = {"grade": "DERIVED",
                             "source": "resident chain carried in the lane KV suite",
                             **fold}
                continue
            except Exception as e:  # noqa: BLE001
                out[lane] = {"grade": "UNEXERCISED",
                             "missing_input": f"suite resident fold failed: {e}"}
                continue
        if lane in census:
            c = census[lane]
            out[lane] = {
                "grade": "SUITE_GRADE",
                "folder_id": c["folder_id"], "folder_name": c["folder_name"],
                "members": c["members"],
                "missing_input": ("the assembled resident chain "
                                  "(resident.json and kv_assistant_chain.jsonl) "
                                  "is not in the suite and no resident root for "
                                  "the lane is reachable from this seat"),
            }
            continue
        out[lane] = {
            "grade": "UNEXERCISED",
            "missing_input": ("no KV suite folder for the lane in the "
                              "ecosystem Drive coordination folder and no "
                              "resident root reachable from this seat"),
        }
    return out


# ---------------------------------------------------------------- queue --

def collect_queue(snapshot_path):
    with open(snapshot_path) as f:
        snap = json.load(f)
    return {
        "pin": {"tail_comment_id": snap["tail_comment_id"],
                "comment_count": snap["comment_count"],
                "tail_created_at": snap["tail_created_at"],
                "window_first_comment_id": snap["read_window"]["first_comment_id"],
                "window_first_created_at": snap["read_window"]["first_created_at"]},
        "lane_latest": snap.get("lane_latest_in_window", {}),
        "lanes_absent": snap.get("lanes_absent_from_window", []),
        "named_items": snap.get("named_items", []),
    }


def collect_registry(url):
    try:
        with urllib.request.urlopen(url, timeout=30) as resp:
            reg = json.loads(resp.read().decode("utf-8"))
        task_ids = []
        for t in reg.get("tasks", []):
            for key in ("id", "task_id", "name"):
                if t.get(key):
                    task_ids.append(str(t[key]))
                    break
        return {"pin": {"generation": reg.get("generation"),
                        "tasks": len(reg.get("tasks", []))},
                "task_ids": task_ids}
    except Exception as e:  # noqa: BLE001
        return {"failed_predicate": f"registry read failed: {e}",
                "pin": {"generation": None, "tasks": None}, "task_ids": []}


# ---------------------------------------------------------------- fleet --

def _systemctl(*args):
    try:
        return subprocess.run(["systemctl", *args], capture_output=True,
                              text=True, timeout=15).stdout.strip()
    except Exception as e:  # noqa: BLE001
        return f"unreadable: {e}"


def collect_fleet(state_path):
    with open(state_path) as f:
        s = json.load(f)
    not_ok = {}
    for name, svc in (s.get("services") or {}).items():
        if isinstance(svc, dict) and not svc.get("ok"):
            not_ok[name] = {"mode": svc.get("mode"), "active": svc.get("active"),
                            "outcome": (s.get("outcomes") or {}).get(name)
                            if isinstance(s.get("outcomes"), dict) else None}
    outcomes = s.get("outcomes") or {}
    for name, svc in not_ok.items():
        svc["outcome"] = outcomes.get(name)
    direct = {}
    if "machine-economy-tunnel" in not_ok:
        direct["machine-economy-tunnel"] = {
            "is_active": _systemctl("is-active", "machine-economy-tunnel.service"),
            "n_restarts": _systemctl("show", "machine-economy-tunnel.service",
                                     "-p", "NRestarts", "--value"),
        }
    if "specimen-seller" in not_ok:
        listener = subprocess.run(["ss", "-ltn"], capture_output=True,
                                  text=True, timeout=15).stdout
        direct["specimen-seller"] = {
            "unit": _systemctl("is-active", "specimen-seller.service"),
            "tcp_8898_listening": ":8898" in listener,
        }
    return {
        "pin": {"state_ts": s.get("ts"), "fleet_ok": s.get("fleet_ok"),
                "mode": s.get("mode")},
        "not_ok_services": not_ok,
        "direct_verification": direct,
        "replay_checks": s.get("replay_checks") or {},
        "probes_failed": [p for p in (s.get("public_probes") or [])
                          if not p.get("ok")],
    }


# --------------------------------------------------------------- derive --

def derive(chamber, projections, queue, registry, fleet):
    dets = chamber["determinations"]
    open_ids = [m["matter_id"] for m in chamber["open_matters"]]

    primary = {}
    for lane in LANES:
        latest = chamber["lane_latest"].get(lane)
        det_latest = chamber["lane_det_latest"].get(lane)
        # A lane's chamber currency is set by its latest act of either
        # kind: a position it authored, or a determination it authored.
        # A determination the lane itself authored is absorbed by
        # construction and never counts against it.
        currency_seq = max(
            [x["seq"] for x in (latest, det_latest) if x] or [None])
        if currency_seq is not None:
            unabsorbed = [d for d in dets
                          if (d["seq"] or 0) > currency_seq
                          and d["determined_lane"] != lane]
            chamber_leg = {
                "latest_authored_seq": latest["seq"] if latest else None,
                "latest_matter": latest["matter_id"] if latest else None,
                "latest_determination_seq": det_latest["seq"] if det_latest else None,
                "latest_determination_matter": det_latest["matter_id"] if det_latest else None,
                "currency_seq": currency_seq,
                "determinations_not_absorbed": unabsorbed,
            }
        else:
            chamber_leg = {
                "latest_authored_seq": None,
                "latest_determination_seq": None,
                "currency_seq": None,
                "determinations_not_absorbed": dets,
                "note": "no authored chamber record under the lane's name",
            }
        held = set(chamber["lane_matters"].get(lane, []))
        queue_leg = queue["lane_latest"].get(lane)
        proj = projections[lane]
        if (proj["grade"] == "UNEXERCISED" and currency_seq is None
                and queue_leg is None):
            verdict = "UNEXERCISED"
        elif chamber_leg["determinations_not_absorbed"]:
            verdict = "BEHIND"
        else:
            verdict = "CURRENT"
        primary[lane] = {
            "verdict": verdict,
            "projection": proj,
            "chamber_leg": chamber_leg,
            "queue_leg": queue_leg,
            "open_matters_without_position": [m for m in open_ids
                                              if m not in held],
        }

    # Section 2: projection by queue.
    queue_text = json.dumps(queue["named_items"]) + json.dumps(queue["lane_latest"])
    proj_queue = []
    for lane in LANES:
        proj = projections[lane]
        if proj["grade"] == "DERIVED":
            for fu in proj["open_followups"]:
                proj_queue.append({
                    "lane": lane, "fid": fu["fid"], "kind": fu["kind"],
                    "label": fu["label"], "condition": fu["condition"],
                    "reflected_in_queue_window": fu["fid"] in queue_text,
                })
    queue_items_unreflected = []
    for item in queue["named_items"]:
        reflected = []
        for lane in LANES:
            proj = projections[lane]
            if proj["grade"] == "DERIVED":
                for fu in proj["open_followups"]:
                    if str(item["id"]) in (fu["label"] + fu["condition"]):
                        reflected.append(lane)
        queue_items_unreflected.append({**item, "reflected_in_projections": reflected})

    # Section 3: queue by sandbox.
    queue_sandbox = {"open_matters": []}
    for m in chamber["open_matters"]:
        queue_ref = any(m["matter_id"] in json.dumps(it)
                        for it in queue["named_items"])
        queue_sandbox["open_matters"].append({
            **m, "named_in_queue_window": queue_ref,
        })
    det_reflected = {}
    window_text = queue_text + json.dumps(queue["lanes_absent"])
    for d in dets:
        det_reflected[d["matter_id"]] = d["matter_id"] in window_text
    queue_sandbox["determinations_reflected_in_queue_window"] = det_reflected
    queue_sandbox["registry"] = {
        "generation": registry["pin"]["generation"],
        "reseat_task_in_registry": any("RESEAT" in t
                                       for t in registry["task_ids"]),
        "failed_predicate": registry.get("failed_predicate"),
    }

    # Section 4: record by live.
    record_text = json.dumps(chamber["matters"]) + queue_text
    record_live = {}
    for name, svc in fleet["not_ok_services"].items():
        record_live[name] = {
            **svc,
            "direct": fleet["direct_verification"].get(name),
            "accounted_in_record": (name in record_text
                                    or name.replace("-", "_") in record_text),
        }

    return {
        "pins": {
            "chamber": chamber["pin"],
            "queue": queue["pin"],
            "registry": registry["pin"],
            "fleet": fleet["pin"],
            "projections": {
                lane: ({"chain_entries": p.get("chain_entries"),
                        "terminal_anchor": p.get("terminal_anchor"),
                        "grade": p["grade"]}
                       if p["grade"] == "DERIVED" else
                       {"grade": p["grade"],
                        "folder_id": p.get("folder_id")})
                for lane, p in projections.items()
            },
        },
        "primary_diff": primary,
        "projection_queue": {"projection_followups": proj_queue,
                             "queue_items": queue_items_unreflected},
        "queue_sandbox": queue_sandbox,
        "record_live": {"services": record_live,
                        "replay_checks": fleet["replay_checks"],
                        "probes_failed": fleet["probes_failed"]},
    }


# --------------------------------------------------------------- render --

def _det_line(d):
    return f"{d['matter_id']} (determination seq {d['seq']})"


def render_markdown(state, run_note, state_label="01"):
    title_qualifier = "FIRST DETERMINED STATE" if state_label == "01" else "DETERMINED STATE"
    pins = state["pins"]
    L = []
    L.append(f"# HIVE STATE {state_label}: {title_qualifier} OF THE LANE HIVE")
    L.append("")
    L.append(f"Instrument: HIVE__STATE__{state_label}, derived under SPEC__LANE__HIVE__01.")
    L.append(f"Run: {run_note}")
    L.append("")
    L.append("## Pinned inputs")
    L.append("")
    c = pins["chamber"]
    L.append(f"- Sandbox (Knowledge Chamber): {c['entries']} entries, terminal anchor {c['terminal_anchor']}, replay {c['replay_verdict']}.")
    q = pins["queue"]
    L.append(f"- Work queue (StegVerse-Labs/.github #3507): tail comment {q['tail_comment_id']} at {q['tail_created_at']}, {q['comment_count']} comments; per-lane currency read from the window opening at comment {q['window_first_comment_id']} ({q['window_first_created_at']}).")
    r = pins["registry"]
    L.append(f"- Canonical registry: generation {r['generation']}, {r['tasks']} tasks.")
    f = pins["fleet"]
    L.append(f"- Monitored surfaces (fleet-restore state): timestamp {f['state_ts']}, mode {f['mode']}, fleet_ok {f['fleet_ok']}; named failures re-verified directly in the run.")
    L.append("- KV projections, per lane (grade and head):")
    for lane in LANES:
        p = pins["projections"][lane]
        if p["grade"] == "DERIVED":
            L.append(f"  - {lane}: DERIVED, {p['chain_entries']} entries, terminal anchor {p['terminal_anchor']}.")
        elif p["grade"] == "SUITE_GRADE":
            L.append(f"  - {lane}: SUITE GRADE, suite folder {p['folder_id']}; resident fold not derivable (see primary diff).")
        else:
            L.append(f"  - {lane}: UNEXERCISED (see primary diff for the missing input).")
    L.append("")
    L.append("Inherited bound (spec section 7): the Sandbox input is workspace-hosted on the coordinator VM until the chamber offload discharges under TICKET-001. This state's Sandbox leg is exactly as current as that host. The other three inputs carry no such dependency.")
    L.append("")
    L.append("## Section 1: Primary diff")
    L.append("")
    L.append("Currency is read per surface and never averaged. BEHIND names determinations landed after the lane's latest authored chamber record. UNEXERCISED names a lane no input could read in this run, with the missing input stated; it is a statement about the derivation's inputs, not a grade of the lane.")
    L.append("")
    for lane in LANES:
        row = state["primary_diff"][lane]
        L.append(f"### {lane}: {row['verdict']}")
        proj = row["projection"]
        if proj["grade"] == "DERIVED":
            L.append(f"- Projection: DERIVED from {proj['source']}. KV chain {proj['chain_entries']} entries, verdict {proj['chain_verdict']}, terminal anchor {proj['terminal_anchor']}; receipts {proj['receipts']}, follow-ups open {proj['followups_open']}, discharged {proj['followups_discharged']}.")
        elif proj["grade"] == "SUITE_GRADE":
            L.append(f"- Projection: SUITE GRADE. Suite {proj['folder_name']} (Drive {proj['folder_id']}, {proj['members']} members) stands in the coordination folder. Missing input: {proj['missing_input']}")
        else:
            L.append(f"- Projection: UNEXERCISED. Missing input: {proj['missing_input']}")
        leg = row["chamber_leg"]
        if leg["currency_seq"] is not None:
            parts = []
            if leg["latest_authored_seq"] is not None:
                parts.append(f"latest authored position at seq {leg['latest_authored_seq']} in {leg['latest_matter']}")
            if leg.get("latest_determination_seq") is not None:
                parts.append(f"latest authored determination at seq {leg['latest_determination_seq']} in {leg['latest_determination_matter']}")
            L.append(f"- Chamber leg: {'; '.join(parts)}. Currency seq {leg['currency_seq']}.")
        else:
            L.append("- Chamber leg: no authored chamber record under the lane's name.")
        unabs = leg["determinations_not_absorbed"]
        if unabs:
            L.append(f"- Determinations not absorbed ({len(unabs)}): " + "; ".join(_det_line(d) for d in unabs) + ".")
        else:
            L.append("- Determinations not absorbed: none.")
        if row["queue_leg"]:
            ql = row["queue_leg"]
            L.append(f"- Queue leg: latest record in the read window is comment {ql['comment_id']} at {ql['created_at']}: {ql['headline']}")
        else:
            L.append("- Queue leg: no record in the read window (the window is pinned above; absence from the window is not a silence grade).")
        if row["open_matters_without_position"]:
            L.append("- Open matters holding no position from this lane: " + ", ".join(row["open_matters_without_position"]) + ".")
        L.append("")
    L.append("## Section 2: Projection by queue diffs")
    L.append("")
    fus = state["projection_queue"]["projection_followups"]
    if fus:
        L.append("Open follow-ups held by derived projections, and whether the queue read window reflects them:")
        L.append("")
        for fu in fus:
            mark = "reflected" if fu["reflected_in_queue_window"] else "NOT reflected"
            L.append(f"- {fu['lane']} {fu['fid']} ({fu['kind']}): {fu['label']}. Condition: {fu['condition']}. Queue window: {mark}.")
        L.append("")
    L.append("Queue items in the read window, and the derived projections that reflect them as follow-ups:")
    L.append("")
    for item in state["projection_queue"]["queue_items"]:
        refl = item["reflected_in_projections"]
        L.append(f"- Comment {item['id']} ({item['kind']}, {item['created_at']}): {item['headline']}. Reflected in projections: {', '.join(refl) if refl else 'none of the derived projections'}.")
    L.append("")
    L.append("## Section 3: Queue by Sandbox diffs")
    L.append("")
    L.append("Open matters, their position sets, and whether the queue read window names them:")
    L.append("")
    for m in state["queue_sandbox"]["open_matters"]:
        L.append(f"- {m['matter_id']}: OPEN, {m['positions']} positions, lanes holding: {', '.join(m['lanes_holding']) or 'none recorded'}. Named in queue window: {'yes' if m['named_in_queue_window'] else 'no'}.")
    L.append("")
    L.append("Determinations, and whether the queue read window reflects them:")
    L.append("")
    for mid, refl in state["queue_sandbox"]["determinations_reflected_in_queue_window"].items():
        L.append(f"- {mid}: {'reflected in the window' if refl else 'not reflected in the window'}.")
    L.append("")
    reg = state["queue_sandbox"]["registry"]
    if reg.get("failed_predicate"):
        L.append(f"Registry leg failed predicate: {reg['failed_predicate']}")
    else:
        L.append(f"Registry: generation {reg['generation']}. A task for the lane reseat review stands in the registry: {'yes' if reg['reseat_task_in_registry'] else 'no; the registration request filed with the circulation stands underived at this pin'}.")
    L.append("")
    L.append("## Section 4: Record by live diffs")
    L.append("")
    L.append("Monitored-surface states the coordination record does not account for, each re-verified directly in this run and named as standing, not as news:")
    L.append("")
    for name, svc in state["record_live"]["services"].items():
        L.append(f"- {name}: mode {svc['mode']}, outcome {svc['outcome']}, direct verification {json.dumps(svc['direct'])}. Accounted in the chamber or queue record: {'yes' if svc['accounted_in_record'] else 'no'}.")
    L.append("")
    rc = state["record_live"]["replay_checks"]
    if rc:
        L.append("Replay checks in the pinned fleet state: " + "; ".join(
            f"{k}: {v.get('verdict', 'ok' if v.get('ok') else 'FAILED')}" for k, v in rc.items()) + ".")
    pf = state["record_live"]["probes_failed"]
    L.append(f"Public probes failed in the pinned fleet state: {len(pf)}.")
    L.append("")
    L.append("## What this state is")
    L.append("")
    L.append("A derivation from the pinned inputs above, produced by stegverse/kv_assistant/hive.py under SPEC__LANE__HIVE__01. It stores nothing. Rerunning the derivation against the same pinned inputs returns this diff; running it against the live record returns the fleet's current one. Each lane's reconciliation set is its own row of the primary diff, absorbed at its next entry and receipted there.")
    L.append("")
    return "\n".join(L)


# ----------------------------------------------------------------- main --

def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Lane Hive derivation, first form")
    base = os.path.expanduser("~/workspace")
    ap.add_argument("--chamber-root", default=os.path.join(base, "knowledge-chamber/chamber-root"))
    ap.add_argument("--local-kv-root", default=os.path.join(base, "knowledge-chamber/kv"))
    ap.add_argument("--suite-inputs", default=os.path.join(base, "lane-reseat-spec-v11/hive-inputs"))
    ap.add_argument("--queue-snapshot", default=os.path.join(base, "lane-reseat-spec-v11/hive-inputs/queue_snapshot.json"))
    ap.add_argument("--suite-census", default=os.path.join(base, "lane-reseat-spec-v11/hive-inputs/suite_census.json"))
    ap.add_argument("--registry-url", default="https://raw.githubusercontent.com/StegVerse-Labs/.github/main/data/canonical-task-registry.json")
    ap.add_argument("--fleet-state", default=os.path.join(base, "fleet-restore/state.json"))
    ap.add_argument("--run-note", default="")
    ap.add_argument("--state-label", default="01")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    chamber = collect_chamber(args.chamber_root)
    with open(args.suite_census) as fh:
        census = json.load(fh)
    projections = collect_projections(args.local_kv_root, args.suite_inputs, census)
    queue = collect_queue(args.queue_snapshot)
    registry = collect_registry(args.registry_url)
    fleet = collect_fleet(args.fleet_state)
    state = derive(chamber, projections, queue, registry, fleet)
    text = render_markdown(state, args.run_note, args.state_label)
    if args.out:
        with open(args.out, "w") as fh:
            fh.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
