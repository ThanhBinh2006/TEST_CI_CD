# Hướng Dẫn Thực Hành CI/CD Từ A Đến Z (Dự Án TaskFlow)

Tài liệu này hướng dẫn bạn từng bước vận hành quy trình **CI/CD thực tế** ngay trên dự án **TaskFlow** (`FastAPI + Pytest + Ruff + Docker + GitHub Actions`).

---

## 1. Hiểu nhanh CI/CD trong 2 phút

| Khái niệm | Viết tắt của | Làm gì trong dự án này? |
| :--- | :--- | :--- |
| **CI** | Continuous Integration (Tích hợp liên tục) | Mỗi khi bạn `push` code hoặc mở **Pull Request**, hệ thống tự động kiểm tra style (`ruff`), chạy toàn bộ unit/API test (`pytest`, bắt buộc coverage >= 80%), build Docker image và chạy thử container để gọi `/health`. |
| **CD (Delivery)** | Continuous Delivery (Phân phối liên tục) | Khi code được merge vào nhánh `main` và vượt qua toàn bộ bước CI, hệ thống tự động đóng gói Docker image và đẩy lên **GitHub Container Registry (`ghcr.io`)**. |
| **CD (Deployment)** | Continuous Deployment (Triển khai liên tục) | Sau khi image mới đã lên `ghcr.io`, pipeline gọi **Deploy Webhook** (`DEPLOY_WEBHOOK_URL`) để nền tảng hosting (Render, Railway, VPS...) tự động kéo bản mới nhất lên Production. |

### Sơ đồ luồng Pipeline (`.github/workflows/ci-cd.yml`)

```mermaid
flowchart LR
    A["git push / Pull Request"] --> B["Stage 1: Lint & Format (Ruff)"]
    A --> C["Stage 2: Pytest + Coverage >= 80%"]
    B --> D["Stage 3: Docker Build & Smoke Test (/health)"]
    C --> D
    D -->|"Chỉ khi push lên nhánh main"| E["Stage 4: Push Image lên GHCR"]
    E --> F["Stage 5: Deploy Webhook (Production)"]
```

---

## 2. Giải phẫu 5 Stage trong `.github/workflows/ci-cd.yml`

1. **`lint` (CI)**: Chạy `ruff check .` và `ruff format --check .` để chặn code bẩn, import thừa, lỗi cú pháp, sai format.
2. **`test` (CI)**: Chạy `pytest --cov=app --cov-fail-under=80 --junitxml=pytest-report.xml`. Nếu 1 test fail hoặc độ phủ code dưới 80%, pipeline lập tức báo đỏ và dừng lại.
3. **`docker-verify` (CI)**: Chỉ chạy khi cả `lint` và `test` xanh (`needs: [lint, test]`). Stage này build `Dockerfile`, chạy container thật và gửi request tới `http://127.0.0.1:8000/health` để đảm bảo ứng dụng khởi động được trong môi trường container.
4. **`publish-image` (CD)**: Chỉ chạy khi push trực tiếp hoặc merge vào `main`. Đăng nhập `ghcr.io` bằng `${{ secrets.GITHUB_TOKEN }}` (có sẵn của GitHub, không cần tạo token thủ công) rồi đẩy image với 2 tag: `:latest` và `:sha-<commit>`.
5. **`deploy` (CD)**: Chỉ chạy sau khi `publish-image` thành công. Nếu bạn đã thêm secret `DEPLOY_WEBHOOK_URL`, GitHub Actions sẽ gửi `POST` để kích hoạt deploy tự động. Nếu chưa thêm, pipeline vẫn pass nhẹ nhàng và in hướng dẫn.

---

## 3. Thực hành từng bước (Step-by-Step)

### Bước 1: Chạy ứng dụng & kiểm thử cục bộ trước khi đẩy lên GitHub

Mở PowerShell tại thư mục `e:\MVC_DATA`:

```powershell
# 1. Kích hoạt môi trường ảo đã tạo sẵn
.\.venv\Scripts\Activate.ps1

# 2. Chạy giống hệt các bước CI trên máy cá nhân
ruff check .
ruff format --check .
pytest

# 3. Khởi động web server để xem giao diện
uvicorn app.main:app --reload --port 8000
```

Mở trình duyệt vào `http://127.0.0.1:8000` (giao diện TaskFlow) và `http://127.0.0.1:8000/docs` (Swagger API).

*(Tùy chọn)* Nếu bạn bật **Docker Desktop**, bạn có thể tự test đóng gói container ngay trên máy:

```powershell
docker build -t taskflow:local .
docker run --rm -p 8000:8000 -e APP_ENV=local taskflow:local
```

---

### Bước 2: Đẩy mã nguồn lên GitHub

