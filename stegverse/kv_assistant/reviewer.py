"""reviewer.py — the reconciliation fold.

The architecture, in Rigel's terms (2026-12-02): the RECORDER
closes a segment and makes this reconciliation — the work
queue against the receipt chain, the queue stating what work
stands and the chain stating what the lanes actually did; the
reconciling is the DETECTION mechanism. Where there are
discrepancies, the recorder issues a report to the SANDBOX,
which requires deliberation and remediation after historical
review — the resolution step. This module performs the
recorder's close-time reconciliation as a derivation over the
two records.

The discrepancies (Rigel, 2026-12-02): inconsistent lane work,
lack of lane work, lack of task pickup — in essence, the
surfaces that matter should work smoothly, queue tasks get
picked up timely, and work is filed and partially or fully
completed and returned accordingly, either to the work queue
or to the record. The fold recognizes:

  predicate_accrual        a lane closing TRIPWIRE_MIN or more
                           cycles under one failed predicate
                           (the NONCE tripwire's number)
  entrance_without_pickup  lack of lane work: a lane entering
                           TRIPWIRE_MIN or more times, checking
                           nothing out, while eligible work
                           stood claimable
  passed_over_item         lack of task pickup: an item
                           standing claimable and unclaimed
                           while TRIPWIRE_MIN or more entrances
                           across the field passed it — the
                           item itself is suspect (frontier,
                           eligibility, visibility), not a lane
  inconsistent_work        a lane's record contradicting the
                           queue or itself: a no-work close
                           filed from a surface where eligible
                           work for that lane stood claimable,
                           or a discharge of work the lane never
                           checked out
  held_work                work checked out and never returned:
                           no discharge, no return, no bounded
                           close from the holding lane, while
                           the field entered TRIPWIRE_MIN or
                           more times around it — taken work
                           must come back, to the queue or to
                           the record
  latent_matter            a Sandbox matter standing open and
                           unworked while TRIPWIRE_MIN or more
                           entrances pass it. Latency is a
                           discrepancy in its own right: on a
                           production surface nothing filed may
                           simply wait. A filing is complete
                           only when it stands on the frontier
                           its lanes read and is aged by this
                           reconciliation; a latent matter's
                           remedy is claimable work on the
                           queue, so latent findings are
                           returned for the queue, never filed
                           as further Sandbox matters

When a shape is detected, the issue is REPORTED TO THE SANDBOX:
report() opens a matter in the Knowledge Chamber with the
evidence filed as positions, for deliberation and resolution
there. Reporting is idempotent — a matter already standing for
the same subject is not opened twice. The reviewer judges
nothing; it detects and files. Diagnosis belongs to the
chamber's deliberation, and the coordinator is a subject of
this system, never its auditor.
"""

TRIPWIRE_MIN = 3
NO_WORK_PREDICATES = ("NO_NEW_ELIGIBLE_WORK",
                      "NO_WORK_ON_MY_SURFACE")


def _surfaces_compatible(a, b):
    """Surfaces compare only when both sides name one, or
    neither does (the single-surface reading). A close filed
    from one frontier says nothing about an item standing on
    another — that is the passed-over case, not inconsistency."""
    return a == b


