"""Refresh the manifest from the reviewed Git index or package a clean HEAD."""
import argparse
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parent.parent
NAME = "Insiyab-V4.3.1"
MANIFEST = "SHA256SUMS"
PACKAGE_DIRS = {"accounts", "ballots", "catalog", "config", "docs", "qa", "scripts", "static", "templates"}
PACKAGE_FILES = {
    ".env.example", "README.md", "START.html", "CONTRIBUTING.md", "CHANGELOG.md",
    "install.sh", "manage.py", "ops.sh", "requirements.txt", "start.sh", "update.sh",
}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def package_files(tree):
    archive = git("archive", "--format=tar", tree, "--", *sorted(PACKAGE_DIRS | PACKAGE_FILES))
    with tarfile.open(fileobj=io.BytesIO(archive)) as src:
        for entry in src:
            if entry.isdir():
                continue
            if not entry.isfile():
                raise SystemExit(f"Unsupported archive entry {entry.name}")
            yield entry.name, src.extractfile(entry).read(), 0o755 if entry.mode & 0o111 else 0o644


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group(required=True)
    commands.add_argument("--refresh", action="store_true", help="Stage reviewed files first")
    commands.add_argument("--output", type=Path, help="New ZIP file outside the repository")
    args = parser.parse_args()
    if not args.refresh and git("status", "--porcelain"):
        raise SystemExit("Build from a clean checkout")
    tree = git("write-tree").decode().strip() if args.refresh else "HEAD"
    files = sorted(package_files(tree))
    manifest = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data, _ in files).encode()
    if args.refresh:
        (ROOT / MANIFEST).write_bytes(manifest)
        return
    if manifest != git("show", "HEAD:" + MANIFEST):
        raise SystemExit("SHA256SUMS is out of date")
    if args.output.resolve().is_relative_to(ROOT):
        raise SystemExit("Choose a destination outside the checkout")
    with zipfile.ZipFile(args.output, "x") as archive:
        for name, data, mode in [*files, (MANIFEST, manifest, 0o644)]:
            entry = zipfile.ZipInfo(f"{NAME}/{name}")
            entry.create_system = 3
            entry.external_attr = (0o100000 | mode) << 16
            archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    print(hashlib.sha256(args.output.read_bytes()).hexdigest(), args.output.name)


if __name__ == "__main__":
    main()
