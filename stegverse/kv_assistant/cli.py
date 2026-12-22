"""stegverse-kv-assistant — the KV AI Assistant component command.

  install <root> [--kv-id ID]   install the capability into a root
                                (a transition; the resident stands there)
  serve <root> [--port N]       stand the resident up over HTTP
                                (production GEN 01 surface + POST /hop)
  status <root>                 state at query time (incl. watch events)
  replay <root>                 reconstruction verdict from the ledger alone
"""
import argparse, json, sys

from .resident import KVAssistantResident


def main(argv=None):
    p = argparse.ArgumentParser(prog="stegverse-kv-assistant")
    sub = p.add_subparsers(dest="cmd", required=True)
    pi = sub.add_parser("install")
    pi.add_argument("root")
    pi.add_argument("--kv-id", default=None)
    ps = sub.add_parser("serve")
    ps.add_argument("root")
    ps.add_argument("--port", type=int, default=8809)
    for name in ("status", "replay"):
        px = sub.add_parser(name)
        px.add_argument("root")
    args = p.parse_args(argv)

    if args.cmd == "install":
        r = KVAssistantResident.install(args.root, kv_id=args.kv_id)
        print(json.dumps({"installed": r.root, "kv_id": r.kv_id,
                          "capability": "MyKV AI Assistant",
                          "standing": json.load(open(
                              __import__("os").path.join(r.root, "standing.json")))},
                         indent=2))
        return 0
    r = KVAssistantResident(args.root)
    if args.cmd == "serve":
        srv = r.serve(port=args.port)
        print(f"kv-assistant standing: {r.kv_id} on 127.0.0.1:{args.port} "
              f"root={r.root}", flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        return 0
    if args.cmd == "status":
        print(json.dumps(r.state_view(), indent=2))
        return 0
    if args.cmd == "replay":
        _, rep = r.replay()
        print(json.dumps(rep, indent=2))
        return 0 if rep["verdict"] == "MATCH" else 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
