"""Consistent error envelope for all API responses."""
import logging

from rest_framework.views import exception_handler

logger = logging.getLogger("elderlink")


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None:
        data = response.data
        # Wrap list errors (e.g. non-field errors) to always be a dict
        if isinstance(data, list):
            data = {"detail": data}
        response.data = {"errors": data, "status_code": response.status_code}
        logger.warning(
            "API error",
            extra={"status_code": response.status_code, "path": context["request"].path},
        )
    return response
