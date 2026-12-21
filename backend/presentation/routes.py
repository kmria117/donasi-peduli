import base64
import re
import os, uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal, Optional
import jwt
from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, HTTPException
from pydantic import BaseModel, Field, field_validator
from ai_evaluator.evaluator import MockAIEvaluator
from ai_evaluator.factory import build_evaluator
from audit_log.tracker import tracker
from business_logic import service as svc
from business_logic.exceptions import *
from data_access.models import AuditLog, Distribution, Donation, Program, Recipient, Session, User, as_dict
from data_access.repository import get_or_404
from data_access.security import check_pw, hash_pw

router = APIRouter(prefix="/api")
SECRET = os.getenv("SECRET_KEY", "").strip()
if len(SECRET) < 32 or SECRET.lower().startswith(("ganti", "changeme", "dev-only")):
    raise RuntimeError("SECRET_KEY wajib diisi di environment/.env dengan nilai acak minimal 32 karakter dan bukan placeholder")
JWT_EXPIRE_MINUTES = 480
UPLOADS = Path(__file__).resolve().parents[2] / "uploads"
import cloudinary
import cloudinary.uploader

cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET"),
    secure=True
)
evaluator_service = svc.RecipientEvaluationService(build_evaluator())

def get_db():
    db = Session()
    try: yield db
    finally: db.close()

def current(request: Request, db=Depends(get_db)):
    try:
        uid = int(jwt.decode(request.headers.get("authorization", "")[7:], SECRET, algorithms=["HS256"], options={"require": ["exp", "sub"]})["sub"])
    except Exception:
        raise UnauthorizedError("Sesi tidak valid, silakan login kembali")
    u = db.get(User, uid)
    if not u: raise UnauthorizedError("Pengguna tidak ditemukan")
    return u

def admin_only(u=Depends(current)):
    if u.role != "admin": raise ForbiddenError("Hanya admin yang dapat mengakses fitur ini")
    return u

ip = lambda r: r.client.host if r.client else ""

def save_file(f: Optional[UploadFile]):
    if not f or not f.filename:
        return None

    ext = Path(f.filename).suffix.lower()

    mime_types = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".pdf": "application/pdf",
    }

    if ext not in mime_types:
        raise ValidationError("Format berkas harus JPG, PNG, atau PDF")

    content = f.file.read()

    if len(content) > 3 * 1024 * 1024:
        raise ValidationError("Ukuran berkas maksimal 3 MB")

    result = cloudinary.uploader.upload(
        content,
        folder="donasi-peduli/proofs",
        resource_type="auto"
    )

    return result["secure_url"]
# ---- Schemas ----

class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=150)
    password: str = Field(min_length=8)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Format email tidak valid")
        return value


class LoginIn(BaseModel):
    email: str = Field(min_length=5, max_length=150)
    password: str = Field(min_length=1)



