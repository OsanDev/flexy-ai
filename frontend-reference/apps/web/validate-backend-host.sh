#!/bin/sh
set -eu

host="${FLEXY_BACKEND_HOST:-}"
if [ "${#host}" -gt 253 ] || ! printf '%s' "$host" | grep -Eq '^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)*$'; then
  echo "FLEXY_BACKEND_HOST must be a valid DNS hostname." >&2
  exit 1
fi
