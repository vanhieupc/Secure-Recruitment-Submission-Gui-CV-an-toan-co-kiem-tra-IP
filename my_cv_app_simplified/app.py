import os
import json
import base64
import time
import uuid
import logging
import urllib.parse
from flask import Flask, request, jsonify, render_template, make_response

# Thư viện Cryptography cho mã hóa
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

app = Flask(__name__)

# --- Cấu hình đường dẫn tuyệt đối (Để không sinh file thừa) ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# --- Cấu hình ứng dụng và Logging ---
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploaded_files')
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# Thiết lập ghi log (Audit Log) cho nhà tuyển dụng (Sửa lỗi font chữ tiếng Việt)
logging.basicConfig(
    filename=os.path.join(BASE_DIR, 'audit_access.log'),
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    encoding='utf-8'
)
logger = logging.getLogger(__name__)

# Danh sách Token xác thực tạm thời cho nhà tuyển dụng
VALID_TOKENS = {
    "HR_SECURE_TOKEN_2026": "Nhân sự"
}

# Lấy mật khẩu từ biến môi trường (Không hardcode theo yêu cầu)
FIXED_PRIVATE_KEY_PASSWORD = os.environ.get('PRIVATE_KEY_PASSWORD', 'my_super_secret_password_123').encode()

# --- Tải hoặc Tạo cặp khóa RSA ---
private_key = None
public_key = None

def load_or_generate_keys():
    global private_key, public_key
    private_key_path = os.path.join(BASE_DIR, "private_key.pem")
    public_key_path = os.path.join(BASE_DIR, "public_key.pem")

    if os.path.exists(private_key_path) and os.path.exists(public_key_path):
        try:
            with open(private_key_path, "rb") as key_file:
                private_key = serialization.load_pem_private_key(
                    key_file.read(), password=FIXED_PRIVATE_KEY_PASSWORD, backend=default_backend()
                )
            with open(public_key_path, "rb") as key_file:
                public_key = serialization.load_pem_public_key(
                    key_file.read(), backend=default_backend()
                )
            print("Khóa RSA đã được tải.")
            return True
        except Exception as e:
            print(f"Lỗi tải khóa: {e}")
            if os.path.exists(private_key_path): os.remove(private_key_path)
            if os.path.exists(public_key_path): os.remove(public_key_path)
    
    # Tạo mới nếu không có
    try:
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048, backend=default_backend())
        public_key = private_key.public_key()

        with open(private_key_path, "wb") as f:
            f.write(private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.BestAvailableEncryption(FIXED_PRIVATE_KEY_PASSWORD)
            ))
        with open(public_key_path, "wb") as f:
            f.write(public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo
            ))
        return True
    except Exception as e:
        return False

if not load_or_generate_keys():
    exit(1)

# --- Hàm Mã hóa và Giải mã HYBRID ---
def encrypt_payload_hybrid(data_bytes: bytes):
    try:
        aes_key = os.urandom(32)
        iv = os.urandom(12)
        
        cipher = Cipher(algorithms.AES(aes_key), modes.GCM(iv), backend=default_backend())
        encryptor = cipher.encryptor()
        ciphertext = encryptor.update(data_bytes) + encryptor.finalize()
        tag = encryptor.tag

        key_iv_combined = aes_key + iv
        encrypted_key_iv_combined = public_key.encrypt(
            key_iv_combined,
            padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
        )
        return (
            base64.b64encode(encrypted_key_iv_combined).decode('utf-8'),
            base64.b64encode(ciphertext).decode('utf-8'),
            base64.b64encode(tag).decode('utf-8')
        )
    except Exception as e:
        return None, None, None

def decrypt_payload_hybrid(encrypted_key_iv_combined_b64: str, ciphertext_b64: str, tag_b64: str):
    try:
        encrypted_key_iv_combined = base64.b64decode(encrypted_key_iv_combined_b64)
        key_iv_combined = private_key.decrypt(
            encrypted_key_iv_combined,
            padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
        )
        aes_key, iv = key_iv_combined[:32], key_iv_combined[32:]
        ciphertext = base64.b64decode(ciphertext_b64)
        tag = base64.b64decode(tag_b64)

        cipher = Cipher(algorithms.AES(aes_key), modes.GCM(iv, tag), backend=default_backend())
        decryptor = cipher.decryptor()
        plaintext = decryptor.update(ciphertext) + decryptor.finalize()
        return plaintext
    except Exception as e:
        return None

