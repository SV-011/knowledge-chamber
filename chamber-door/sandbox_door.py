#!/usr/bin/env python3
"""SANDBOX DOOR -- the write door to the Knowledge Chamber (Sandbox).

Built 2026-12-11 (round 3 of the escrow-delivery confirmation
exercise) after round 2 measured the chamber's ingress as
WRITE-ONE: every lane could read the docket (mirrors, coordination
folder) but no lane could file a position from its own surface;
all seven outside positions stood by coordinator carriage.

This door ends the carriage. A lane files its OWN bytes:

  POST /sandbox/register  {lane, key}
      Derives the lane's address from its key and records
      lane -> address in the lane-key registry. First registration
      binds; a later registration for the same lane must present
      the same key or it is refused (LANE_KEY_MISMATCH).

  POST /sandbox/position  {matter_id, lane, key, position}
      The presented key must derive the registered address for
      the claimed lane (403 otherwise). The position text is
      appended VERBATIM to the chamber by the chamber module
      itself, attributed to the registered lane -- attribution by
      construction, no coordinator composition in between.
      Governance binds the transition, never the ingress: the
      chamber's own rules refuse unknown or determined matters,
      and the refusal is surfaced to the filer as-is.

  SIGNATURE ROUTE (added 2026-12-11, option (c) of the doorless-
  lane determination): a lane that can sign but must not send its
  secret uses the same two endpoints with a signature instead of
  a key. Keys never travel; signatures do.

  POST /sandbox/register  {lane, address, signature}
      signature is an Ethereum personal_sign (EIP-191) over:
        STEGVERSE SANDBOX REGISTER\nlane: <lane>\naddress: <address>
      The recovered signer must equal the claimed address
      (proof of possession without the secret). First
      registration binds; a different address for a registered
      lane is refused (LANE_KEY_MISMATCH), as with the key form.

  POST /sandbox/position  {matter_id, lane, position, signature}
      signature is a personal_sign over:
        STEGVERSE SANDBOX POSITION\nlane: <lane>\nmatter: <id>\n---\n<position>
      The recovered signer must equal the lane's registered
      address (403 SIGNATURE_MISMATCH otherwise). An identical
      position already filed by the same lane on the same matter
      is refused (DUPLICATE_POSITION): a replayed signature
      appends nothing. The key form above remains available.

  GET  /sandbox/docket          docket summary (state per matter)
  GET  /sandbox/matter/<id>     the full matter: question,
                                positions, determination
  GET  /sandbox/health

The key is the credential (the testing form, as with the escrow
package gate): the private half transits only the caller's own
HTTPS request to this door. Stdlib only. Demand-instantiated
under systemd socket activation; the chamber record on disk is
what stands, this process holds nothing between acts.

REPO HOME (Offload Leg 7): this door operates from the
SV-011/knowledge-chamber repository. Its chamber package is the
repo's stegverse/kv_assistant package; its chamber root and
lane-address registry are the repo-carried chamber-state export,
materialized by chamber-state/assemble.py. No path in this file
names a coordinator workspace.
"""

import importlib.util
import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("SANDBOX_DOOR_PORT", "8829"))
# REPO HOME (Offload Leg 7, 2026-12-29): the door's paths resolve
# against this repository, never against a coordinator workspace.
# Every path is overridable by environment; the defaults are the
# repo-carried state (chamber-state/, materialized by
# chamber-state/assemble.py via chamber-door/install.sh) and the
# repo-carried chamber package (stegverse/kv_assistant/).
_DOOR_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.environ.get("SANDBOX_DOOR_REPO_DIR",
                          os.path.dirname(_DOOR_DIR))
CHAMBER_ROOT = os.environ.get(
    "SANDBOX_DOOR_CHAMBER_ROOT",
    os.path.join(REPO_DIR, "chamber-state", "root"))
REGISTRY_FILE = os.environ.get(
    "SANDBOX_DOOR_REGISTRY",
    os.path.join(REPO_DIR, "chamber-state", "lane_keys.json"))
PACKAGE_DIR = os.environ.get(
    "SANDBOX_DOOR_PACKAGE_DIR",
    os.path.join(REPO_DIR, "stegverse", "kv_assistant"))
IDLE_EXIT_SECONDS = 240

sys.path.insert(0, PACKAGE_DIR)

_spec = importlib.util.spec_from_file_location(
    "chamber_mod", os.path.join(PACKAGE_DIR, "chamber.py"))
