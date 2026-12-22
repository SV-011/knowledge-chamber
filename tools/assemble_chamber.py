"""Build an offline F01 review ZIP from a trusted checkout and two pinned files."""
import argparse
import hashlib
import io
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BASE = "01afdcb84308452b83241479ec923dc77ba516bbd6d53cd648fcd1f070855732"
INPUTS = {
    "projection.py": "e4f5600f35d513bc224189c84df0e5ab3d7d3ef2445df679665c0d5eb028ed31",
    "capability_install.py": "14b8f1eda5bc6f85d033dadc9f9630d0098aba8b563044c35d3344d61c70c8ef",
}
EXTRA = {"tests/sdk_integration.py", "tests/test_sdk_assembly.py",
         "tools/assemble_chamber.py", "MANIFEST.r028.sha256"}
DOCS = {"README.md", "docs/CHAMBER_IMPORT_REPAIR_MIRROR_HANDOFF.md"}


# Explicit, reviewed deltas from the R028 source inventory. Keep every other pin.
UPDATED = {
    "stegverse/kv_assistant/eos_app.py": "338cb42309f2acd7e753429e1dd663747a9ba9f954bd405ad09945ae9eeb6bdf",
    "stegverse/kv_assistant/resident.py": "f941734457f148572a58f58535a1cacea3860ceceb6f0b0f95c77f557921502d",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(root, name, expected):
    path = root / name
    if (path.is_symlink() or not path.is_file()
            or path.resolve() != root.resolve() / name):
        raise ValueError("Missing or indirect file: " + name)
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError("Digest mismatch: " + name)
    return data


def inventory(data):
    rows = {}
    for line in data.decode("utf-8").splitlines():
        sha, name = line.split("  ./", 1)
        if name in rows:
            raise ValueError("Duplicate manifest member")
        rows[name] = sha
    return rows


def carrier(root):
    base = inventory(checked(root, "MANIFEST.r028.sha256", BASE))
    source = root / "MANIFEST.source.sha256"
    current = inventory((source if source.is_file() else root / "MANIFEST.sha256").read_bytes())
    if set(current) != set(base) | EXTRA:
        raise ValueError("Unexpected carrier inventory")
    for name in set(base) - DOCS:
        if UPDATED.get(name, base[name]) != current[name]:
            raise ValueError("Unexpected R028 source change: " + name)
    return {k: checked(root, k, pin) for k, pin in current.items()}


def isolate_standing(data):
    # The original SDK uses the same path as the assistant's install view.
    before = b'STANDING = "standing.json"'
    if data.count(before) != 1:
        raise ValueError("Unknown SDK standing layout")
    return data.replace(before, b'STANDING = "capability_standing.json"')


def replace_once(source, before, after):
    if source.count(before) != 1:
        raise ValueError("Unexpected SDK source layout")
    return source.replace(before, after)


def repair_installer(data):
    source = isolate_standing(data).decode()
    source = replace_once(source, "import hashlib, json, os",
                          "import hashlib, json, os\nfrom pathlib import Path")
    for name in ("fp", "full"):
        source = replace_once(source, f'open({name}, "rb").read()',
                              f"Path({name}).read_bytes()")
    return source.encode()


def repair_projection(data):
    """Validate integer micro-USD and prevent recording rejected payments."""
    source = data.decode()
    source = replace_once(source, 'and not rule.get("price_microusd"):',
                          'and not _valid_price(rule.get("price_microusd")):')
    source = replace_once(source, 'def derive(resident, rule, issue=True):',
                          '''def _valid_price(value):
    return type(value) is int and value > 0


def derive(resident, rule, issue=True):''')
    source = replace_once(source, '    # compensable\n    paid = None',
                          '''    # Price and duplicated scope fields must agree with the rule.
    price = proj.get("price_microusd")
    rule = proj["rule"]
    if (scope != "compensable" or rule.get("scope") != scope
            or not _valid_price(price) or not _valid_price(rule.get("price_microusd"))
            or price != rule["price_microusd"] or _hash(rule) != proj["rule_hash"]):
        return _refuse(resident, proj, who, "invalid_payment_rule", act_id)
    paid = None''')
    source = replace_once(source, '    for e in resident.chain.entries:',
                          '''    entries = resident.chain.entries
    for e, member in zip(entries, entries[1:]):''')
    source = replace_once(source, '        if (e.get("amount") or 0) >= proj["price_microusd"]:',
                          '''        if (member.get("side") == "member"
                and member.get("prev_hash") == e["hash"]
                and all(e.get(k) == member.get(k)
                        for k in ("kind", "act_kind", "act_id", "refs", "parties", "amount"))
                and _valid_price(member.get("amount"))
                and _valid_price(e.get("amount")) and e["amount"] >= price):''')
    source = replace_once(source, '    if paid is None and pay is not None:',
                          '''    if paid is None and pay is not None:
        if (not isinstance(pay, dict) or not _valid_price(pay.get("amount"))
                or not isinstance(pay.get("act_id"), str) or not pay["act_id"].strip()):
            return _refuse(resident, proj, who, "invalid_payment", act_id)
        if pay["amount"] < price:
            return _refuse(resident, proj, who, "underpayment", act_id)''')
    source = replace_once(source, 'int(pay["amount"])', 'pay["amount"]')
    return source.encode()


def build(sdk, target):
    files = carrier(ROOT)
    files["MANIFEST.source.sha256"] = "".join(
        f"{digest(files[n])}  ./{n}\n" for n in sorted(files)
    ).encode()
    for name, pin in INPUTS.items():
        data = checked(sdk, name, pin)
        if name == "capability_install.py":
            data = repair_installer(data)
        else:
            data = repair_projection(data)
        files["stegverse/" + name] = data
    files["stegverse/__init__.py"] = b'"""Standalone F01 review package."""\n'
    files["MANIFEST.sha256"] = "".join(
        f"{digest(files[n])}  ./{n}\n" for n in sorted(files)
    ).encode()
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, files[name])
    data = stream.getvalue()
    with target.open("xb") as output:
        output.write(data)
    return digest(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sdk", type=Path, help="directory with both SDK sources")
    parser.add_argument("target", type=Path, help="new ZIP outside the checkout")
    args = parser.parse_args()
    print(build(args.sdk, args.target))
