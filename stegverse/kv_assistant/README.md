# stegverse.kv_assistant — the KV AI Assistant component

The named assistant of a KnowledgeVault (**MyKV AI Assistant**), seated at
the KV's ingress/egress point, shipped as an SDK component in standing
form. GEN 02 of the assistant (GEN 01 is the fleet service; its chain and
HTTP surface are carried here byte-identical as `chain.py` / `service.py`).

The resident is a state-transition capability. It is **installed** into a
root by a transition (an `install_capability` pair in its own ledger), it
**stands** there as its record, and every use is a transition over that
record:

- **Ingress** — acts receipted unconditionally and idempotently;
  follow-ups held as state, readable at query time.
- **Transitions** — a follow-up discharges only against evidence; a
  refused discharge is itself receipted.
- **The hop** — a manifest states the route (InTr). The destination
  ledgers the payload act and a hop receipt binding the manifest hash,
  the origin, and the payload pair; the result returns to the origin. A
  transfer that does not pass is a manifest defect or a hop failure; the
  hop issues no dispositions.
- **The watch** — after every act transition, the resident recognizes
  the relative change and ledgers the recognition as a `watch_event` in
  the same ledger, bound to the triggering transition. The event is the
  recognition, produced when the transition happens.

## Use

```
stegverse-kv-assistant install <root> [--kv-id ID]
stegverse-kv-assistant serve   <root> [--port 8809]   # GEN 01 surface + POST /hop
stegverse-kv-assistant status  <root>
stegverse-kv-assistant replay  <root>                 # reconstruction verdict
```

Or as a library: `KVAssistantResident.install(root)`, `.submit_act(...)`,
`.send_hop(peer_or_url, act, dest_kv_id=...)`, `.state_view()`.

## Bounds

Standing in the SDK is not ecosystem production binding: the mesh hop
between organizations stands on its own record, and this component
claims the capability's grammar, receipts, and reconstruction — proven
against installed residents — not a production inter-org crossing.
