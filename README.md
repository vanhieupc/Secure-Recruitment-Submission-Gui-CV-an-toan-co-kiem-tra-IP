<h1 align="center">🛡️Gửi CV An toàn có Kiểm tra IP</h1>
<p align="center">
  <img src="https://img.shields.io/badge/Python-3.9+-blue.svg" alt="Python">
  <img src="https://img.shields.io/badge/Framework-Flask-green.svg" alt="Flask">
  <img src="https://img.shields.io/badge/License-MIT-purple.svg" alt="License">
  <img src="https://img.shields.io/badge/Status-Đang%20phát%20triển-orange.svg" alt="Status">
</p>

> **Học phần:** Nhập môn An toàn, bảo mật thông tin
> **Chủ đề:** Đề tài 8 - Gửi CV an toàn
> **Mô hình:** Client - Server (Flask RESTful API)

Hệ thống tiếp nhận và quản lý hồ sơ ứng viên (CV) an toàn, áp dụng cơ chế mã hóa lai (Hybrid Encryption) để bảo vệ dữ liệu nhạy cảm ở trạng thái nghỉ. Dự án được thiết kế với tiêu chí Zero-Trust, mọi dữ liệu lưu trữ đều được mã hóa, xác thực và kiểm soát thời gian truy cập.

---

## ✨ Các Nâng Cấp Bảo Mật Bắt Buộc

Hệ thống đã được nâng cấp toàn diện so với phiên bản cơ sở:

| Tính năng bảo mật | Mô tả chi tiết nâng cấp |
| :--- | :--- |
| 🔐 **Hybrid Cryptography** | Kết hợp **AES-256-GCM** (mã hóa dữ liệu tốc độ cao) và **RSA-2048 OAEP** (bảo vệ khóa phiên an toàn). |
| 🛡️ **Tamper-Evident Storage** | Sử dụng `Authentication Tag` của thuật toán GCM. Mọi hành vi chỉnh sửa trái phép tệp tin `.json_enc` sẽ bị phát hiện ngay lập tức (Báo lỗi 500). |
| ⏱️ **Time-Bound Access** | Cơ chế Hạn sử dụng (Expire Time) cho từng CV. Tự động từ chối truy cập khi hết hạn sau 7 ngày (Báo lỗi 403). |
| 🔑 **Token Authentication** | Thay thế IP Whitelist bằng mã xác thực (Token) cấp quyền cho Nhà tuyển dụng (Báo lỗi 401 nếu truy cập trái phép). |
| 📜 **Audit Logging** | Ghi vết mọi sự kiện (Thành công, Sai Token, Sửa đổi dữ liệu) vào tệp `audit_access.log`. Dữ liệu ứng viên được ẩn danh hóa bằng UUID. |
| 🌐 **Xử lý Unicode** | Hỗ trợ tải xuống nguyên vẹn, không bị lỗi với các tệp CV có tên tiếng Việt có dấu. |

---

## 📂 Cấu Trúc Mã Nguồn

```text
my_cv_app_simplified/
├── templates/              # Thư mục chứa giao diện web (Frontend)
│   └── index.html          # Form nộp CV dành cho Ứng viên
├── uploaded_files/         # Thư mục lưu trữ CV mã hóa (Tự động sinh)
│   └── *.json_enc          # File CV đã mã hóa (chứa Ciphertext, Metadata, Tag)
├── app.py                  # Mã nguồn Server chính (API Routes & Logic mã hóa)
├── generate_keys.py        # Script khởi tạo cặp khóa bảo mật RSA ban đầu
├── audit_access.log        # Nhật ký hệ thống (Audit Log)
├── private_key.pem         # Khóa bí mật RSA (Được bảo vệ bằng mật khẩu)
├── public_key.pem          # Khóa công khai RSA (Dùng để mã hóa file)
```

---

## 🚀 Hướng Dẫn Cài Đặt & Khởi Chạy (Install & Run)
Vui lòng thực hiện tuần tự các bước sau trong Terminal của Visual Studio Code:

Bước 1: Cài đặt thư viện mật mã và Web Server ```pip install flask cryptography```

Bước 2: Khởi tạo cặp khóa bảo mật RSA (Chỉ làm 1 lần đầu tiên)
Hệ thống cần khóa RSA để bảo vệ khóa phiên AES. Chạy lệnh sau và nhập mật khẩu bảo vệ khóa khi được yêu cầu:
```python generate_keys.py```

Bước 3: Khởi động hệ thống (Chạy Server) ```python app.py```
Hệ thống sẽ chạy và có địa chỉ ấn vào để truy cập tại: http://127.0.0.1:5000/

----

# 🧪 Hướng Dẫn Kiểm Thử (Testing)
# Kịch Bản 1: Ứng viên nộp CV (Upload)
* Mở trình duyệt, truy cập http://127.0.0.1:5000/.
* Điền Form và đính kèm file CV gốc bấm Gửi CV.
* Nhận thông báo thành công kèm theo đoạn mã <file_id>.

# Kịch Bản 2: Nhà tuyển dụng tải CV (Download - Đúng Token)

* Mở tab mới, sử dụng cấu trúc đường link sau (Dán mã <file_id> vừa nhận được vào):
``` http://127.0.0.1:5000/download_cv/<file_id>?token=HR_SECURE_TOKEN_2026 ```
* Nhấn Enter, trình duyệt sẽ tự động giải mã và tải tệp tin gốc về máy.

# Kịch Bản 3: Các kịch bản tấn công và báo lỗi bảo mật
* Tấn công mạo danh (Sai Token): Đổi Token trên URL thành chữ khác ➔ Báo lỗi 401 Unauthorized.
* Tấn công toàn vẹn (Tampering): Mở thư mục uploaded_files, thay đổi 1 ký tự bất kỳ trong tệp .json_enc rồi lưu lại. Dùng đường link tải hợp lệ tải lại ➔ Báo lỗi 500 Internal Server Error (Phát hiện sửa đổi trái phép).

* Mọi kịch bản trên đều được ghi log chi tiết tại tệp ```audit_access.log```
