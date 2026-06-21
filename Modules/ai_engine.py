import os
import gc
import logging
import torch
import whisperx

logger = logging.getLogger(__name__)

class AIEngine:
    def __init__(self, model_size: str = "small"):
        self.model_size = model_size

    def transcribe_audio(self, audio_path, language_code=None, initial_prompt=None):
        # /=== ĐOẠN CODE TẠM ĐỂ SỬA VÀ CHECK DỮ LIỆU ===
        print(f"DEBUG: Đang cố đọc file: {audio_path}")
        
        if not audio_path: 
            print("DEBUG: Đường dẫn file là None!")
            return []
        if not os.path.exists(audio_path): 
            print(f"DEBUG: File không tồn tại tại: {audio_path}")
            return []
            
        # Kiểm tra dung lượng file (Phải lớn hơn 100 bytes mới là file thật)
        if os.path.getsize(audio_path) < 100:
            print(f"DEBUG: File bị hỏng (dung lượng quá nhỏ): {os.path.getsize(audio_path)} bytes")
            return []
        # ============================================/
        
        device = "cuda" if torch.cuda.is_available() else "cpu"
        compute_type = "float16" if device == "cuda" else "int8"
        model = None
        model_a = None

        try:
            with torch.no_grad():
                # 1. Hạ VAD xuống mức tiêu chuẩn để không bị nuốt mất thời lượng
                vad_options = {"vad_onset": 0.500, "vad_offset": 0.363}
                model = whisperx.load_model(self.model_size, device=device, compute_type=compute_type, vad_options=vad_options)
                
                # 2. TẢI FILE ÂM THANH LÊN BỘ NHỚ (Ép chuẩn 16000Hz để fix lỗi thời gian)
                audio_array = whisperx.load_audio(audio_path)
                
                transcribe_kwargs = {
                    "batch_size": 8,
                }
                
                if language_code:
                    transcribe_kwargs["language"] = language_code
                if initial_prompt:
                    transcribe_kwargs["initial_prompt"] = initial_prompt

                # 3. Truyền audio_array thay vì audio_path
                result = model.transcribe(audio_array, **transcribe_kwargs)
                
                detected_language = language_code or result.get("language")
                if not detected_language: raise RuntimeError("Không nhận diện được ngôn ngữ.")

                model_a, metadata = whisperx.load_align_model(language_code=detected_language, device=device)
                
                # 4. TRUYỀN audio_array VÀO HÀM ALIGN
                result = whisperx.align(result["segments"], model_a, metadata, audio_array, device, return_char_alignments=False)
                
                return result.get("segments", [])
        finally:
            # /=== ĐOẠN CODE TẠM ĐỂ SỬA (FIX LỖI LOCAL VARIABLE) ===
            if 'model' in locals() and model is not None: del model
            if 'model_a' in locals() and model_a is not None: del model_a
            # ====================================================/
            
            gc.collect()
            if device == "cuda":
                try:
                    torch.cuda.synchronize()
                    torch.cuda.empty_cache()
                except Exception as e:
                    logger.warning(f"Không thể dọn dẹp GPU sạch sẽ: {e}")