"""ratings.py — lane ratings in the Knowledge Chamber.

Practice form of Rigel's 2026-11-07 ratings discussion, placed in
the Knowledge Chamber 2026-12-02. The governing rules are his:

  - A rating is DETERMINED, folded from the measured record, never
    self-declared or hand-entered. What is receipted into the chamber
    is the metric row (lane x capability x elapsed x outcome x depth
    class x cost), in the Addition 02 form; the rating is a
    derivation over those rows at query time.
  - Ratings attach to a lane AT a capability, never to the lane as
    a whole: some lanes perform better at some tasks than others.
  - A lane with no history at a capability is UNRATED, not zero.
  - Grades (Addition 02): DEMONSTRATED (>= 3 verified repetitions),
    PROVISIONAL (>= 1 verified), NOT_DEMONSTRATED (records, no
    verified repetition), SUSPENDED (a fabrication at that class).
  - The three axes of 2026-11-07, as data: cost ($ per compute
    volume), depth (the response class demonstrated: INSTANT /
    INTERMEDIATE / IMMERSIVE), rate (measured time to respond).
    Cost and rate glyphs are relative to the field rated at the
    same capability (terciles of the folded record), so no
    threshold is hand-set; depth is the highest class the lane has
    demonstrated verified work at.

The chamber object is used through its interface only, so this
module rides the chamber bundle and works on a chamber born from a
landed copy exactly as on the home copy.

The lane market (Rigel, 2026-12-12): a lane is a respondent, not a
category of machine. Every lane carries two DECLARED states,
receipted into the chamber as lane_declared pairs:

  - KIND: HUMAN / MACHINE / HYBRID, with the respondent's identity
    declared — a provider+model pairing for a machine lane, the
    builder's identity for a human lane standing in their DevKV.
    The declared-source rule: a position on the metric range is
    honest only with the kind declared. A lane with performance
    rows but no declaration is UNDECLARED and has no honest
    position; a crossing cannot be checked against it.
  - The HUMAN-INPUT TOGGLE: WAIT (human input is constitutive of
    the response), WAIT_PERIOD (the act is held open for a human
    window of a declared length, then proceeds), NEVER (no human
    wait). The toggle is read BEFORE a crossing: an act that must
    not wait cannot cross to a WAIT lane; an act requiring a human
    in the loop cannot cross to a NEVER lane.

The metric is the COMPLETE RANGE between human speed and machine
speed: the ratings fold places every lane on that one continuous
range by measurement, kind declared. The range does not prefer an
end; the act's purpose selects the point in the range it requires.

A lane may be offered from anywhere — a builder's DevKV, the EOS
App, the fleet. Nothing in the declaration or the fold requires a
lane to be a fleet lane or a vendor model; settlement is by
attribution (contributor / host / rails), the same for every lane.
"""
import math
import statistics

DEPTH_CLASSES = ("INSTANT", "INTERMEDIATE", "IMMERSIVE")
OUTCOMES = ("verified", "discharged", "failed", "fabrication")
DEMONSTRATED_MIN_VERIFIED = 3


def record_performance(chamber, act_id, lane, capability, elapsed_ms,
                       outcome, depth_class, cost_microusd=None,
                       volume=None, signal_pct=None):
    """Receipt a measured performance row into the chamber. This is
    the only way performance enters; ratings fold from these rows.
    signal_pct, when present, is the StegNeuro signal measure for
    the path this work traveled (0-100, verified from the signal
    record, outside the user's and the lane's control)."""
    assert outcome in OUTCOMES, outcome
    assert depth_class in DEPTH_CLASSES, depth_class
    if signal_pct is not None:
        assert 0 <= signal_pct <= 100, signal_pct
    chamber.resident._append_pair("performance_recorded", {
        "act_id": act_id, "lane": lane, "capability": capability,
        "elapsed_ms": elapsed_ms, "outcome": outcome,
        "depth_class": depth_class, "cost_microusd": cost_microusd,
        "volume": volume, "signal_pct": signal_pct})
    return {"verdict": "RECORDED", "lane": lane,
            "capability": capability}


# ------------------------------------------------------ lane market --
# Declared states (Rigel, 2026-12-12). A declaration is a state
# transition on the chamber chain: the LATEST lane_declared pair for
# a lane is its standing declaration; earlier ones are its history.
KINDS = ("HUMAN", "MACHINE", "HYBRID")
TOGGLES = ("WAIT", "WAIT_PERIOD", "NEVER")

