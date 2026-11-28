"""Settings for the Linux container that runs Fieldbook in Kubernetes."""
import os

from .settings import *  # noqa: F403

ROOT_URLCONF = 'config.cluster_urls'
MIDDLEWARE = [
    'core.telemetry.observe_api',
    *MIDDLEWARE[:1],
    'whitenoise.middleware.WhiteNoiseMiddleware',
    *MIDDLEWARE[1:],
]
CSRF_TRUSTED_ORIGINS = os.environ.get('CSRF_TRUSTED_ORIGINS', '').split()
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'stdout': {'class': 'logging.StreamHandler', 'stream': 'ext://sys.stdout'}},
    'loggers': {'fieldbook.requests': {'handlers': ['stdout'], 'level': 'INFO', 'propagate': False}},
}
