#!/bin/sh
set -eu

: "${FLAG:=SYC{set_a_real_flag_before_deploy}}"
if [ -z "${GHOSTCAT_WHISKER:-}" ]; then
    GHOSTCAT_WHISKER="$(tr -d '-' < /proc/sys/kernel/random/uuid | cut -c1-16)"
fi
export FLAG GHOSTCAT_WHISKER

exec catalina.sh run
