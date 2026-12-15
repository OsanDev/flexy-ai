#!/bin/sh
set -eu

host="${FLEXY_BACKEND_HOST:-}"
if [ -z "$host" ] || [ "${#host}" -gt 253 ]; then
  echo "FLEXY_BACKEND_HOST must be a DNS hostname." >&2
  exit 1
fi

# Accept DNS labels only: no scheme, port, path, whitespace, or NGINX syntax.
printf '%s' "$host" | grep -Eq '^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)*$' || {
  echo "FLEXY_BACKEND_HOST must contain only valid DNS labels." >&2
  exit 1
}
