import os
import logging
from typing import Optional
from Modules.video_renderer import VideoRenderer

logger = logging.getLogger(__name__)

def run_render_hardsub(video_path: str, srt_path: str, output_dir: str, ffmpeg_path: str, enable_hardsub: bool) -> Optional[str]:
    """
    Hàm xử lý: Đóng gói và in đè trực tiếp phụ đề (file .srt) vào từng khung hình của video.
    Giải quyết vấn đề: Cung cấp thành phẩm video hoàn chỉnh có chữ chạy bên dưới mà không cần trình phát phải hỗ trợ tính năng bật/tắt phụ đề ngoài.
    - Tham số đầu vào:
      + video_path: File video gốc ban đầu.
      + srt_path: File chứa nội dung phụ đề đã được dịch hoàn tất.
      + output_dir: Nơi lưu video thành phẩm.
      + ffmpeg_path: Đường dẫn bộ biên dịch FFmpeg trên hệ điều hành.
      + enable_hardsub: Cờ cấu hình bật/tắt chức năng đóng gói này.
    - Đầu ra: Tên đường dẫn của file mp4 thành phẩm, hoặc None nếu người dùng tắt chức năng này hoặc xảy ra lỗi render.
    """
    if not enable_hardsub:
        return None

    # input_ext: Biến chuỗi trích xuất đuôi định dạng mở rộng của tệp nguồn để kiểm tra tính tương thích
    input_ext = os.path.splitext(video_path)[1].lower()
    if input_ext not in (".mp4", ".mkv", ".avi", ".mov"):
        return None

    # base_name: Cụm tên gốc của file (không chứa đuôi .mp4) dùng làm tiền tố đặt tên file mới
    base_name = os.path.splitext(os.path.basename(video_path))[0]
    # out_video: Đường dẫn đích hoàn thiện cho video chuẩn bị xuất ra
    out_video = os.path.join(output_dir, f"{base_name}_hardsub_FINAL.mp4")
    
    # renderer: Đối tượng chuyên trách kiểm soát tiến trình dựng (render) của thư viện FFMPEG
    renderer = VideoRenderer(ffmpeg_path=ffmpeg_path)
    # success: Kết quả trạng thái sau quá trình kết xuất video
    success = renderer.burn_subtitles_to_video(
        input_video=video_path, subtitle_file=srt_path, output_video=out_video
    )
    
    if success:
        return out_video
    else:
        return None