import os
import logging
from typing import Optional
from Modules.media_proc import MediaProcessor

logger = logging.getLogger(__name__)

def run_extract_vocals(video_path: str, vocal_dir: str) -> Optional[str]:
    """
    Hàm xử lý: Điều phối quy trình tách giọng nói con người ra khỏi tệp video gốc.
    Giải quyết vấn đề: Là bước bản lề, làm sạch dữ liệu đầu vào để loại bỏ nhiễu âm thanh, tăng tỷ lệ nhận diện chữ viết ở các bước sau.
    - Tham số đầu vào:
      + video_path: Vị trí file video cần xử lý trên ổ cứng.
      + vocal_dir: Thư mục đích dùng để chứa file âm thanh giọng nói (vocal) thuần túy sau khi xuất ra.
    - Đầu ra: Đường dẫn tới file audio chứa giọng nói, hoặc None nếu có lỗi xảy ra.
    """
    # mp: Khởi tạo đối tượng xử lý đa phương tiện chuyên dụng
    mp = MediaProcessor(vocal_dir=vocal_dir)
    # vocal_path: Đường dẫn thực tế của tệp âm thanh thu được sau quá trình chạy màng lọc
    vocal_path = mp.extract_vocals_with_demucs(video_path)
    
    if not vocal_path or not os.path.exists(vocal_path):
        return None
        
    return vocal_path