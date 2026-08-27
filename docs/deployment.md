# Déploiement DokNova sur VPS Ubuntu (sans Docker)

Guide d'installation manuelle complète pour Ubuntu Server 22.04 ou 24.04 LTS. Aucun conteneur : environnement virtuel Python, Gunicorn (HTTP), Daphne (WebSocket), Nginx en reverse proxy, services systemd.

## 0. Pré-requis

- Un VPS Ubuntu 22.04/24.04 LTS avec accès root ou sudo
- Un nom de domaine pointant vers l'IP du VPS (pour HTTPS)
- Le code du projet accessible (dépôt git ou archive)

## 1. Préparation du système

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3.12 python3.12-venv python3-pip build-essential libpq-dev \
    postgresql postgresql-contrib redis-server nginx git ufw curl

# Pare-feu : autoriser uniquement SSH, HTTP, HTTPS
sudo ufw allow OpenSSH
sudo ufw allow 80
sudo ufw allow 443
sudo ufw enable

# Utilisateur applicatif dédié (non-root)
sudo adduser --system --group --home /opt/doknova doknova
```

## 2. PostgreSQL

```bash
sudo -u postgres psql <<'SQL'
CREATE ROLE doknova WITH LOGIN PASSWORD 'CHANGEZ_MOI';
CREATE DATABASE doknova_prod OWNER doknova;
ALTER DATABASE doknova_prod SET timezone TO 'Africa/Douala';
\c doknova_prod
CREATE EXTENSION IF NOT EXISTS pg_trgm;
SQL
```

`pg_trgm` améliore la recherche floue sur les noms de praticiens/spécialités.

## 3. Redis

```bash
sudo sed -i "s/^# requirepass.*/requirepass CHANGEZ_MOI_AUSSI/" /etc/redis/redis.conf
sudo sed -i "s/^appendonly no/appendonly yes/" /etc/redis/redis.conf
sudo systemctl restart redis-server
sudo systemctl enable redis-server
```

`appendonly yes` évite de perdre les tâches Celery en attente lors d'un redémarrage. Adaptez `REDIS_URL` dans `.env` pour inclure le mot de passe : `redis://:CHANGEZ_MOI_AUSSI@127.0.0.1:6379/0`.

## 4. Récupération du code et environnement virtuel

```bash
sudo mkdir -p /opt/doknova/app
sudo chown doknova:doknova /opt/doknova/app
# adduser --system --group crée /opt/doknova en mode 750 (doknova:doknova) : Nginx (www-data)
# ne peut alors pas traverser le répertoire pour servir /static/ et /media/. Autoriser la
# traversée (sans donner le listing) :
sudo chmod o+x /opt/doknova
sudo -u doknova git clone <URL_DU_DEPOT> /opt/doknova/app
cd /opt/doknova/app

sudo -u doknova python3.12 -m venv /opt/doknova/venv
sudo -u doknova /opt/doknova/venv/bin/pip install --upgrade pip
sudo -u doknova /opt/doknova/venv/bin/pip install -r requirements.txt
sudo -u doknova /opt/doknova/venv/bin/pip install gunicorn
```

## 5. Variables d'environnement de production

```bash
sudo -u doknova cp .env.example /opt/doknova/app/.env
sudo -u doknova nano /opt/doknova/app/.env
```

> **Important** : `manage.py` retombe sur `config.settings.dev` par défaut tant que
> `DJANGO_SETTINGS_MODULE` n'est pas une variable d'environnement réellement exportée dans le
> shell (la valeur dans `.env` n'est lue qu'une fois Django déjà démarré avec les settings dev,
> donc trop tard). Les services systemd (`EnvironmentFile=`) exportent correctement la variable,
> mais toute commande `manage.py` lancée manuellement en SSH doit préfixer explicitement
> `DJANGO_SETTINGS_MODULE=config.settings.prod`, sous peine de builder les fichiers statiques
> sans manifest (`STATICFILES_STORAGE` diffère entre dev et prod) et sans les réglages de
> sécurité prod (DEBUG, ALLOWED_HOSTS, cookies sécurisés, etc.) :
> ```bash
> sudo -u doknova DJANGO_SETTINGS_MODULE=config.settings.prod /opt/doknova/venv/bin/python manage.py migrate
> ```

Renseigner au minimum :

