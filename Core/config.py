from dataclasses import dataclass, field
from typing import Optional, Dict

@dataclass
class EngineConfig:
    """
    Đối tượng cấu hình trung tâm (Data Transfer Object).
    Lưu trữ toàn bộ thông số cài đặt của người dùng để truyền xuyên suốt giữa các giai đoạn xử lý.
    """
    # model_size: Dung lượng và độ chính xác của bộ công cụ nhận diện âm thanh
    model_size: str = "small"
    
    # src_lang_code, target_lang_code: Mã ngôn ngữ (chuẩn ISO) của âm thanh gốc và phụ đề đích
    src_lang_code: Optional[str] = None
    target_lang_code: Optional[str] = None
    
    # api_provider: Tên hệ thống máy chủ dịch vụ đám mây sẽ xử lý dịch thuật
    api_provider: str = "Local"
    # api_model_id: Mã định danh cụ thể của phiên bản thuật toán xử lý ngôn ngữ
    api_model_id: str = "local-model"
    # api_key: Khóa xác thực quyền truy cập vào máy chủ dịch vụ
    api_key: str = ""
    
    # content_style: Phong cách hành văn áp dụng cho bản dịch (Trang trọng, tự nhiên...)
    content_style: str = "Tổng Quát"
    # output_format: Định dạng tệp tin văn bản sẽ xuất ra (mặc định là .srt)
    output_format: str = ".srt"
    # enable_hardsub: Cờ quyết định có tiến hành in chết phụ đề vào video hay không
    enable_hardsub: bool = True
    
    # glossary_path: Tệp lưu trữ danh sách từ vựng chuyên ngành / quy tắc dịch cố định
    glossary_path: str = "glossary.json"
    # vocal_dir: Thư mục tạm chứa tệp âm thanh đã lọc nhiễu
    vocal_dir: str = "vocal"
    # output_dir: Thư mục chứa thành phẩm cuối cùng (Sub hoặc Video)
    output_dir: str = "output"
    # ffmpeg_path: Đường dẫn tới lõi render đa phương tiện
    ffmpeg_path: str = "ffmpeg"

    # max_chars_per_line: Số lượng ký tự tối đa hiển thị trên một dòng phụ đề
    max_chars_per_line: int = 42
    # max_duration_per_line: Giới hạn thời gian (giây) tối đa một dòng hiển thị trên màn hình
    max_duration_per_line: float = 3.5
    # max_cps: Tốc độ đọc ký tự mỗi giây (Characters Per Second), quản lý độ nhấp nháy của chữ
    max_cps: int = 22

    # auto_apply_glossary_review: Cờ cho phép tự động cập nhật từ điển sau mỗi lần chạy
    auto_apply_glossary_review: bool = True

@dataclass
class JobResult:
    """
    Đối tượng lưu trữ kết quả trả về sau khi hoàn tất xử lý một tệp tin.
    Được dùng để giao tiếp trạng thái giữa bộ máy nền và giao diện hiển thị.
    """
    # success: Trạng thái báo hiệu tác vụ thành công hay thất bại
    success: bool
    # srt_path: Đường dẫn tệp phụ đề đã tạo ra
    srt_path: Optional[str] = None
    # video_path: Đường dẫn tệp video hardsub (nếu có)
    video_path: Optional[str] = None
    # error: Nội dung thông báo lỗi chi tiết nếu quá trình bị gián đoạn
    error: Optional[str] = None
    # learned_glossary: Danh sách từ vựng mới hệ thống trích xuất được trong phiên làm việc
    learned_glossary: Dict[str, str] = field(default_factory=dict)