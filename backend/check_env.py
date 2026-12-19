import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

secret = os.getenv("SECRET_TOKEN")

if secret:
    print("SECRET_TOKEN berhasil dibaca.")
    print("Nilai rahasia: [DISEMBUNYIKAN]")
else:
    print("SECRET_TOKEN belum dikonfigurasi.")