class ProgramIn(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    category: Literal["Bencana Alam", "Pendidikan", "Kesehatan", "Bantuan Sosial", "Kebutuhan Pokok"]
    location: str = Field(min_length=2)
    description: str = Field(min_length=10)
    needs: str = ""
    target: int = Field(gt=0)
    start_date: date
    deadline: date
    photo: Optional[str] = None


class RecipientIn(BaseModel):
    program_id: Optional[int] = None
    name: str = Field(min_length=3, max_length=120)
    location: str = ""
    contact: str = ""
    need_type: str = ""
    recipient_type: str = ""
    reason: str = ""
    note: str = ""

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        value = value.strip()

        if not re.fullmatch(
            r"[^\W\d_]+(?:[ '-][^\W\d_]+)*",
            value
        ):
            raise ValueError(
                "Nama hanya boleh berisi huruf, spasi, tanda hubung, atau apostrof"
            )

        return value
# ---- Auth ----
def token_for(u):
    now = datetime.now(timezone.utc)
    claims = {"sub": str(u.id), "role": u.role, "iat": now, "exp": now + timedelta(minutes=JWT_EXPIRE_MINUTES)}
    return {"token": jwt.encode(claims, SECRET, "HS256"),
                          "user": {"id": u.id, "name": u.name, "email": u.email, "role": u.role}}

@router.post("/auth/register", status_code=201)
def register(b: RegisterIn, request: Request, db=Depends(get_db)):
    if db.query(User).filter_by(email=b.email.lower()).first(): raise BusinessRuleError("Email sudah terdaftar")
    u = User(name=b.name, email=b.email.lower(), password=hash_pw(b.password), role="donor")
    db.add(u); db.flush(); svc.audit(db, u, "auth.register", u.email, ip(request)); db.commit()
    return token_for(u)

@router.post("/auth/login")
def login(b: LoginIn, request: Request, db=Depends(get_db)):
    u = db.query(User).filter_by(email=b.email.lower()).first()
    if not u or not check_pw(b.password, u.password): raise UnauthorizedError("Email atau password salah")
    svc.audit(db, u, "auth.login", u.email, ip(request)); db.commit()
    return token_for(u)

@router.get("/dashboard")
def dashboard(u=Depends(current), db=Depends(get_db)): return svc.dashboard(db, u)

# ---- Program ----
@router.get("/programs")
def programs(status: Optional[str] = None, db=Depends(get_db)):
    q = db.query(Program).order_by(Program.id.desc())
    if status: q = q.filter_by(status=status)
    return [svc.program_view(db, p) for p in q.all()]

@router.get("/programs/{id}")
def program_detail(id: int, db=Depends(get_db)):
    p = get_or_404(db, Program, id)
    ds = db.query(Distribution).filter_by(program_id=id).order_by(Distribution.date.desc()).all()
    return {**svc.program_view(db, p), "distributions": [svc.distribution_view(x) for x in ds]}

@router.post("/programs", status_code=201)
def program_create(
    request: Request,
    name: str = Form(..., min_length=3, max_length=150),
    category: Literal["Bencana Alam", "Pendidikan", "Kesehatan", "Bantuan Sosial", "Kebutuhan Pokok"] = Form(...),
    location: str = Form(..., min_length=2),
    description: str = Form(..., min_length=10),
    needs: str = Form(""),
    target: int = Form(..., gt=0),
    start_date: date = Form(...),
    deadline: date = Form(...),
    photo: Optional[UploadFile] = File(None),
    a=Depends(admin_only),
    db=Depends(get_db)
):
    if deadline < start_date:
        raise ValidationError("Batas waktu tidak boleh sebelum tanggal mulai")

    image = save_image(photo)
    last_id = db.query(Program.id).order_by(Program.id.desc()).first()
    next_id = (last_id[0] if last_id else 0) + 1
    p = Program(
        id=next_id,
        name=name,
        category=category,
        location=location,
        description=description,
        needs=needs,
        target=target,
        start_date=start_date,
        deadline=deadline,
        photo=image
    )

    db.add(p)
    svc.audit(db, a, "program.create", name, ip(request))
    db.commit()
    return svc.program_view(db, p)


@router.put("/programs/{id}")
def program_update(
    id: int,
    request: Request,
    name: str = Form(..., min_length=3, max_length=150),
    category: Literal["Bencana Alam", "Pendidikan", "Kesehatan", "Bantuan Sosial", "Kebutuhan Pokok"] = Form(...),
    location: str = Form(..., min_length=2),
    description: str = Form(..., min_length=10),
    needs: str = Form(""),
    target: int = Form(..., gt=0),
    start_date: date = Form(...),
    deadline: date = Form(...),
    photo: Optional[UploadFile] = File(None),
    a=Depends(admin_only),
    db=Depends(get_db)
):
    if deadline < start_date:
        raise ValidationError("Batas waktu tidak boleh sebelum tanggal mulai")

    p = get_or_404(db, Program, id)

    p.name = name
    p.category = category
    p.location = location
    p.description = description
    p.needs = needs
    p.target = target
    p.start_date = start_date
    p.deadline = deadline

    new_photo = save_image(photo)
    if new_photo:
        p.photo = new_photo

    svc.audit(db, a, "program.update", p.name, ip(request))
    db.commit()
    return svc.program_view(db, p)
@router.post("/programs/{id}/status")
def program_status(id: int, status: Literal["active", "closed"], request: Request, a=Depends(admin_only), db=Depends(get_db)):
    p = get_or_404(db, Program, id); p.status = status
    svc.audit(db, a, f"program.{status}", p.name, ip(request)); db.commit()
    return svc.program_view(db, p)

# ---- Alokasi Dana Antarprogram ----

@router.post("/fund-transfers", status_code=201)
def fund_transfer_create(
    request: Request,
    source_program_id: int = Form(..., gt=0),
    destination_program_id: int = Form(..., gt=0),
    amount: int = Form(..., gt=0),
    note: str = Form(""),
    a=Depends(admin_only),
    db=Depends(get_db)
):
    return svc.create_fund_transfer(
        db,
        a,
        source_program_id,
        destination_program_id,
        amount,
        note,
        ip(request)
    )


# ---- Donasi ----
@router.post("/donations", status_code=201)
def donation_create(request: Request, program_id: int = Form(...), amount: int = Form(...),
                    method: Literal["transfer", "e-wallet", "tunai"] = Form(...), proof: Optional[UploadFile] = File(None),
                    u=Depends(current), db=Depends(get_db)):
    return svc.create_donation(db, u, program_id, amount, method, save_file(proof), ip(request))

@router.get("/donations")
def donation_list(status: Optional[str] = None, program_id: Optional[int] = None, u=Depends(current), db=Depends(get_db)):
    q = db.query(Donation).order_by(Donation.id.desc())
    if u.role != "admin": q = q.filter_by(user_id=u.id)
    if status: q = q.filter_by(status=status)
    if program_id: q = q.filter_by(program_id=program_id)
    return [svc.donation_view(d) for d in q.all()]

@router.post("/donations/{id}/verify")
def donation_verify(id: int, request: Request, a=Depends(admin_only), db=Depends(get_db)):
    return svc.set_donation_status(db, a, id, "verified", ip(request))

@router.post("/donations/{id}/reject")
def donation_reject(id: int, request: Request, a=Depends(admin_only), db=Depends(get_db)):
    return svc.set_donation_status(db, a, id, "rejected", ip(request))

@router.post("/donations/{id}/cancel")
def donation_cancel(id: int, request: Request, u=Depends(current), db=Depends(get_db)):
    return svc.cancel_donation(db, u, id, ip(request))

# ---- Penerima ----
@router.get("/recipients")
def recipient_list(a=Depends(admin_only), db=Depends(get_db)):
    return [{**as_dict(r), "evaluation": evaluator_service.evaluate(r)} for r in db.query(Recipient).order_by(Recipient.id.desc())]
def validate_recipient_location(db, program_id, recipient_location):
    program = get_or_404(db, Program, program_id)

    if not program.location or not recipient_location:
        raise HTTPException(
            status_code=400,
            detail="Lokasi program dan lokasi penerima wajib diisi."
        )

    if program.location.lower() not in recipient_location.lower():
        raise HTTPException(
            status_code=400,
            detail=f"Lokasi penerima harus berada di wilayah program: {program.location}."
        )

@router.post("/recipients", status_code=201)
def recipient_create(b: RecipientIn, request: Request, a=Depends(admin_only), db=Depends(get_db)):
    validate_recipient_location(db, b.program_id, b.location)
    r = Recipient(**b.model_dump())
    db.add(r)
    svc.audit(db, a, "recipient.create", b.name, ip(request))
    db.commit()
    return as_dict(r)
@router.put("/recipients/{id}")
def recipient_update(id: int, b: RecipientIn, request: Request, a=Depends(admin_only), db=Depends(get_db)):
    r = get_or_404(db, Recipient, id)
    validate_recipient_location(db, b.program_id, b.location)

    for k, v in b.model_dump().items():
        setattr(r, k, v)

    svc.audit(db, a, "recipient.update", r.name, ip(request))
    db.commit()
    return as_dict(r)

@router.delete("/recipients/{id}")
def recipient_delete(id: int, request: Request, a=Depends(admin_only), db=Depends(get_db)):
    r = get_or_404(db, Recipient, id)
    if db.query(Distribution).filter_by(recipient_id=id).first():
        raise BusinessRuleError("Penerima sudah memiliki riwayat penyaluran dan tidak dapat dihapus")
    svc.audit(db, a, "recipient.delete", r.name, ip(request)); db.delete(r); db.commit()
    return {"deleted": id}

# ---- Penyaluran ----
@router.get("/distributions")
def distribution_list(u=Depends(current), db=Depends(get_db)):
    return [svc.distribution_view(x) for x in db.query(Distribution).order_by(Distribution.date.desc(), Distribution.id.desc())]


@router.post("/distributions", status_code=201)
def distribution_create(
    request: Request,
    program_id: int = Form(...),
    recipient_id: int = Form(...),
    aid_type: str = Form(..., min_length=2),
    amount: int = Form(...),
    date_: date = Form(..., alias="date"),
    location: str = Form(""),
    note: str = Form(""),
    distribution_type: Literal["money", "goods"] = Form("money"),
    item_name: Optional[str] = Form(None),
    quantity: Optional[int] = Form(None),
    proofs: list[UploadFile] = File(default=[]),
    a=Depends(admin_only),
    db=Depends(get_db)
):
    files = [f for f in (save_file(p) for p in proofs) if f]

    data = dict(
        program_id=program_id,
        recipient_id=recipient_id,
        aid_type=aid_type,
        amount=amount,
        date=date_,
        location=location,
        note=note,
        distribution_type=distribution_type,
        item_name=item_name,
        quantity=quantity
    )

    return svc.create_distribution(db, a, data, files, ip(request))

# ---- Audit ----
@router.get("/audit")
def audit_list(a=Depends(admin_only), db=Depends(get_db)):
    logs = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(100).all()
    return {"memory": tracker.summary(), "logs": [{**as_dict(l), "user": l.user.name if l.user else "-"} for l in logs]}
def save_image(f: Optional[UploadFile]):
    if not f or not f.filename:
        return None

    ext = Path(f.filename).suffix.lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        raise ValidationError("Foto harus berformat JPG, JPEG, PNG, atau WEBP")

    content = f.file.read()
    if len(content) > 5 * 1024 * 1024:
        raise ValidationError("Ukuran foto maksimal 5 MB")

    result = cloudinary.uploader.upload(
        content,
        folder="donasi-peduli/programs",
        resource_type="image"
    )

    return result["secure_url"]