# DokNova

Plateforme web médicale premium : prise de rendez-vous en ligne 24h/24, téléconsultation, dossier médical, gestion de cabinets et établissements de santé.

## Stack technique

- **Backend** : Django 5, Django REST Framework, PostgreSQL, Celery, Redis, Django Channels, JWT (SimpleJWT)
- **Frontend** : Django Templates, HTMX, Alpine.js, Tailwind CSS v4 (CLI standalone, sans Node)
- **Temps réel** : WebSocket (notifications, téléconsultation WebRTC)
- **Déploiement** : sans Docker — venv, Gunicorn, Daphne, Nginx, systemd (voir [docs/deployment.md](docs/deployment.md))

## Architecture du projet

```
doknova/
  manage.py
  requirements.txt
  config/
    settings/{base,dev,prod,test}.py
    asgi.py, wsgi.py, urls.py, routing.py, celery.py
  apps/
    core/             # BaseModel, AuditLog, permissions, vues publiques
    accounts/         # User custom, authentification
    patients/         # Profil patient, dossier médical
    professionals/    # Profil professionnel, spécialités, disponibilités
    clinics/          # Établissements, équipes, services
    appointments/     # Rendez-vous, réservation, créneaux
    teleconsultation/ # Sessions WebRTC, chat, documents
    notifications/    # Notifications temps réel, email, SMS
    payments/         # Factures, paiements (provider pluggable)
    dashboard/        # Tableaux de bord par espace
    analytics/        # Rapports et statistiques
    api/               # API REST DRF (api/v1/)
  static/{src,dist,vendor,js}/
  templates/
  tests/
```

## Installation locale (développement)

### Prérequis

- Python 3.11+
- PostgreSQL 14+ (ou SQLite en dépannage local, voir plus bas)
- Redis (ou backends mémoire locale en dépannage, voir plus bas)

### 1. Cloner et créer l'environnement virtuel

```bash
cd doknova
python -m venv venv
# Windows
venv\Scripts\activate
# Linux/macOS
source venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Configurer l'environnement

```bash
cp .env.example .env
```

Éditez `.env` et renseignez au minimum `DJANGO_SECRET_KEY`. Par défaut, le projet utilise **SQLite** et des backends **mémoire locale** pour Celery/Channels/cache en développement (`USE_SQLITE=True`, `USE_REDIS=False`), ce qui permet de démarrer sans installer PostgreSQL ni Redis. Pour utiliser la vraie stack :

```env
USE_SQLITE=False
DATABASE_URL=postgres://doknova:doknova@127.0.0.1:5432/doknova
USE_REDIS=True
REDIS_URL=redis://127.0.0.1:6379/0
```

### 3. Configurer PostgreSQL (recommandé, optionnel en dev)

```bash
sudo -u postgres psql
CREATE ROLE doknova WITH LOGIN PASSWORD 'doknova';
CREATE DATABASE doknova OWNER doknova;
\q
```

### 4. Configurer Redis (recommandé, optionnel en dev)

```bash
sudo apt install redis-server   # Linux
redis-server                     # démarrer en avant-plan, ou via systemd
```

### 5. Migrations et compte administrateur

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_periodic_tasks   # planifie les rappels Celery beat (django-celery-beat)
```

### 6. Compiler le CSS (Tailwind CLI standalone)

Aucun Node/npm requis. Télécharger le binaire correspondant à votre OS depuis les [releases Tailwind CSS](https://github.com/tailwindlabs/tailwindcss/releases) (`tailwindcss-linux-x64`, `tailwindcss-macos-arm64`, `tailwindcss-windows-x64.exe`, etc.), le placer à la racine du projet, puis :

```bash
# build unique
./tailwindcss -i static/src/input.css -o static/dist/output.css

# mode watch pendant le développement
./tailwindcss -i static/src/input.css -o static/dist/output.css --watch
```

### 7. Lancer les services de développement

Dans des terminaux séparés (avec le venv activé) :

```bash
# Serveur web (HTTP + WebSocket via Daphne, intégré à runserver)
python manage.py runserver

# Worker Celery (tâches asynchrones : emails, SMS, rappels)
celery -A config worker -l info

# Celery beat (planification des rappels automatiques)
celery -A config beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler
```

Le site est accessible sur http://127.0.0.1:8000/, l'administration sur http://127.0.0.1:8000/admin/, la documentation API sur http://127.0.0.1:8000/api/v1/docs/.

## Tests

```bash
pytest
```

La suite couvre notamment : les contraintes anti-double-réservation, le service de génération de créneaux, le flux de réservation de bout en bout, l'isolation des permissions par rôle, et le flux de validation des professionnels.

## Qualité de code

```bash
ruff check .
ruff format .
```

## Intégrations pluggables

- **Paiements** : `PAYMENT_PROVIDER=stub` (par défaut, simulation locale) ou `stripe` (renseigner `STRIPE_SECRET_KEY` / `STRIPE_WEBHOOK_SECRET`). Voir `apps/payments/providers/`.
- **SMS** : `SMS_PROVIDER=stub` (par défaut, journalisation console) ou `twilio` (renseigner `TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN` / `TWILIO_FROM_NUMBER`). Voir `apps/notifications/sms/`.
- **Email** : backend console en développement, SMTP en production (`EMAIL_*` dans `.env`).

Basculer d'un provider stub vers le provider réel ne nécessite **aucune modification de code** : uniquement les variables d'environnement.

## Déploiement en production

Voir le guide complet : [docs/deployment.md](docs/deployment.md) — installation manuelle sur VPS Ubuntu 22.04/24.04 LTS, sans Docker (PostgreSQL, Redis, Gunicorn, Daphne, Nginx, systemd, HTTPS).
