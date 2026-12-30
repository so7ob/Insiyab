#!/usr/bin/env bash
set -Eeuo pipefail
BASE=$(cd -P -- "$(dirname -- "$0")" && pwd)
if [[ $# == 0 ]]; then set -- start; fi
exec /bin/bash "$BASE/ops.sh" "$@"