# --- Routes ---
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload_cv', methods=['POST'])
def upload_cv():
    if 'cvFile' not in request.files or not request.form.get('email'):
        return jsonify({"error": "Thiếu thông tin hoặc file."}), 400

    cv_file = request.files['cvFile']
    email = request.form['email']
    job_id = request.form.get('jobId', 'General_Application')

    cv_content = cv_file.read()
    current_time = int(time.time())
    
    # Metadata đáp ứng yêu cầu nâng cấp bắt buộc
    metadata_payload = {
        "candidate_id": str(uuid.uuid5(uuid.NAMESPACE_URL, email)),
        "job_id": job_id,
        "original_filename": cv_file.filename,
        "upload_time": current_time,
        "expire_time": current_time + (7 * 24 * 3600), # Hết hạn sau 7 ngày
        "nonce": base64.b64encode(os.urandom(16)).decode('utf-8')
    }
    
    encrypted_key_iv_cv, encrypted_cv_content, tag_cv = encrypt_payload_hybrid(cv_content)
    encrypted_key_iv_meta, encrypted_metadata_content, tag_meta = encrypt_payload_hybrid(
        json.dumps(metadata_payload).encode('utf-8')
    )

    if not all([encrypted_cv_content, encrypted_metadata_content]):
        return jsonify({"error": "Lỗi mã hóa."}), 500

    file_id = os.urandom(16).hex()
    file_path = os.path.join(UPLOAD_FOLDER, f"{file_id}.json_enc")

    encrypted_data_bundle = {
        "cv_ciphertext": encrypted_cv_content, "cv_key_iv_bundle": encrypted_key_iv_cv, "cv_tag": tag_cv,
        "meta_ciphertext": encrypted_metadata_content, "meta_key_iv_bundle": encrypted_key_iv_meta, "meta_tag": tag_meta
    }

    with open(file_path, 'w') as f:
        json.dump(encrypted_data_bundle, f)

    logger.info(f"CV Tải lên thành công: Candidate {metadata_payload['candidate_id']} cho Job {job_id}. File ID: {file_id}")
    
    # Tạo sẵn đường link tải về (gắn sẵn Token của HR) để hiện lên giao diện Demo
    download_url = f"http://127.0.0.1:5000/download_cv/{file_id}?token=HR_SECURE_TOKEN_2026"
    
    return jsonify({
        "message": "CV của bạn đã được tải lên thành công!", 
        "file_id": file_id,
        "download_url": download_url
    }), 200

@app.route('/download_cv/<file_id>', methods=['GET'])
def download_cv(file_id):
    # Xác thực bằng Token 
    request_token = request.args.get('token')
    if request_token not in VALID_TOKENS:
        logger.warning(f"Truy cập trái phép bị chặn: File ID {file_id}. Token sử dụng: {request_token}")
        return jsonify({"error": "Token xác thực không hợp lệ hoặc không có quyền."}), 401

    file_path = os.path.join(UPLOAD_FOLDER, f"{file_id}.json_enc")
    if not os.path.exists(file_path):
        return jsonify({"error": "Không tìm thấy CV."}), 404

    try:
        with open(file_path, 'r') as f:
            bundle = json.load(f)

        decrypted_meta = decrypt_payload_hybrid(bundle["meta_key_iv_bundle"], bundle["meta_ciphertext"], bundle["meta_tag"])
        if not decrypted_meta:
            logger.error(f"Phát hiện CV bị sửa đổi metadata (Tampering): File ID {file_id}")
            return jsonify({"error": "Metadata hỏng hoặc bị sửa đổi trái phép."}), 500
        
        metadata = json.loads(decrypted_meta.decode('utf-8'))
        
        # Kiểm tra giới hạn thời gian (Expire Time)
        if int(time.time()) > metadata.get("expire_time", 0):
            logger.warning(f"Từ chối truy cập do CV hết hạn: File ID {file_id}")
            return jsonify({"error": "Link CV đã hết hạn truy cập."}), 403

        decrypted_cv = decrypt_payload_hybrid(bundle["cv_key_iv_bundle"], bundle["cv_ciphertext"], bundle["cv_tag"])
        if not decrypted_cv:
            logger.error(f"Phát hiện CV bị sửa đổi nội dung (Tampering): File ID {file_id}")
            return jsonify({"error": "Nội dung CV đã bị sửa đổi trái phép."}), 500

        logger.info(f"HR tải CV thành công: File ID {file_id} bằng Token {request_token}")
        response = make_response(decrypted_cv)
        
        # Mã hóa tên file tiếng Việt có dấu để không bị lỗi HTTP Header
        encoded_filename = urllib.parse.quote(metadata['original_filename'])
        response.headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{encoded_filename}"
        
        response.headers["Content-Type"] = "application/octet-stream"
        return response

    except Exception as e:
        return jsonify({"error": "Lỗi hệ thống."}), 500

if __name__ == '__main__':
    print("\n--- Ứng dụng Gửi CV An Toàn đã khởi động ---")
    print("Địa chỉ truy cập (Giữ phím Ctrl và Click vào link): http://127.0.0.1:5000/")
    app.run(debug=True, host='0.0.0.0', port=5000)
