"""Check the exact published ZIP bytes and the original manifest set, without Django."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
MANIFEST_SET = "71fd5e9a9671f699db1dfc23f92e1c06221df918498ce2ca8808131d7df05304"
SCHEMA = "insiyab.artwork-library/1"


def require(ok, label):
    if not ok:
        raise ValueError(f"Artwork check failed: {label}")


def describe(path):
    require(path.is_file() and not path.is_symlink(), path)
    raw = path.read_bytes()
    require(raw.startswith(b"PK\x03\x04"), f"{path.name} must contain a ZIP, not a pointer")
    with ZipFile(path) as archive:
        info = archive.getinfo("manifest.json")
        require(info.file_size <= 2 * 1024**2, path)
        manifest = archive.read(info)
    data = json.loads(manifest)
    key, rev = data["app"]["key"], data["revision"]
    require(data["packId"] == f"{key}-{rev}" and path.name == f"{key}-{rev}.zip", path.name)
    styles = {}
    for native in data["native"]:
        style = native["styleId"]
        versions = Counter(r["revision"] for r in data["designs"] if r["styleId"] == style)
        styles[style] = {"native": native["revision"], "designs": dict(sorted(versions.items()))}
    return dict(key=key, revision=rev, path=f"packs/{path.name}", bytes=len(raw),
                sha256=sha256(raw).hexdigest(), manifestSha256=sha256(manifest).hexdigest(),
                styles=styles)


def metadata(root):
    folder = root / "packs"
    require(folder.is_dir() and not folder.is_symlink(), folder)
    paths = sorted(folder.iterdir())
    require(len(paths) == 74, f"expected 74 packs, found {len(paths)}")
    for path in paths:
        require(re.fullmatch(r"[a-z0-9-]+-R\d{2}\.zip", path.name), path.name)
    rows = sorted(map(describe, paths), key=lambda row: row["key"])
    require(len({row["key"] for row in rows}) == 74, "duplicate app")
    lines = "".join("{key} {revision} {manifestSha256}\n".format(**row) for row in rows)
    require(sha256(lines.encode()).hexdigest() == MANIFEST_SET, "unexpected manifests")
    library = dict(schema=SCHEMA, manifestSetSha256=MANIFEST_SET, packs=rows)
    index = (json.dumps(library, ensure_ascii=False, indent=2) + "\n").encode()
    sums = f"{sha256(index).hexdigest()}  index.json\n"
    sums += "".join("{sha256}  {path}\n".format(**row) for row in rows)
    return {"index.json": index, "SHA256SUMS": sums.encode()}


if __name__ == "__main__":
    for name, expected in metadata(ROOT).items():
        file = ROOT / name
        require(not file.is_symlink() and file.read_bytes() == expected, name)
    print(f"Verified 74 artwork ZIPs and manifests ({MANIFEST_SET})")
