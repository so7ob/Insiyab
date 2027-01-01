#!/usr/bin/env bash
set -Eeuo pipefail
umask 022
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
BASE=$(cd -P -- "$(dirname -- "$0")" && pwd)
# shellcheck source=scripts/common.sh
source "$BASE/scripts/common.sh"
UNIT=/etc/systemd/system/insiyab.service
SITE=/etc/nginx/sites-available/insiyab.conf
LINK=/etc/nginx/sites-enabled/insiyab.conf

usage() {
    cat <<'USAGE'
Insiyab V4.6.0 / Debian 12
  sudo bash install.sh --host 192.168.1.20
  sudo bash install.sh --host vote.example.org --letsencrypt admin@example.org
  sudo bash install.sh --host 192.168.1.20 --pg-port 5433
  sudo bash install.sh --host vote.so7ob.local --ipv4-only
  sudo bash update.sh                        # existing Insiyab V4.0 through V4.5
  --skip-admin    create the first administrator later
USAGE
}
HOST='' EMAIL='' PORT='' SKIP=0 IPV4_ONLY=0
while (($#)); do
    case $1 in
        --host) HOST=${2:?--host needs an IP address or DNS name}; HOST=${HOST,,}; shift 2 ;;
        --letsencrypt) EMAIL=${2:?--letsencrypt needs an email address}; shift 2 ;;
        --pg-port) PORT=${2:?--pg-port needs a port}; shift 2 ;;
        --ipv4-only) IPV4_ONLY=1; shift ;;
        --skip-admin) SKIP=1; shift ;;
        --help|-h) usage; exit 0 ;;
        *) usage; exit 2 ;;
    esac
done
need_root
lock_install
[[ -d /run/systemd/system ]] || die "يتطلب التثبيت Debian 12 مع systemd."
[[ -f "$BASE/manage.py" && -f "$BASE/requirements.txt" && -f "$BASE/config/wsgi.py" ]] || die "حزمة غير مكتملة."
cd /
if [[ -f $ENVFILE ]]; then
    read_env
    if [[ -f $SITE ]] && ! grep -Fq 'listen [::]' "$SITE"; then IPV4_ONLY=1; fi
    [[ -z $HOST || $HOST == "$INS_PUBLIC_HOST" ]] || die "لا يغيّر التحديث عنوان الخادم المسجّل."
    [[ -z $PORT || $PORT == "$INS_DB_PORT" ]] || die "لا يغيّر التحديث منفذ قاعدة البيانات."
    HOST=$INS_PUBLIC_HOST
    PORT=$INS_DB_PORT
elif [[ -z $HOST ]]; then
    addr=$(hostname -I | awk '{for(i=1;i<=NF;i++) if ($i ~ /^[0-9.]+$/) {print $i; exit}}')
    read -r -p "عنوان IPv4 أو اسم النطاق [$addr] " HOST || die "حدّد --host."
    HOST=${HOST:-$addr}
    HOST=${HOST,,}
fi
valid_host "$HOST" || die "أدخل عنوان IPv4 أو اسم نطاق، دون https أو مسار."
[[ -z $PORT || $PORT =~ ^[1-9][0-9]{0,4}$ ]] || die "منفذ PostgreSQL غير صالح."
if [[ -n $EMAIL ]]; then
    [[ $EMAIL == *@*.* && $HOST =~ [a-z] && $HOST == *.* ]] || die "تتطلب الشهادة العامة اسم نطاق وبريدًا إلكترونيًا."
fi
for f in "$UNIT" "$SITE"; do
    if [[ -e $f || -L $f ]]; then
        if [[ ! -f $f || -L $f ]] || ! grep -Fqx '# Managed by Insiyab 4' "$f"; then die "ملف آخر يستخدم $f"; fi
    fi
done
if [[ -e $LINK || -L $LINK ]]; then
    [[ -L $LINK && $(readlink "$LINK") == "$SITE" ]] || die "اسم موقع Nginx مستخدم."
