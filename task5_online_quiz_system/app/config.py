"""Settings. Override secrets with environment variables in real deployments."""
import os

SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
ADMIN_KEY = os.environ.get("ADMIN_KEY", "change-me-admin-key")  # needed to register an admin
TOKEN_MAX_AGE = 60 * 60 * 24        # auth token lifetime (seconds)
GRACE_SECONDS = 5                   # leniency on the quiz timer for network delay
DEFAULT_CERTIFICATE_THRESHOLD = 80.0
DEFAULT_PASS_PERCENTAGE = 40.0
