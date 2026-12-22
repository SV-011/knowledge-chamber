"""The keyless local layer (Rigel, 2026-12-02): local open-weight models
running WITHOUT API keys, born on demand, handling everything within
their capability between EOS and the Build Lanes — including the sort
itself: what goes to the ecosystem Sandbox, what goes to the Build
Lanes, what the standing record already answers, and what local does
itself. The API-keyed models live on the Build Lanes side and only
supplement local capability where applicable (depth, speed, scale);
hosted open weights are first-class lanes there too.

Framework rules carried in the shape:
- No key exists anywhere in this layer's path. Nothing here can make
  a metered crossing; a local act costs nothing at the margin.
- Deterministic before model: pure arithmetic is computed exactly by
  code, never by a model (any model's arithmetic is a guess).
- Demand-instantiated: the sovereign runtime is launched by the act
  that needs it, hash-verifies its weights before serving, and is
  reaped when the act completes. No standing process.
- Every act is dual-receipted on the resident chain (assistant +
  member pair) with the weights hash stamped, and a performance row
  is receipted into the chamber ratings when a chamber is given, so
  the local lane's standing is measured, never asserted.
- A sort verdict the model cannot produce cleanly fails closed to
  the Build Lanes with the reason named — an item is never dropped
  and ingress is never gated; governance binds after input.
"""
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

if __package__:
    from .resident import KVAssistantResident
else:  # legacy flat bundle
    from resident import KVAssistantResident

ROUTES = ("sandbox", "build_lanes", "local", "record")

SORT_SYSTEM = (
    "You sort incoming items for StegVerse. Reply with one JSON object "
    "only, no other text: {\"route\": R, \"reason\": S}. "
    "R is exactly one of: \"sandbox\" (a question or unsettled knowledge "
    "needing deliberation), \"build_lanes\" (work to build, fix, or "
    "file), \"local\" (a simple transformation or statement you can "
    "do), \"record\" (a question the standing StegVerse record already "
    "answers). S is one short sentence saying why that route fits. "
    "Do not answer the item itself. Examples: "
    "Item: \"Why did the downloads keep failing?\" -> {\"route\": "
    "\"sandbox\", \"reason\": \"an unsettled question needing "
    "deliberation\"}. "
    "Item: \"Fix the conformance check.\" -> {\"route\": \"build_lanes\", "
    "\"reason\": \"work to fix something\"}. "
    "Item: \"Rewrite this line in plain words.\" -> {\"route\": "
    "\"local\", \"reason\": \"a simple transformation\"}."
)

# Specialty scopes (Rigel, 2026-12-02): a capability that has a
# dedicated local model class is served by that specialty, in its
# intended scope — never by the general model standing in silently.
# Each scope is backed by its own pinned model when the node carries
# one; a scope with no model on the node is Not Demonstrated, and any
# act is stamped with the model that actually performed it, so the
# ratings show which model earned which scope.
SPECIALTIES = {
    "speech_to_text": "audio in, transcript out: a dedicated "
                      "speech-to-text model",
    "text_to_speech": "text in, spoken audio out: a dedicated "
                      "text-to-speech model",
    "image_generation": "prompt in, image out: a dedicated local "
                        "image model",
    "file_intake": "uploaded bytes recognized and files created by "
                   "type: the deterministic content machinery first, "
                   "a model only where recognition needs one",
    "vision": "image in, reading out: a vision-scoped model",
    "transform": "text in, text out: the general local model "
                 "(structured transformation, extraction, statement)",
}

# The class of a routed item is derived from its route, never asked
# of the model: one decision, one field (live proof 2026-12-02: the
# 3B sorter put the right destination in a second field and defaulted
# the route; the contract was simplified to match the capability).
ROUTE_CLASS = {"sandbox": "deliberation", "build_lanes": "work",
               "local": "transform", "record": "standing"}

_ARITH = re.compile(
    r"(\d+(?:\.\d+)?(?:\s*[+\-*/%]\s*\d+(?:\.\d+)?)+)")


def deterministic_arithmetic(text):
    """Exact arithmetic by code, or None. The one class no model is
    ever asked to perform."""
    m = _ARITH.search(text or "")
    if not m:
        return None
    expr = m.group(1).strip()
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError:
        return None
    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp):
            a, b = ev(node.left), ev(node.right)
            op = node.op
            if isinstance(op, ast.Add): return a + b
            if isinstance(op, ast.Sub): return a - b
            if isinstance(op, ast.Mult): return a * b
            if isinstance(op, ast.Div): return a / b
            if isinstance(op, ast.FloorDiv): return a // b
            if isinstance(op, ast.Mod): return a % b
            raise ValueError("operator not allowed")
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -ev(node.operand)
        raise ValueError("node not allowed")
    try:
        value = ev(tree)
    except Exception:
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return {"expression": expr, "result": value}


