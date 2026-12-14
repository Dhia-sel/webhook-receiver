import logging

_logger = logging.getLogger("webhook")
_logger.setLevel(logging.INFO)


def log(message: str, **fields) -> None:
    _logger.info(message, extra=fields)