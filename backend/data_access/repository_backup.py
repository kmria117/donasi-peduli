
import os
import hashlib
import hmac
from datetime import date, datetime, timedelta

from business_logic.exceptions import NotFoundError
from data_access.models import (
    Base, Donation, Program, Recipient, Session, User, engine
)


def get_or_404(db, model, id):
    obj = db.get(model, id)
    if not obj:
        raise NotFoundError(
            f"{model.__name__} dengan id {id} tidak ditemukan"
        )
    return obj


def hash_pw(p):
    s = os.urandom(16)
    return s.hex() + "$" + hashlib.pbkdf2_hmac(
        "sha256", p.encode(), s, 100_000
    ).hex()


def check_pw(p, h):
    s, x = h.split("$")
    return hmac.compare_digest(
        hashlib.pbkdf2_hmac(
            "sha256", p.encode(), bytes.fromhex(s), 100_000
        ).hex(),
        x
    )


def seed():
    Base.metadata.create_all(engine)

    # Data demo hanya dibuat jika diaktifkan secara eksplisit.
    if os.getenv("SEED_DEMO", "").strip() != "1":
        return

    with Session() as db:
        if db.query(User).first():
            return

        admin = User(
            name="Admin Donasi",
            email="admin@donasi.id",
            password=hash_pw("admin123"),
            role="admin"
        )
        donor = User(
            name="Donatur Contoh",
            email="donor@donasi.id",
            password=hash_pw("donor123"),
            role="donor"
        )

        db.add_all([admin, donor])
        db.flush()

        t = date.today()

        progs = [
            Program(
                name="[Contoh] Bantuan Banjir Sulawesi Selatan",
                category="Bencana Alam",
                location="Maros, Sulawesi Selatan",
                description="Data contoh untuk demonstrasi. Bantuan logistik bagi keluarga terdampak banjir.",
                needs="Sembako, selimut, air bersih",
                target=50_000_000,
                start_date=t,
                deadline=t + timedelta(days=60)
            ),
            Program(
                name="[Contoh] Beasiswa Anak Pesisir",
                category="Pendidikan",
                location="Makassar",
                description="Data contoh untuk demonstrasi. Perlengkapan sekolah dan biaya pendidikan.",
                needs="Seragam, buku, SPP",
                target=30_000_000,
                start_date=t,
                deadline=t + timedelta(days=90)
            ),
            Program(
                name="[Contoh] Klinik Keliling Desa",
                category="Kesehatan",
                location="Gowa",
                description="Data contoh untuk demonstrasi. Pemeriksaan kesehatan gratis.",
                needs="Obat dasar, tenaga medis",
                target=20_000_000,
                start_date=t,
                deadline=t + timedelta(days=45)
            )
        ]

        db.add_all(progs)
        db.add(
            Recipient(
                name="[Contoh] Kelompok Warga Desa Bontoa",
                location="Maros",
                contact="0811-0000-0000",
                need_type="Logistik",
                note="Data contoh penerima"
            )
        )

        db.flush()

        for p, amt in zip(progs, [12_000_000, 8_000_000, 5_000_000]):
            db.add(
                Donation(
                    token=os.urandom(16).hex(),
                    user_id=donor.id,
                    program_id=p.id,
                    amount=amt,
                    method="e-wallet",
                    status="verified",
                    created_at=datetime.now()
                )
            )

        db.commit()