_chamber_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_chamber_mod)

# --- secp256k1 + Keccak-256 key derivation -----------------------
# Copied verbatim from the document-escrow service (its key_address
# is verified against the canonical test vector and against the
# live gate); copied rather than imported because the escrow
# module's own `chain` import collides with the chamber package's.
_KECCAK_RC = [
    0x0000000000000001, 0x0000000000008082, 0x800000000000808a,
    0x8000000080008000, 0x000000000000808b, 0x0000000080000001,
    0x8000000080008081, 0x8000000000008009, 0x000000000000008a,
    0x0000000000000088, 0x0000000080008009, 0x000000008000000a,
    0x000000008000808b, 0x800000000000008b, 0x8000000000008089,
    0x8000000000008003, 0x8000000000008002, 0x8000000000000080,
    0x000000000000800a, 0x800000008000000a, 0x8000000080008081,
    0x8000000000008080, 0x0000000080000001, 0x8000000080008008]
_KECCAK_R = [[0, 36, 3, 41, 18], [1, 44, 10, 45, 2],
             [62, 6, 43, 15, 61], [28, 55, 25, 21, 56],
             [27, 20, 39, 8, 14]]
_M64 = (1 << 64) - 1


def _rol64(x, n):
    return ((x << n) | (x >> (64 - n))) & _M64 if n else x


def _keccak_f1600(a):
    for rc in _KECCAK_RC:
        c = [a[x] ^ a[x + 5] ^ a[x + 10] ^ a[x + 15] ^ a[x + 20]
             for x in range(5)]
        d = [c[(x - 1) % 5] ^ _rol64(c[(x + 1) % 5], 1)
             for x in range(5)]
        for x in range(5):
            for y in range(5):
                a[x + 5 * y] ^= d[x]
        b = [0] * 25
        for x in range(5):
            for y in range(5):
                b[y + 5 * ((2 * x + 3 * y) % 5)] = _rol64(
                    a[x + 5 * y], _KECCAK_R[x][y])
        for x in range(5):
            for y in range(5):
                a[x + 5 * y] = b[x + 5 * y] ^ (
                    (~b[(x + 1) % 5 + 5 * y] & _M64)
                    & b[(x + 2) % 5 + 5 * y])
        a[0] ^= rc