# The range's scale anchors, constants of the scale itself (as
# SIGNAL_FLOOR is a constant of the signal display): the machine
# end is an instant machine response, the human end a human day.
# A lane's position is the log interpolation of its measured median
# elapsed between the anchors, clamped to the range.
RANGE_MACHINE_MS = 100.0
RANGE_HUMAN_MS = 86_400_000.0


def declare_lane(chamber, act_id, lane, kind, identity, toggle,
                 wait_period_ms=None, offered_from=None):
    """Receipt a lane's declared states into the chamber: its KIND
    with the respondent's identity declared, and its HUMAN-INPUT
    TOGGLE. This is the only way a declaration enters; standings
    fold from these pairs. offered_from names the KV the lane is
    offered from (a builder's DevKV, the EOS App, the fleet) — any
    source stands; nothing requires a fleet lane or a vendor
    model."""
    assert kind in KINDS, kind
    assert toggle in TOGGLES, toggle
    assert isinstance(identity, dict) and identity, identity
    if kind == "MACHINE":
        assert identity.get("provider") and identity.get("model"), \
            "a machine lane declares its provider+model pairing"
    if kind == "HUMAN":
        assert identity.get("builder"), \
            "a human lane declares the builder's identity"
    if kind == "HYBRID":
        assert identity.get("provider") and identity.get("model") \
            and (identity.get("builder") or identity.get("human")), \
            "a hybrid lane declares both its pairing and its human"
    if toggle == "WAIT_PERIOD":
        assert wait_period_ms and float(wait_period_ms) > 0, \
            "WAIT_PERIOD declares the length of its human window"
    else:
        assert wait_period_ms is None, \
            "only WAIT_PERIOD carries a declared period"
    chamber.resident._append_pair("lane_declared", {
        "act_id": act_id, "lane": lane, "lane_kind": kind,
        "identity": identity, "toggle": toggle,
        "wait_period_ms": wait_period_ms,
        "offered_from": offered_from})
    return {"verdict": "DECLARED", "lane": lane, "kind": kind,
            "toggle": toggle}


def _declarations(chamber):
    """Fold the chain into standing declarations: the latest
    lane_declared pair per lane governs."""
    decls = {}
    for e in chamber.resident.chain.entries:
        if e.get("side") == "assistant" \
                and e.get("kind") == "lane_declared":
            decls[e["lane"]] = {
                "kind": e.get("lane_kind"),
                "identity": e.get("identity"),
                "toggle": e.get("toggle"),
                "wait_period_ms": e.get("wait_period_ms"),
                "offered_from": e.get("offered_from"),
                "declared_seq": e["seq"]}
    return decls


def lane_declaration(chamber, lane):
    """One lane's standing declaration, or None: UNDECLARED. An
    undeclared lane has no honest position on the range."""
    return _declarations(chamber).get(lane)


def range_position(elapsed_ms):
    """Place a measured median elapsed on the complete range
    between machine speed (0.0) and human speed (1.0): the log
    interpolation between the scale's anchors, clamped. The range
    prefers neither end; the act's purpose selects the point it
    requires."""
    if elapsed_ms is None:
        return None
    lo = math.log(RANGE_MACHINE_MS)
    hi = math.log(RANGE_HUMAN_MS)
    pos = (math.log(max(float(elapsed_ms), 1.0)) - lo) / (hi - lo)
    return min(max(pos, 0.0), 1.0)