fi
if [[ ! -f $CONF/managed-v4 ]]; then
    for f in "$ROOT" "$CONF" "$STATE" "$VAULT"; do
        [[ ! -e $f && ! -L $f ]] || die "المسار $f موجود مسبقًا. لن يُستبدل."
    done
    if getent passwd insiyab >/dev/null; then die "حساب النظام insiyab محجوز."; fi
fi

msg 'تجهيز متطلبات Debian'
export DEBIAN_FRONTEND=noninteractive
packages=(nodejs util-linux ca-certificates python3 python3-venv libpq5 nginx openssl curl rsync)
if ! command -v pg_lsclusters >/dev/null || ! compgen -G '/usr/lib/postgresql/*/bin/postgres' >/dev/null; then packages+=(postgresql); fi
if [[ -n $EMAIL ]]; then packages+=(certbot); fi
apt-get update
apt-get install -y --no-install-recommends "${packages[@]}"
systemctl enable --now postgresql
if [[ -z $PORT ]]; then
    PORT=$(LC_ALL=C pg_lsclusters --no-header | awk '$4=="online" && $1>=15 {print $3; exit}')
    [[ -n $PORT ]] || die "شغّل عنقود PostgreSQL 15 أو أحدث ثم حدّد --pg-port."
fi
MAJOR=$(LC_ALL=C pg_lsclusters --no-header | awk -v p="$PORT" '$4=="online" && $1>=15 && $3==p {print $1; exit}')
[[ $MAJOR =~ ^[0-9]{2}$ ]] || die "لا يوجد عنقود PostgreSQL 15 أو أحدث يعمل على المنفذ $PORT."
db_admin() {
    runuser -u postgres -- "/usr/lib/postgresql/$MAJOR/bin/psql" -X -q -v ON_ERROR_STOP=1 -h /var/run/postgresql -p "$PORT" -d postgres "$@"
}
if [[ ! -f $ENVFILE ]]; then
    busy=$(db_admin -Atc "SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='insiyab4') OR EXISTS(SELECT 1 FROM pg_database WHERE datname='insiyab4')")
    [[ $busy == f ]] || die "اسم قاعدة البيانات أو الدور insiyab4 مستخدم مسبقًا. لم تُعدّل البيانات."
fi
install -d -m 0700 "$CONF" "$VAULT"
touch "$CONF/managed-v4"
install -d -m 0755 "$ROOT" "$ROOT/releases" "$STATE" "$STATE/acme"
if ! getent passwd insiyab >/dev/null; then
    useradd --system --user-group --no-create-home --home-dir "$STATE" --shell /usr/sbin/nologin insiyab
fi
install -d -m 0750 -o insiyab -g www-data "$STATE/media"
if [[ ! -f $ENVFILE ]]; then
    key=$(openssl rand -hex 48)
    password=$(openssl rand -hex 30)
    (umask 077; cat > "$ENVFILE.new" <<VARS
# Managed by Insiyab 4
INS_PUBLIC_HOST=$HOST
INS_ALLOWED_HOSTS=$HOST
INS_CSRF_TRUSTED_ORIGINS=https://$HOST
INS_SECRET_KEY=$key
INS_DEBUG=0
INS_HTTPS=1
INS_ACCEL_MEDIA=1
INS_PG_MAJOR=$MAJOR
INS_DB_NAME=insiyab4
INS_DB_USER=insiyab4
INS_DB_PASSWORD=$password
INS_DB_HOST=127.0.0.1
INS_DB_PORT=$PORT
INS_STATIC_ROOT=$CURRENT/public
INS_MEDIA_ROOT=$STATE/media
INS_REGISTRATION=0
INS_ICON_EDITOR=0
INS_SAVED_VIEWS=0
INS_ANGLE_VOTING=0
INS_EMAIL_HOST=
INS_EMAIL_PORT=587
INS_EMAIL_USER=
INS_EMAIL_PASSWORD=
INS_EMAIL_TLS=1
INS_EMAIL_FROM=noreply@$HOST
VARS
    )
    mv "$ENVFILE.new" "$ENVFILE"
