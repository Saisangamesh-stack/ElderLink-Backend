# ElderLink Backend

REST API for **ElderLink** (elderlink.in) — an elderly-care booking service in Bangalore.

Built with Python 3.12 · Django 5.x · DRF · PostgreSQL · Celery + Redis · Razorpay.

---

## Architecture

```
accounts/    — Custom User model (phone as USERNAME_FIELD), OTP, JWT auth
profiles/    — ElderProfile (owned by customer)
catalog/     — Service catalogue (admin-managed)
bookings/    — Booking + BookingUpdate, state machine, Celery reminders
payments/    — Razorpay create-order / verify / webhook
notifications/ — Pluggable SMS backend (console dev | MSG91 prod)
```

### Booking state machine

```
pending ──► confirmed ──► assigned ──► in_progress ──► completed
   │             │            │
   └────────────►└────────────►── cancelled (terminal)
```

Role permissions:
| Action | customer | caretaker | admin |
|---|---|---|---|
| Create booking | ✅ | ❌ | ✅ |
| Cancel booking | pending/confirmed only | ❌ | any open |
| Assign caretaker | ❌ | ❌ | ✅ |
| Update status | ❌ | assigned→in_progress→completed | any valid |

---

## Local development

### 1. Prerequisites

- Python 3.12
- PostgreSQL 14+ (or use SQLite fallback for first run)
- Redis 7+

### 2. Clone & virtualenv

```bash
git clone https://github.com/your-org/elderlink-backend.git
cd elderlink-backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements/dev.txt
```

### 3. Environment variables

```bash
cp .env.example .env
# Edit .env — at minimum set DJANGO_SECRET_KEY
```

SQLite is used automatically if `DATABASE_URL` is not set (dev only).

### 4. Migrate & seed

```bash
python manage.py migrate
python manage.py seed_services          # loads 4 canonical services
python manage.py createsuperuser        # prompts for phone + password
```

### 5. Run the development server

```bash
python manage.py runserver
```

API root: `http://localhost:8000/api/v1/`
Swagger UI: `http://localhost:8000/api/v1/docs/`
OpenAPI schema: `http://localhost:8000/api/v1/schema/`

### 6. Celery (optional for reminders)

```bash
# Terminal 1 — worker
celery -A elderlink worker --loglevel=info

# Terminal 2 — beat scheduler
celery -A elderlink beat --loglevel=info
```

---

## Environment variables reference

| Variable | Required | Default | Description |
|---|---|---|---|
| `DJANGO_SECRET_KEY` | ✅ | — | Django secret key |
| `DJANGO_DEBUG` | | `False` | Enable debug mode |
| `DJANGO_ALLOWED_HOSTS` | prod | — | Comma-separated allowed hosts |
| `DATABASE_URL` | prod | SQLite | PostgreSQL DSN |
| `REDIS_URL` | | `redis://localhost:6379/0` | Redis / Celery broker |
| `CORS_ALLOWED_ORIGINS` | | elderlink.in | Allowed CORS origins |
| `RAZORPAY_KEY_ID` | prod | — | Razorpay key ID |
| `RAZORPAY_KEY_SECRET` | prod | — | Razorpay key secret |
| `RAZORPAY_WEBHOOK_SECRET` | prod | — | Webhook HMAC secret |
| `NOTIFIER_BACKEND` | | `console` | SMS backend class path |
| `MSG91_AUTH_KEY` | prod SMS | — | MSG91 auth key |
| `MSG91_TEMPLATE_ID` | prod SMS | — | MSG91 OTP template ID |
| `SENTRY_DSN` | | — | Sentry DSN (omit to disable) |

---

## Running tests

```bash
pytest                          # run all tests + coverage
pytest accounts/                # single app
pytest -k "test_state_machine"  # by name
pytest --no-cov                 # skip coverage
```

Coverage report is printed to terminal and `coverage.xml` is generated for CI.

---

## API endpoints

### Auth
| Method | Path | Description |
|---|---|---|
| POST | `/api/v1/otp/request/` | Send OTP to phone |
| POST | `/api/v1/otp/verify/` | Verify OTP → JWT pair |
| POST | `/api/v1/auth/token/refresh/` | Refresh access token |
| GET | `/api/v1/users/me/` | Current user profile |
| PATCH | `/api/v1/users/me/` | Update name |

