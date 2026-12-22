"""labels.py — lane labels: defaults ship, users rename freely.

Rigel's landing, 2026-12-02: "The lanes should have default labels
and a user can rename them however they wish."

Two layers, kept apart:
  - The lane's durable registered identity (its registry ID) is the
    attribution name. Ratings, standing, and history accumulate to
    it. Nothing in this module touches it.
  - The label is the user's own presentation of a lane. It lives on
    the user's side, in the user's KV, as receipted acts of that KV
    (label_set / label_cleared). It governs display only.

Resolution, derived at query time: the user's latest label for the
lane, else the shipped default, else the lane's ID itself. A rename
changes nothing underneath — the chamber keys its rows on the
durable ID, so a lane renamed in the morning carries the identical
grade, axes, and signal bar it had under any other label. One user's
labels are theirs alone; another user's view is unaffected.
"""
if __package__:
    from .resident import KVAssistantResident
else:  # legacy flat bundle
    from resident import KVAssistantResident
import os


class LaneLabels:
    """A user's label view over the lanes, held in the user's own
    KV. Born by the act that needs it, like everything else here."""

    def __init__(self, root, owner_kv):
        if os.path.exists(os.path.join(root, "resident.json")):
            self.resident = KVAssistantResident(root)
        else:
            self.resident = KVAssistantResident.install(
                root, kv_id=owner_kv)
        self.owner_kv = self.resident.kv_id

    def set_label(self, act_id, lane_id, label):
        """Rename a lane, in this user's view only. However the user
        wishes: the label is theirs and is not governed here."""
        self.resident._append_pair("label_set", {
            "act_id": act_id, "lane_id": lane_id, "label": label})
        return {"verdict": "SET", "lane_id": lane_id, "label": label}

    def clear_label(self, act_id, lane_id):
        """Drop the user's label; the default shows again."""
        self.resident._append_pair("label_cleared", {
            "act_id": act_id, "lane_id": lane_id})
        return {"verdict": "CLEARED", "lane_id": lane_id}

    def _overrides(self):
        out = {}
        for e in self.resident.chain.entries:
            if e.get("side") != "assistant":
                continue
            if e.get("kind") == "label_set":
                out[e["lane_id"]] = e["label"]
            elif e.get("kind") == "label_cleared":
                out.pop(e["lane_id"], None)
        return out

    def resolve(self, lane_id, default=None):
        """The label this user sees for a lane: their latest rename,
        else the shipped default, else the durable ID itself."""
        overrides = self._overrides()
        if lane_id in overrides:
            return overrides[lane_id]
        return default if default is not None else lane_id

    def labels(self):
        """All of this user's current overrides, derived at query
        time."""
        return dict(self._overrides())

    def replay(self):
        return self.resident.replay()
