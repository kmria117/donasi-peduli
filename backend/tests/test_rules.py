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
        assert svc.balance(db, p.id)[2] == 0                       # menunggu: belum jadi saldo
        svc.set_donation_status(db, admin, d["id"], "verified")
        assert svc.balance(db, p.id)[2] == 1_000
        base = dict(program_id=p.id, recipient_id=r.id, aid_type="Logistik", date=__import__("datetime").date.today(), location="", note="")
        with pytest.raises(ValidationError): svc.create_distribution(db, admin, {**base, "amount": 100}, [])
        with pytest.raises(InsufficientBalanceError): svc.create_distribution(db, admin, {**base, "amount": 1_500}, ["/uploads/x.png"])   # melebihi saldo 1.000
        svc.create_distribution(db, admin, {**base, "amount": 300}, ["/uploads/x.png"])
        assert svc.balance(db, p.id)[2] == 700
        with pytest.raises(BusinessRuleError): svc.set_donation_status(db, admin, d["id"], "rejected")
        p.status = "closed"; db.commit()
        with pytest.raises(BusinessRuleError): svc.create_donation(db, donor, p.id, 1_000, "tunai", "/uploads/bukti.png")   # input valid: yang ditolak murni karena program ditutup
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

def test_ai_dan_retry_fallback():
    g = MockAIEvaluator().evaluate({"name": "A B C"}); assert isinstance(g, GradingSummary) and g.grade == "D"
    calls = []
    def flaky():
        calls.append(1)
        if len(calls) < 3: raise ConnectionError("x")
        return "ok"
    assert with_retry(flaky, lambda: "fb", "t") == ("ok", False)
    assert with_retry(lambda: (_ for _ in ()).throw(TimeoutError()), lambda: "fb", "t") == ("fb", True)
