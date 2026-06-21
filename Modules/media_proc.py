import os
import sys
import shutil
import subprocess
import logging

logger = logging.getLogger(__name__)

def _resolve_demucs_executable() -> str:
    """
    Hàm xử lý: Tìm kiếm vị trí file thực thi của thư viện tách âm thanh Demucs.
    Giải quyết vấn đề: Ngăn chặn lỗi thất lạc thư viện khi chạy mã qua môi trường ảo (venv).
    - Tham số đầu vào: Không có.
    - Đầu ra: str - Đường dẫn khả thi nhất của tệp demucs.exe.
    """
    # venv_bin_dir: Thư mục chứa các tệp nhị phân/thực thi của Python hiện tại
    venv_bin_dir = os.path.dirname(sys.executable)
    # candidate_names: Danh sách tên có thể của chương trình tùy theo hệ điều hành đang dùng
    candidate_names = ["demucs.exe", "demucs"] if os.name == "nt" else ["demucs"]

    for name in candidate_names:
        # candidate: Đường dẫn thử nghiệm ghép vào thư mục môi trường ảo
        candidate = os.path.join(venv_bin_dir, name)
        if os.path.isfile(candidate):
            return candidate

    # found_in_path: Tìm kiếm thư viện toàn cục trong biến PATH của hệ điều hành
    found_in_path = shutil.which("demucs")
    if found_in_path:
        return found_in_path

    return "demucs"

class MediaProcessor:
    def __init__(self, vocal_dir="vocal"):
        # vocal_dir: Tên thư mục đích lưu các dải âm thanh đã được làm sạch
        self.vocal_dir = vocal_dir
        if not os.path.exists(self.vocal_dir):
            os.makedirs(self.vocal_dir)
        # _demucs_exe: Lưu cố định đường dẫn công cụ tách âm thanh
        self._demucs_exe = _resolve_demucs_executable()

    def extract_vocals_with_demucs(self, video_path):
        """
        Hàm xử lý: Tách riêng giọng nói người khỏi tạp âm nền và nhạc.
        Giải quyết vấn đề: Cung cấp âm thanh sạch, nâng cao độ chính xác khi nhận diện chữ.
        - Tham số đầu vào: video_path (str) - Đường dẫn file video chứa âm thanh.
        - Đầu ra: str - Đường dẫn file giọng nói wav, hoặc None nếu thất bại.
        """
        if not os.path.exists(video_path):
            return None

        # base_name: Tên gốc của file, không bao gồm đường dẫn và đuôi mở rộng
        base_name = os.path.splitext(os.path.basename(video_path))[0]
        # expected_vocal_path: Vị trí mặc định mà demucs sẽ tạo ra sau khi chạy xong
        expected_vocal_path = os.path.join(self.vocal_dir, "htdemucs", base_name, "vocals.wav")

        if os.path.exists(expected_vocal_path):
            return expected_vocal_path

        try:
            # command: Cấu trúc mảng lệnh CLI để gọi tiến trình xử lý từ hệ điều hành
            command = [self._demucs_exe, "-n", "htdemucs", "--two-stems=vocals", "--float32", video_path, "-o", self.vocal_dir]
            subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, check=True, timeout=1800)

            if os.path.exists(expected_vocal_path):
                return expected_vocal_path
            return None

        except Exception as e:
            logger.error(f"Lỗi xử lý âm thanh: {e}")
            return None