1. Vào [github.com/new](https://github.com/new), tạo một repository mới (ví dụ: `taskflow-cicd-demo`), **không** chọn khởi tạo sẵn README hay `.gitignore`.
2. Tại thư mục `e:\MVC_DATA`, chạy các lệnh sau (thay `<USERNAME>` bằng tên GitHub của bạn):

```powershell
git init
git add .
git commit -m "feat: initial TaskFlow app with GitHub Actions CI/CD"
git branch -M main
git remote add origin https://github.com/<USERNAME>/taskflow-cicd-demo.git
git push -u origin main
```

---

### Bước 3: Quan sát CI/CD chạy tự động trên GitHub Actions

1. Mở repo trên GitHub → chọn tab **Actions**.
2. Bạn sẽ thấy workflow **CI/CD Pipeline** tự động khởi chạy qua đủ 5 stage:
   - `Lint & Format (Ruff)`
   - `Unit & API Tests (Pytest)`
   - `Docker Build & Smoke Test`
   - `Publish Image to GHCR`
   - `Deploy to Production`
3. Sau khi toàn bộ xanh, quay lại trang chính của repo → nhìn góc phải mục **Packages** → bạn sẽ thấy Docker image `ghcr.io/<username>/taskflow-cicd-demo:latest` đã được xuất bản tự động!

> **Mẹo phân quyền (nếu Stage 4 báo lỗi 403 `permission_denied`):**
> Vào **Settings → Actions → General → Workflow permissions**, đảm bảo chọn **Read and write permissions** (hoặc workflow đã khai báo `packages: write` như sẵn có).

---

### Bước 4: Thực hành quy trình Pull Request & thấy CI "bắt lỗi" thật

Đây là bài tập quan trọng nhất để hiểu giá trị của CI trong đội nhóm:

1. **Bật Branch Protection (khuyên làm):**
   - Trên GitHub: **Settings → Branches → Add classic branch protection rule** (hoặc **Rules → Rulesets**).
   - Branch name pattern: `main`.
   - Tích chọn **Require a pull request before merging** và **Require status checks to pass before merging** → chọn 3 check: `Lint & Format (Ruff)`, `Unit & API Tests (Pytest)`, `Docker Build & Smoke Test`.
2. **Tạo nhánh tính năng mới & thử cố tình gây lỗi:**
   ```powershell
   git checkout -b feat/test-ci-gate
   ```
   Thử sửa 1 dòng trong `app/main.py` (ví dụ đổi `status="ok"` thành `status="broken"`), sau đó commit và push nhánh lên:
   ```powershell
   git add app/main.py
   git commit -m "test: intentionally break healthcheck to verify CI"
   git push -u origin feat/test-ci-gate
   ```
3. Mở **Pull Request** từ `feat/test-ci-gate` vào `main`.
   - Bạn sẽ thấy GitHub Actions chạy 3 stage CI (KHÔNG chạy CD đẩy image) và **báo đỏ ở `test`**, chặn không cho merge!
4. **Sửa lỗi & push lại:**
   - Đổi lại `status="ok"`, chạy `pytest` ở máy cho xanh, rồi commit & push lại lên nhánh `feat/test-ci-gate`.
   - CI tự động chạy lại → xanh toàn bộ → nhấn **Merge pull request** → ngay lập tức CD tự động kích hoạt trên `main` để build & push phiên bản image mới!

---

### Bước 5: Nối CD để tự động Deploy lên Internet (miễn phí với Render)

Để hoàn thiện mắt xích cuối cùng (**Continuous Deployment**):

1. Đăng ký tài khoản miễn phí tại [render.com](https://render.com).
2. Chọn **New + → Web Service** → kết nối tới repo `taskflow-cicd-demo` của bạn.
3. Ở mục **Language / Runtime**, chọn **Docker** (Render tự đọc `Dockerfile` có sẵn trong repo).
4. Thiết lập biến môi trường (Environment Variables):
   - `APP_ENV = production`
   - `APP_VERSION = 1.0.0`
5. Tắt **Auto-Deploy** trong mục Settings của Render (để Render chỉ deploy khi CI/CD của GitHub Actions pass xong xuôi!).
6. Sao chép **Deploy Hook URL** trong phần Settings của Render.
7. Quay lại GitHub repo → **Settings → Secrets and variables → Actions → New repository secret**:
   - Name: `DEPLOY_WEBHOOK_URL`
   - Value: *(dán Deploy Hook URL của Render)*
8. Từ giờ trở đi, mỗi khi bạn merge PR vào `main`:
   **Lint → Test → Docker Smoke Test → Push GHCR → Tự động Deploy lên Render!**

---

## 4. Checklist các lỗi thường gặp khi làm CI/CD

- **Lỗi format trên CI dù test pass:** Chạy `ruff format .` trên máy trước khi commit.
- **Lộ bí mật (API key, mật khẩu):** Tuyệt đối không commit file `.env`; luôn lưu thông tin nhạy cảm trong **GitHub Secrets**.
- **Test pass trên máy nhưng fail trên CI:** Do thiếu package trong `requirements.txt` / `requirements-dev.txt` hoặc dùng đường dẫn kiểu Windows (`\`) thay vì `pathlib.Path`.
- **Coverage không đạt 80%:** Mỗi khi thêm endpoint hoặc hàm mới trong `app/`, hãy viết thêm test tương ứng trong `tests/test_api.py`.
