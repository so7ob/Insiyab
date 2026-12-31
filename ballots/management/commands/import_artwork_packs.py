import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from ballots.artwork.archive import STYLES
from ballots.artwork.importer import process, scan


class Command(BaseCommand):
    help = "Verify artwork ZIPs, preview changes or import to private design drafts."

    def add_arguments(self, parser):
        parser.add_argument("source", type=Path)
        mode = parser.add_mutually_exclusive_group(required=True)
        for flag in ("dry-run", "verify-only", "apply"):
            mode.add_argument("--"+flag, action="store_true")
        parser.add_argument("--app")
        parser.add_argument("--revision")
        parser.add_argument("--style", choices=STYLES)
        parser.add_argument("--draft", type=int, help="Explicit number of a selected style draft")
        parser.add_argument("--report", type=Path)

    def handle(self, **opts):
        source = opts["source"]
        if opts["draft"] is not None and not opts["style"]:
            raise CommandError("--draft requires --style")
        if not source.exists():
            raise CommandError(str(source))
        files = sorted(source.iterdir()) if source.is_dir() else [source]
        packs, report = scan(files, app=opts["app"], revision=opts["revision"])
        try:
            if not opts["verify_only"]:
                process(packs, report, apply=opts["apply"], style=opts["style"], draft=opts["draft"])
        except (ValueError, OSError) as error:
            report["errors"].append(str(error))
        value = json.dumps(report, ensure_ascii=False, indent=2)
        if opts["report"]:
            opts["report"].write_text(value+"\n", encoding="utf-8")
        self.stdout.write(value)
        if report["errors"]:
            raise CommandError("لم تُستورد الحزم. راجع الأخطاء في التقرير.")
