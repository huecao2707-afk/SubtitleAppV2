from dataclasses import dataclass, field
from typing import Optional, Dict

@dataclass
class EngineConfig:
    """
    Đối tượng cấu hình trung tâm (Data Transfer Object).
    Thay thế cho các biến tk.StringVar trong GUI cũ.
    """
    # Cấu hình Model
    model_size: str = "small"
    
    # Cấu hình Ngôn ngữ
    src_lang_code: Optional[str] = None
    target_lang_code: Optional[str] = None
    
    # Cấu hình API LLM
    api_provider: str = "Local"  # "Local", "Groq", "Gemini", "OpenAI"
    api_model_id: str = "local-model"
    api_key: str = ""
    
    # Cấu hình Phong cách & Xuất file
    content_style: str = "Tổng Quát"
    output_format: str = ".srt"
    enable_hardsub: bool = True
    
    # Cấu hình Đường dẫn
    glossary_path: str = "glossary.json"
    vocal_dir: str = "vocal"
    output_dir: str = "output"
    # Đường dẫn tới ffmpeg.exe (nếu để "ffmpeg" thì dùng ffmpeg có sẵn trong PATH hệ thống)
    ffmpeg_path: str = "ffmpeg"

    # Cấu hình Thuật toán
    max_chars_per_line: int = 42
    max_duration_per_line: float = 3.5
    max_cps: int = 22

    # Auto-mode
    auto_apply_glossary_review: bool = True

@dataclass
class JobResult:
    """
    Đối tượng trả về sau khi chạy xong một file video.
    Giúp GUI hoặc CLI biết được trạng thái thành công/thất bại mà không cần in log lộn xộn.
    """
    success: bool
    srt_path: Optional[str] = None
    video_path: Optional[str] = None
    error: Optional[str] = None
    learned_glossary: Dict[str, str] = field(default_factory=dict)