```env
DJANGO_SETTINGS_MODULE=config.settings.prod
DJANGO_SECRET_KEY=<générer une clé aléatoire longue>
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=doknova.example.com
USE_SQLITE=False
DATABASE_URL=postgres://doknova:CHANGEZ_MOI@127.0.0.1:5432/doknova_prod
USE_REDIS=True
REDIS_URL=redis://:CHANGEZ_MOI_AUSSI@127.0.0.1:6379/0
CELERY_BROKER_URL=redis://:CHANGEZ_MOI_AUSSI@127.0.0.1:6379/1
CELERY_RESULT_BACKEND=redis://:CHANGEZ_MOI_AUSSI@127.0.0.1:6379/2
CHANNEL_LAYERS_REDIS_URL=redis://:CHANGEZ_MOI_AUSSI@127.0.0.1:6379/3
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=<votre serveur SMTP>
EMAIL_HOST_USER=<...>
EMAIL_HOST_PASSWORD=<...>
DEFAULT_FROM_EMAIL=no-reply@doknova.example.com
SITE_URL=https://doknova.example.com
PAYMENT_PROVIDER=stub
SMS_PROVIDER=stub
```

Générer une clé secrète : `python -c "import secrets; print(secrets.token_urlsafe(64))"`

## 6. Migrations, super-utilisateur, fichiers statiques

```bash
cd /opt/doknova/app
sudo -u doknova DJANGO_SETTINGS_MODULE=config.settings.prod /opt/doknova/venv/bin/python manage.py migrate
sudo -u doknova DJANGO_SETTINGS_MODULE=config.settings.prod /opt/doknova/venv/bin/python manage.py createsuperuser
sudo -u doknova DJANGO_SETTINGS_MODULE=config.settings.prod /opt/doknova/venv/bin/python manage.py seed_periodic_tasks
```

## 7. Build Tailwind CSS (avant collectstatic)

```bash
cd /opt/doknova/app
sudo -u doknova curl -L -o tailwindcss \
  https://github.com/tailwindlabs/tailwindcss/releases/latest/download/tailwindcss-linux-x64
sudo -u doknova chmod +x tailwindcss
sudo -u doknova ./tailwindcss -i static/src/input.css -o static/dist/output.css --minify

sudo -u doknova DJANGO_SETTINGS_MODULE=config.settings.prod /opt/doknova/venv/bin/python manage.py \
    collectstatic --noinput --ignore=src --ignore=src/*
```

> `--ignore=src` exclut le fichier source `static/src/input.css` (directive `@import
> "tailwindcss"` non résolue par le post-processeur de fichiers statiques — seul le
> `static/dist/output.css` compilé doit être servi).
>
> `static/vendor/chartjs/chart.umd.min.js` référence une sourcemap
> (`chart.umd.min.js.map`) absente du dépôt : `CompressedManifestStaticFilesStorage` fait
> échouer `collectstatic` tant qu'elle n'est pas présente. La récupérer une fois pour la
> version utilisée (voir le commentaire `Chart.js vX.Y.Z` en fin de fichier minifié) :
> ```bash
> sudo -u doknova curl -sL -o static/vendor/chartjs/chart.umd.min.js.map \
>   https://cdn.jsdelivr.net/npm/chart.js@<VERSION>/dist/chart.umd.min.js.map
> ```

## 8. Service systemd — Gunicorn (HTTP)

`/etc/systemd/system/doknova-gunicorn.service` :

```ini
[Unit]
Description=DokNova Gunicorn (HTTP)
After=network.target postgresql.service redis-server.service

[Service]
User=doknova
Group=doknova
WorkingDirectory=/opt/doknova/app
EnvironmentFile=/opt/doknova/app/.env
RuntimeDirectory=doknova
ExecStart=/opt/doknova/venv/bin/gunicorn config.wsgi:application \
    --workers 3 \
    --bind unix:/run/doknova/gunicorn.sock \
    --access-logfile - --error-logfile -
Restart=always

[Install]
WantedBy=multi-user.target
```

## 9. Service systemd — Daphne (WebSocket)

`/etc/systemd/system/doknova-daphne.service` :

```ini
[Unit]
Description=DokNova Daphne (ASGI / WebSocket)
After=network.target postgresql.service redis-server.service

[Service]
User=doknova
Group=doknova
WorkingDirectory=/opt/doknova/app
EnvironmentFile=/opt/doknova/app/.env
ExecStart=/opt/doknova/venv/bin/daphne -b 127.0.0.1 -p 8001 config.asgi:application
Restart=always

[Install]
WantedBy=multi-user.target
```

## 10. Service systemd — Celery worker

`/etc/systemd/system/doknova-celery-worker.service` :

```ini
[Unit]
Description=DokNova Celery Worker
After=network.target redis-server.service

[Service]
User=doknova
Group=doknova
WorkingDirectory=/opt/doknova/app
EnvironmentFile=/opt/doknova/app/.env
ExecStart=/opt/doknova/venv/bin/celery -A config worker --loglevel=info --concurrency=2
Restart=always

[Install]
WantedBy=multi-user.target
```

## 11. Service systemd — Celery beat

