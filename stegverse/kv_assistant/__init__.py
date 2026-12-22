"""stegverse.kv_assistant — the KV AI Assistant, as a shipped SDK component.

The named assistant of a KnowledgeVault (MyKV AI Assistant), seated at the
KV's ingress/egress point. GEN 02: the capability in standing form —
installed by a transition into a resident root, exercised as transitions
over its own ledger (ingress, evidenced discharge, the InTr destination
hop, the watch), and proven by reconstruction from that ledger alone.

GEN 01 is the fleet service; its chain and HTTP surface are carried in
this package byte-identical (chain.py, service.py) as the resident's
grammar and surface.
"""
from .resident import KVAssistantResident, ManifestDefect, HopFailure

__all__ = ["KVAssistantResident", "ManifestDefect", "HopFailure"]
