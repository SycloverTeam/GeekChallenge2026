#!/bin/sh
set -eu

: "${FLAG:=SYC{local_dynamic_flag_for_test}}"
printf '%s\n' "$FLAG" > /flag
chown www-data:www-data /flag
chmod 0444 /flag
unset FLAG

exec apache2-foreground
