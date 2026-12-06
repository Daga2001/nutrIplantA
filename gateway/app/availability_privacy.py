"""Redact public availability candidates from Uvicorn/HTTPX normal logs."""
import logging
import re


class AvailabilityLogFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        if '/api/v1/auth/usernames/availability?' in message:
            record.msg = re.sub(r'(/api/v1/auth/usernames/availability)\?[^\s\"\']*', r'\1', message)
            record.args = ()
        return True


def configure_availability_log_privacy() -> None:
    for name in ('uvicorn.access', 'httpx'):
        logger = logging.getLogger(name)
        if not any(isinstance(f, AvailabilityLogFilter) for f in logger.filters):
            logger.addFilter(AvailabilityLogFilter())
