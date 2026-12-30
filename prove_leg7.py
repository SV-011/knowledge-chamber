#!/usr/bin/env python3
"""prove_leg7.py — in-repo conformance for the Offload Leg 7
conversion (F01 chamber door, F02 seam carriage, F03 lane runners).

Every check runs from this repository alone, against scratch state;
the live Sandbox is never touched.

  1. MANIFEST.sha256 verifies for every entry.
  2. The filed chamber chain export verifies (segment hashes,
     whole-file hash) and replays MATCH at the filed entry count
     and terminal anchor.
  3. The chamber bundle lands and proves MATCH (CHAMBER__EXERCISE).
  4. The converted Sandbox Door, served from this checkout over
     HTTP against a scratch copy of the export: a fresh lane
     registers by key, files a position on a scratch matter, and
     the matter reads back with the position standing.
  5. One full seam carriage from a lane seat: a disposition is
     hash-verified and attached via SEAM-SANDBOX-ATTACH, and the
     pairing record is written with replay MATCH.
  6. The Build Lanes v2 runner self-check (Gemini config) passes
     end to end in dry form from its repo home.

Exit 0 only if every check passes.
"""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(HERE, "stegverse", "kv_assistant")
sys.path.insert(0, PKG)

results = []


def check(name, ok, detail=""):
    results.append((name, ok))
    print(("PASS " if ok else "FAIL ") + name +
          (f" — {detail}" if detail else ""))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def http(method, port, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=data, method=method,
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def main():
    work = tempfile.mkdtemp(prefix="leg7-prove-")
    try:
        # 1. manifest integrity
        bad = []
        for line in open(os.path.join(HERE, "MANIFEST.sha256")):
            line = line.strip()
            if not line:
                continue
            want, rel = line.split(None, 1)
            p = os.path.join(HERE, rel.strip().lstrip("./"))
            if not os.path.exists(p) or \
                    hashlib.sha256(open(p, "rb").read()).hexdigest() != want:
                bad.append(rel)
        check("MANIFEST.sha256 verifies", not bad, ",".join(bad))

        # 2. chain export
        assemble = load("assemble", os.path.join(
            HERE, "chamber-state", "assemble.py"))
        root = os.path.join(work, "chamber-root")
        res = assemble.assemble(root)
        check("chain export assembles + replays MATCH",
              res["verdict"] == "MATCH",
              f"{res.get('replay', {}).get('entries')} entries @ "
              f"{str(res.get('replay', {}).get('terminal_anchor'))[:12]}")

        # 3. chamber exercise (bundle land/prove + grammar)
        ex = subprocess.run([sys.executable,
                             os.path.join(HERE, "CHAMBER__EXERCISE.py")],
                            capture_output=True, text=True, timeout=300)
        shutil.rmtree(os.path.join(HERE, "chamber-exercise-work"),
                      ignore_errors=True)
        check("CHAMBER__EXERCISE passes",
              ex.returncode == 0 and "FAIL" not in ex.stdout,
              f"rc={ex.returncode}")

        # 4. door exercise over HTTP on a scratch copy of the export
        door_root = os.path.join(work, "door-root")
        assemble.assemble(door_root)
        registry = os.path.join(work, "lane_keys.json")
        with open(registry, "w") as f:
            json.dump({}, f)
        chamber_mod = load("chamber_pkg", os.path.join(PKG, "chamber.py"))
        ch = chamber_mod.Chamber(door_root)
        ch.open_matter("prove-open", "LEG7-PROVE-001",
                       "Does the converted door file a lane position "
                       "from its repo home?", "leg7 conformance",
                       "leg7-prove")
        door = load("sandbox_door", os.path.join(
            HERE, "chamber-door", "sandbox_door.py"))
        priv = hashlib.sha256(b"leg7-prove-lane-key").hexdigest()
        addr = door.key_address(priv)
        port = 18829
        env = dict(os.environ,
                   SANDBOX_DOOR_PORT=str(port),
                   SANDBOX_DOOR_CHAMBER_ROOT=door_root,
                   SANDBOX_DOOR_REGISTRY=registry,
                   SANDBOX_DOOR_PACKAGE_DIR=PKG)
        proc = subprocess.Popen(
            [sys.executable, os.path.join(HERE, "chamber-door",
                                          "sandbox_door.py")],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            up = False
            for _ in range(50):
                try:
                    code, health = http("GET", port, "/sandbox/health")
                    up = code == 200 and health.get("service") == \
                        "sandbox-door"
                    if up:
                        break
                except Exception:
                    time.sleep(0.2)
            check("door serves from repo home", up,
                  f"entries={health.get('chamber_entries')}")
            code, reg = http("POST", port, "/sandbox/register",
                             {"lane": "Leg7 Prove Lane", "key": priv})
            check("door registers a lane by key",
                  code == 200 and reg.get("address") == addr,
                  f"code={code}")
            code, filed = http("POST", port, "/sandbox/position", {
                "matter_id": "LEG7-PROVE-001", "lane": "Leg7 Prove Lane",
                "key": priv,
                "position": "FILED FROM THE REPO HOME — the door, the "
                            "package, and the chain export all stand "
                            "in this repository."})
            check("door files the lane's own position",
                  code == 200 and filed.get("verdict") == "FILED",
                  f"code={code} verdict={filed.get('verdict')}")
            code, matter = http("GET", port,
                                "/sandbox/matter/LEG7-PROVE-001")
            parties = [p.get("party") for p in
                       matter.get("positions", [])]
            check("position stands on the matter, attributed to the lane",
                  code == 200 and "Leg7 Prove Lane" in parties,
                  f"parties={parties}")
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except Exception:
                proc.kill()

        # 5. seam carriage exercise
        seam_root = os.path.join(work, "seam-root")
        assemble.assemble(seam_root)
        ch2 = chamber_mod.Chamber(seam_root)
        ch2.open_matter("prove-open-seam", "LEG7-SEAM-001",
                        "Does a seam carriage land from a lane seat?",
                        "leg7 conformance", "leg7-prove")
        doc = os.path.join(work, "disposition.md")
        with open(doc, "w") as f:
            f.write("SEAM DISPOSITION — filed from the lane's own seat "
                    "out of this repository; hash-verified at "
                    "attachment.\n")
        digest = hashlib.sha256(open(doc, "rb").read()).hexdigest()
        pairing = os.path.join(work, "pairing.json")
        sc = subprocess.run(
            [sys.executable, os.path.join(HERE, "seam-carriage",
                                          "seam_carriage.py"),
             "--root", seam_root, "--source", doc,
             "--source-id", "leg7 prove disposition",
             "--sha256", digest, "--party", "Leg7 Prove Lane",
             "--matter", "LEG7-SEAM-001", "--act-id", "prove-seam-1",
             "--carried-by", "leg7 prove (lane seat form)",
             "--pairing-out", pairing],
            capture_output=True, text=True, timeout=120)
        prec = json.load(open(pairing)) if os.path.exists(pairing) \
            else {}
        rec = prec.get("receipt", {})
        check("seam carriage files + pairing record written",
              sc.returncode == 0
              and rec.get("filing", {}).get("verdict") == "FILED"
              and rec.get("replay_verdict") == "MATCH",
              f"rc={sc.returncode}")

        # 6. runner self-check (dry form, Gemini config)
        run = subprocess.run(
            [sys.executable, os.path.join(HERE, "lane-runners",
                                          "runner.py"),
             "--config", os.path.join(HERE, "lane-runners", "lanes",
                                      "gemini.json"),
             "--self-check"],
            capture_output=True, text=True, timeout=300)
        check("lane runner self-check PASS (Gemini, dry form)",
              run.returncode == 0
              and "SELF-CHECK RESULT: PASS" in run.stdout,
              f"rc={run.returncode}")

        failed = [n for n, ok in results if not ok]
        print("LEG7 CONFORMANCE:", "PASS" if not failed else
              "FAIL — " + ", ".join(failed))
        return 0 if not failed else 1
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