elif ! grep -q "^INS_ACCEL_MEDIA=" "$ENVFILE"; then
    printf "\nINS_ACCEL_MEDIA=1\n" >> "$ENVFILE"
fi
read_env
[[ $MAJOR == "$INS_PG_MAJOR" ]] || die "الإصدار الرئيسي لـ PostgreSQL لا يطابق التثبيت السابق."
db_admin <<'SQL'
\getenv dbpass INS_DB_PASSWORD
SELECT format('CREATE ROLE insiyab4 LOGIN PASSWORD %L', :'dbpass')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname='insiyab4') \gexec
SELECT 'CREATE DATABASE insiyab4 OWNER insiyab4 ENCODING ''UTF8'' TEMPLATE template0'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname='insiyab4') \gexec
SQL
[[ $(pg_tool psql -XAtc "SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname=current_database()") == insiyab4 ]] || die "تعذر التحقق من ملكية قاعدة انسياب."
msg 'تثبيت حزم Python في بيئة معزولة'
PY=/usr/bin/python3
if command -v python3.12 >/dev/null && python3.12 -m ensurepip --version >/dev/null 2>&1; then PY=$(command -v python3.12); fi
APP_RELEASE=$(mktemp -d "$ROOT/releases/4.6.0-$(date -u +%Y%m%d%H%M%S)-XXXXXXXX")
chmod 0755 "$APP_RELEASE"
rsync -r --chmod=D755,F644 --exclude='__pycache__' --exclude='*.pyc' --exclude='.git' --exclude='.env' --exclude='.verify' --exclude='/venv' --exclude='/.venv' --exclude='/collected' --exclude='/public' --exclude='/media' --exclude='wheelhouse' "$BASE/" "$APP_RELEASE/"
chmod 0755 "$APP_RELEASE/"{install,start,ops,update}.sh "$APP_RELEASE"/manage.py "$APP_RELEASE"/scripts/*.sh
install -d -m 0755 -o insiyab "$APP_RELEASE/public" "$APP_RELEASE/venv"
runuser -u insiyab -- "$PY" -m venv "$APP_RELEASE/venv"
runuser -u insiyab -- "$APP_RELEASE/venv/bin/python" -m pip --disable-pip-version-check install --no-cache-dir -r "$APP_RELEASE/requirements.txt"
chown -R root:root "$APP_RELEASE/venv"
INS_STATIC_ROOT="$APP_RELEASE/public" run_manage collectstatic --noinput --verbosity 0
chown -R root:root "$APP_RELEASE/public"
chmod -R a+rX "$APP_RELEASE/public"
run_manage check
trap 'resume_app' EXIT
if [[ -L $CURRENT ]]; then
    msg 'إيقاف مؤقت لإنشاء نسخة ما قبل التحديث'
    pause_app
    make_backup
elif [[ -e $CURRENT ]]; then
    die "المسار $CURRENT ليس رابط إصدار."
fi
run_manage migrate --noinput
run_manage seed_insiyab
run_manage check --deploy
install -m 0644 "$APP_RELEASE/scripts/insiyab.service" "$UNIT"
ln -s "$APP_RELEASE" "$ROOT/.next.$$"
mv -Tf "$ROOT/.next.$$" "$CURRENT"
systemctl daemon-reload
systemctl enable insiyab
systemctl restart insiyab
RESUME=0
trap - EXIT
msg 'تهيئة Nginx وHTTPS'
apply_site() {
    local cert=$1 keyfile=$2 log
    if [[ -e $SITE ]]; then cp -p "$SITE" "$CONF/site.prev"; else rm -f "$CONF/site.prev"; fi
    sed -e "s|__HOST__|$HOST|g" -e "s|__CERT__|$cert|g" -e "s|__KEY__|$keyfile|g" "$APP_RELEASE/scripts/nginx.conf.tpl" > "$CONF/site.new"
    if [[ $IPV4_ONLY == 1 || ! -f /proc/net/if_inet6 ]]; then sed -i '/listen \[::\]/d' "$CONF/site.new"; fi
    install -m 0644 "$CONF/site.new" "$SITE"
    if [[ ! -L $LINK ]]; then ln -s "$SITE" "$LINK"; fi
    if ! log=$(nginx -t 2>&1) || grep -Fq "conflicting server name \"$HOST\"" <<< "$log"; then
        if [[ -f $CONF/site.prev ]]; then cp -p "$CONF/site.prev" "$SITE"; else rm -f "$LINK" "$SITE"; fi
        printf '%s\n' "$log" >&2
        die "تعذّر تحميل موقع انسياب. تحقق من تعارض اسم النطاق ومن إعدادات Nginx."
    fi
    if systemctl is-active --quiet nginx; then
        systemctl reload nginx
    else
        systemctl enable --now nginx
    fi
}
live="/etc/letsencrypt/live/insiyab-$HOST"
if [[ ! -e $CONF/letsencrypt ]]; then
    if [[ ! -s $CONF/local.crt || ! -s $CONF/local.key ]] || ! openssl x509 -in "$CONF/local.crt" -noout -checkend 604800; then
        typ=DNS
        if [[ $HOST =~ ^[0-9.]+$ ]]; then typ=IP; fi
        openssl req -x509 -newkey rsa:3072 -nodes -days 365 -keyout "$CONF/local.key" -out "$CONF/local.crt" \
            -subj '/CN=Insiyab' -addext "subjectAltName=$typ:$HOST" -addext 'basicConstraints=critical,CA:FALSE' -addext 'extendedKeyUsage=serverAuth'
        chmod 0600 "$CONF/local.key"
    fi
    apply_site "$CONF/local.crt" "$CONF/local.key"
else
    apply_site "$live/fullchain.pem" "$live/privkey.pem"
fi
if [[ -n $EMAIL ]]; then
    certbot certonly --webroot -w "$STATE/acme" --cert-name "insiyab-$HOST" --keep-until-expiring \
        --non-interactive --agree-tos --email "$EMAIL" -d "$HOST"
    install -d -m 0755 /etc/letsencrypt/renewal-hooks/deploy
    hook=/etc/letsencrypt/renewal-hooks/deploy/insiyab-nginx
    if [[ ! -e $hook ]]; then
        printf '%s\n' '#!/bin/sh' 'nginx -t && systemctl reload nginx' > "$hook"
        chmod 0755 "$hook"
    fi
    systemctl enable --now certbot.timer
    apply_site "$live/fullchain.pem" "$live/privkey.pem"
    touch "$CONF/letsencrypt"
fi
check_site
if [[ ! -f $CONF/letsencrypt ]]; then
    msg 'الشهادة محلية. تحقّق من بصمتها قبل تسجيل الدخول.'
    openssl x509 -in "$CONF/local.crt" -noout -fingerprint -sha256
fi
if [[ $(run_manage shell -v 0 -c 'from django.contrib.auth import get_user_model; print(get_user_model().objects.filter(is_active=True, is_superuser=True).exists())') != True ]]; then
    if [[ $SKIP == 0 && -t 0 ]]; then
        msg 'أدخل بيانات أول مدير. لن تظهر كلمة المرور أثناء الكتابة.'
        run_manage createsuperuser
    else
        msg "أنشئ المدير بالأمر sudo bash $CURRENT/ops.sh manage createsuperuser"
    fi
fi
msg "اكتمل التثبيت. رابط الدخول https://$HOST/"