def crossing_check(chamber, lane, requires_human=False,
                   max_wait_ms=None):
    """Read the lane's toggle BEFORE a crossing, as the design
    requires. Caller facts: requires_human (the act requires a
    human in the loop) and max_wait_ms (the longest the act can
    wait; None = unconstrained, 0 = must not wait at all). Every
    refusal names its predicate exactly."""
    decl = lane_declaration(chamber, lane)
    if decl is None:
        return {"lane": lane, "admissible": False,
                "reason": "LANE_UNDECLARED"}
    toggle = decl["toggle"]
    out = {"lane": lane, "admissible": True, "kind": decl["kind"],
           "toggle": toggle,
           "wait_period_ms": decl["wait_period_ms"]}
    if requires_human and toggle == "NEVER":
        out.update(admissible=False,
                   reason="ACT_REQUIRES_HUMAN_IN_LOOP__LANE_NEVER_WAITS")
    elif max_wait_ms is not None and max_wait_ms <= 0 \
            and toggle in ("WAIT", "WAIT_PERIOD"):
        out.update(admissible=False,
                   reason="ACT_MUST_NOT_WAIT__LANE_" + toggle)
    elif toggle == "WAIT" and max_wait_ms is not None:
        out.update(admissible=False,
                   reason="LANE_WAIT_UNBOUNDED__ACT_HAS_A_DEADLINE")
    elif toggle == "WAIT_PERIOD" and max_wait_ms is not None \
            and max_wait_ms < decl["wait_period_ms"]:
        out.update(
            admissible=False,
            reason="ACT_DEADLINE_SHORTER_THAN_DECLARED_WAIT_PERIOD")
    return out


def lane_cost_summary(chamber):
    """The measured per-lane rate, folded from the performance
    rows: what a lane's acts actually cost, per lane, from its own
    record. This is the derivation the pricing comparison stands
    on — a rate measured, never a tariff asserted."""
    folded = {}
    for r in _rows(chamber):
        f = folded.setdefault(r["lane"], {
            "lane": r["lane"], "acts": 0, "costed_acts": 0,
            "total_cost_microusd": 0, "total_volume": 0,
            "elapsed_ms": []})
        f["acts"] += 1
        f["elapsed_ms"].append(r["elapsed_ms"])
        if r.get("cost_microusd") is not None:
            f["costed_acts"] += 1
            f["total_cost_microusd"] += r["cost_microusd"]
            f["total_volume"] += r.get("volume") or 0
    out = []
    for lane in sorted(folded):
        f = folded[lane]
        out.append({
            "lane": lane, "acts": f["acts"],
            "costed_acts": f["costed_acts"],
            "total_cost_microusd": f["total_cost_microusd"],
            "cost_per_costed_act_microusd":
                f["total_cost_microusd"] / f["costed_acts"]
                if f["costed_acts"] else None,
            "median_elapsed_ms": statistics.median(f["elapsed_ms"]),
            "range_position": range_position(
                statistics.median(f["elapsed_ms"]))})
    return out


SIGNAL_FLOOR = 50.0


def signal_fill(percent):
    """The display curve for a signal measure (Rigel, 2026-12-02).
    The scale runs 50% to 100%, 50% the floor: at or below the floor
    the bar is empty, at 100% it is full. The mapping is a power
    curve, not a line, shaped so slight drops in service show MORE
    at the top end than at the bottom end: an equal five-point drop
    moves the bar further near 100 than near 55."""
    if percent is None:
        return None
    x = (min(max(float(percent), SIGNAL_FLOOR), 100.0)
         - SIGNAL_FLOOR) / (100.0 - SIGNAL_FLOOR)
    return x ** 2


def _rows(chamber):
    rows = []
    for e in chamber.resident.chain.entries:
        if e.get("side") == "assistant" \
                and e.get("kind") == "performance_recorded":
            rows.append(e)
    return rows


def _grade(rows):
    if any(r["outcome"] == "fabrication" for r in rows):
        return "SUSPENDED"
    verified = sum(1 for r in rows if r["outcome"] == "verified")
    if verified >= DEMONSTRATED_MIN_VERIFIED:
        return "DEMONSTRATED"
    if verified >= 1:
        return "PROVISIONAL"
    return "NOT_DEMONSTRATED"


def _tercile_glyph(rank, n, invert=False):
    """rank 0 is the best (fastest / cheapest). Best tercile earns
    the strongest mark; for cost the strongest mark is a single $
    (cheapest), for rate it is three rockets (fastest)."""
    if n <= 1:
        band = 0
    elif rank < n / 3:
        band = 0
    elif rank < 2 * n / 3:
        band = 1
    else:
        band = 2
    return band + 1 if invert else 3 - band


