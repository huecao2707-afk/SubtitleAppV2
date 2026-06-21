import os
import gc
import logging
import torch
import whisperx

logger = logging.getLogger(__name__)

class AIEngine:
    def __init__(self, model_size: str = "small"):
        # model_size: Kích thước của mô hình nhận diện giọng nói (VD: tiny, base, small)
        self.model_size = model_size

    def transcribe_audio(self, audio_path, language_code=None, initial_prompt=None):
        """
        Hàm xử lý: Chuyển đổi âm thanh thành văn bản (Speech-to-Text).
        Giải quyết vấn đề: Trích xuất lời thoại từ file audio và căn chỉnh thời gian chuẩn xác.
        - Tham số đầu vào:
          + audio_path (str): Đường dẫn đến file âm thanh.
          + language_code (str, optional): Mã ngôn ngữ ép kiểu nhận diện (VD: 'vi', 'en').
          + initial_prompt (str, optional): Câu mồi để định hướng ngữ cảnh cho mô hình.
        - Đầu ra:
          + List[Dict]: Danh sách các đoạn hội thoại kèm timestamp (start, end, text).
        """
        if not audio_path or not os.path.exists(audio_path): 
            return []
            
        if os.path.getsize(audio_path) < 100:
            return []
        
        # device: Cờ xác định phần cứng sử dụng, ưu tiên card đồ họa ('cuda') hoặc CPU ('cpu')
        device = "cuda" if torch.cuda.is_available() else "cpu"
        # compute_type: Định dạng tính toán tối ưu bộ nhớ (float16 cho GPU, int8 cho CPU)
        compute_type = "float16" if device == "cuda" else "int8"
        # model: Biến lưu trữ mô hình nền tảng WhisperX
        model = None
        # model_a: Biến lưu trữ mô hình đồng bộ hóa (alignment) thời gian cho từng từ
        model_a = None

        try:
            with torch.no_grad():
                # vad_options: Ngưỡng tham số cắt dải âm (Voice Activity Detection) để lọc khoảng lặng
                vad_options = {"vad_onset": 0.500, "vad_offset": 0.363}
                model = whisperx.load_model(self.model_size, device=device, compute_type=compute_type, vad_options=vad_options)
                
                # audio_array: Mảng ma trận số hóa của file âm thanh với tần số lấy mẫu chuẩn
                audio_array = whisperx.load_audio(audio_path)
                # transcribe_kwargs: Cấu hình bổ sung nạp vào lệnh dịch
                transcribe_kwargs = {"batch_size": 8}
                
                if language_code:
                    transcribe_kwargs["language"] = language_code
                if initial_prompt:
                    transcribe_kwargs["initial_prompt"] = initial_prompt

                # result: Kết quả nhận diện thô từ mô hình trả về
                result = model.transcribe(audio_array, **transcribe_kwargs)
                # detected_language: Ngôn ngữ thực tế đã được phát hiện trong file audio
                detected_language = language_code or result.get("language")
                
                if not detected_language: 
                    raise RuntimeError("Không nhận diện được ngôn ngữ.")

                # metadata: Thông tin cấu trúc từ vựng chuyên biệt dùng cho việc căn lề thời gian
                model_a, metadata = whisperx.load_align_model(language_code=detected_language, device=device)
                result = whisperx.align(result["segments"], model_a, metadata, audio_array, device, return_char_alignments=False)
                
                return result.get("segments", [])
        finally:
            if 'model' in locals() and model is not None: del model
            if 'model_a' in locals() and model_a is not None: del model_a
            
            gc.collect()
            if device == "cuda":
                try:
                    torch.cuda.synchronize()
                    torch.cuda.empty_cache()
                except Exception as e:
                    logger.warning(f"Lỗi dọn dẹp bộ nhớ: {e}")