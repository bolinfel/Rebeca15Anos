#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="/var/www/casamentoAnaLucas-release"
PROJECT_DIR="$REPO_DIR/casamentoAnaLucas"
VENV_DIR="/var/www/casamentoAnaLucas-venv"

if [[ "$EUID" -ne 0 ]]; then
    echo "Execute este script como root: sudo bash $REPO_DIR/update.sh" >&2
    exit 1
fi

git -C "$REPO_DIR" pull --ff-only
"$VENV_DIR/bin/pip" install -r "$PROJECT_DIR/requirements.txt"

sudo -u www-data /bin/bash -c "
    set -euo pipefail
    set -a
    source /etc/casamentoAnaLucas.env
    set +a
    cd '$PROJECT_DIR'
    '$VENV_DIR/bin/python' manage.py check
    '$VENV_DIR/bin/python' manage.py migrate --noinput
    '$VENV_DIR/bin/python' manage.py collectstatic --noinput
"

systemctl restart gunicorn-casamento
systemctl is-active --quiet gunicorn-casamento

echo "Deploy do casamentoAnaLucas concluído."
