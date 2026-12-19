from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from business_logic.exceptions import DomainError

async def domain_error(request: Request, exc: DomainError):
    return JSONResponse(
        {"detail": str(exc)},
        status_code=exc.code
    )

async def validation_error(request: Request, exc: RequestValidationError):
    msgs = [
        f"{'.'.join(str(x) for x in e['loc'][1:])}: {e['msg']}"
        for e in exc.errors()
    ]

    return JSONResponse(
        {"detail": "Data tidak valid. " + "; ".join(msgs)},
        status_code=422
    )

def register_exception_handlers(app):
    app.add_exception_handler(DomainError, domain_error)
    app.add_exception_handler(RequestValidationError, validation_error)
