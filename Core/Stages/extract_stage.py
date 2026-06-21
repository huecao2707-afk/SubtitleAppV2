import os
import logging
from typing import Optional
from Modules.media_proc import MediaProcessor

logger = logging.getLogger(__name__)

def run_extract_vocals(video_path: str, vocal_dir: str) -> Optional[str]:
    """
    Stage 1: Tách giọng nói khỏi nhạc nền bằng hệ thống Demucs.
    """
    logger.info("--- [STAGE 1] Bắt đầu trích xuất Vocal (Demucs) ---")
    
    mp = MediaProcessor(vocal_dir=vocal_dir)
    vocal_path = mp.extract_vocals_with_demucs(video_path)
    
    if not vocal_path or not os.path.exists(vocal_path):
        logger.error("--- [STAGE 1] LỖI: Không thể trích xuất vocal. File bị lỗi hoặc hỏng. ---")
        return None
        
    return vocal_path