
# Sistem Pencatatan Donasi dan Penyaluran Bantuan

FastAPI + SQLAlchemy (MySQL) + JWT, frontend HTML/CSS/JS, dan WebSocket Node.js.

## Menjalankan Aplikasi

1. Salin `.env.example` menjadi `.env`, kemudian sesuaikan `DATABASE_URL` dan `SECRET_KEY`.
2. Buat database MySQL terlebih dahulu:

   ```sql
   CREATE DATABASE donasi;
   ```

3. Jalankan backend:

   ```bash
   cd backend
   pip install -r requirements.txt
   uvicorn main:app --reload --port 8000
   ```

4. Jalankan WebSocket:

   ```bash
   cd websocket-server
   npm install
   npm start
   ```

5. Buka aplikasi melalui `http://localhost:8000`.

   - Swagger: `http://localhost:8000/docs`
   - CSR: `http://localhost:8000/csr`
   - SSR: `http://localhost:8000/ssr`

## Konfigurasi Keamanan

- Gunakan SECRET_KEY acak minimal 32 karakter.
- Jangan membagikan atau memasukkan file `.env` ke repositori publik.
- Akun dan data demonstrasi hanya dibuat jika `SEED_DEMO=1`.
- Jangan aktifkan data demo pada lingkungan produksi.

## Data Demonstrasi

Jika ingin membuat akun dan data demonstrasi untuk pengujian, atur:

```env
SEED_DEMO=1
```

Akun demo hanya dibuat ketika tabel pengguna masih kosong. Untuk lingkungan produksi, gunakan `SEED_DEMO=0` atau hapus pengaturannya.

## Audit Log

Aplikasi memiliki mekanisme audit log untuk mencatat aktivitas request
yang masuk ke sistem.

Informasi yang dicatat meliputi:
- IP address pengguna.
- Endpoint yang diakses.
- HTTP status code dari request.

Pencatatan dilakukan melalui `ILogTracker` dengan implementasi
`MemoryLogTracker` dan penyimpanan log ke database.

## Pengujian

Jalankan dari folder backend:

```bash
python -m pytest tests -v
```