def review(events, items, matters=()):
    """Fold the activity record against the queue's standing
    state. events: ordered act dicts {lane, kind, predicate?,
    item?, surface?} with kind in entrance / checkout /
    discharge / return / close. items: {item_id, eligible
    (list of lanes or None for any), claimable_from (event
    index from which the item stood claimable), claimed_by
    (lane or None), surface?}. matters: the Sandbox docket
    {matter_id, opened_from (event index), determined}.
    Returns per-lane counters and the findings."""
    lanes = {}
    streaks = {}
    findings = []
    open_checkouts = {}   # item -> (lane, event index)
    ever_checked_out = set()

    def lane(name):
        return lanes.setdefault(name, {
            "entrances": 0, "checkouts": 0, "discharges": 0,
            "closes": 0, "predicates": {}})

    for idx, e in enumerate(events):
        L = lane(e["lane"])
        kind = e["kind"]
        if kind == "entrance":
            L["entrances"] += 1
        elif kind == "checkout":
            L["checkouts"] += 1
            streaks[e["lane"]] = (None, 0)
            if e.get("item"):
                open_checkouts[e["item"]] = (e["lane"], idx)
                ever_checked_out.add((e["lane"], e["item"]))
        elif kind == "discharge":
            L["discharges"] += 1
            streaks[e["lane"]] = (None, 0)
            if e.get("item"):
                if (e["lane"], e["item"]) not in ever_checked_out:
                    findings.append({
                        "kind": "inconsistent_work",
                        "subject": e["lane"], "predicate": None,
                        "count": 1,
                        "evidence": f"lane {e['lane']} discharged "
                                    f"item {e['item']} it never "
                                    f"checked out — work booked "
                                    f"without a checkout"})
                open_checkouts.pop(e["item"], None)
        elif kind == "return":
            if e.get("item"):
                open_checkouts.pop(e["item"], None)
        elif kind == "close":
            L["closes"] += 1
            pred = e.get("predicate")
            if pred:
                L["predicates"][pred] = \
                    L["predicates"].get(pred, 0) + 1
                last, n = streaks.get(e["lane"], (None, 0))
                streaks[e["lane"]] = (pred, n + 1) \
                    if last == pred else (pred, 1)
            else:
                streaks[e["lane"]] = (None, 0)
            # a bounded close returns whatever the lane held,
            # its predicate on the record
            for held in [i for i, (ln, _) in
                         open_checkouts.items() if ln == e["lane"]]:
                open_checkouts.pop(held, None)
            if pred in NO_WORK_PREDICATES:
                for it in items:
                    if it["claimed_by"] is None \
                            and it["claimable_from"] <= idx \
                            and (it["eligible"] is None
                                 or e["lane"] in it["eligible"]) \
                            and _surfaces_compatible(
                                it.get("surface"),
                                e.get("surface")):
                        findings.append({
                            "kind": "inconsistent_work",
                            "subject": e["lane"],
                            "predicate": pred, "count": 1,
                            "evidence": f"lane {e['lane']} closed "
                                        f"{pred} while item "
                                        f"{it['item_id']}, "
                                        f"eligible to it, stood "
                                        f"claimable on the same "
                                        f"surface"})
                        break

    for held_item, (holder, cidx) in open_checkouts.items():
        passed = sum(1 for e in events[cidx:]
                     if e["kind"] == "entrance")
        if passed >= TRIPWIRE_MIN:
            findings.append({
                "kind": "held_work", "subject": holder,
                "predicate": None, "count": passed,
                "evidence": f"lane {holder} checked out item "
                            f"{held_item} and never returned it "
                            f"— no discharge, no return, no "
                            f"bounded close — while {passed} "
                            f"entrances passed; taken work must "
                            f"come back, to the queue or to the "
                            f"record"})

    for name, L in lanes.items():
        if L["predicates"]:
            accrued = max(L["predicates"],
                          key=lambda p: L["predicates"][p])
            total_same = L["predicates"][accrued]
        else:
            accrued, total_same = None, 0
        if accrued and total_same >= TRIPWIRE_MIN:
            findings.append({
                "kind": "predicate_accrual", "subject": name,
                "predicate": accrued,
                "count": total_same,
                "evidence": f"lane {name} closed {total_same}"
                            f" cycles under failed predicate "
                            f"{accrued}"
                            f" (entrances {L['entrances']}, checkouts"
                            f" {L['checkouts']}, discharges"
                            f" {L['discharges']})"})
        eligible_stood = any(
            it["claimed_by"] is None
            and (it["eligible"] is None or name in it["eligible"])
            for it in items)
        if L["entrances"] >= TRIPWIRE_MIN and L["checkouts"] == 0 \
                and eligible_stood:
            findings.append({
                "kind": "entrance_without_pickup", "subject": name,
                "predicate": None, "count": L["entrances"],
                "evidence": f"lane {name} entered {L['entrances']} "
                            f"times and checked nothing out while "
                            f"eligible work stood claimable"})

    for it in items:
        if it["claimed_by"] is not None:
            continue
        passed = sum(1 for e in events[it["claimable_from"]:]
                     if e["kind"] == "entrance")
        if passed >= TRIPWIRE_MIN:
            findings.append({
                "kind": "passed_over_item", "subject": it["item_id"],
                "predicate": None, "count": passed,
                "evidence": f"item {it['item_id']} stood claimable "
                            f"and unclaimed while {passed} "
                            f"entrances across the field passed "
                            f"it (eligible: "
                            f"{it['eligible'] or 'any lane'})"})

    for mt in matters:
        if mt.get("determined"):
            continue
        passed = sum(1 for e in events[mt["opened_from"]:]
                     if e["kind"] == "entrance")
        if passed >= TRIPWIRE_MIN:
            findings.append({
                "kind": "latent_matter", "subject": mt["matter_id"],
                "predicate": None, "count": passed,
                "evidence": f"Sandbox matter {mt['matter_id']} "
                            f"stands open and unworked while "
                            f"{passed} entrances passed it — "
                            f"nothing filed may simply wait"})

    merged, seen = [], {}
    for f in findings:
        key = (f["kind"], f["subject"], f["predicate"])
        if key in seen:
            seen[key]["count"] += f["count"]
        else:
            seen[key] = f
            merged.append(f)
    return {"lanes": lanes, "findings": merged}


def _slug(text):
    return "".join(c if c.isalnum() else "-"
                   for c in text.upper()).strip("-")[:72]