def ratings(chamber, capability=None):
    """All ratings, folded from the chamber record at query time.
    Optionally restricted to one capability."""
    grouped = {}
    for r in _rows(chamber):
        if capability and r["capability"] != capability:
            continue
        grouped.setdefault((r["lane"], r["capability"]), []).append(r)

    decls = _declarations(chamber)
    out = []
    caps = sorted({cap for _, cap in grouped})
    for cap in caps:
        field = [(lane, rows) for (lane, c), rows in grouped.items()
                 if c == cap]
        medians = {lane: statistics.median(
            [r["elapsed_ms"] for r in rows]) for lane, rows in field}
        cpv = {}
        for lane, rows in field:
            costed = [r for r in rows
                      if r.get("cost_microusd") is not None
                      and r.get("volume")]
            if costed:
                cpv[lane] = sum(r["cost_microusd"] for r in costed) \
                    / sum(r["volume"] for r in costed)
        rate_rank = {lane: i for i, lane in enumerate(
            sorted(medians, key=lambda l: medians[l]))}
        cost_rank = {lane: i for i, lane in enumerate(
            sorted(cpv, key=lambda l: cpv[l]))}
        for lane, rows in field:
            verified_depths = [r["depth_class"] for r in rows
                               if r["outcome"] == "verified"]
            depth_glyph = max(
                (DEPTH_CLASSES.index(d) + 1 for d in verified_depths),
                default=0)
            signals = [r["signal_pct"] for r in rows
                       if r.get("signal_pct") is not None]
            signal_pct = statistics.median(signals) if signals \
                else None
            decl = decls.get(lane)
            out.append({
                "lane": lane, "capability": cap,
                "grade": _grade(rows),
                "repetitions": len(rows),
                "verified": sum(1 for r in rows
                                if r["outcome"] == "verified"),
                "median_elapsed_ms": medians[lane],
                "range_position": range_position(medians[lane]),
                "declared": decl is not None,
                "kind": decl["kind"] if decl else None,
                "identity": decl["identity"] if decl else None,
                "toggle": decl["toggle"] if decl else None,
                "wait_period_ms": decl["wait_period_ms"]
                if decl else None,
                "offered_from": decl["offered_from"]
                if decl else None,
                "cost_per_volume": cpv.get(lane),
                "signal_pct": signal_pct,
                "signal_fill": signal_fill(signal_pct),
                "axes": {
                    "cost": "$" * _tercile_glyph(
                        cost_rank[lane], len(cpv), invert=True)
                    if lane in cpv else None,
                    "depth": "💡" * depth_glyph if depth_glyph
                    else None,
                    "rate": "🚀" * _tercile_glyph(
                        rate_rank[lane], len(field))},
                "depth_classes_demonstrated": sorted(
                    set(verified_depths),
                    key=DEPTH_CLASSES.index)})
    return out


def rating_for(chamber, lane, capability):
    """One lane at one capability. No rows in the record: UNRATED,
    never zero (the 2026-11-07 cold-start rule)."""
    for r in ratings(chamber, capability):
        if r["lane"] == lane:
            return r
    decl = lane_declaration(chamber, lane)
    return {"lane": lane, "capability": capability,
            "grade": "UNRATED", "repetitions": 0, "verified": 0,
            "median_elapsed_ms": None, "range_position": None,
            "declared": decl is not None,
            "kind": decl["kind"] if decl else None,
            "identity": decl["identity"] if decl else None,
            "toggle": decl["toggle"] if decl else None,
            "wait_period_ms": decl["wait_period_ms"]
            if decl else None,
            "offered_from": decl["offered_from"] if decl else None,
            "cost_per_volume": None,
            "signal_pct": None, "signal_fill": None,
            "axes": {"cost": None, "depth": None, "rate": None},
            "depth_classes_demonstrated": []}


def common_mode(chamber, capability=None):
    """The right-hand margin (Rigel, 2026-12-02): one value spanning
    every row, active or not — the part of the signal degradation
    NOT attributed to any specific lane, the drag affecting all
    lanes simultaneously. Derived, not declared: the best lane's
    signal proves the shared environment allowed at least that
    much, so the common degradation is 100 minus the best lane's
    signal measure. No signal data in the record: no margin."""
    view = ratings(chamber, capability)
    signals = [r["signal_pct"] for r in view
               if r["signal_pct"] is not None]
    if not signals:
        return {"signal_pct": None, "degradation_pct": None,
                "fill": None}
    best = max(signals)
    return {"signal_pct": best, "degradation_pct": 100.0 - best,
            "fill": signal_fill(best)}
