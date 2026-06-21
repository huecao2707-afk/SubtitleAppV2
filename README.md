# SubtitleAppV2

Ứng dụng tạo phụ đề AI cho video (tách vocal → WhisperX transcription → chunk theo ngữ nghĩa → dịch + hiệu đính → render hardsub).

## 1) Yêu cầu hệ thống

- Windows 10/11
- Python 3.10+ (khuyến nghị 3.11/3.12)
- Có `ffmpeg`:
  - Repo đã kèm `ffmpeg_lib/ffmpeg.exe` và GUI tự thêm DLL vào PATH.
  - Tuy nhiên vẫn cần chạy đúng từ root project để truy cập đúng đường dẫn.
- (Khuyến nghị) Có GPU NVIDIA + CUDA (nếu không, vẫn chạy được nhưng chậm hơn tùy model).

---

## 2) Clone source

```bash
git clone <URL_REPO>
cd SubtitleAppV2
```

---

## 3) Tạo virtual environment (venv)

```bash
python -m venv .venv
```

Kích hoạt:

- **PowerShell**:

```bash
.\ .venv\Scripts\Activate.ps1
```

- **cmd**:

```bash
.venv\Scripts\activate.bat
```

---

## 4) Cài dependencies

Cài theo file `requirements.txt`:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

---

## 5) Chạy ứng dụng

Chạy GUI:

```bash
python UX_UI\maingui.py
```

### Cách dùng nhanh (GUI)

1. Bấm **Chọn file** và chọn video.
2. Chọn:
   - Model Whisper (vd: `base`, `small`...)
   - Ngôn ngữ gốc (Auto Detect hoặc chọn)
   - Ngôn ngữ đích
   - Provider API (Local/Groq/Gemini/Anthropic)
   - Style dịch
3. Bấm **Chạy**.
4. Kết quả:
   - File SRT: trong thư mục `output/`
   - Video hardsub (nếu bật enable trong pipeline): trong `output/`

---

## 6) Glossary (từ điển)

- Mặc định dùng `glossary.json` (trong root).
- GUI có nút **“📖 Sửa Từ Điển”** để cập nhật.

---

## 7) Troubleshooting

### Lỗi thiếu FFmpeg / DLL

- Đảm bảo bạn chạy lệnh từ thư mục `SubtitleAppV2/` (root repo).

### Lỗi model / OOM (Out of Memory)

- Giảm Whisper model (vd. từ `large-v3` xuống `small/base`).
- Đóng các ứng dụng nặng khác.

### Lỗi API key

- Với provider cần API (Groq/Gemini/Anthropic/OpenAI...), điền key trong UI.
- Với `Local` thường không cần API key (tùy cách chạy LLM local).
