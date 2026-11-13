"""Настройки PC Vision: по умолчанию только локальная dev-среда."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.getenv("PCVISION_DEBUG", "1") == "1"
SECRET_KEY = os.getenv("PCVISION_SECRET_KEY", "dev-only-pcvision-change-before-deploy")
if not DEBUG and SECRET_KEY == "dev-only-pcvision-change-before-deploy":
    raise RuntimeError("Для PCVISION_DEBUG=0 обязательно установить PCVISION_SECRET_KEY")
ALLOWED_HOSTS = [s.strip() for s in os.getenv("PCVISION_ALLOWED_HOSTS", "localhost,127.0.0.1,10.0.2.2").split(",") if s.strip()]
CORS_ALLOWED_ORIGINS = [s.strip() for s in os.getenv("PCVISION_CORS_ORIGINS", "").split(",") if s.strip()]

INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "corsheaders", "vision",
]
MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware", "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware", "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware", "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware", "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "backend.urls"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [],
              "APP_DIRS": True, "OPTIONS": {"context_processors": [
                  "django.template.context_processors.request", "django.contrib.auth.context_processors.auth",
                  "django.contrib.messages.context_processors.messages"]}}]
WSGI_APPLICATION = "backend.wsgi.application"
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "ru-ru"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DATA_UPLOAD_MAX_MEMORY_SIZE = 15 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 4 * 1024 * 1024
# Локальный кеш не требует Redis для простого запуска Windows.
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# S11: source and output files are private; never register MEDIA_ROOT as a public URL.
MEDIA_ROOT = Path(os.getenv("PCVISION_MEDIA_ROOT", str(BASE_DIR / "pcvision_media"))).resolve()
