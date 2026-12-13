"""Every error leaves the API in one form: {"detail": "a friendly sentence"}."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError

log = logging.getLogger(__name__)


async def database_error(request: Request, error: PyMongoError) -> JSONResponse:
    log.error("MongoDB error: %s", error)
    return JSONResponse({"detail": "The database cannot be reached right now."}, 503)


async def validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    """FastAPI answers with a technical list; we pick the first problem and write one sentence."""
    first = error.errors()[0]
    field = str(first["loc"][-1])
    if field == "url":
        message = "Please enter a web address."
    elif first["loc"][0] == "body":
        message = 'Please send a web address as JSON, like this: {"url": "example.com"}'
    else:
        message = f"The value for {field} is not valid: {first['msg']}."
    return JSONResponse({"detail": message}, 422)


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(PyMongoError, database_error)
    app.add_exception_handler(RequestValidationError, validation_error)
