# TaskFlow — Mini CI/CD Practice Project

Một dự án web nhỏ gọn (FastAPI + HTML/CSS/JS + Pytest + Ruff + Docker + GitHub Actions) được thiết kế sẵn để bạn thực hành **CI/CD từ A đến Z**.

## Kiến trúc dự án

```text
.
├── .github/workflows/ci-cd.yml  # Pipeline CI/CD hoàn chỉnh trên GitHub Actions
├── app/
│   ├── main.py                  # FastAPI routes, /health, static serving
│   ├── models.py                # Pydantic v2 schemas & validation
│   ├── store.py                 # Thread-safe TaskStore + seed data
│   └── static/                  # Giao diện web TaskFlow (HTML/CSS/JS thuần)
├── tests/
│   └── test_api.py              # Unit & API tests (Pytest + TestClient)
├── Dockerfile                   # Non-root Python 3.12-slim container + HEALTHCHECK
├── pyproject.toml               # Cấu hình Ruff & Pytest
├── requirements.txt             # Runtime dependencies
├── requirements-dev.txt         # Dev & CI dependencies
└── CICD_GUIDE.md                # Hướng dẫn từng bước thực hành CI/CD
```

## Chạy cục bộ (Local Development)

### 1. Cài đặt môi trường Python

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

### 2. Khởi động ứng dụng

```powershell
uvicorn app.main:app --reload --port 8000
```

Mở trình duyệt tại:
- Giao diện chính: `http://127.0.0.1:8000`
- Swagger API Docs: `http://127.0.0.1:8000/docs`
- Healthcheck endpoint: `http://127.0.0.1:8000/health`

### 3. Chạy kiểm tra giống như CI tại máy cá nhân

```powershell
ruff check .
ruff format --check .
pytest
```

### 4. Chạy bằng Docker

```powershell
docker build -t taskflow:local .
docker run --rm -p 8000:8000 -e APP_ENV=local taskflow:local
```

## Hướng dẫn chi tiết CI/CD

Xem tài liệu từng bước tại **[CICD_GUIDE.md](CICD_GUIDE.md)**.
