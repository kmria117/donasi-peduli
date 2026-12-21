import os, uuid, json, urllib.request
from datetime import date, datetime
from sqlalchemy import func
from ai_evaluator.evaluator import GradingSummary, IAIEvaluator
from business_logic.exceptions import *
from data_access.models import (
    AuditLog, Distribution, DistributionProof, Donation,
    FundTransfer, Program, Recipient, User, as_dict
)
from data_access.repository import get_or_404
from retry_fallback.retry import with_retry

def audit(db, user, action, detail="", ip=""):
    db.add(AuditLog(user_id=user.id if user else None, action=action, detail=detail, ip=ip))

def notify(event, message):
    """Kirim notifikasi ke server WebSocket; jika gagal setelah retry, aplikasi tetap berjalan."""
    def send():
        req = urllib.request.Request(os.getenv("WS_NOTIFY_URL", "http://localhost:3001/notify"),
                                     json.dumps({"event": event, "message": message}).encode(),
                                     {"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=1).read()
    with_retry(send, lambda: None, "ws-notify")



def balance(db, pid):
    donations = db.query(
        func.coalesce(func.sum(Donation.amount), 0)
    ).filter_by(
        program_id=pid,
        status="verified"
    ).scalar()

    distributed = db.query(
        func.coalesce(func.sum(Distribution.amount), 0)
    ).filter(
        Distribution.program_id == pid,
        Distribution.status == "distributed"
    ).scalar()

    incoming = db.query(
        func.coalesce(func.sum(FundTransfer.amount), 0)
    ).filter_by(destination_program_id=pid).scalar()

    outgoing = db.query(
        func.coalesce(func.sum(FundTransfer.amount), 0)
    ).filter_by(source_program_id=pid).scalar()

    donations = int(donations)
    distributed = int(distributed)
    incoming = int(incoming)
    outgoing = int(outgoing)

    available = donations + incoming - distributed - outgoing

    return donations, distributed, incoming, outgoing, available


def program_view(db, p):
    donations, distributed, incoming, outgoing, available = balance(db, p.id)

    target_fulfillment = donations + incoming
    pct = min(round(target_fulfillment * 100 / p.target), 100) if p.target else 0
    remaining = max(p.target - target_fulfillment, 0)

    return {
        **as_dict(p),
        "collected": donations,
        "incoming": incoming,
        "outgoing": outgoing,
        "target_fulfillment": target_fulfillment,
        "remaining": remaining,
        "distributed": distributed,
        "balance": available,
        "pct": pct
    }

def donation_view(d):
    return {**as_dict(d), "program": d.program.name, "donor": d.user.name}

def distribution_view(x):
    return {**as_dict(x), "program": x.program.name, "recipient": x.recipient.name, "proofs": [p.file for p in x.proofs]}

# ---- Donasi ----
MIN_DONATION = {"transfer": 10_000, "e-wallet": 1_000, "tunai": 1_000}

def create_donation(db, user, program_id, amount, method, proof, ip=""):
    p = get_or_404(db, Program, program_id)
    if p.status != "active" or (p.deadline and p.deadline < date.today()):
        raise BusinessRuleError("Program sudah ditutup dan tidak menerima donasi baru")
    if amount <= 0: raise ValidationError("Nominal donasi harus lebih dari nol")
    minimum = MIN_DONATION.get(method, 1_000)
    if amount < minimum:
        raise ValidationError(f"Nominal minimal donasi via {method} adalah Rp {minimum:,}".replace(",", "."))
    if not proof: raise ValidationError("Bukti pembayaran wajib diunggah")
    d = Donation(token=str(uuid.uuid4()), user_id=user.id, program_id=p.id, amount=amount, method=method, proof=proof)
    db.add(d); audit(db, user, "donation.create", f"{amount} ke {p.name}", ip); db.commit()
    notify("donation.new", f"Donasi baru {amount:,} untuk {p.name}")
    return donation_view(d)

def set_donation_status(db, admin, id, status, ip=""):
    d = get_or_404(db, Donation, id)
    if d.status != "pending": raise BusinessRuleError("Hanya donasi berstatus menunggu yang dapat diproses")
    d.status = status; audit(db, admin, f"donation.{status}", f"donasi #{id}", ip); db.commit()
    notify(f"donation.{status}", f"Donasi #{id} {'diverifikasi' if status == 'verified' else 'ditolak'}")
    return donation_view(d)

def cancel_donation(db, user, id, ip=""):
    d = get_or_404(db, Donation, id)
    if d.user_id != user.id: raise ForbiddenError("Donasi ini bukan milik Anda")
    if d.status != "pending": raise BusinessRuleError("Donasi hanya dapat dibatalkan saat masih menunggu")
    d.status = "cancelled"; audit(db, user, "donation.cancel", f"donasi #{id}", ip); db.commit()
    return donation_view(d)

# ---- Penyaluran (transaksi + row lock agar saldo tidak negatif) ----

def create_distribution(db, admin, data, proof_files, ip=""):
    if not proof_files:
        raise ValidationError("Bukti dokumentasi wajib diunggah")

    p = db.query(Program).filter_by(
        id=data["program_id"]
    ).with_for_update().one_or_none()

    if not p:
        raise NotFoundError("Program tidak ditemukan")

    recipient = get_or_404(db, Recipient, data["recipient_id"])

    amount = data["amount"]
    distribution_type = data.get("distribution_type", "money")
    item_name = data.get("item_name")
    quantity = data.get("quantity")

    if amount <= 0:
        raise ValidationError("Nominal penyaluran harus lebih dari nol")

    if distribution_type not in ("money", "goods"):
        raise ValidationError("Jenis penyaluran tidak valid")

    if distribution_type == "goods":
        if not item_name or not item_name.strip():
            raise ValidationError("Nama barang wajib diisi")

        if quantity is None or quantity <= 0:
            raise ValidationError("Jumlah barang harus lebih dari nol")

    elif distribution_type == "money":
        data["item_name"] = None
        data["quantity"] = None

    _, _, _, _, bal = balance(db, p.id)
    if amount > bal:
        raise InsufficientBalanceError(
            f"Saldo program tidak cukup. Saldo tersedia Rp {bal:,}"
        )

    data["status"] = "distributed"
    data["officer"] = admin.name
    data["verified_at"] = datetime.now()
    last_id = db.query(Distribution.id).order_by(Distribution.id.desc()).first()
    next_id = (last_id[0] if last_id else 0) + 1

    x = Distribution(id=next_id, **data)
    x.proofs = [DistributionProof(file=f) for f in proof_files]

    db.add(x)

    audit(
        db,
        admin,
        "distribution.create",
        f"{distribution_type} Rp {amount:,} untuk {recipient.name} dari {p.name}",
        ip
    )

    db.commit()
    notify("distribution.new", f"Penyaluran baru dari {p.name}")

    return distribution_view(x)

# ---- Alokasi Dana Antarprogram ----

def create_fund_transfer(db, admin, source_id, destination_id, amount, note="", ip=""):
    if source_id == destination_id:
        raise ValidationError("Program sumber dan tujuan tidak boleh sama")

    if amount <= 0:
        raise ValidationError("Jumlah alokasi harus lebih dari nol")

    # Kunci kedua program agar saldo tidak dialokasikan bersamaan.
    programs = (
        db.query(Program)
        .filter(Program.id.in_([source_id, destination_id]))
        .order_by(Program.id)
        .with_for_update()
        .all()
    )

    by_id = {p.id: p for p in programs}
    source = by_id.get(source_id)
    destination = by_id.get(destination_id)

    if not source:
        raise NotFoundError("Program sumber tidak ditemukan")

    if not destination:
        raise NotFoundError("Program tujuan tidak ditemukan")

    if destination.status != "active":
        raise BusinessRuleError("Program tujuan harus berstatus aktif")

    # Surplus dihitung dari donasi terverifikasi dan dana masuk.
    donations, _, incoming, _, available = balance(db, source.id)
    fulfillment = donations + incoming
    surplus = max(fulfillment - source.target, 0)

    transferable = min(surplus, available)

    if transferable <= 0:
        raise BusinessRuleError("Program sumber belum memiliki surplus dana")

    if amount > transferable:
        raise InsufficientBalanceError(
            f"Alokasi melebihi surplus. Maksimal Rp {transferable:,}"
        )

    last_id = db.query(FundTransfer.id).order_by(FundTransfer.id.desc()).first()
    next_id = (last_id[0] if last_id else 0) + 1

    transfer = FundTransfer(
        id=next_id,
        source_program_id=source.id,
        destination_program_id=destination.id,
        admin_id=admin.id,
        amount=amount,
        note=note.strip() if note else None
    )

    db.add(transfer)

    audit(
        db,
        admin,
        "fund_transfer.create",
        f"Alokasi Rp {amount:,} dari {source.name} ke {destination.name}",
        ip
    )

    try:
        db.commit()
        db.refresh(transfer)
    except Exception:
        db.rollback()
        raise

    notify(
        "fund_transfer.create",
        f"Alokasi dana Rp {amount:,} dari {source.name} ke {destination.name}"
    )

    return {
        "id": transfer.id,
        "source_program": source.name,
        "destination_program": destination.name,
        "amount": transfer.amount,
        "note": transfer.note,
        "message": "Alokasi dana berhasil"
    }


# ---- Penerima + AI Evaluator (DIP: bergantung pada IAIEvaluator) ----

class RecipientEvaluationService:
    def __init__(self, evaluator: IAIEvaluator):
        self.evaluator = evaluator

    def evaluate(self, recipient: Recipient):
        data = as_dict(recipient)

        def fallback():
            return GradingSummary(
                grade="D",
                similarity_score=0.0,
                notes="Evaluator tidak tersedia (layanan cadangan)"
            )

        result, used_fb = with_retry(
            lambda: self.evaluator.evaluate(data),
            fallback,
            "ai-evaluator"
        )

        # Validasi ulang output dari evaluator
        result = GradingSummary.model_validate(result)

        return {**result.model_dump(), "from_fallback": used_fb}


# ---- Dashboard ----
def dashboard(db, user):
    progs = db.query(Program).all()
    if user.role == "admin":
        views = [program_view(db, p) for p in progs]
        logs = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(8).all()
        return {"programs": len(progs), "active": sum(p.status == "active" for p in progs),
                "verified": sum(v["collected"] for v in views), "distributed": sum(v["distributed"] for v in views),
                "balance": sum(v["balance"] for v in views),
                "pending": db.query(Donation).filter_by(status="pending").count(), "recap": views,
                "activity": [{"action": l.action, "detail": l.detail, "at": l.created_at.isoformat(), "user": l.user.name if l.user else "-"} for l in logs]}
    mine = db.query(Donation).filter_by(user_id=user.id).order_by(Donation.id.desc()).all()
    ok = [d for d in mine if d.status == "verified"]
    return {"total": sum(d.amount for d in ok), "supported": len({d.program_id for d in ok}), "verified": len(ok),
            "recent": [donation_view(d) for d in mine[:5]],
            "active": [program_view(db, p) for p in progs if p.status == "active"][:3]}

