#!/usr/bin/env bash
set -Eeuo pipefail
umask 022
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
BASE=$(cd -P -- "$(dirname -- "$0")" && pwd)
# shellcheck source=scripts/common.sh
source "$BASE/scripts/common.sh"
usage() {
    cat <<'USAGE'
sudo bash ops.sh start|stop|restart|status|health|logs
sudo bash ops.sh manage createsuperuser
sudo bash ops.sh manage changepassword username
sudo bash ops.sh backup
sudo bash ops.sh restore /path/to/backup.tar.gz --confirm
sudo bash update.sh  # update using the extracted release
USAGE
}
cmd=${1:-help}
case "$cmd" in
    help|--help|-h) usage; exit 0 ;;
    logs|status|health) need_root ;;
    start|stop|restart|manage|backup|restore) need_root; lock_install ;;
    *) usage; exit 2 ;;
esac
read_env
unset APP_RELEASE
RESUME=0
case "$cmd" in
    start|restart)
        systemctl start postgresql
        nginx -t
        systemctl start nginx
        systemctl "$cmd" insiyab
        check_site
        ;;
    stop) systemctl stop insiyab ;;
    status)
        systemctl --no-pager --full status insiyab nginx postgresql
        check_site
        ;;
    health) check_site ;;
    logs) journalctl -u insiyab --no-pager -n 100 ;;
    manage)
        shift
        run_manage "$@"
        ;;
    backup)
        trap resume_app EXIT
        pause_app
        make_backup
        ;;
    restore)
        [[ $# == 3 && $3 == --confirm && -f $2 ]] || { usage; exit 2; }
        umask 077
        tmp=$(mktemp -d "$STATE/.restore.XXXXXXXX")
        # Never remove the old artwork if the previous state could not be recovered.
        cleanup() {
            if [[ -d "$tmp/old" ]]; then
                if [[ -d "$STATE/media" ]]; then mv "$STATE/media" "$tmp/failed"; fi
                mv "$tmp/old" "$STATE/media"
            fi
            rm -rf -- "$tmp"
            resume_app
        }
        trap cleanup EXIT
        /usr/bin/python3 -I "$BASE/scripts/unpack_backup.py" "$2" "$tmp"
        pg_tool pg_restore -l < "$tmp/database.dump" > /dev/null
        chown -R insiyab:www-data "$tmp/media"
        chmod -R u+rwX,g+rX,o-rwx "$tmp/media"
        msg 'إنشاء نسخة أمان تلقائية قبل الاستعادة'
        pause_app
        make_backup
        mv "$STATE/media" "$tmp/old"
        mv "$tmp/media" "$STATE/media"
        pg_tool pg_restore --dbname "$INS_DB_NAME" --single-transaction --clean \
            --if-exists --exit-on-error --no-owner --no-acl < "$tmp/database.dump"
        mv "$tmp/old" "$tmp/replaced"
        run_manage check
        msg 'اكتملت استعادة قاعدة البيانات والوسائط.'
        ;;
esac
