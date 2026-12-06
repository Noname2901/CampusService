#!/bin/sh
# Render pre-deploy (render.yaml → preDeployCommand).
# Docker сервисінде Render бұл команданы shell-сіз, аргументтер ретінде береді,
# сондықтан `a && b` жолы жұмыс істемейді: әр қадам осы скриптте.
set -e

python manage.py migrate --noinput
# Аударма сәтсіз болса, жазба түпнұсқамен көрсетіледі; deploy тоқтамауы керек.
python manage.py translate_news || echo "translate_news failed; deploy continues with original texts." >&2
