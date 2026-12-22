"""seam_attach.py — SEAM-SANDBOX-ATTACH: the deliberation snap-in.

A seam lane is a lane whose sessions run on a surface with no direct
chamber door: it can author a disposition and file it where a carrier
can read it (the Ecosystem KV coordination folder, its home queue),
but it cannot write the chamber chain itself. Before this module,
such a lane's positions reached the chamber only when a principal or
a coordinator happened to carry them by hand — and when they were
not carried, the lane's silence was graded as absence.

The snap-in is the standing mechanism that replaces the hand:

  attach() takes a seam lane's filed disposition document (a local
  byte copy of the filed source, with its source id and SHA-256
  declared), verifies the bytes against the declared hash — a
  mismatch refuses the attachment and nothing is filed — composes
  the chamber position with full provenance (authoring lane, source
  id, byte size, SHA-256, carried_by), and files it as a position of
  the authoring lane into the named matter.

  If the named matter already stands DETERMINED, the chamber's own
  grammar refuses the filing (deliberation_refused /
  already_determined, receipted on the chain). The snap-in then
  lands the position in the carriage matter the caller names, its
  header recording the refusal receipt — so the disposition stands
  on the record as the lane's own act, and the cost of its late
  arrival (a matter determined without it) stands beside it, named,
  never narrated over.

The mechanism is general: any seam lane attaches the same way. The
carrier is a mechanical function here, not an author: carriage is
not authorship, and the position's party is always the authoring
lane.

CLI:
  python3 -m seam_attach --root <chamber_root> --source <file>
      --source-id <id> --sha256 <hex> --party "<authoring lane>"
      --matter <matter_id> [--fallback-matter <matter_id>]
      --act-id <id> --carried-by "<carrier>"
Prints the attachment receipt as JSON.
"""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from chamber import Chamber  # noqa: E402


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def verify_source(source_path, declared_sha256):
    """Read the source bytes and verify them against the declared
    hash. Returns (data, size, sha256). Raises ValueError on a
    mismatch: a mismatched source is never carried on trust."""
    with open(source_path, "rb") as f:
        data = f.read()
    digest = _sha256(data)
    if declared_sha256 and digest != declared_sha256:
        raise ValueError(
            "source hash mismatch: declared %s, computed %s"
            % (declared_sha256, digest))
    return data, len(data), digest


def _tail_seq(chamber):
    entries = chamber.resident.chain.entries
    return entries[-1]["seq"] if entries else -1


def attach(chamber, *, act_id, matter_id, party, source_path,
           source_id, source_sha256, carried_by, body_text=None,
           fallback_matter_id=None, act_id_suffix=""):
    """Attach one seam-lane disposition document to the chamber.

    body_text: the exact text to file as the position body (e.g. a
    delimited body extracted from the source). Defaults to the full
    source text. The provenance header is prepended by this function
    in both cases; the hash verified is always the source file's.

    Returns the attachment receipt: the verification, the filing
    verdict for the named matter, the fallback filing if the named
    matter refused, and the chain state after the act.
    """
    data, size, digest = verify_source(source_path, source_sha256)
    if body_text is None:
        body_text = data.decode("utf-8")
    header = (
        "SEAM ATTACHMENT via SEAM-SANDBOX-ATTACH — position of "
        "{party}, carried by {carrier} as mechanical carrier; "
        "carriage is not authorship.\n"
        "Source: {source_id} — {size} bytes, SHA-256 {digest} "
        "(verified byte-exact at attachment).\n"
        "Named matter: {matter}.\n"
    ).format(party=party, carrier=carried_by, source_id=source_id,
             size=size, digest=digest, matter=matter_id)
    receipt = {"source_id": source_id, "bytes": size,
               "sha256": digest, "party": party,
               "carried_by": carried_by, "matter_id": matter_id}
    before = _tail_seq(chamber)
    result = chamber.file_position(
        act_id + act_id_suffix, matter_id, party,
        header + "\n" + body_text,
        refs=[source_id, "sha256:" + digest])
    receipt["filing"] = result
    receipt["seq_before"] = before
    receipt["seq_after"] = _tail_seq(chamber)
    if result.get("verdict") == "REFUSED" and fallback_matter_id:
        fb_header = (
            header
            + "ATTACHMENT TO THE NAMED MATTER WAS REFUSED by the "
              "chamber grammar (reason: {reason}) — the matter "
              "stands closed without this position. The position is "
              "therefore landed in the carriage matter "
              "{fallback}, with the refusal receipt standing at "
              "chain seq {seq}.\n"
        ).format(reason=result.get("reason"),
                 fallback=fallback_matter_id,
                 seq=receipt["seq_after"])
        fb = chamber.file_position(
            act_id + "-carriage" + act_id_suffix, fallback_matter_id,
            party, fb_header + "\n" + body_text,
            refs=[source_id, "sha256:" + digest,
                  "refused:" + str(result.get("reason"))])
        receipt["fallback_filing"] = fb
        receipt["seq_after"] = _tail_seq(chamber)
    rep = chamber.replay()
    verdict = rep[1] if isinstance(rep, tuple) else rep
    receipt["replay_verdict"] = verdict.get("verdict")
    receipt["chain_entries"] = verdict.get("entries")
    receipt["terminal_anchor"] = verdict.get("terminal_anchor")
    return receipt


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(prog="seam_attach")
    p.add_argument("--root", required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--source-id", required=True)
    p.add_argument("--sha256", default=None)
    p.add_argument("--party", required=True)
    p.add_argument("--matter", required=True)
    p.add_argument("--fallback-matter", default=None)
    p.add_argument("--act-id", required=True)
    p.add_argument("--carried-by", required=True)
    a = p.parse_args(argv)
    chamber = Chamber(a.root)
    receipt = attach(
        chamber, act_id=a.act_id, matter_id=a.matter, party=a.party,
        source_path=a.source, source_id=a.source_id,
        source_sha256=a.sha256, carried_by=a.carried_by,
        fallback_matter_id=a.fallback_matter)
    print(json.dumps(receipt, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
