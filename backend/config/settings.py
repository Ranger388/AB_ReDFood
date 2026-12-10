import os
from pathlib import Path

import environ
from corsheaders.defaults import default_headers

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()
environ.Env.read_env(os.path.join(BASE_DIR, ".env"))

SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-only-insecure-key")
DEBUG = env.bool("DEBUG", default=True)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["127.0.0.1", "localhost"])



# Application definition

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "mainapp",
]


MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

DATABASE_URL = env.str("DATABASE_URL", default="").strip()

if DATABASE_URL:
    DATABASES = {"default": env.db_url_config(DATABASE_URL)}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = "zh-hans"

TIME_ZONE = "Asia/Shanghai"

CORS_ALLOWED_ORIGINS = env.list(
    "CORS_ALLOWED_ORIGINS",
    default=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
)

CORS_ALLOW_HEADERS = list(default_headers) + [
    "x-demo-user",
    "x-request-id",
]

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = 'static/'

# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

APP_VERSION = env("APP_VERSION", default="0.1.0")
PROVIDER_MODE = env("PROVIDER_MODE", default="mock").lower()
LLM_PROVIDER = env("LLM_PROVIDER", default="mock").lower()
EMBEDDING_PROVIDER = env("EMBEDDING_PROVIDER", default="mock").lower()
MAP_PROVIDER = env("MAP_PROVIDER", default="mock").lower()
CONTENT_PROVIDER = env("CONTENT_PROVIDER", default="mock").lower()
EMBEDDING_DIM = env.int("EMBEDDING_DIM", default=1024)
DEMO_MODE = env.bool("DEMO_MODE", default=True)
JWT_ACCESS_TTL_SECONDS = env.int("JWT_ACCESS_TTL_SECONDS", default=3600)
JWT_REFRESH_TTL_SECONDS = env.int("JWT_REFRESH_TTL_SECONDS", default=604800)
AMAP_WEB_KEY = env("AMAP_WEB_KEY", default="")
AMAP_JS_KEY = env("AMAP_JS_KEY", default="")
AMAP_JS_SECURITY_CODE = env("AMAP_JS_SECURITY_CODE", default="")
AMAP_TIMEOUT = env.float("AMAP_TIMEOUT", default=4.0)
AMAP_DEFAULT_CITY = env("AMAP_DEFAULT_CITY", default="杭州")

RECOMMENDATION_NODE_TIMEOUT = env.float("RECOMMENDATION_NODE_TIMEOUT", default=10.0)
RECOMMENDATION_NODE_BUDGETS = {
    "recipe_agent": env.float("RECOMMENDATION_RECIPE_BUDGET", default=6.0),
    "restaurant_agent": env.float("RECOMMENDATION_RESTAURANT_BUDGET", default=8.0),
    "content": env.float("RECOMMENDATION_CONTENT_BUDGET", default=5.0),
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "mainapp.authentication.JWTAuthentication",
        "mainapp.authentication.DemoUserAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "EXCEPTION_HANDLER": "mainapp.exceptions.api_exception_handler",
}
