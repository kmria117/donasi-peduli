
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import os

from audit_log.tracker import LogEntry, tracker
from business_logic import service as svc
from data_access.models import Program, Session
from data_access.repository import seed
from presentation.routes import router
from presentation.handlers import register_exception_handlers

ROOT = Path(__file__).resolve().parent.parent
seed()

app = FastAPI(
    title="Sistem Pencatatan Donasi dan Penyaluran Bantuan",
    docs_url="/docs"
)

register_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "CORS_ORIGINS",
        "http://localhost:8000"
    ).split(","),
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True
)


@app.middleware("http")
async def track(request: Request, call_next):
    resp = await call_next(request)
    if request.url.path.startswith("/api"):
        tracker.record_log(
            LogEntry(
                request.client.host if request.client else "-",
                request.url.path,
                resp.status_code
            )
        )
    return resp


app.include_router(router)

app.mount(
    "/static",
    StaticFiles(directory=ROOT / "frontend/static"),
    name="static"
)

app.mount(
    "/uploads",
    StaticFiles(directory=ROOT / "uploads"),
    name="uploads"
)

templates = Jinja2Templates(directory=str(ROOT / "frontend/templates"))


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(ROOT / "frontend/static/index.html")


@app.get("/csr", include_in_schema=False)
def csr():
    return FileResponse(ROOT / "frontend/static/csr.html")


@app.get("/ssr", include_in_schema=False)
def ssr(request: Request):
    with Session() as db:
        items = [
            svc.program_view(db, p)
            for p in db.query(Program).filter_by(status="active")
        ]

    return templates.TemplateResponse(
        request,
        "ssr.html",
        {
            "items": items,
            "total": sum(i["collected"] for i in items)
        }
    )