`/etc/systemd/system/doknova-celery-beat.service` :

```ini
[Unit]
Description=DokNova Celery Beat
After=network.target redis-server.service

[Service]
User=doknova
Group=doknova
WorkingDirectory=/opt/doknova/app
EnvironmentFile=/opt/doknova/app/.env
ExecStart=/opt/doknova/venv/bin/celery -A config beat --loglevel=info \
    --scheduler django_celery_beat.schedulers:DatabaseScheduler
Restart=always

[Install]
WantedBy=multi-user.target
```

## 12. Activation des services

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now doknova-gunicorn doknova-daphne doknova-celery-worker doknova-celery-beat
sudo systemctl status doknova-gunicorn doknova-daphne doknova-celery-worker doknova-celery-beat
```

## 13. Nginx — reverse proxy

`/etc/nginx/sites-available/doknova` :

```nginx
upstream doknova_http {
    server unix:/run/doknova/gunicorn.sock;
}

upstream doknova_ws {
    server 127.0.0.1:8001;
}

server {
    listen 80;
    server_name doknova.example.com;

    client_max_body_size 25M;

    location /static/ {
        alias /opt/doknova/app/staticfiles/;
        expires 30d;
        access_log off;
    }

    # Fichiers sensibles (dossiers médicaux, documents de téléconsultation) :
    # ne JAMAIS les exposer via un alias public. Ils transitent par Django,
    # qui vérifie les permissions avant de les streamer.
    location /media/medical_records/ {
        proxy_pass http://doknova_http;
    }
    location /media/teleconsultation/ {
        proxy_pass http://doknova_http;
    }
    location /media/ {
        alias /opt/doknova/app/media/;
        expires 7d;
        access_log off;
    }

    location /ws/ {
        proxy_pass http://doknova_ws;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_read_timeout 86400;
    }

    location / {
        proxy_pass http://doknova_http;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/doknova /etc/nginx/sites-enabled/doknova
sudo nginx -t
sudo systemctl reload nginx
```

## 14. HTTPS avec Let's Encrypt

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d doknova.example.com
```

Certbot configure automatiquement la redirection HTTPS et le renouvellement via un timer systemd (`systemctl status certbot.timer`).

## 15. Serveur TURN (recommandé pour la téléconsultation WebRTC)

Les utilisateurs derrière un pare-feu strict ou un NAT symétrique ont besoin d'un serveur TURN en plus du STUN public utilisé par défaut.

```bash
sudo apt install -y coturn
sudo nano /etc/turnserver.conf
# listening-port=3478, fingerprint, lt-cred-mech, realm=doknova.example.com,
# user=doknova:CHANGEZ_MOI, et certificats TLS pour turns:// en production.
sudo systemctl enable --now coturn
```

Référencer ensuite le serveur TURN dans `static/js/teleconsultation.js` (tableau `iceServers`).

## 16. Vérifications post-déploiement

```bash
# Logs
sudo journalctl -u doknova-gunicorn -f
sudo journalctl -u doknova-daphne -f
sudo journalctl -u doknova-celery-worker -f

# Tâches Celery actives
sudo -u doknova /opt/doknova/venv/bin/celery -A config inspect active

# Vérification Django
sudo -u doknova /opt/doknova/venv/bin/python manage.py check --deploy
```

Tester manuellement : page d'accueil, connexion, réservation d'un rendez-vous, notification temps réel (WebSocket), téléconsultation entre deux onglets/comptes.

## 17. Sauvegardes

```bash
# Sauvegarde quotidienne de la base (cron ou timer systemd)
pg_dump -U doknova doknova_prod | gzip > /opt/doknova/backups/doknova_$(date +%F).sql.gz

# Sauvegarde des fichiers médias (documents médicaux, téléconsultation)
rsync -a /opt/doknova/app/media/ /opt/doknova/backups/media/
```

Prévoir une rotation des sauvegardes (ex. `find /opt/doknova/backups -mtime +30 -delete`) et un stockage hors du VPS (S3, autre serveur).

## 18. Mise à jour de l'application

```bash
cd /opt/doknova/app
sudo -u doknova git pull
sudo -u doknova /opt/doknova/venv/bin/pip install -r requirements.txt
sudo -u doknova DJANGO_SETTINGS_MODULE=config.settings.prod /opt/doknova/venv/bin/python manage.py migrate
sudo -u doknova ./tailwindcss -i static/src/input.css -o static/dist/output.css --minify
sudo -u doknova DJANGO_SETTINGS_MODULE=config.settings.prod /opt/doknova/venv/bin/python manage.py \
    collectstatic --noinput --ignore=src --ignore=src/*
sudo systemctl restart doknova-gunicorn doknova-daphne doknova-celery-worker doknova-celery-beat
```
