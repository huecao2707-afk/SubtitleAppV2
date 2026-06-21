import logging
from typing import List, Dict, Any, Optional
from Modules.ai_engine import AIEngine

logger = logging.getLogger(__name__)

def run_transcribe(vocal_path: str, model_size: str, src_lang_code: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Stage 2: Nhận diện giọng nói và căn chỉnh mốc thời gian chi tiết (WhisperX).
    """
    logger.info(f"--- [STAGE 2] Khởi chạy Whisper [{model_size.upper()}] ---")
    
    # Khởi tạo Engine
    engine = AIEngine(model_size=model_size)
    
    # Module ai_engine.py đã có sẵn logic quản lý bộ nhớ (try/finally -> del model)
    # nên ở đây chúng ta chỉ việc gọi hàm một cách an toàn.
    segments = engine.transcribe_audio(audio_path=vocal_path, language_code=src_lang_code)
    
    if not segments:
        logger.warning("--- [STAGE 2] CẢNH BÁO: Không phát hiện đoạn hội thoại nào trong file audio. ---")
        
    return segments