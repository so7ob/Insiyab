#!/usr/bin/env bash
# In-place application upgrade for an existing managed Insiyab V4.0 through V4.6 installation.
# Applies the reviewed additive ballots migrations after the backup. Never runs install.sh,
# package managers, seeders or proxy configuration. Rollback only switches the app.
set -Eeuo pipefail
umask 022
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
BASE=$(cd -P -- "$(dirname -- "$0")" && pwd)
case "${1:-}" in
    --help|-h) printf '%s\n' 'sudo bash update.sh [--check]'; exit 0 ;;
    ''|--check) (( $# <= 1 )) || exit 2 ;;
    *) printf '%s\n' 'sudo bash update.sh [--check]' >&2; exit 2 ;;
esac

# Validate the extracted package before loading its helpers. Stage only listed files.
package() {
    /usr/bin/python3 -I - "$BASE" "${1:-}" <<'PY'
import hashlib, pathlib, re, sys
src = pathlib.Path(sys.argv[1])
dst = pathlib.Path(sys.argv[2]) if sys.argv[2] else None
manifest = (src / 'SHA256SUMS').read_bytes()
names = set()
for line in manifest.decode('utf-8').splitlines():
    match = re.fullmatch(r'([a-f0-9]{64})  ([a-zA-Z0-9._/-]+)', line)
    if not match:
        sys.exit('صيغة SHA256SUMS غير صحيحة.')
    digest, name = match.groups()
    if (name in names or any(part in ('', '.', '..') for part in name.split('/'))
        or name.split('/')[0] in {'venv', 'media', 'public', '.env', 'SHA256SUMS'}):
        sys.exit('مسار غير صالح في SHA256SUMS: ' + name)
    names.add(name)
    path = src / name
    if path.resolve() != path or not path.is_file():
        sys.exit('ملف مفقود أو غير صالح: ' + name)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        sys.exit('لا يتطابق الملف مع بصمة الحزمة: ' + name)
    if dst:
        target = dst / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as f:
            f.write(data)
        target.chmod(0o755 if name.endswith('.sh') or name == 'manage.py' else 0o644)
required = {'update.sh', 'manage.py', 'ops.sh', 'scripts/common.sh', 'requirements.txt',
            'config/wsgi.py', 'catalog/initial.json', 'ballots/studio.py', 'ballots/preview.py',
            'static/app/personal.js', 'static/app/neutral.svg', 'templates/launcher.html'}
required.update({'templates/navigation.html', 'templates/navigation_assets.html',
                 'ballots/templatetags/navigation.py', 'static/app/headers.js', 'static/styles/headers.css'})
required.update({'ballots/design.py', 'ballots/editions.py', 'ballots/collections.py',
                 'ballots/ideas.py', 'templates/collections/detail.html',
                 'static/app/collection_editor.js', 'static/app/collections.js'})
required.update({'ballots/artwork/archive.py', 'ballots/artwork/importer.py',
                 'ballots/artwork/library.py', 'ballots/management/commands/import_artwork_packs.py',
                 'templates/studio/packs.html', 'templates/studio/pack.html', 'static/studio/packs.js'})
required.update('ballots/migrations/' + migration + '.py' for migration in (
    '0002_round_show_when_closed', '0003_design_system', '0004_style_editions',
    '0005_account_collections', '0006_artwork_packs', '0007_saved_views', '0008_angle_policy',
    '0009_icon_projects', '0010_design_submissions',
))
required.update({'templates/editor.html','templates/review.html','scripts/derive.cjs','scripts/scene.cjs',
                 'ballots/editor/api.py','ballots/editor/review.py','ballots/editor/scenes.py',
                 'static/editor/account.js','static/editor/resources.js','static/naht/engine3.js',
                 'static/naht/soft.js','static/naht/views.js'})
if not required <= names:
    sys.exit('الحزمة غير مكتملة.')
if dst:
    (dst / 'SHA256SUMS').write_bytes(manifest)
PY
}
package
# shellcheck source=scripts/common.sh
source "$BASE/scripts/common.sh"
need_root
command -v prlimit >/dev/null && command -v node >/dev/null &&
    node -e 'process.exit(Number(process.versions.node.split(".")[0]) >= 18 ? 0 : 1)' ||
    die 'ثبّت nodejs بإصدار 18 أو أحدث وutil-linux قبل التحديث.'
lock_install
cd /
[[ -f $CONF/managed-v4 && -L $CURRENT && -f $ENVFILE && ! -L $ENVFILE ]] ||
    die 'يتطلب التحديث تثبيتًا سابقًا مكتملًا لانسياب.'
OLD=$(readlink -e "$CURRENT") || die 'تعذّر تحديد الإصدار السابق.'
[[ ${OLD%/*} == "$ROOT/releases" && -x $OLD/venv/bin/gunicorn && -x $OLD/venv/bin/python &&
   ! -L $OLD/venv && -f $OLD/venv/pyvenv.cfg && -d $STATE/media ]] ||
    die 'المسار الحالي أو بيئة بايثون غير مطابقين لتثبيت انسياب.'
read_env
cmp -s "$OLD/requirements.txt" "$BASE/requirements.txt" ||
    die 'تختلف حزم بايثون المطلوبة. لم يُغيّر التطبيق.'
systemctl is-active --quiet insiyab || die 'خدمة انسياب غير نشطة. عالج مشكلة التشغيل قبل التحديث.'
msg 'فحص التطبيق الحالي والاتصال بقاعدة البيانات'
check_site
# Reserve space for staging, collected assets, two copies of a dump and the archive.
db_bytes=$(pg_tool psql -XAt -c 'SELECT pg_database_size(current_database())')
[[ $db_bytes =~ ^[0-9]+$ ]] || die 'تعذّر تقدير حجم قاعدة البيانات.'
app_bytes=$(du -sb "$BASE" "$OLD/venv" "$BASE/static" | awk '{s+=$1} END {printf "%.0f",s}')
media_bytes=$(du -sb "$STATE/media" | cut -f1)
backup_bytes=$((db_bytes * 2 + media_bytes + 67108864))
vault_dir=$VAULT
[[ -d $vault_dir ]] || vault_dir=/var/backups
if [[ $(stat -c %d "$ROOT") == $(stat -c %d "$vault_dir") ]]; then
    app_bytes=$((app_bytes + backup_bytes))
fi
(( $(df -B1 --output=avail "$ROOT" | tail -1) >= app_bytes + 67108864 &&
   $(df -B1 --output=avail "$vault_dir" | tail -1) >= backup_bytes )) ||
    die 'لا توجد مساحة كافية للإصدار والنسخة الاحتياطية. لم تُوقَف الخدمة.'
if [[ ${1:-} == --check ]]; then
    msg 'نجح فحص الحزمة والتثبيت الحالي دون تبديل الإصدار.'
    exit 0
fi
if cmp -s "$OLD/SHA256SUMS" "$BASE/SHA256SUMS" &&
   (cd "$OLD" && sha256sum --quiet --check --strict SHA256SUMS); then
    msg 'هذه النسخة مثبتة بالفعل.'
    exit 0
fi

APP_RELEASE=$(mktemp -d "$ROOT/releases/4.6.1-$(date -u +%Y%m%d%H%M%S)-XXXXXXXX")
chmod 0755 "$APP_RELEASE"
NEXT="$ROOT/.next-${APP_RELEASE##*/}"
switch_to() {
    ln -sT -- "$1" "$NEXT" && mv -Tf -- "$NEXT" "$CURRENT"
}
# Fall back only before any new-version writes are possible.
restore_app() {
    local code=$?
    trap - EXIT INT TERM HUP
    set +e
    rm -f -- "$NEXT"
    if [[ ${EXPOSED:-0} == 1 ]]; then
        msg 'بدأ تشغيل الإصدار الجديد. أبقينا رابط الإصدار لحماية الصيغ الجديدة. افحص الصحة وعطّل الميزات عند الحاجة.'
        exit "$code"
    fi
    msg "تعذّر التحديث. تجري إعادة تشغيل الإصدار السابق $OLD"
    if [[ $(readlink -e "$CURRENT") != "$OLD" ]]; then
        switch_to "$OLD" || { msg 'فشلت إعادة رابط الإصدار، راجع الخدمة فورًا.'; exit 1; }
    fi
    if systemctl restart insiyab && (set -e; check_site); then
        msg 'عاد الإصدار السابق واجتاز فحص الصحة.'
    else
        msg 'تعذّر تأكيد عمل الإصدار السابق. راجع journalctl -u insiyab.'
    fi
    exit "$code"
}
msg 'تجهيز إصدار مستقل من التطبيق بالاعتماد على الحزم المثبتة محليًا'
package "$APP_RELEASE"
# Copy this fixed-version venv on the same host, then relocate script entry points.
cp -a --reflink=auto -- "$OLD/venv" "$APP_RELEASE/venv"
/usr/bin/python3 -I - "$OLD/venv" "$APP_RELEASE/venv" <<'PY'
import os, pathlib, sys
old, new = map(os.fsencode, sys.argv[1:])
venv = pathlib.Path(sys.argv[2])
for path in [venv / 'pyvenv.cfg', *(venv / 'bin').iterdir()]:
    if path.is_symlink() or not path.is_file():
        continue
    data = path.read_bytes()
    if b'\0' not in data and old in data:
        path.write_bytes(data.replace(old, new))
if new not in (venv / 'bin/gunicorn').read_bytes().splitlines()[0]:
    sys.exit('مشغّل Gunicorn غير قياسي. بقي الإصدار الحالي قيد التشغيل.')
PY
runuser -u insiyab -- "$APP_RELEASE/venv/bin/gunicorn" --version
install -d -m 0755 -o insiyab "$APP_RELEASE/public"
INS_STATIC_ROOT="$APP_RELEASE/public" run_manage collectstatic --noinput --verbosity 0
chown -R root:root "$APP_RELEASE/public"
chmod -R a+rX "$APP_RELEASE/public"
INS_STATIC_ROOT="$APP_RELEASE/public" run_manage check
# Refuse unrelated schema work on a nonstandard or incomplete installation.
run_manage shell -v 0 -c '
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
executor = MigrationExecutor(connection)
plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
allowed = {"0002_round_show_when_closed", "0003_design_system",
           "0004_style_editions", "0005_account_collections", "0006_artwork_packs",
           "0007_saved_views", "0008_angle_policy", "0009_icon_projects", "0010_design_submissions"}
if any(reverse or migration.app_label != "ballots" or migration.name not in allowed
       for migration, reverse in plan):
    raise SystemExit("توجد ترحيلات معلّقة خارج نطاق هذا التحديث. لم تُوقَف الخدمة.")
'
msg 'إيقاف انسياب مؤقتًا لحفظ نسخة احتياطية وتبديل الإصدار'
trap restore_app EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP
systemctl stop insiyab
make_backup
# show_when_closed uses db_default=True. Both the new and previous app can
# create rounds after migration, so no destructive reverse migration is needed.
msg 'تطبيق الترحيلات المعتمدة إن وجدت'
run_manage migrate --noinput
switch_to "$APP_RELEASE"
EXPOSED=1
systemctl start insiyab
check_site
systemctl is-active --quiet insiyab
trap - EXIT INT TERM HUP
msg "اكتمل تحديث انسياب إلى V4.6.1. الإصدار السابق محفوظ في $OLD"
