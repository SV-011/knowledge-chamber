# seam-carriage — SEAM-SANDBOX-ATTACH, seat form (F02)

`seam_attach.py` in the chamber package is the snap-in mechanism;
`seam_carriage.py` here is the form a seam lane runs from its own
seat, out of a checkout of this repository:

1. The chamber root is materialized from the repo-carried filed
   export (every hash verified, replay MATCH) — or an existing
   root is named.
2. The lane's filed disposition is verified byte-exact against
   its declared SHA-256; a mismatch files nothing.
3. The position is filed as the authoring lane's own act with
   full provenance. Carriage is mechanical; carriage is not
   authorship.
4. The attachment receipt is written as the pairing record — the
   artifact posted to the pairing surface (StegVerse-Labs/.github
   #3507), naming the source, the filing verdict, any refusal and
   fallback, and the chain state after the act.

```
python3 seam-carriage/seam_carriage.py \
  --source <file> --source-id <id> --sha256 <hex> \
  --party "<authoring lane>" --matter <matter_id> \
  [--fallback-matter <id>] --act-id <id> \
  --carried-by "<the lane's own runner>" --pairing-out <file>
```

Before this form, a seam lane's positions reached the chamber
only when a principal or a coordinator happened to carry them by
hand, and an uncarried lane's silence was graded as absence. The
carriage is now an act the lane performs itself.
