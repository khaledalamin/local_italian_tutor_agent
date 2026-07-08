import argparse
import asyncio
import logging
import os
import sys


def apply_windows_stability_policy() -> None:
    """Reduce noisy Proactor connection-reset tracebacks on Windows."""
    if sys.platform.startswith("win"):
        try:
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        except Exception:
            pass


class ConnectionResetFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        noisy_markers = [
            "ConnectionResetError",
            "WinError 10054",
            "_ProactorBasePipeTransport._call_connection_lost",
        ]
        return not any(marker in message for marker in noisy_markers)


def install_log_filter() -> None:
    filter_instance = ConnectionResetFilter()
    for logger_name in ["asyncio", "uvicorn", "uvicorn.error"]:
        logger = logging.getLogger(logger_name)
        logger.addFilter(filter_instance)


def main() -> None:
    apply_windows_stability_policy()
    install_log_filter()

    parser = argparse.ArgumentParser(description="Stable Windows launcher for Local Italian Tutor.")
    parser.add_argument("--host", default=os.getenv("ITALIAN_TUTOR_HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.getenv("ITALIAN_TUTOR_PORT", "8443")))
    parser.add_argument("--ssl-certfile", default=os.getenv("ITALIAN_TUTOR_SSL_CERTFILE", "certs/italian-tutor.pem"))
    parser.add_argument("--ssl-keyfile", default=os.getenv("ITALIAN_TUTOR_SSL_KEYFILE", "certs/italian-tutor-key.pem"))
    parser.add_argument("--reload", action="store_true")
    parser.add_argument("--log-level", default=os.getenv("ITALIAN_TUTOR_LOG_LEVEL", "info"))
    args = parser.parse_args()

    import uvicorn

    uvicorn.run(
        "italian_agents.api_server:app",
        host=args.host,
        port=args.port,
        ssl_certfile=args.ssl_certfile,
        ssl_keyfile=args.ssl_keyfile,
        reload=args.reload,
        log_level=args.log_level,
        loop="asyncio",
    )


if __name__ == "__main__":
    main()