def _find_model_hash(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("model_hash", "stegverse.model_hash"):
                return v
            found = _find_model_hash(v)
            if found:
                return found
    if isinstance(obj, list):
        for v in obj:
            found = _find_model_hash(v)
            if found:
                return found
    return None


class LocalModelClient:
    """Talks to a sovereign local runtime (loopback, strict-JSON
    envelope, weights hash stamped by the runtime itself)."""

    def __init__(self, base_url, model="stegverse-reference-lm-v1",
                 timeout=600):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def complete_json(self, system, user):
        body = {"model": self.model,
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": user}],
                "temperature": 0}
        req = urllib.request.Request(
            self.base_url + "/v1/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode())
        elapsed_ms = int((time.time() - t0) * 1000)
        content = data["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        return parsed, _find_model_hash(data), elapsed_ms


class SovereignRuntime:
    """Demand instantiation of the node's sovereign local runtime:
    launched by the act, hash-verifying its own weights before it
    serves (fail closed on mismatch), reaped at the act's end."""

    TOOL = Path(os.path.expanduser(
        "~/.stegverse/workloads/micro-node-runtime/tools/"
        "run_sovereign_model.py"))

    def __init__(self, port=11435, tool=None, model=None):
        self.port = port
        self.proc = None
        if tool is not None:
            self.TOOL = Path(tool)
        kw = {} if model is None else {"model": model}
        self.client = LocalModelClient(f"http://127.0.0.1:{port}", **kw)

    def __enter__(self):
        self.proc = subprocess.Popen(
            [sys.executable, str(self.TOOL), "--host", "127.0.0.1",
             "--port", str(self.port)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.time() + 300
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError("sovereign runtime exited at birth")
            try:
                self.client.complete_json("Reply with {} only.", "go")
                return self
            except Exception:
                time.sleep(2)
        raise RuntimeError("sovereign runtime never became ready")

    def __exit__(self, *exc):
        if self.proc is not None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=15)
            except Exception:
                self.proc.kill()
        return False


MODELS_ROOT = Path(os.path.expanduser("~/workspace/local-models"))


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _specialty_engine(scope):
    """The pinned engine for a specialty scope, read from the
    provisioning manifests under ~/workspace/local-models (the
    2026-12-02 provisioning pass). Returns None when the node
    carries no engine for the scope: the scope then stands Not
    Demonstrated, never silently covered by the general model."""
    root = MODELS_ROOT
    try:
        if scope == "speech_to_text":
            m = json.loads((root / "stt" / "manifest.json").read_text())
            return {"engine": m["engine"],
                    "model_hash": m["model_sha256"],
                    "binary": root / "build" / "whisper.cpp" / "build"
                              / "bin" / "whisper-cli",
                    "weights": root / "stt" / "weights" / m["model"]}
        if scope == "text_to_speech":
            m = json.loads((root / "tts" / "manifest.json").read_text())
            return {"engine": m["engine"],
                    "model_hash": m["model_sha256"],
                    "binary": root / "tts" / "venv" / "bin" / "piper",
                    "weights": root / "tts" / "voices" / m["model"]}
        if scope == "image_generation":
            m = json.loads(
                (root / "image" / "manifest.json").read_text())
            return {"engine": m["engine"],
                    "model_hash": m["runtime_form_sha256"],
                    "binary": root / "build" / "stable-diffusion.cpp"
                              / "build" / "bin" / "sd-cli",
                    "weights": root / "image" / "weights"
                               / "sd15-q8_0.gguf"}
    except (OSError, KeyError, ValueError):
        return None
    return None


class LocalLane:
    """The keyless local framework over one resident KV chain."""

    def __init__(self, root, kv_id="LocalLane", client=None):
        self.root = root
        try:
            self.resident = KVAssistantResident(root)
        except Exception:
            self.resident = KVAssistantResident.install(root, kv_id)
        self.client = client

    # -- the sort ----------------------------------------------------
    def sort(self, act_id, item, chamber=None):
        """Route one incoming item. Deterministic classes are settled
        by code; the rest are the local model's act, receipted either
        way. Returns the verdict dict."""
        t0 = time.time()
        arith = deterministic_arithmetic(item)
        if arith is not None:
            verdict = {"route": "local", "class": "arithmetic",
                       "reason": "pure arithmetic is computed exactly "
                                 "by code, never by a model",
                       "answer": arith, "model_hash": None,
                       "elapsed_ms": int((time.time() - t0) * 1000)}
        else:
            if self.client is None:
                raise RuntimeError("no local model client bound")
            parsed, model_hash, elapsed_ms = self.client.complete_json(
                SORT_SYSTEM, item)
            verdict = self._verify(
                item, self._verdict(parsed, model_hash, elapsed_ms))
        self.resident._append_pair("local_sort", {
            "act_id": act_id, "item": item[:400], **verdict})
        self._performance(chamber, act_id, "sort",
                          verdict["elapsed_ms"], "discharged", "INSTANT")
        return verdict

    # The verifier gate over sort verdicts (the planner-executor
    # pattern's standing rule: local output counts when verified).
    # One named failure class: an imperative work order — no question
    # asked — routed to deliberation or the record. The overturn is
    # receipted with the model's own route beside it, so the model's
    # raw accuracy stays measurable in the ratings.
    _IMPERATIVE = re.compile(
        r"\b(fix|build|file|add|update|repair|implement|create|"
        r"remove|delete|install|change|make it pass|make .{0,30} pass)\b",
        re.IGNORECASE)
    _QUESTION = re.compile(r"\?|^(why|what|whether|how|when|who|is|are|"
                           r"does|do|should)\b", re.IGNORECASE)

    def _verify(self, item, verdict):
        if verdict["route"] in ("sandbox", "record") \
                and not self._QUESTION.search(item or "") \
                and self._IMPERATIVE.search(item or ""):
            return {**verdict, "route": "build_lanes", "class": "work",
                    "reason": "verifier: an imperative work order is "
                              "work, not a matter for deliberation",
                    "verifier": "imperative_work_order",
                    "model_route": verdict["route"]}
        return verdict

    @staticmethod
    def _verdict(parsed, model_hash, elapsed_ms):
        route = (parsed or {}).get("route")
        if route not in ROUTES:
            return {"route": "build_lanes", "class": "sort_unresolved",
                    "reason": "the local sort produced no clean verdict; "
                              "the item goes to the Build Lanes whole, "
                              "never dropped",
                    "model_hash": model_hash, "elapsed_ms": elapsed_ms}
        return {"route": route,
                "class": ROUTE_CLASS[route],
                "reason": str(parsed.get("reason", ""))[:300],
                "model_hash": model_hash, "elapsed_ms": elapsed_ms}

    # -- local work --------------------------------------------------
    def do(self, act_id, instruction, chamber=None, scope="transform"):
        """A local-class act performed by the local model and
        dual-receipted, stamped with its specialty scope (see
        SPECIALTIES) and the hash of the model that performed it."""
        if scope not in SPECIALTIES:
            raise ValueError(f"unknown specialty scope: {scope}")
        if scope == "text_to_speech":
            out = Path(self.root) / "artifacts" / f"{act_id}.wav"
            r = self.speak(act_id, instruction, out, chamber=chamber)
            return {"result": str(out), **r}
        if scope == "speech_to_text":
            r = self.transcribe(act_id, instruction, chamber=chamber)
            return {"result": r["text"], **r}
        if scope == "image_generation":
            out = Path(self.root) / "artifacts" / f"{act_id}.png"
            r = self.generate_image(act_id, instruction, out,
                                    chamber=chamber)
            return {"result": str(out), **r}
        if self.client is None:
            raise RuntimeError("no local model client bound")
        parsed, model_hash, elapsed_ms = self.client.complete_json(
            "You perform the requested transformation and reply with "
            "one JSON object only: {\"result\": R} where R is the "
            "result as a string.", instruction)
        result = str((parsed or {}).get("result", ""))
        self.resident._append_pair("local_act", {
            "act_id": act_id, "scope": scope,
            "instruction": instruction[:400],
            "result": result[:2000], "model_hash": model_hash,
            "elapsed_ms": elapsed_ms})
        self._performance(chamber, act_id, scope,
                          elapsed_ms, "discharged", "INTERMEDIATE")
        return {"result": result, "model_hash": model_hash,
                "scope": scope, "elapsed_ms": elapsed_ms}

    # -- specialty engines -------------------------------------------
    def _specialty(self, act_id, scope, chamber, run, payload):
        """Run one specialty engine act: the engine is the pinned one
        from the provisioning manifest, the act is dual-receipted
        with the performing model's hash and the input/output
        hashes, and a performance row is receipted under the scope.
        Fails closed when the node carries no engine for the scope."""
        eng = _specialty_engine(scope)
        if (eng is None or not Path(eng["binary"]).exists()
                or not Path(eng["weights"]).exists()):
            raise RuntimeError(
                f"no local engine for scope {scope} on this node")
        t0 = time.time()
        run(eng)
        elapsed_ms = int((time.time() - t0) * 1000)
        payload.update({"act_id": act_id, "scope": scope,
                        "engine": eng["engine"],
                        "model_hash": eng["model_hash"],
                        "elapsed_ms": elapsed_ms})
        self.resident._append_pair("local_specialty_act", payload)
        self._performance(chamber, act_id, scope, elapsed_ms,
                          "discharged", "INTERMEDIATE")
        return payload

    def transcribe(self, act_id, audio_path, chamber=None):
        """speech_to_text: whisper.cpp over the pinned small.en
        weights. Any input audio is resampled to 16 kHz mono first
        (whisper's input form); the transcript is the output."""
        audio_path = Path(audio_path)
        work = Path(self.root) / "artifacts"
        work.mkdir(parents=True, exist_ok=True)
        wav16 = work / f"{act_id}.16k.wav"
        out_base = work / f"{act_id}.transcript"
        payload = {"input": str(audio_path),
                   "input_sha256": _sha256_file(audio_path)}

        def run(eng):
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", str(audio_path),
                 "-ar", "16000", "-ac", "1", str(wav16)],
                check=True)
            subprocess.run(
                [str(eng["binary"]), "-m", str(eng["weights"]),
                 "-f", str(wav16), "-otxt", "-of", str(out_base)],
                check=True, capture_output=True)
            payload["text"] = Path(
                str(out_base) + ".txt").read_text().strip()
        return self._specialty(act_id, "speech_to_text", chamber,
                               run, payload)

    def speak(self, act_id, text, out_path, chamber=None):
        """text_to_speech: Piper over the pinned lessac voice."""
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"text": text[:400], "output": str(out_path)}

        def run(eng):
            subprocess.run(
                [str(eng["binary"]), "-m", str(eng["weights"]),
                 "-f", str(out_path)],
                input=text.encode(), check=True, capture_output=True)
            payload["output_sha256"] = _sha256_file(out_path)
        return self._specialty(act_id, "text_to_speech", chamber,
                               run, payload)

    def generate_image(self, act_id, prompt, out_path, chamber=None,
                       steps=20, weight_type=None):
        """image_generation: stable-diffusion.cpp over the pinned
        SD 1.5 weights in their converted GGUF runtime form (the
        form that stages within this node's memory budget). A
        weight_type requantizes in memory at load and is recorded
        on the receipt when used; the stamped hash is always the
        weights file's own."""
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"prompt": prompt[:400], "output": str(out_path)}
        if weight_type:
            payload["weight_type"] = weight_type

        def run(eng):
            cmd = [str(eng["binary"]), "-m", str(eng["weights"]),
                   "-p", prompt, "-W", "256", "-H", "256",
                   "--steps", str(steps), "--seed", "42",
                   "-o", str(out_path)]
            if weight_type:
                cmd += ["--type", weight_type]
            log_path = out_path.with_suffix(".log")
            with open(log_path, "wb") as log:
                proc = subprocess.run(
                    cmd, stdout=log, stderr=subprocess.STDOUT)
            if proc.returncode != 0:
                tail = log_path.read_text(errors="replace")[-400:]
                raise RuntimeError(
                    f"sd-cli failed ({proc.returncode}): {tail}")
            payload["output_sha256"] = _sha256_file(out_path)
        return self._specialty(act_id, "image_generation", chamber,
                               run, payload)

    def _performance(self, chamber, act_id, capability, elapsed_ms,
                     outcome, depth_class):
        if chamber is None:
            return
        if __package__:
            from . import ratings
        else:
            import ratings
        ratings.record_performance(
            chamber, act_id + ":perf", lane="local:keyless",
            capability=capability, elapsed_ms=int(elapsed_ms),
            outcome=outcome, depth_class=depth_class,
            cost_microusd=0)

    def replay(self):
        return self.resident.replay()
