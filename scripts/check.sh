#!/usr/bin/env bash
set -euo pipefail
: "${INS_DB_NAME:?Set up an isolated test database first}"
sha256sum --check --strict --quiet SHA256SUMS
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py collectstatic --noinput --verbosity 0
while IFS= read -r -d "" file; do node --check "$file"; done < <(find static -type f -name "*.js" -print0)
for script in scripts/*.cjs; do node --check "$script"; done
for file in ./*.sh scripts/*.sh; do bash -n "$file"; done
python manage.py test --noinput
if [[ ${INS_BROWSER_TESTS:-0} == 1 ]]; then
    python manage.py test qa.preview_browser --noinput
    python manage.py test qa.ux_integrity qa.ux_voting qa.ux_navigation qa.ux_editor qa.ux_results qa.ux_integration qa.ux_shell --noinput
fi
