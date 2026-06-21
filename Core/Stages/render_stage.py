import os
import logging
from typing import Optional
from Modules.video_renderer import VideoRenderer

logger = logging.getLogger(__name__)

def run_render_hardsub(video_path: str, srt_path: str, output_dir: str, ffmpeg_path: str, enable_hardsub: bool) -> Optional[str]:
    """
    Stage 6: Nhúng cứng phụ đề vào video (Hardsub) bằng FFmpeg.
    """
    if not enable_hardsub:
        return None

    input_ext = os.path.splitext(video_path)[1].lower()
    if input_ext not in (".mp4", ".mkv", ".avi", ".mov"):
        logger.warning("--- [STAGE 6] Bỏ qua Hardsub: File đầu vào không phải là video hợp lệ. ---")
        return None

    logger.info("--- [STAGE 6] Tiến hành nhúng phụ đề (Hardsub) vào video... ---")
    base_name = os.path.splitext(os.path.basename(video_path))[0]
    out_video = os.path.join(output_dir, f"{base_name}_hardsub_FINAL.mp4")
    
    renderer = VideoRenderer(ffmpeg_path=ffmpeg_path)
    success = renderer.burn_subtitles_to_video(
        input_video=video_path, subtitle_file=srt_path, output_video=out_video
    )
    
    if success:
        logger.info(f"--- [STAGE 6] Hoàn tất Render Video: {out_video} ---")
        return out_video
    else:
        logger.error("--- [STAGE 6] LỖI: Render video thất bại. File .srt vẫn được giữ lại. ---")
        return None