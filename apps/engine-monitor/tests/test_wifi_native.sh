#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
set -eu
app=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
exe=$(mktemp)
trap 'rm -f "$exe"' EXIT HUP INT TERM
cc -std=c99 -Wall -Wextra -Werror -I"$app/tests/mock" -I"$app/host" \
  "$app/tests/wifi_client_mock.c" "$app/host/wifi_test_client.c" "$app/host/wifi_test_snapshot.c" "$app/host/live_protocol.c" -o "$exe"
"$exe"

