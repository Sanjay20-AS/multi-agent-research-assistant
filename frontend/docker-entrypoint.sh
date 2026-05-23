#!/bin/sh
set -e

# Substitute BACKEND_URL into nginx config template and write final config
if [ -z "${BACKEND_URL}" ]; then
  echo "WARNING: BACKEND_URL not set; defaulting to http://localhost:8080"
  export BACKEND_URL="http://localhost:8080"
fi

envsubst '${BACKEND_URL}' < /etc/nginx/templates/default.conf.template > /etc/nginx/conf.d/default.conf

exec "$@"
