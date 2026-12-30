#!/usr/bin/env bash
# Shared by the Debian installer and maintenance utility.
ROOT=/opt/insiyab
CURRENT=$ROOT/current
STATE=/var/lib/insiyab
CONF=/etc/insiyab
ENVFILE=$CONF/insiyab.env
VAULT=/var/backups/insiyab
die() { printf 'خطأ — %s\n' "$*" >&2; exit 1; }
msg() { printf '\n%s\n' "$*"; }
need_root() { [[ $EUID == 0 ]] || die "شغّل الأمر بصلاحية root أو عبر sudo."; }
lock_install() {
    exec 9>/run/lock/insiyab-v4.lock
    flock -n 9 || die "توجد عملية إدارة أخرى قيد التنفيذ."
}
read_env() {
    [[ -f $ENVFILE ]] || die "لم يكتمل التثبيت. شغّل install.sh أولًا."
    local line key value
    while IFS= read -r line || [[ -n $line ]]; do
        [[ -z $line || $line == \#* ]] && continue
        key=${line%%=*}
        value=${line#*=}
        [[ $line == *=* && $key =~ ^INS_[A-Z0-9_]+$ && $value != *$'\r'* ]] || die "صيغة غير صحيحة في $ENVFILE"
        [[ $value != \'* && $value != \"* && $value != *\\ && $value != [[:space:]]* && $value != *[[:space:]] ]] || die "لا تضف علامات تنصيص أو مسافات طرفية إلى $key"
        export "$key=$value"
    done < "$ENVFILE"
    [[ $INS_DB_NAME == insiyab4 && $INS_DB_USER == insiyab4 && $INS_DB_HOST == 127.0.0.1 &&
        $INS_MEDIA_ROOT == "$STATE/media" && $INS_STATIC_ROOT == "$CURRENT/public" &&
        $INS_DB_PORT =~ ^[0-9]{1,5}$ && $INS_PG_MAJOR =~ ^[1-9][0-9]$ ]] || die "إعداد قاعدة البيانات أو المسارات لا يطابق التثبيت المحلي."
    [[ -x /usr/lib/postgresql/$INS_PG_MAJOR/bin/pg_dump ]] || die "حزم PostgreSQL للإصدار $INS_PG_MAJOR غير مثبتة."
}
pg_tool() (
    export PGUSER="$INS_DB_USER" PGPASSWORD="$INS_DB_PASSWORD" PGHOST="$INS_DB_HOST" PGPORT="$INS_DB_PORT" PGDATABASE="$INS_DB_NAME"
    cd / || exit 1
    local exe=$1
    shift
    runuser -u insiyab -- "/usr/lib/postgresql/$INS_PG_MAJOR/bin/$exe" "$@"
)
run_manage() (
    local app_root=${APP_RELEASE:-$CURRENT}
    cd "$app_root" || exit 1
    export PYTHONDONTWRITEBYTECODE=1
    runuser -u insiyab -- "$app_root/venv/bin/python" manage.py "$@"
)
valid_host() {
    /usr/bin/python3 - "$1" <<'PY'
import ipaddress, re, sys
name=sys.argv[1]
if re.fullmatch(r"[0-9.]+",name):
    try: ipaddress.IPv4Address(name)
    except ValueError: sys.exit(1)
elif len(name)>253 or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",a) for a in name.split(".")):
    sys.exit(1)
PY
}
check_site() {
    local hosts=$INS_PUBLIC_HOST
    valid_host "$hosts" || die "اسم المضيف غير صحيح."
    local -a trust=()
    if [[ ! -e $CONF/letsencrypt ]]; then trust=(--cacert "$CONF/local.crt"); fi
    local code
    for _ in {1..20}; do
        code=$(curl --silent --output /dev/null --write-out '%{http_code}' --noproxy '*' \
            --resolve "$hosts:443:127.0.0.1" --connect-timeout 2 --max-time 5 \
            "${trust[@]}" "https://$hosts/health/" || true)
        if [[ $code == 200 ]]; then msg "انسياب يعمل على https://$hosts/"; return 0; fi
        sleep 1
    done
    die "فشل فحص HTTPS. راجع sudo bash ops.sh logs وملف /var/log/nginx/error.log."
}
make_backup() (
    umask 077
    install -d -m 0700 "$VAULT"
    local tmp dest
    tmp=$(mktemp -d "$VAULT/.tmp.XXXXXXXX")
    trap 'rm -rf -- "$tmp"' EXIT
    pg_tool pg_dump -Fc --no-owner --no-acl > "$tmp/database.dump"
    pg_tool pg_restore -l < "$tmp/database.dump" > /dev/null
    printf 'insiyab-backup-v4\n%s\n%s\n' "$(date -u +%FT%TZ)" "$(readlink "$CURRENT" || true)" > "$tmp/manifest.txt"
    dest="$VAULT/insiyab-$(date -u +%Y%m%d-%H%M%S)-${tmp##*.}.tar.gz"
    tar -czf "$tmp/snapshot.tar.gz" -C "$tmp" database.dump manifest.txt -C "$STATE" media
    mv "$tmp/snapshot.tar.gz" "$dest"
    msg "حُفظت نسخة قاعدة البيانات والوسائط في $dest"
)
pause_app() {
    if systemctl is-active --quiet insiyab; then
        systemctl stop insiyab
        RESUME=1
    fi
}
resume_app() {
    if [[ ${RESUME:-0} == 1 ]]; then systemctl start insiyab; fi
}
