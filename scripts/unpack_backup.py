"""Extract Insiyab data files only; never apply archive modes, links or owners."""

import shutil
import sys
import tarfile
from pathlib import Path, PurePosixPath


def unpack(archive, destination):
    required = {"manifest.txt", "database.dump"}
    with tarfile.open(archive, "r|gz") as tar:
        for member in tar:
            name = PurePosixPath(member.name)
            if not name.parts or name.is_absolute() or ".." in name.parts:
                raise ValueError("unsafe path")
            if name.parts[0] != "media" and str(name) not in required:
                raise ValueError("unexpected member")
            dest = destination / name
            if member.isdir() and name.parts[0] == "media":
                dest.mkdir(parents=True, exist_ok=True)
            elif member.isreg() and str(name) != "media":
                dest.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(member) as source, dest.open("xb") as out:
                    shutil.copyfileobj(source, out)
            else:
                raise ValueError("links and special entries are prohibited")
    if not (destination / "media").is_dir() or not (destination / "database.dump").is_file():
        raise ValueError("incomplete archive")
    with (destination / "manifest.txt").open("rb") as manifest:
        if manifest.readline(64) != b"insiyab-backup-v4\n":
            raise ValueError("invalid backup format")


if __name__ == "__main__":
    try:
        unpack(sys.argv[1], Path(sys.argv[2]))
    except (OSError, EOFError, tarfile.TarError, ValueError) as exc:
        raise SystemExit(f"تعذّرت قراءة نسخة انسياب — {exc}") from exc
