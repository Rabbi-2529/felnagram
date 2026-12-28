FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# System deps for psycopg2 + Pillow
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev libjpeg-dev zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Collect static at build time (needs a dummy secret; DEBUG off uses WhiteNoise)
ENV FELNAGRAM_SECRET_KEY=build-time-dummy FELNAGRAM_DEBUG=0
RUN python manage.py collectstatic --noinput

EXPOSE 8000
CMD ["gunicorn", "felnagram.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]
