"""Rebuild the reviewed runtime set into a new directory from original deliveries."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from ballots.artwork.archive import inspect, ROLES
from .verify import ROOT, metadata, require


def pack_one(source, apps, destination):
    require(source.is_file() and not source.is_symlink(), source)
    pack = inspect(source, apps)
    manifest = pack["manifest"]
    files = {"manifest.json": pack["sha"]}
    for record in manifest["native"] + manifest["designs"]:
        for role in ROLES:
            if role in record:
                ref = record[role]
                files[ref["file"]] = ref["sha256"]

    # The originals carry these two notices. Stop for review if the set changes.
    require(set(pack["licenses"]) == {"licenses/Font.txt", "licenses/Odoo.txt"}, source)
    for name in pack["licenses"]:
        files[name] = sha256((ROOT.parent / "docs" / name).read_bytes()).hexdigest()
    notices = {f"licenses/{name}.txt": (Path("/usr/share/common-licenses") / name).read_bytes()
               for name in ("GPL-3", "LGPL-3")}
    if manifest["app"]["key"] == "kitchen-display":
        notices["licenses/Naht.txt"] = (ROOT.parent / "docs/licenses/Naht.txt").read_bytes()

    path = destination / (manifest["packId"] + ".zip")
    with ZipFile(source) as original, ZipFile(path, "x") as output:
        sums = []
        for name in sorted(files.keys() | notices.keys()):
            if name in notices:
                data = notices[name]
            else:
                data = original.read(pack["root"] + name)
                require(sha256(data).hexdigest() == files[name], name)
            sums.append(f"{sha256(data).hexdigest()}  {name}\n")
            put(output, name, data)
        put(output, "SHA256SUMS", "".join(sums).encode())


def put(output, name, data):
    info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    output.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    catalog = json.loads((ROOT.parent / "catalog/initial.json").read_bytes())
    apps = {a["slug"]: a["id"] for a in catalog["apps"]}
    args.destination.mkdir()
    packs = args.destination / "packs"
    packs.mkdir()
    for source in sorted(args.source.glob("*.zip")):
        pack_one(source, apps, packs)
    for name, data in metadata(args.destination).items():
        (args.destination / name).write_bytes(data)
