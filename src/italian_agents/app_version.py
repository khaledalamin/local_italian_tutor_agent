APP_NAME = "Local Italian Tutor"
APP_VERSION = "0.38.2"
APP_PHASE = "Phase 38D Stable Launcher + HTTP Smoke Fix"
APP_CACHE_VERSION = "v38d"


def version_info() -> dict:
    return {
        "name": APP_NAME,
        "version": APP_VERSION,
        "phase": APP_PHASE,
        "cache_version": APP_CACHE_VERSION,
        "open_url_suffix": "?v=38d",
    }
