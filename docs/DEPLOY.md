# FelnaGram — Deployment guide (Phase 9)

FelnaGram is a standard Django 5 app. It runs on SQLite in development and
PostgreSQL in production. Static files are served by **WhiteNoise** (no separate
static server needed); user-uploaded product images live under `media/`.

Everything is configured through **environment variables** — see `.env.example`.

---

## 1. Environment variables

| Variable | Purpose |
|---|---|
| `FELNAGRAM_SECRET_KEY` | Long random string. **Required** in prod. |
| `FELNAGRAM_DEBUG` | `0` in production (default `1`). |
| `FELNAGRAM_ALLOWED_HOSTS` | Comma list, e.g. `felnagram.com,www.felnagram.com`. |
| `CSRF_TRUSTED_ORIGINS` | Comma list of `https://` origins. |
| `DATABASE_URL` | `postgres://user:pass@host:5432/dbname`. Omit → SQLite. |
| `EMAIL_HOST` … | SMTP settings. Omit → emails print to the console. |
| `SHIPPING_FLAT_FEE` | Flat shipping fee in Taka (default 60). |

When `FELNAGRAM_DEBUG=0`, security is hardened automatically: SSL redirect,
HSTS, secure cookies, nosniff, `X-Frame-Options: DENY`, and WhiteNoise's
compressed+hashed static storage.

Generate a secret key:
```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

---

## 2. Option A — Docker (recommended)

```bash
cp .env.example .env            # edit values
docker compose up -d --build    # starts Postgres + Gunicorn web
docker compose exec web python manage.py createsuperuser
```

The app is served on port 8000 (put Nginx/Cloudflare in front for TLS). The
`web` service runs migrations on start; Postgres data and `media/` persist in
named volumes.

---

## 3. Option B — Manual (VPS + Nginx + Gunicorn)

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
export $(grep -v '^#' .env | xargs)      # load env vars

python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
gunicorn felnagram.wsgi:application --bind 127.0.0.1:8000 --workers 3
```

Run Gunicorn under systemd, and put Nginx in front:

```nginx
server {
    server_name felnagram.com www.felnagram.com;
    client_max_body_size 10M;

    location /media/ { alias /srv/felnagram/media/; }
    # static is served by WhiteNoise from the app, so no /static/ block needed

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```
Then issue TLS with `certbot --nginx`.

---

## 4. Seed / demo data

```bash
python manage.py seed_demo          # 40 products + variants
python manage.py gen_demo_images    # generate placeholder product images
```

Replace demo images by uploading real photos per product in the admin.

---

## 5. Database backups

PostgreSQL dump on a cron schedule, e.g. daily:

```bash
# /etc/cron.d/felnagram-backup
0 2 * * *  root  pg_dump "$DATABASE_URL" | gzip > /srv/backups/felnagram-$(date +\%F).sql.gz
```
Also back up the `media/` directory (product images). Keep ~14 days and copy
off-box (S3/rsync). Restore with `gunzip -c dump.sql.gz | psql "$DATABASE_URL"`.

---

## 6. Go-live checklist

- [ ] `FELNAGRAM_DEBUG=0`, strong `FELNAGRAM_SECRET_KEY`
- [ ] `FELNAGRAM_ALLOWED_HOSTS` + `CSRF_TRUSTED_ORIGINS` set to the real domain
- [ ] Postgres `DATABASE_URL` configured and reachable
- [ ] `collectstatic` run (automatic in Docker build)
- [ ] SMTP configured so order emails actually send
- [ ] TLS certificate installed; `python manage.py check --deploy` is clean
- [ ] Superuser created; a real payment gateway wired in `orders/payments.py`
- [ ] Backups scheduled for the database **and** `media/`
