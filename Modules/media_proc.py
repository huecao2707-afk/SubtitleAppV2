import os
import sys
import shutil
import subprocess
import logging

logger = logging.getLogger(__name__)


def _resolve_demucs_executable() -> str:
    """
    Tìm đường dẫn thực thi 'demucs' một cách chắc chắn.
    Lý do cần hàm này: khi chạy python.exe bằng đường dẫn tuyệt đối
    (ví dụ d:/SubtitleApp/whisper_env/Scripts/python.exe script.py)
    mà KHÔNG activate venv, biến PATH của process không chứa
    'whisper_env/Scripts', nên subprocess.run(["demucs", ...]) báo
    WinError 2 dù demucs đã được pip install đầy đủ trong venv đó.

    Thứ tự ưu tiên tìm kiếm:
    1. Thư mục Scripts/bin cùng cấp với python.exe đang chạy (sys.executable)
       -> đây chính là venv hiện tại, chắc chắn đúng nếu đã pip install demucs.
    2. shutil.which("demucs") -> tìm trong PATH hệ thống (phòng trường hợp
       người dùng cài demucs global / đã activate venv đúng cách).
    """
    venv_bin_dir = os.path.dirname(sys.executable)
    candidate_names = ["demucs.exe", "demucs"] if os.name == "nt" else ["demucs"]

    for name in candidate_names:
        candidate = os.path.join(venv_bin_dir, name)
        if os.path.isfile(candidate):
            return candidate

    found_in_path = shutil.which("demucs")
    if found_in_path:
        return found_in_path

    # Không tìm thấy ở đâu cả -> trả về "demucs" để subprocess tự báo lỗi rõ ràng,
    # nhưng đã log cảnh báo trước để người dùng biết hướng debug.
    logger.warning(
        f"--- [TẦNG 1] Không tìm thấy demucs.exe trong venv ({venv_bin_dir}) "
        f"hoặc trong PATH hệ thống. Kiểm tra lại: pip show demucs ---"
    )
    return "demucs"


class MediaProcessor:
    def __init__(self, vocal_dir="vocal"):
        self.vocal_dir = vocal_dir
        if not os.path.exists(self.vocal_dir):
            os.makedirs(self.vocal_dir)
        self._demucs_exe = _resolve_demucs_executable()

    def extract_vocals_with_demucs(self, video_path):
        if not os.path.exists(video_path):
            logger.error(f"Lỗi: Không tìm thấy video {video_path}")
            return None

        base_name = os.path.splitext(os.path.basename(video_path))[0]
        expected_vocal_path = os.path.join(self.vocal_dir, "htdemucs", base_name, "vocals.wav")

        if os.path.exists(expected_vocal_path):
            logger.info("--- [TẦNG 1] ⏭️ Đã có sẵn audio sạch. Bỏ qua Demucs! ---")
            return expected_vocal_path

        logger.info(f"--- [TẦNG 1] Bắt đầu dùng Demucs cho: {os.path.basename(video_path)} ---")
        logger.info(f"--- [TẦNG 1] Sử dụng demucs tại: {self._demucs_exe} ---")

        try:
            command = [self._demucs_exe, "-n", "htdemucs", "--two-stems=vocals", "--float32", video_path, "-o", self.vocal_dir]

            # Chụp log lỗi nếu ffmpeg/codec fail
            result = subprocess.run(
                command,
                stdout=subprocess.DEVNULL, # Bỏ qua log tiến trình bình thường
                stderr=subprocess.PIPE,    # Chỉ lưu lại log lỗi để debug
                text=True,
                check=True,
                timeout=1800
            )

            if os.path.exists(expected_vocal_path):
                logger.info(f"--- [TẦNG 1] Âm thanh sạch tại: {expected_vocal_path} ---")
                return expected_vocal_path
            else:
                logger.error("--- [TẦNG 1] Lỗi: Demucs chạy xong nhưng không xuất ra vocals.wav ---")
                return None

        except FileNotFoundError as e:
            logger.error(
                f"--- [TẦNG 1] Không tìm thấy file thực thi demucs ({self._demucs_exe}). "
                f"Kiểm tra lại 'pip show demucs' trong venv đang dùng. Chi tiết: {e} ---"
            )
            return None
        except subprocess.CalledProcessError as e:
            logger.error(f"--- [TẦNG 1] Lỗi Demucs Crashed: {e.stderr} ---")
            return None
        except Exception as e:
            logger.error(f"--- [TẦNG 1] Lỗi không xác định: {e} ---")
            return None