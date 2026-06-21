import logging
from typing import List, Dict, Any, Optional
from Modules.ai_engine import AIEngine

logger = logging.getLogger(__name__)

def run_transcribe(vocal_path: str, model_size: str, src_lang_code: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Hàm xử lý: Chuyển thể luồng âm thanh kỹ thuật số thành văn bản có mốc thời gian rõ ràng.
    Giải quyết vấn đề: Là cầu nối giữa giọng nói thô và dữ liệu text thô mà hệ thống có thể xử lý ngữ nghĩa phía sau.
    - Tham số đầu vào:
      + vocal_path: Tệp âm thanh đã lọc sạch tiếng ồn.
      + model_size: Dung lượng thuật toán sẽ được nạp (tiny, base, small...).
      + src_lang_code: Ngôn ngữ ưu tiên cưỡng bức hệ thống nhận diện.
    - Đầu ra: Danh sách các mảng dữ liệu thời gian chứa từng từ nói ra.
    """
    # engine: Khởi tạo cỗ máy lõi của trình nhận diện âm thanh
    engine = AIEngine(model_size=model_size)
    
    # segments: Kết quả tập hợp toàn bộ các phân đoạn lời thoại thô chưa qua lọc ghép ngữ nghĩa
    segments = engine.transcribe_audio(audio_path=vocal_path, language_code=src_lang_code)
        
    return segments