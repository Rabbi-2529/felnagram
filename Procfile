release: python manage.py migrate --noinput
web: gunicorn felnagram.wsgi:application --bind 0.0.0.0:$PORT --workers 3
