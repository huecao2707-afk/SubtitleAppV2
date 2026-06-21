import os
import gc
import json
import logging
import torch
from typing import Optional, Callable

# Import cấu hình
from Core.config import EngineConfig, JobResult

# Import các stage thực thi
from Core.Stages.extract_stage import run_extract_vocals
from Core.Stages.transcribe_stage import run_transcribe
from Core.Stages.chunk_stage import semantic_chunking
from Core.Stages.translate_stage import run_translate_and_review
from Core.Stages.render_stage import run_render_hardsub

from Modules.translator import LLMProcessor
logger = logging.getLogger(__name__)

ProgressCallback = Optional[Callable[[str, str], None]]

class ResourceGuard:
    """
    Context manager đảm bảo dọn VRAM/RAM triệt để SAU MỖI TẦNG,
    ngăn chặn lỗi Out of Memory khi chạy các file dài.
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
    Core Engine điều phối toàn bộ pipeline một cách tự động (Headless).
    """
    def __init__(self, config: EngineConfig, progress_cb: ProgressCallback = None):
        self.cfg = config
        self._progress_cb = progress_cb or (lambda msg, level="info": logger.info(msg))

    def _emit(self, message: str, level: str = "info") -> None:
        self._progress_cb(message, level)

    def _persist_glossary(self, new_entries: dict) -> None:
        """Lưu trữ từ điển mới học được vào file json."""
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
        Entrypoint duy nhất. Nhận file đầu vào và chạy xuyên suốt quy trình.
        """
        try:
            self._emit("Bắt đầu xử lý quy trình AI Subtitle...", "info")
            base_name = os.path.splitext(os.path.basename(video_path))[0]

            # ---------------------------------------------------------
            # STAGE 1: Extract Vocals
            # ---------------------------------------------------------
            self._emit("Bước 1/6: Đang trích xuất giọng nói...")
            with ResourceGuard():
                vocal_path = run_extract_vocals(video_path, self.cfg.vocal_dir)
            if not vocal_path:
                return JobResult(success=False, error="Demucs không trích xuất được vocal.")

            # ---------------------------------------------------------
            # STAGE 2: Transcribe (WhisperX)
            # ---------------------------------------------------------
            self._emit("Bước 2/6: Đang nhận diện AI (WhisperX)...")
            with ResourceGuard():
                segments = run_transcribe(vocal_path, self.cfg.model_size, self.cfg.src_lang_code)
            
            if not segments:
                return JobResult(success=False, error="Không tìm thấy tiếng người trong audio.")

            # ---------------------------------------------------------
            # STAGE 3: Semantic Chunking
            # ---------------------------------------------------------
            self._emit("Bước 3/6: Đang phân mảnh phụ đề theo ngữ nghĩa...")
            blocks = semantic_chunking(
                segments, 
                max_chars=self.cfg.max_chars_per_line, 
                max_dur=self.cfg.max_duration_per_line
            )

            # ---------------------------------------------------------
            # STAGE 4 & 5: Auto Review, Translate & NMT
            # ---------------------------------------------------------
            self._emit("Bước 4/6 & 5/6: Đang hiệu đính và dịch thuật...")
            print("[DEBUG][ENGINE] cfg.src_lang_code =", self.cfg.src_lang_code)
            print("[DEBUG][ENGINE] cfg.target_lang_code =", self.cfg.target_lang_code)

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

            # Xuất file SRT
            os.makedirs(self.cfg.output_dir, exist_ok=True)
            srt_path = os.path.join(self.cfg.output_dir, f"{base_name}_sub.srt")
            # Tái sử dụng hàm export từ LLMProcessor (hoặc bạn có thể viết 1 hàm util riêng)
            LLMProcessor(self.cfg.api_provider, self.cfg.api_model_id, api_key=self.cfg.api_key).export_to_srt(final_blocks, srt_path)

            # ---------------------------------------------------------
            # STAGE 6: Hardsub
            # ---------------------------------------------------------
            self._emit("Bước 6/6: Đang render video...")
            video_out = run_render_hardsub(
                video_path, srt_path, self.cfg.output_dir, self.cfg.ffmpeg_path, self.cfg.enable_hardsub
            )

            self._emit(f"Hoàn tất quy trình! File SRT lưu tại: {srt_path}", "ok")
            return JobResult(
                success=True, srt_path=srt_path, video_path=video_out, learned_glossary=learned
            )

        except Exception as err:
            logger.exception("Pipeline thất bại")
            self._emit(f"LỖI HỆ THỐNG: {str(err)}", "err")
            return JobResult(success=False, error=str(err))