import os
import subprocess
import logging

logger = logging.getLogger(__name__)

class VideoRenderer:
    def __init__(self, ffmpeg_path="ffmpeg"):
        # ffmpeg_path: Lưu lại đường dẫn tới công cụ render mã nguồn mở FFmpeg
        self.ffmpeg_path = ffmpeg_path

    def burn_subtitles_to_video(self, input_video: str, subtitle_file: str, output_video: str, style_dict: dict = None) -> bool:
        """
        Hàm xử lý: Nén (burn) trực tiếp phụ đề dính chặt vào khung hình video.
        Giải quyết vấn đề: Tạo thành phẩm video chứa chữ chạy chuẩn trên mọi thiết bị phát sóng (hardsub).
        - Tham số đầu vào: 
          + input_video: Tệp hình ảnh thô.
          + subtitle_file: File văn bản .srt.
          + output_video: Đích đến xuất file mp4.
        - Đầu ra: bool - Trả về True nếu tác vụ đóng gói thành công.
        """
        if not os.path.exists(input_video) or not os.path.exists(subtitle_file):
            return False

        # subtitle_abs: Lấy cấu trúc thư mục toàn phần một cách an toàn
        subtitle_abs = os.path.abspath(subtitle_file)
        # sub_path_escaped: Chuyển đổi dấu sổ gạch chéo để phù hợp với quy tắc tham số của FFMPEG
        sub_path_escaped = subtitle_abs.replace('\\', '/').replace(':', '\\:')

        # default_style: Chuỗi lệnh tạo định dạng chữ, màu sắc, đổ bóng và viền cho phụ đề
        default_style = (
            "Fontname=Arial,Fontsize=10,PrimaryColour=&H00FFFFFF,"
            "OutlineColour=&H00000000,BackColour=&H80000000,Bold=-1,"
            "Italic=0,Alignment=2,Outline=1.5,Shadow=1,MarginV=25"
        )

        # command: Khối lệnh thực thi thao tác render ép ảnh
        command = [
            self.ffmpeg_path, "-y", "-i", input_video,
            "-vf", f"subtitles='{sub_path_escaped}':force_style='{default_style}'",
            "-c:v", "libx264", "-crf", "23", "-preset", "fast",
            "-c:a", "copy", output_video
        ]

        try:
            subprocess.run(
                command, 
                stdout=subprocess.PIPE, 
                stderr=subprocess.PIPE, 
                text=True, 
                check=True,
                timeout=1800
            )
            return True
            
        except Exception as e:
            logger.error(f"Lỗi xuất video: {e}")
            return False