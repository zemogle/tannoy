#!/usr/bin/env bash
# Run by the Juju charm before the app starts (instead of a plain "manage.py migrate").
set -euo pipefail

python3 manage.py collectstatic --noinput
python3 manage.py migrate --noinput