def prior_attempts(chamber, finding):
    """Survey the chamber's record for previous attempts at
    fixing the same and similar issues (Rigel, 2026-12-02:
    deliberation and resolution must include them, so the issue
    doesn't become a circular issue). Same subject, same finding
    kind, or same failed predicate all count as kin. Returns the
    kin matters with their states and outcomes."""
    kin = []
    kind_head = "REVIEW-" + _slug(finding["kind"])
    subj = _slug(finding["subject"])
    pred_ref = f"predicate={finding['predicate']}" \
        if finding["predicate"] else None
    for m in chamber.docket()["matters"]:
        related = (
            m["matter_id"].startswith(kind_head)
            or subj in m["matter_id"]
            or (pred_ref and any(pred_ref in (p.get("refs") or [])
                                 for p in m["positions"])))
        if related:
            det = m["determination"] or {}
            kin.append({"matter_id": m["matter_id"],
                        "state": m["state"],
                        "outcome": det.get("outcome")})
    return kin


def _survey_text(chamber, finding):
    kin = prior_attempts(chamber, finding)
    if not kin:
        total = len(chamber.docket()["matters"])
        return ("PRIOR ATTEMPTS SURVEY: none on this chamber's "
                f"record for this issue or similar issues — the "
                f"full docket ({total} matters) was surveyed at "
                f"filing time. The deliberation must reckon with "
                f"this being the first recorded attempt.")
    lines = ["PRIOR ATTEMPTS SURVEY: previous attempts at fixing "
             "this issue or similar issues stand on the record "
             "and the deliberation must reckon with them:"]
    for k in kin:
        lines.append(f" - {k['matter_id']} [{k['state']}]"
                     + (f" outcome: {k['outcome']}"
                        if k["outcome"] else ""))
    return "\n".join(lines)


def action_library(chamber):
    """The library of corrective actions (Rigel, 2026-12-02):
    every Sandbox resolution becomes a reusable entry, keyed by
    the discrepancy's kind and predicate, carrying the
    determination's outcome as the action of record. The
    library is a derivation over determined deliberation
    matters — it fills as the Sandbox resolves, and an empty
    library is a stated finding, not an absence. A future
    historical review reads kin entries here before a
    deliberation prescribes anything already tried."""
    entries = []
    for m in chamber.docket()["matters"]:
        if m["state"] != "DETERMINED":
            continue
        if "deliberation and resolution" not in (m["scope"] or ""):
            continue
        kind = predicate = None
        for p in m["positions"]:
            for r in (p.get("refs") or []):
                if r.startswith("kind="):
                    kind = r[len("kind="):]
                elif r.startswith("predicate="):
                    predicate = r[len("predicate="):]
        det = m["determination"] or {}
        entries.append({"matter_id": m["matter_id"], "kind": kind,
                        "predicate": predicate,
                        "corrective_action": det.get("outcome"),
                        "determined_by": det.get("determined_by")})
    return {"entries": entries, "count": len(entries)}


def report(chamber, findings, reporter="recorder"):
    """Report each finding to the Sandbox: a matter in the
    Knowledge Chamber, with the evidence, a prior-attempts
    survey, and the discharge form filed as positions.
    Idempotent: a subject with a matter already standing is not
    reported twice."""
    filed, standing, for_queue = [], [], []
    docket = {m["matter_id"]: m for m in chamber.docket()["matters"]}
    for i, f in enumerate(findings):
        if f["kind"] == "latent_matter":
            # a latent matter's remedy is claimable work on the
            # queue frontier, not another Sandbox matter
            for_queue.append(f["subject"])
            continue
        matter_id = "REVIEW-" + _slug(f["kind"] + "-" + f["subject"])
        if matter_id in docket:
            standing.append(matter_id)
            continue
        survey = _survey_text(chamber, f)
        chamber.open_matter(
            f"REV-OPEN-{i}", matter_id,
            "Diagnostic review: " + f["evidence"] +
            ". What is the defect — lane-side, surface, path, or "
            "queue — and what resolves it?",
            "alternative reviewer finding, for deliberation and "
            "resolution in the Sandbox", reporter)
        chamber.file_position(
            f"REV-POS-{i}-E", matter_id, "the recorder",
            f["evidence"],
            [f"kind={f['kind']}", f"count={f['count']}"] +
            ([f"predicate={f['predicate']}"] if f["predicate"]
             else []))
        chamber.file_position(
            f"REV-POS-{i}-P", matter_id, "the recorder",
            survey, ["prior-attempts-survey"],
            tag="prior_attempts")
        chamber.file_position(
            f"REV-POS-{i}-D", matter_id, "the recorder",
            "Discharge form: a determination in the standing "
            "grammar naming the defect class (lane-side / surface "
            "/ path / queue) with its evidence, and the resolution "
            "act that clears the pattern — filed by a validator "
            "lane; the subject lane and the coordinator are "
            "subjects of this review, never its judges.", [])
        filed.append(matter_id)
        docket[matter_id] = {"matter_id": matter_id}
    return {"filed": filed, "already_standing": standing,
            "for_queue": for_queue}
