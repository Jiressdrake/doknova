from .base import *  # noqa: F401,F403

DEBUG = False

# Certains déploiements exposent aussi un accès direct IP:port en HTTP simple (sans domaine/
# certificat), le temps qu'un nom de domaine soit configuré. Nginx force déjà le HTTPS pour les
# vhosts avec certificat (redirection gérée par Certbot) ; ce réglage reste activable/désactivable
# via l'environnement pour ne pas casser cet accès de secours.
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
# Cookies "Secure" = jamais envoyés par le navigateur en HTTP simple : nécessaire pour
# que la connexion fonctionne aussi sur l'accès de secours IP:port en HTTP (cf. ci-dessus).
SESSION_COOKIE_SECURE = env.bool("DJANGO_SESSION_COOKIE_SECURE", default=True)
CSRF_COOKIE_SECURE = env.bool("DJANGO_CSRF_COOKIE_SECURE", default=True)
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Sans ce réglage, Django n'a aucun filet de secours si la vérification d'origine du
# CSRF échoue pour une raison ponctuelle (jeton expiré, onglet resté ouvert, réseau
# mobile instable) : la requête est rejetée avec un 403 générique, sans possibilité de
# la rattraper. Domaines alignés sur DJANGO_ALLOWED_HOSTS.
CSRF_TRUSTED_ORIGINS = env.list(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    default=["https://doknova.com", "https://www.doknova.com"],
)

if not SECRET_KEY or SECRET_KEY == "insecure-dev-key-change-me":  # noqa: F405
    raise RuntimeError("DJANGO_SECRET_KEY doit être défini en production.")
