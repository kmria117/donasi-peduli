import os, sys, pytest
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["SEED_DEMO"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from fastapi.testclient import TestClient
from main import app
from business_logic.exceptions import *
from business_logic import service as svc
from ai_evaluator.evaluator import MockAIEvaluator, GradingSummary
from data_access.models import Session, User, Program, Recipient, Donation
from retry_fallback.retry import with_retry

svc.notify = lambda *a, **k: None
c = TestClient(app)
def login(e, p): return {"Authorization": "Bearer " + c.post("/api/auth/login", json={"email": e, "password": p}).json()["token"]}

def test_flow_saldo_dan_bukti():
    with Session() as db:
        admin = db.query(User).filter_by(role="admin").first(); donor = db.query(User).filter_by(role="donor").first()
        p = Program(name="Uji Program", category="Pendidikan", target=1000, status="active"); r = Recipient(name="Penerima Uji")
        db.add_all([p, r]); db.commit()
        d = svc.create_donation(db, donor, p.id, 1_000, "e-wallet", "/uploads/bukti.png")   # nominal = minimum e-wallet, bukti valid
        assert d["status"] == "pending" and d["proof"] == "/uploads/bukti.png"
        assert svc.balance(db, p.id)[4] == 0                     # menunggu: belum jadi saldo
        svc.set_donation_status(db, admin, d["id"], "verified")
        assert svc.balance(db, p.id)[4] == 1_000
        base = dict(program_id=p.id, recipient_id=r.id, aid_type="Logistik", date=__import__("datetime").date.today(), location="", note="")
        with pytest.raises(ValidationError): svc.create_distribution(db, admin, {**base, "amount": 100}, [])
        with pytest.raises(InsufficientBalanceError): svc.create_distribution(db, admin, {**base, "amount": 1_500}, ["/uploads/x.png"])   # melebihi saldo 1.000
        svc.create_distribution(db, admin, {**base, "amount": 300}, ["/uploads/x.png"])
        assert svc.balance(db, p.id)[4] == 700
        with pytest.raises(BusinessRuleError): svc.set_donation_status(db, admin, d["id"], "rejected")
        p.status = "closed"; db.commit()
        with pytest.raises(BusinessRuleError): svc.create_donation(db, donor, p.id, 1_000, "tunai", "/uploads/bukti.png")   # input valid: yang ditolak murni karena program ditutup

def test_alokasi_dana_antarprogram():
    with Session() as db:
        admin = db.query(User).filter_by(role="admin").first()
        donor = db.query(User).filter_by(role="donor").first()

        sumber = Program(
            name="Program Sumber Uji",
            category="Pendidikan",
            target=1_000,
            status="active"
        )
        tujuan = Program(
            name="Program Tujuan Uji",
            category="Kesehatan",
            target=2_000,
            status="active"
        )
        belum_surplus = Program(
            name="Program Belum Surplus",
            category="Bantuan Sosial",
            target=1_000,
            status="active"
        )

        db.add_all([sumber, tujuan, belum_surplus])
        db.commit()

        db.add_all([
            Donation(
                user_id=donor.id,
                program_id=sumber.id,
                amount=1_500,
                method="transfer",
                status="verified"
            ),
            Donation(
                user_id=donor.id,
                program_id=belum_surplus.id,
                amount=500,
                method="transfer",
                status="verified"
            )
        ])
        db.commit()

        # Alokasi berhasil dari program yang memiliki surplus.
        result = svc.create_fund_transfer(
            db, admin, sumber.id, tujuan.id, 400, "Uji alokasi"
        )
        assert result["amount"] == 400
        assert svc.balance(db, sumber.id)[4] == 1_100
        assert svc.balance(db, tujuan.id)[2] == 400

        # Alokasi melebihi surplus harus ditolak.
        with pytest.raises(InsufficientBalanceError):
            svc.create_fund_transfer(
                db, admin, sumber.id, tujuan.id, 600
            )

        # Program yang belum mencapai target tidak boleh mengalokasikan dana.
        with pytest.raises(BusinessRuleError):
            svc.create_fund_transfer(
                db, admin, belum_surplus.id, tujuan.id, 100
            )
def test_penyaluran_barang_berhasil():
    with Session() as db:
        admin = db.query(User).filter_by(role="admin").first()

        p = Program(
            name="Uji Barang",
            category="Bantuan Sosial",
            target=1_000_000,
            status="active"
        )
        r = Recipient(name="Penerima Barang")

        db.add_all([p, r])
        db.commit()

        donor = db.query(User).filter_by(role="donor").first()

        donasi = Donation(
            user_id=donor.id,
            program_id=p.id,
            amount=500_000,
            method="transfer",
            status="verified"
        )

        db.add(donasi)
        db.commit()

        data = {
            "program_id": p.id,
            "recipient_id": r.id,
            "aid_type": "Sembako",
            "amount": 100_000,
            "date": __import__("datetime").date.today(),
            "location": "Makassar",
            "note": "Bantuan sembako",
            "distribution_type": "goods",
            "item_name": "Beras",
            "quantity": 10
        }

        result = svc.create_distribution(
            db, admin, data, ["/uploads/bukti.png"]
        )

        assert result["distribution_type"] == "goods"
        assert result["item_name"] == "Beras"
        assert result["quantity"] == 10
        assert result["status"] == "distributed"
def test_penyaluran_barang_tanpa_nama_ditolak():
    with Session() as db:
        admin = db.query(User).filter_by(role="admin").first()

        p = Program(
            name="Uji Validasi Barang",
            category="Bantuan Sosial",
            target=1_000_000,
            status="active"
        )
        r = Recipient(name="Penerima Uji")
        db.add_all([p, r])
        db.commit()

        data = {
            "program_id": p.id,
            "recipient_id": r.id,
            "aid_type": "Sembako",
            "amount": 100_000,
            "date": __import__("datetime").date.today(),
            "distribution_type": "goods",
            "item_name": "",
            "quantity": 10
        }

        with pytest.raises(ValidationError):
            svc.create_distribution(
                db, admin, data, ["/uploads/bukti.png"]
            )
def test_penyaluran_barang_jumlah_nol_ditolak():
    with Session() as db:
        admin = db.query(User).filter_by(role="admin").first()

        p = Program(
            name="Uji Jumlah Barang",
            category="Bantuan Sosial",
            target=1_000_000,
            status="active"
        )
        r = Recipient(name="Penerima Uji")
        db.add_all([p, r])
        db.commit()

        data = {
            "program_id": p.id,
            "recipient_id": r.id,
            "aid_type": "Sembako",
            "amount": 100_000,
            "date": __import__("datetime").date.today(),
            "distribution_type": "goods",
            "item_name": "Beras",
            "quantity": 0
        }

        with pytest.raises(ValidationError):
            svc.create_distribution(
                db, admin, data, ["/uploads/bukti.png"]
            )
def test_penyaluran_uang_berhasil():
    with Session() as db:
        admin = db.query(User).filter_by(role="admin").first()
        donor = db.query(User).filter_by(role="donor").first()

        p = Program(
            name="Uji Penyaluran Uang",
            category="Bantuan Sosial",
            target=1_000_000,
            status="active"
        )
        r = Recipient(name="Penerima Uang")
        db.add_all([p, r])
        db.commit()

        db.add(Donation(
            user_id=donor.id,
            program_id=p.id,
            amount=500_000,
            method="transfer",
            status="verified"
        ))
        db.commit()

        data = {
            "program_id": p.id,
            "recipient_id": r.id,
            "aid_type": "Bantuan tunai",
            "amount": 100_000,
            "date": __import__("datetime").date.today(),
            "distribution_type": "money"
        }

        result = svc.create_distribution(
            db, admin, data, ["/uploads/bukti.png"]
        )

        assert result["distribution_type"] == "money"
        assert result["item_name"] is None
        assert result["quantity"] is None
        assert result["status"] == "distributed"
def _setup(db):
    """Program aktif baru, supaya tiap tes berdiri sendiri."""
    p = Program(name="Uji Program", category="Pendidikan", target=1_000_000, status="active")
    db.add(p); db.commit()
    return p, db.query(User).filter_by(role="donor").first()

@pytest.mark.parametrize("method,minimum", [("e-wallet", 1_000), ("tunai", 1_000), ("transfer", 10_000)])
def test_donasi_nominal_minimum_diterima(method, minimum):
    with Session() as db:
        p, donor = _setup(db)
        d = svc.create_donation(db, donor, p.id, minimum, method, "/uploads/bukti.png")
        assert d["status"] == "pending" and d["amount"] == minimum and d["token"]

@pytest.mark.parametrize("method,amount", [("e-wallet", 500), ("e-wallet", 999), ("tunai", 999), ("transfer", 9_999)])
def test_donasi_di_bawah_minimum_ditolak(method, amount):
    with Session() as db:
        p, donor = _setup(db)
        with pytest.raises(ValidationError, match="minimal"): svc.create_donation(db, donor, p.id, amount, method, "/uploads/bukti.png")
        assert db.query(Donation).filter_by(program_id=p.id).count() == 0     # tidak ada yang tersimpan

@pytest.mark.parametrize("amount", [0, -1_000])
def test_donasi_nominal_nol_atau_negatif_ditolak(amount):
    with Session() as db:
        p, donor = _setup(db)
        with pytest.raises(ValidationError, match="lebih dari nol"): svc.create_donation(db, donor, p.id, amount, "tunai", "/uploads/bukti.png")
        assert db.query(Donation).filter_by(program_id=p.id).count() == 0

@pytest.mark.parametrize("proof", [None, ""])
def test_donasi_tanpa_bukti_ditolak(proof):
    with Session() as db:
        p, donor = _setup(db)
        with pytest.raises(ValidationError, match="Bukti pembayaran"): svc.create_donation(db, donor, p.id, 1_000, "e-wallet", proof)
        assert db.query(Donation).filter_by(program_id=p.id).count() == 0

def test_api_donasi_di_bawah_minimum_dan_tanpa_bukti():
    h = login("donor@donasi.id", "donor123")
    r = c.post("/api/donations", headers=h, data={"program_id": 1, "amount": 999, "method": "e-wallet"})
    assert r.status_code == 422 and "minimal" in r.json()["detail"]
    r = c.post("/api/donations", headers=h, data={"program_id": 1, "amount": 1000, "method": "e-wallet"})
    assert r.status_code == 422 and "Bukti pembayaran" in r.json()["detail"]

def test_api_auth_dan_validasi():
    assert c.get("/api/dashboard").status_code == 401
    h = login("donor@donasi.id", "donor123")
    assert c.get("/api/recipients", headers=h).status_code == 403
    assert c.post("/api/donations", headers=h, data={"program_id": 1, "amount": 0, "method": "tunai"}).status_code == 422
    assert c.get("/api/programs/9999").status_code == 404
    assert c.get("/ssr").status_code == 200 and c.get("/csr").status_code == 200

def test_retry_berhasil_percobaan_pertama():
    calls = []

    def success():
        calls.append(1)
        return "ok"

    result, fallback = with_retry(success, lambda: "fb", "test-first")

    assert result == "ok"
    assert fallback is False
    assert len(calls) == 1


def test_retry_gagal_sementara_lalu_berhasil():
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise ConnectionError("Gangguan sementara")
        return "ok"

    result, fallback = with_retry(flaky, lambda: "fb", "test-transient")

    assert result == "ok"
    assert fallback is False
    assert len(calls) == 3


def test_retry_maksimal_tiga_kali():
    calls = []

    def fail():
        calls.append(1)
        raise TimeoutError("Layanan tidak tersedia")

    result, fallback = with_retry(fail, lambda: "fb", "test-max-retry")

    assert result == "fb"
    assert fallback is True
    assert len(calls) == 4


def test_fallback_menghasilkan_data_cadangan():
    result, fallback = with_retry(
        lambda: (_ for _ in ()).throw(ConnectionError("Koneksi gagal")),
        lambda: {"status": "cadangan"},
        "test-fallback"
    )

    assert result == {"status": "cadangan"}
    assert fallback is True


def test_retry_tidak_mengulang_error_non_retryable():
    calls = []

    def fail():
        calls.append(1)
        raise ValueError("Kesalahan input")

    with pytest.raises(ValueError):
        with_retry(fail, lambda: "fb", "test-non-retryable")

    assert len(calls) == 1

def test_api_crud_penerima():
    # Login sebagai admin
    h = login("admin@donasi.id", "admin123")

    # Buat program untuk kebutuhan pengujian
    with Session() as db:
        p = Program(
            name="Program Uji CRUD",
            category="Pendidikan",
            location="Makassar",
            target=1_000_000,
            status="active"
        )
        db.add(p)
        db.commit()
        program_id = p.id

    # CREATE
    data = {
        "program_id": program_id,
        "name": "Penerima Uji CRUD",
        "location": "Makassar",
        "contact": "08123456789",
        "need_type": "Pendidikan",
        "recipient_type": "Pelajar",
        "reason": "Membutuhkan bantuan pendidikan",
        "note": "Data pengujian CRUD"
    }

    create = c.post("/api/recipients", headers=h, json=data)
    assert create.status_code == 201
    recipient_id = create.json()["id"]

    # READ
    read = c.get("/api/recipients", headers=h)
    assert read.status_code == 200
    assert any(r["id"] == recipient_id for r in read.json())

    # UPDATE
    data["name"] = "Penerima Uji Update"
    update = c.put(
        f"/api/recipients/{recipient_id}",
        headers=h,
        json=data
    )
    assert update.status_code == 200
    assert update.json()["name"] == "Penerima Uji Update"

    # DELETE
    delete = c.delete(
        f"/api/recipients/{recipient_id}",
        headers=h
    )
    assert delete.status_code == 200
    assert delete.json()["deleted"] == recipient_id

    # Pastikan data sudah terhapus
    with Session() as db:
        assert db.get(Recipient, recipient_id) is None
def test_foreign_key_penerima_menolak_program_tidak_valid():
    from sqlalchemy import create_engine, event
    from sqlalchemy.exc import IntegrityError
    from data_access.models import Base

    test_engine = create_engine("sqlite:///:memory:")

    # Aktifkan pemeriksaan Foreign Key SQLite
    def enable_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    event.listen(test_engine, "connect", enable_foreign_keys)
    Base.metadata.create_all(test_engine)

    # program_id 999999 belum tersedia
    with test_engine.begin() as conn:
        with pytest.raises(IntegrityError):
            conn.execute(
                Recipient.__table__.insert().values(
                    program_id=999999,
                    name="Penerima Uji FK"
                )
            )

    test_engine.dispose()
def test_api_integrasi_dashboard_dan_audit():
    admin_headers = login("admin@donasi.id", "admin123")
    donor_headers = login("donor@donasi.id", "donor123")

    # Dashboard dapat diakses oleh pengguna yang login
    dashboard = c.get("/api/dashboard", headers=admin_headers)
    assert dashboard.status_code == 200

    # Audit hanya dapat diakses admin
    audit = c.get("/api/audit", headers=admin_headers)
    assert audit.status_code == 200
    assert "logs" in audit.json()
    assert "memory" in audit.json()

    # Donor tidak boleh mengakses audit
    audit_donor = c.get("/api/audit", headers=donor_headers)
    assert audit_donor.status_code == 403

def test_register_pydantic_validation():
    # Email tidak valid harus ditolak
    response_email = c.post(
        "/api/auth/register",
        json={
            "name": "Pengguna Uji",
            "email": "email-salah",
            "password": "Password123"
        }
    )
    assert response_email.status_code == 422

    # Password terlalu pendek harus ditolak
    response_password = c.post(
        "/api/auth/register",
        json={
            "name": "Pengguna Uji",
            "email": "uji@example.com",
            "password": "123"
        }
    )
    assert response_password.status_code == 422

    # Nama terlalu pendek harus ditolak
    response_name = c.post(
        "/api/auth/register",
        json={
            "name": "A",
            "email": "uji@example.com",
            "password": "Password123"
        }
    )
    assert response_name.status_code == 422

def test_api_alokasi_hanya_admin():
    donor_headers = login("donor@donasi.id", "donor123")
    admin_headers = login("admin@donasi.id", "admin123")

    data = {
        "source_program_id": 1,
        "destination_program_id": 2,
        "amount": 1000,
        "note": "Uji akses"
    }

    # Donor tidak boleh mengalokasikan dana.
    response = c.post(
        "/api/fund-transfers",
        headers=donor_headers,
        data=data
    )
    assert response.status_code == 403

    # Nominal nol harus ditolak oleh validasi API.
    response = c.post(
        "/api/fund-transfers",
        headers=admin_headers,
        data={**data, "amount": 0}
    )
    assert response.status_code == 422