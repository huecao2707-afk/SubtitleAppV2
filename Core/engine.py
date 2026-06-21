import os
import gc
import json
import logging
import torch
from typing import Optional, Callable

from Core.config import EngineConfig, JobResult
from Core.Stages.extract_stage import run_extract_vocals
from Core.Stages.transcribe_stage import run_transcribe
from Core.Stages.chunk_stage import semantic_chunking
from Core.Stages.translate_stage import run_translate_and_review
from Core.Stages.render_stage import run_render_hardsub
from Modules.translator import LLMProcessor

logger = logging.getLogger(__name__)

# ProgressCallback: Kiểu dữ liệu hàm nội bộ dùng để phát tín hiệu tiến độ ra giao diện
ProgressCallback = Optional[Callable[[str, str], None]]

class ResourceGuard:
    """
    Trình quản lý không gian nhớ.
    Giải quyết vấn đề: Tự động dọn dẹp RAM/VRAM rác sau mỗi giai đoạn xử lý để ngăn chặn lỗi tràn bộ nhớ (Out of Memory) khi làm việc với video dài.
    """
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        gc.collect()
        if torch.cuda.is_available():
            try:
                torch.cuda.synchronize()
                torch.cuda.empty_cache()
                torch.cuda.ipc_collect()
            except Exception as e:
                logger.warning(f"Dọn VRAM không triệt để: {e}")
        return False


class SubtitleEngine:
    """
    Bộ máy điều phối lõi. Quản lý toàn bộ luồng dữ liệu tự động mà không cần can thiệp thủ công.
    """
    def __init__(self, config: EngineConfig, progress_cb: ProgressCallback = None):
        # cfg: Nắm giữ toàn bộ cấu hình thiết lập của phiên chạy
        self.cfg = config
        # _progress_cb: Hàm tiếp nhận thông báo trạng thái để hiển thị lên thanh tiến trình
        self._progress_cb = progress_cb or (lambda msg, level="info": logger.info(msg))

    def _emit(self, message: str, level: str = "info") -> None:
        """Phát sóng tín hiệu văn bản ra ngoài luồng (GUI)"""
        self._progress_cb(message, level)

    def _persist_glossary(self, new_entries: dict) -> None:
        """
        Hàm xử lý: Ghi đè các từ vựng mới vào file cấu trúc JSON.
        Giải quyết vấn đề: Giữ lại kiến thức ngôn ngữ hệ thống thu thập được cho những lần sử dụng sau.
        """
        path = self.cfg.glossary_path
        current = {}
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    current = json.load(f)
            except Exception:
                current = {}
        current.update(new_entries)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(current, f, ensure_ascii=False, indent=4)

    def run(self, video_path: str) -> JobResult:
        """
        Hàm xử lý cốt lõi: Điểm neo duy nhất để khởi động toàn bộ dây chuyền 6 bước.
        Tham số: video_path (Đường dẫn tệp phương tiện nguồn).
        Đầu ra: JobResult (Chứa thông tin tệp đích hoặc nguyên nhân lỗi).
        """
        try:
            self._emit("Bắt đầu xử lý quy trình...", "info")
            # base_name: Tên tệp gốc dùng làm tiền tố tạo tệp mới
            base_name = os.path.splitext(os.path.basename(video_path))[0]

            self._emit("Bước 1/6: Đang trích xuất giọng nói...")
            with ResourceGuard():
                # vocal_path: Đường dẫn trỏ tới tệp âm thanh đã lọc sạch tạp âm
                vocal_path = run_extract_vocals(video_path, self.cfg.vocal_dir)
            if not vocal_path:
                return JobResult(success=False, error="Hệ thống không trích xuất được âm thanh nền.")

            self._emit("Bước 2/6: Đang nhận diện văn bản...")
            with ResourceGuard():
                # segments: Danh sách thời gian và chuỗi ký tự nhận diện được
                segments = run_transcribe(vocal_path, self.cfg.model_size, self.cfg.src_lang_code)
            
            if not segments:
                return JobResult(success=False, error="Không tìm thấy tiếng người trong audio.")

            self._emit("Bước 3/6: Đang phân mảnh phụ đề theo ngữ nghĩa...")
            # blocks: Tập hợp văn bản đã được gom dòng gọn gàng
            blocks = semantic_chunking(
                segments, 
                max_chars=self.cfg.max_chars_per_line, 
                max_dur=self.cfg.max_duration_per_line
            )

            self._emit("Bước 4/6 & 5/6: Đang hiệu đính và dịch thuật...")
            # final_blocks: Thành phẩm phụ đề đã phiên dịch hoàn chỉnh
            # learned: Từ vựng đặc thù trích xuất được trong phiên làm việc
            final_blocks, learned = run_translate_and_review(
                blocks=blocks,
                provider=self.cfg.api_provider,
                model_id=self.cfg.api_model_id,
                api_key=self.cfg.api_key,
                src_lang=self.cfg.src_lang_code or "Auto Detect",
                target_lang_code=self.cfg.target_lang_code,
                style=self.cfg.content_style,
                glossary_path=self.cfg.glossary_path,
                max_cps=self.cfg.max_cps,
                auto_apply=self.cfg.auto_apply_glossary_review
            )

            if learned:
                self._persist_glossary(learned)

            os.makedirs(self.cfg.output_dir, exist_ok=True)
            # srt_path: Đích lưu trữ cuối cùng của tệp văn bản phụ đề
            srt_path = os.path.join(self.cfg.output_dir, f"{base_name}_sub.srt")
            LLMProcessor(self.cfg.api_provider, self.cfg.api_model_id, api_key=self.cfg.api_key).export_to_srt(final_blocks, srt_path)

            self._emit("Bước 6/6: Đang xuất video...")
            # video_out: Đích lưu trữ của tệp video đã in cứng chữ
            video_out = run_render_hardsub(
                video_path, srt_path, self.cfg.output_dir, self.cfg.ffmpeg_path, self.cfg.enable_hardsub
            )

            self._emit(f"Hoàn tất quy trình! File SRT lưu tại: {srt_path}", "ok")
            return JobResult(
                success=True, srt_path=srt_path, video_path=video_out, learned_glossary=learned
            )

        except Exception as err:
            logger.exception("Tiến trình thất bại")
            self._emit(f"LỖI HỆ THỐNG: {str(err)}", "err")
            return JobResult(success=False, error=str(err))