### Elder Profiles
| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/elders/` | List (own for customer, all for admin) |
| POST | `/api/v1/elders/` | Create elder profile |
| GET | `/api/v1/elders/{id}/` | Detail |
| PATCH | `/api/v1/elders/{id}/` | Update |
| DELETE | `/api/v1/elders/{id}/` | Delete |

### Services
| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/services/` | List active services |
| POST | `/api/v1/services/` | Create (admin) |
| GET | `/api/v1/services/{id}/` | Detail |
| PATCH | `/api/v1/services/{id}/` | Update (admin) |

### Bookings
| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/bookings/` | List (filtered by role) |
| POST | `/api/v1/bookings/` | Create (customer) |
| GET | `/api/v1/bookings/{id}/` | Detail |
| PATCH | `/api/v1/bookings/{id}/status/` | Change status (caretaker/admin) |
| POST | `/api/v1/bookings/{id}/cancel/` | Cancel (customer/admin) |
| POST | `/api/v1/bookings/{id}/assign/` | Assign caretaker (admin) |
| GET | `/api/v1/bookings/{id}/updates/` | Progress notes |
| POST | `/api/v1/bookings/{id}/updates/` | Add note (caretaker/admin) |

### Payments
| Method | Path | Description |
|---|---|---|
| POST | `/api/v1/payments/create-order/` | Create Razorpay order |
| POST | `/api/v1/payments/verify/` | Verify client-side payment |
| POST | `/api/v1/payments/webhook/` | Razorpay webhook (no auth) |

---

## Docker Compose (all-in-one)

```bash
cp .env.example .env
# Set POSTGRES_PASSWORD, DJANGO_SECRET_KEY, RAZORPAY_* in .env
docker compose up -d
```

Services started: `web`, `db`, `redis`, `celery`, `celery-beat`.

---

## VPS + Nginx + Gunicorn + systemd deploy

### 1. Server setup (Ubuntu 22.04 example)

```bash
sudo apt update && sudo apt install -y python3.12 python3.12-venv libpq-dev nginx

# Create app user & directory
sudo useradd --system --home /opt/elderlink --shell /sbin/nologin elderlink
sudo mkdir -p /opt/elderlink /var/log/elderlink
sudo chown elderlink:www-data /opt/elderlink /var/log/elderlink
```

### 2. Deploy application

```bash
cd /opt/elderlink
git clone https://github.com/your-org/elderlink-backend.git .
python3.12 -m venv venv
venv/bin/pip install -r requirements/prod.txt
cp .env.example .env
# Fill in .env with real secrets
venv/bin/python manage.py migrate
venv/bin/python manage.py seed_services
venv/bin/python manage.py collectstatic --noinput
```

### 3. systemd socket + service

```bash
sudo cp systemd/elderlink.socket /etc/systemd/system/
sudo cp systemd/elderlink.service /etc/systemd/system/
# Edit WorkingDirectory + ExecStart paths if different
sudo systemctl daemon-reload
sudo systemctl enable --now elderlink.socket elderlink.service
```

### 4. Nginx

```bash
sudo cp nginx/elderlink.conf /etc/nginx/sites-available/elderlink
sudo ln -s /etc/nginx/sites-available/elderlink /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

### 5. SSL with Certbot

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d elderlink.in -d www.elderlink.in
```

### 6. Celery systemd services

Create `/etc/systemd/system/elderlink-celery.service` and `elderlink-celerybeat.service` following the same pattern as `elderlink.service`, replacing the `ExecStart` with:

```
# worker
venv/bin/celery -A elderlink worker --loglevel=info --concurrency=4

# beat
venv/bin/celery -A elderlink beat --loglevel=info
```

---

## GitHub Actions CI/CD

The workflow at `.github/workflows/ci-cd.yml` runs:

1. **lint** — ruff + black on every push/PR
2. **test** — pytest with Postgres + Redis services
3. **build** (main branch only) — builds & pushes Docker image to GHCR
4. **deploy** (main branch only) — SSH into VPS, `docker compose pull && up`

Required GitHub secrets for deploy:

| Secret | Value |
|---|---|
| `VPS_HOST` | VPS IP or hostname |
| `VPS_USER` | SSH user |
| `VPS_SSH_KEY` | Private key (matching VPS `~/.ssh/authorized_keys`) |

---

## Management commands

```bash
python manage.py seed_services          # seed 4 canonical services
python manage.py seed_services --reset  # delete all, then seed
```

---

## Code quality

```bash
ruff check .          # lint
black .               # format
black --check .       # format check (CI)
```
