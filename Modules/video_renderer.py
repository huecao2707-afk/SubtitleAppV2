import os
import subprocess
import logging

logger = logging.getLogger(__name__)

class VideoRenderer:
    # 1. Hàm khởi tạo khớp với renderer = VideoRenderer(ffmpeg_path=...)
    def __init__(self, ffmpeg_path="ffmpeg"):
        self.ffmpeg_path = ffmpeg_path

    # 2. Hàm xử lý khớp hoàn toàn với renderer.burn_subtitles_to_video(...)
    def burn_subtitles_to_video(self, input_video: str, subtitle_file: str, output_video: str, style_dict: dict = None) -> bool:
        """
        Nhúng cứng phụ đề vào video sử dụng FFmpeg.
        Trả về True nếu thành công, False nếu thất bại.
        """
        if not os.path.exists(input_video) or not os.path.exists(subtitle_file):
            logger.error("Không tìm thấy video gốc hoặc file phụ đề SRT.")
            return False

        logger.info(f"Đang tiến hành nhúng phụ đề vào video: {output_video}...")

        # [BẢN VÁ 1] Lấy đường dẫn tuyệt đối (absolute path) trước, sau đó mới escape cho FFmpeg
        subtitle_abs = os.path.abspath(subtitle_file)
        sub_path_escaped = subtitle_abs.replace('\\', '/').replace(':', '\\:')

        # Cấu hình Style chữ chuẩn thương mại (Màu trắng, viền đen, bóng mờ, nằm giữa dưới cùng)
        default_style = (
            "Fontname=Arial,"
            "Fontsize=14,"
            "PrimaryColour=&H00FFFFFF,"
            "OutlineColour=&H00000000,"
            "BackColour=&H80000000,"
            "Bold=-1,"
            "Italic=0,"
            "Alignment=2,"
            "Outline=1.5,"
            "Shadow=1,"
            "MarginV=25"
        )

        # Lệnh command chạy FFmpeg ngầm
        command = [
            self.ffmpeg_path,
            "-y",  # Ghi đè nếu file đầu ra đã tồn tại
            "-i", input_video,  # File video đầu vào
            "-vf", f"subtitles='{sub_path_escaped}':force_style='{default_style}'",  # Gắn Sub
            "-c:v", "libx264",  # Mã hóa Video
            "-crf", "23",       # Giữ chất lượng video tốt
            "-preset", "fast",  # Tốc độ render nhanh
            "-c:a", "copy",     # Giữ nguyên chất lượng âm thanh gốc
            output_video        # File video đầu ra
        ]

        try:
            # [BẢN VÁ 2] Chạy tiến trình FFmpeg bằng subprocess và thêm timeout (30 phút)
            process = subprocess.run(
                command, 
                stdout=subprocess.PIPE, 
                stderr=subprocess.PIPE, 
                text=True, 
                check=True,
                timeout=1800  # <--- Ngăn FFMPEG treo vĩnh viễn
            )
            return True
            
        except subprocess.TimeoutExpired:
            logger.error("Lỗi FFmpeg: Quá thời gian xử lý (Timeout).")
            return False
        except subprocess.CalledProcessError as e:
            logger.error(f"Lỗi FFmpeg khi render: {e.stderr}")
            return False
        except Exception as e:
            logger.error(f"Lỗi hệ thống khi render: {str(e)}")
            return False