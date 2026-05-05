#!/bin/bash
pip install -r /var/www/Rebeca15Anos/requirements.txt
python /var/www/Rebeca15Anos/rebeca15anos/manage.py migrate
python /var/www/Rebeca15Anos/rebeca15anos/manage.py collectstatic --noinput
sudo systemctl restart gunicorn
echo "Site atualizado com sucesso!"