def keccak256(data):
    rate = 136
    padded = bytearray(data)
    padded.append(0x01)
    while len(padded) % rate != rate - 1:
        padded.append(0x00)
    padded.append(0x80)
    a = [0] * 25
    for off in range(0, len(padded), rate):
        block = padded[off:off + rate]
        for i in range(rate // 8):
            a[i] ^= int.from_bytes(block[8 * i:8 * i + 8], "little")
        _keccak_f1600(a)
    return b"".join(a[i].to_bytes(8, "little") for i in range(4))


_EC_P = 0xfffffffffffffffffffffffffffffffffffffffffffffffffffffffefffffc2f
_EC_N = 0xfffffffffffffffffffffffffffffffebaaedce6af48a03bbfd25e8cd0364141
_EC_G = (0x79be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798,
         0x483ada7726a3c4655da4fbfc0e1108a8fd17b448a68554199c47d08ffb10d4b8)


def _ec_add(p, q):
    if p is None:
        return q
    if q is None:
        return p
    if p[0] == q[0] and (p[1] + q[1]) % _EC_P == 0:
        return None
    if p == q:
        m = (3 * p[0] * p[0]) * pow(2 * p[1], -1, _EC_P) % _EC_P
    else:
        m = (q[1] - p[1]) * pow(q[0] - p[0], -1, _EC_P) % _EC_P
    x = (m * m - p[0] - q[0]) % _EC_P
    return x, (m * (p[0] - x) - p[1]) % _EC_P


def _ec_mul(k, p):
    r = None
    while k:
        if k & 1:
            r = _ec_add(r, p)
        p = _ec_add(p, p)
        k >>= 1
    return r


def key_address(priv_hex):
    """Derive the EVM address of a secp256k1 private key."""
    h = str(priv_hex).strip().lower()
    if h.startswith("0x"):
        h = h[2:]
    k = int(h, 16)
    if not 1 <= k < _EC_N:
        raise ValueError("private key out of range")
    x, y = _ec_mul(k, _EC_G)
    pub = x.to_bytes(32, "big") + y.to_bytes(32, "big")
    return "0x" + keccak256(pub)[-20:].hex()


def _point_address(pt):
    pub = pt[0].to_bytes(32, "big") + pt[1].to_bytes(32, "big")
    return "0x" + keccak256(pub)[-20:].hex()


def ecdsa_recover(digest, sig_hex):
    """Recover the signer address of an ECDSA signature over a
    32-byte digest (secp256k1, v in {27,28} or {0,1})."""
    try:
        s = str(sig_hex).strip().lower()
        if s.startswith("0x"):
            s = s[2:]
        raw = bytes.fromhex(s)
        if len(raw) != 65:
            return None
        r = int.from_bytes(raw[0:32], "big")
        sv = int.from_bytes(raw[32:64], "big")
        v = raw[64]
        if v >= 27:
            v -= 27
        if v not in (0, 1) or not (1 <= r < _EC_N) \
                or not (1 <= sv < _EC_N):
            return None
        x = r
        y2 = (pow(x, 3, _EC_P) + 7) % _EC_P
        y = pow(y2, (_EC_P + 1) // 4, _EC_P)
        if (y & 1) != v:
            y = _EC_P - y
        big_r = (x, y)
        z = int.from_bytes(digest, "big") % _EC_N
        rinv = pow(r, -1, _EC_N)
        q = _ec_mul(rinv, _ec_add(_ec_mul(sv, big_r),
                                  _ec_mul((-z) % _EC_N, _EC_G)))
        if q is None:
            return None
        return _point_address(q)
    except Exception:
        return None


def personal_digest(msg_bytes):
    """EIP-191 personal_sign digest of a message."""
    prefix = b"\x19Ethereum Signed Message:\n" \
        + str(len(msg_bytes)).encode()
    return keccak256(prefix + msg_bytes)


def register_payload(lane, address):
    return ("STEGVERSE SANDBOX REGISTER\nlane: %s\naddress: %s"
            % (lane, address)).encode()


def position_payload(lane, matter_id, position):
    return ("STEGVERSE SANDBOX POSITION\nlane: %s\nmatter: %s\n"
            "---\n%s" % (lane, matter_id, position)).encode()

LOCK = threading.Lock()
LANE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 \-_/()]{0,63}$")
_last_act = time.monotonic()


def load_registry():
    try:
        with open(REGISTRY_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_registry(reg):
    tmp = REGISTRY_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(reg, f, indent=1, sort_keys=True)
    os.replace(tmp, REGISTRY_FILE)


def chamber():
    return _chamber_mod.Chamber(CHAMBER_ROOT)


def derive(key):
    try:
        return key_address(str(key).strip().lower())
    except Exception:
        return None


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj, indent=1).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            return None
        if n <= 0 or n > 256 * 1024:
            return None
        try:
            return json.loads(self.rfile.read(n))
        except Exception:
            return None

    def do_GET(self):
        global _last_act
        _last_act = time.monotonic()
        if self.path == "/sandbox/health":
            with LOCK:
                ch = chamber()
                rep = ch.replay()[1]
                d = ch.docket()
            self._send(200, {"status": "ok", "service": "sandbox-door",
                             "chamber_entries": rep["entries"],
                             "chamber_replay": rep["verdict"],
                             "matters_open": d["open"],
                             "matters_determined": d["determined"]})
            return
        if self.path == "/sandbox/docket":
            with LOCK:
                d = chamber().docket()
            out = [{"matter_id": m["matter_id"], "state": m["state"],
                    "positions": len(m["positions"]),
                    "opened_by": m.get("opened_by", "")}
                   for m in sorted(d["matters"],
                                   key=lambda x: x["matter_id"])]
            self._send(200, {"matters": out,
                             "open": d["open"],
                             "determined": d["determined"]})
            return
        if self.path.startswith("/sandbox/matter/"):
            mid = self.path[len("/sandbox/matter/"):]
            with LOCK:
                m = chamber().matter(mid)
            if m is None:
                self._send(404, {"error": "unknown matter",
                                 "failure_code": "UNKNOWN_MATTER"})
            else:
                self._send(200, m)
            return
        self._send(404, {"error": "not found"})

    def do_POST(self):
        global _last_act
        _last_act = time.monotonic()
        body = self._body()
        if body is None:
            self._send(400, {"error": "JSON body required",
                             "failure_code": "BODY_FORM"})
            return
        if self.path == "/sandbox/register":
            lane = str(body.get("lane", "")).strip()
            if body.get("signature") is not None:
                addr = str(body.get("address", "")).strip().lower()
                if not LANE_RE.match(lane) \
                        or not re.match(r"^0x[0-9a-f]{40}$", addr):
                    self._send(422, {"error": "lane or address form "
                                              "unreadable",
                                     "failure_code": "REGISTER_FORM"})
                    return
                signer = ecdsa_recover(
                    personal_digest(register_payload(lane, addr)),
                    body.get("signature", ""))
                if signer != addr:
                    self._send(403, {"error": "signature does not "
                                              "recover the claimed "
                                              "address",
                                     "failure_code":
                                         "SIGNATURE_MISMATCH"})
                    return
            else:
                addr = derive(body.get("key", ""))
                if not LANE_RE.match(lane) or addr is None:
                    self._send(422, {"error": "lane form or key "
                                              "unreadable",
                                     "failure_code": "REGISTER_FORM"})
                    return
            with LOCK:
                reg = load_registry()
                if lane in reg:
                    if reg[lane] != addr:
                        self._send(409, {
                            "error": "lane already registered to a "
                                     "different key",
                            "failure_code": "LANE_KEY_MISMATCH"})
                        return
                    self._send(200, {"registered": True, "already": True,
                                     "lane": lane, "address": addr})
                    return
                reg[lane] = addr
                save_registry(reg)
            self._send(200, {"registered": True, "lane": lane,
                             "address": addr})
            return
        if self.path == "/sandbox/position":
            lane = str(body.get("lane", "")).strip()
            matter_id = str(body.get("matter_id", "")).strip()
            position = body.get("position")
            sig_form = body.get("signature") is not None
            addr = None if sig_form else derive(body.get("key", ""))
            if (addr is None and not sig_form) \
                    or not isinstance(position, str) \
                    or not position.strip():
                self._send(422, {"error": "key or signature, lane, "
                                          "matter_id and a non-empty "
                                          "position required",
                                 "failure_code": "POSITION_FORM"})
                return
            with LOCK:
                reg = load_registry()
                if lane not in reg:
                    self._send(403, {"error": "lane not registered",
                                     "failure_code": "LANE_NOT_REGISTERED"})
                    return
                if sig_form:
                    signer = ecdsa_recover(
                        personal_digest(position_payload(
                            lane, matter_id, position)),
                        body.get("signature", ""))
                    if signer != reg[lane]:
                        self._send(403, {
                            "error": "signature does not recover "
                                     "the registered lane address",
                            "failure_code": "SIGNATURE_MISMATCH"})
                        return
                    m = chamber().matter(matter_id)
                    if m is not None and any(
                            p.get("party") == lane
                            and p.get("position") == position
                            for p in m.get("positions", [])):
                        self._send(409, {
                            "verdict": "REFUSED",
                            "error": "identical position already "
                                     "filed by this lane on this "
                                     "matter",
                            "failure_code": "DUPLICATE_POSITION"})
                        return
                elif reg[lane] != addr:
                    self._send(403, {"error": "key does not match the "
                                              "registered lane address",
                                     "failure_code": "LANE_KEY_MISMATCH"})
                    return
                slug = re.sub(r"[^a-z0-9]+", "-",
                              lane.lower()).strip("-")[:24]
                act_id = "door-%d-%s" % (int(time.time()), slug)
                out = chamber().file_position(act_id, matter_id, lane,
                                              position)
            if out.get("verdict") == "FILED":
                self._send(200, out)
            else:
                self._send(409, out)
            return
        self._send(404, {"error": "not found"})


class DoorServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_timeout(self):
        raise TimeoutError()


def main():
    fds = []
    raw = os.environ.get("LISTEN_FDS")
    if raw:
        try:
            fds = [int(x) for x in raw.split(":") if x]
        except ValueError:
            fds = []
    if fds:
        import socket as s
        sock = s.socket(fileno=3)
        srv = DoorServer(("127.0.0.1", PORT), Handler,
                         bind_and_activate=False)
        srv.socket = sock
        srv.server_address = sock.getsockname()
    else:
        srv = DoorServer(("127.0.0.1", PORT), Handler)
    srv.socket.settimeout(IDLE_EXIT_SECONDS)
    try:
        while True:
            srv.handle_request()
            if time.monotonic() - _last_act > IDLE_EXIT_SECONDS:
                break
    except (TimeoutError, KeyboardInterrupt):
        pass


if __name__ == "__main__":
    main()
