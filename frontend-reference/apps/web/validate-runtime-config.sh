#!/bin/sh
set -eu

host="${FLEXY_BACKEND_HOST:-}"
if [ -z "$host" ] || [ "${#host}" -gt 253 ]; then
  echo "FLEXY_BACKEND_HOST must be a DNS hostname." >&2
  exit 1
fi

# Accept DNS labels only: no scheme, port, path, whitespace, or NGINX syntax.
printf '%s' "$host" | grep -Eq '^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?(\\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)*$' || {
  echo "FLEXY_BACKEND_HOST must contain only valid DNS labels." >&2
  exit 1
}

proxy_secret="${FLEXY_TRUSTED_PROXY_SECRET:-}"
if [ "${#proxy_secret}" -lt 32 ]; then
  echo "FLEXY_TRUSTED_PROXY_SECRET must contain at least 32 characters." >&2
  exit 1
fi

# Restrict the secret to characters safe for direct NGINX template substitution.
printf '%s' "$proxy_secret" | grep -Eq '^[A-Za-z0-9_-]+$' || {
  echo "FLEXY_TRUSTED_PROXY_SECRET may contain only letters, digits, underscores, and hyphens." >&2
  exit 1
}
