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
        if base[name] != current[name]:
            raise ValueError("Unexpected R028 source change: " + name)
    return {k: checked(root, k, pin) for k, pin in current.items()}


def isolate_standing(data):
    # The original SDK uses the same path as the assistant's install view.
    before = b'STANDING = "standing.json"'
    if data.count(before) != 1:
        raise ValueError("Unknown SDK standing layout")
    return data.replace(before, b'STANDING = "capability_standing.json"')


def build(sdk, target):
    files = carrier(ROOT)
    files["MANIFEST.source.sha256"] = "".join(
        f"{digest(files[n])}  ./{n}\n" for n in sorted(files)
    ).encode()
    for name, pin in INPUTS.items():
        data = checked(sdk, name, pin)
        if name == "capability_install.py":
            data = isolate_standing(data)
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
