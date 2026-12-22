import hashlib, json, os, threading

def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()

def _read_jsonl(path):
    """Read a JSONL record with torn-tail tolerance (cure, 2026-12-19,
    Part 7 Test 1 finding, carried to the SDK from the anchor cure).
    A torn final line -- a crash mid-append left a last line that is
    not newline-terminated and does not parse -- is not an entry and
    never was one: it is excluded and reported as
    torn = {'bytes': N, 'after_entries': M}. A parse failure on any
    earlier line, or on a newline-terminated last line, is interior
    corruption and raises, exactly as before.
    Returns (entries, torn, valid_bytes); valid_bytes is the offset
    just past the last complete entry line."""
    if not os.path.exists(path):
        return [], None, 0
    with open(path, 'rb') as f:
        raw = f.read()
    if not raw:
        return [], None, 0
    terminated = raw.endswith(b'\n')
    chunks = raw.split(b'\n')
    nonempty = [i for i, c in enumerate(chunks) if c.strip()]
    out, torn, valid_bytes = [], None, 0
    offset = 0
    for i, chunk in enumerate(chunks):
        end = offset + len(chunk) + (1 if i < len(chunks) - 1 else 0)
        if chunk.strip():
            try:
                out.append(json.loads(chunk))
                valid_bytes = end
            except ValueError:
                if i == nonempty[-1] and not terminated:
                    torn = {'bytes': len(chunk), 'after_entries': len(out)}
                    break
                raise
        offset = end
    return out, torn, valid_bytes

class Chain:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.entries, self.torn_tail, self._valid_bytes = _read_jsonl(path)
    def _disk_entries(self):
        entries, torn, valid_bytes = _read_jsonl(self.path)
        self.torn_tail = torn
        self._valid_bytes = valid_bytes
        return entries
    def _sync(self):
        # Adopt the file's entries when they strictly extend ours with a
        # matching prefix (another process appended since we loaded).
        # Returns False when the file and memory disagree in the overlap:
        # an existing fork, which no append may deepen.
        disk = self._disk_entries()
        if len(disk) >= len(self.entries) and \
           [e['hash'] for e in disk[:len(self.entries)]] == \
           [e['hash'] for e in self.entries]:
            self.entries = disk
            return True
        return False
    def _truncate_torn(self):
        if self.torn_tail is not None and os.path.exists(self.path):
            with open(self.path, 'r+b') as f:
                f.truncate(self._valid_bytes)
            self.torn_tail = None
    def append(self, entry):
        with self.lock:
            if not self._sync():
                raise RuntimeError(
                    'chain file diverged from memory; refusing to append')
            self._truncate_torn()
            e = dict(entry)
            e['seq'] = len(self.entries) + 1
            e['prev_hash'] = self.entries[-1]['hash'] if self.entries else 'GENESIS'
            e['hash'] = hashlib.sha256(canon({k: v for k, v in e.items() if k != 'hash'})).hexdigest()
            with open(self.path, 'a') as f: f.write(json.dumps(e, sort_keys=True) + '\n')
            self.entries.append(e)
            return e
    def replay(self):
        # The file is the record: when memory and the file disagree, the
        # verdict is computed over the file's entries, never the cache.
        if self._sync():
            entries = self.entries
        else:
            entries = self._disk_entries()
        torn = self.torn_tail
        prev = 'GENESIS'
        for i, e in enumerate(entries, 1):
            if e['seq'] != i or e['prev_hash'] != prev: return {'verdict': 'DIVERGED', 'at': i, 'torn_tail': torn}
            h = hashlib.sha256(canon({k: v for k, v in e.items() if k != 'hash'})).hexdigest()
            if h != e['hash']: return {'verdict': 'DIVERGED', 'at': i, 'torn_tail': torn}
            prev = e['hash']
        return {'verdict': 'MATCH', 'entries': len(entries),
                'terminal_anchor': entries[-1]['hash'] if entries else None,
                'torn_tail': torn}
