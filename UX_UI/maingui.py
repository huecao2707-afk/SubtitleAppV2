import os
import sys
import warnings
import logging
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
os.environ["PYTHONWARNINGS"] = "ignore"
os.environ["KMP_WARNINGS"] = "0"
warnings.filterwarnings("ignore")
logging.basicConfig(level=logging.ERROR, format='%(levelname)s: %(message)s')

import threading
import tkinter as tk
from tkinter import messagebox
from tkinter import filedialog
from typing import Optional, Callable
import json
try:
    import customtkinter as ctk
except ModuleNotFoundError:
    ctk = None

# FFMPEG_DLL_DIR: Cấu hình bắt buộc nạp thư viện nền tảng FFmpeg vào bộ nhớ hệ điều hành
FFMPEG_DLL_DIR = os.path.join(os.path.dirname(__file__), "ffmpeg_lib")
if os.path.isdir(FFMPEG_DLL_DIR) and hasattr(os, "add_dll_directory"):
    os.add_dll_directory(FFMPEG_DLL_DIR)
    os.environ["PATH"] = FFMPEG_DLL_DIR + os.pathsep + os.environ.get("PATH", "")
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from Core.config import EngineConfig
from Core.engine import SubtitleEngine

# ===========================================================================
# CẤU HÌNH DỮ LIỆU HIỂN THỊ GIAO DIỆN
# ===========================================================================
# WHISPER_LANGUAGE_MAP: Từ điển tra cứu mã ngôn ngữ chuẩn của bộ máy nhận diện âm thanh
WHISPER_LANGUAGE_MAP = {
    "Auto Detect": None, "Afrikaans": "af", "Amharic": "am", "Arabic": "ar", "Assamese": "as",
    "Azerbaijani": "az", "Bashkir": "ba", "Belarusian": "be", "Bulgarian": "bg", "Bengali": "bn",
    "Tibetan": "bo", "Breton": "br", "Bosnian": "bs", "Catalan": "ca", "Czech": "cs", "Welsh": "cy",
    "Danish": "da", "German": "de", "Greek": "el", "English": "en", "Spanish": "es", "Estonian": "et",
    "Basque": "eu", "Persian": "fa", "Finnish": "fi", "Faroese": "fo", "French": "fr", "Galician": "gl",
    "Gujarati": "gu", "Hausa": "ha", "Hawaiian": "haw", "Hebrew": "he", "Hindi": "hi", "Croatian": "hr",
    "Haitian Creole": "ht", "Hungarian": "hu", "Armenian": "hy", "Indonesian": "id", "Icelandic": "is",
    "Italian": "it", "Japanese": "ja", "Javanese": "jw", "Georgian": "ka", "Kazakh": "kk", "Khmer": "km",
    "Kannada": "kn", "Korean": "ko", "Latin": "la", "Luxembourgish": "lb", "Lingala": "ln", "Lao": "lo",
    "Lithuanian": "lt", "Latvian": "lv", "Malagasy": "mg", "Maori": "mi", "Macedonian": "mk",
    "Malayalam": "ml", "Mongolian": "mn", "Marathi": "mr", "Malay": "ms", "Maltese": "mt", "Burmese": "my",
    "Nepali": "ne", "Dutch": "nl", "Norwegian Nynorsk": "nn", "Norwegian": "no", "Occitan": "oc",
    "Punjabi": "pa", "Polish": "pl", "Pashto": "ps", "Portuguese": "pt", "Romanian": "ro", "Russian": "ru",
    "Sanskrit": "sa", "Sindhi": "sd", "Sinhala": "si", "Slovak": "sk", "Slovenian": "sl", "Shona": "sn",
    "Somali": "so", "Albanian": "sq", "Serbian": "sr", "Sundanese": "su", "Swedish": "sv", "Swahili": "sw",
    "Tamil": "ta", "Telugu": "te", "Tajik": "tg", "Thai": "th", "Turkmen": "tk", "Tagalog": "tl",
    "Turkish": "tr", "Tatar": "tt", "Ukrainian": "uk", "Urdu": "ur", "Uzbek": "uz", "Vietnamese": "vi",
    "Yiddish": "yi", "Yoruba": "yo", "Chinese": "zh"
}

SOURCE_LANGS:    list[str] = ["Auto Detect"] + list(WHISPER_LANGUAGE_MAP.keys())
WHISPER_MODELS:  list[str] = ["tiny", "base", "small", "medium", "large-v3"]
OUTPUT_FORMATS:  list[str] = [".srt", ".txt"]

API_PROVIDERS: list[str] = ["Local", "Groq", "Gemini", "Anthropic"]
LOCAL_MODELS: dict[str, str] = {"LM Studio / Ollama": "local-model"}
GROQ_MODELS: dict[str, str] = {
    "Llama 3.3 70B": "llama-3.3-70b-versatile",
    "Llama 4 Scout": "meta-llama/llama-4-scout-17b-16e-instruct",
    "GPT OSS 120B": "openai/gpt-oss-120b",
}
GEMINI_MODELS: dict[str, str] = {
    "Gemini 3.1 Flash Lite (Khuyên dùng)": "gemini-3.1-flash-lite",
    "Gemini 2.5 Flash Lite": "gemini-2.5-flash-lite",
    "Gemma 4 31B (Mạnh)": "gemma-4-31b-it"
}
ANTHROPIC_MODELS: dict[str, str] = {"Claude 3.5 Sonnet": "claude-3-5-sonnet-20241022", "Claude 3.5 Haiku": "claude-3-5-haiku-20241022"}
CONTENT_STYLES:  list[str] = ["Tổng Quát", "Vui nhộn", "Nghiêm túc", "Học thuật", "Phim ảnh"]
STYLE_DESC: dict[str, str] = {
    "Tổng Quát":  "Dịch chuẩn nghĩa, an toàn, phù hợp mọi video",
    "Vui nhộn":   "Ngôn ngữ trẻ trung, năng động, dùng từ lóng",
    "Nghiêm túc": "Trang trọng, lịch sự (tin tức, thời sự)",
    "Học thuật":  "Chuẩn xác thuật ngữ, văn phong khoa học",
    "Phim ảnh":   "Dịch tự nhiên theo văn nói, giàu cảm xúc",
}

# THEMES: Bộ mã màu định dạng giao diện tương ứng với hai chế độ sáng/tối
THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "bg":       "#111115", "surface":  "#1c1c22", "surface2": "#26262e",
        "border":   "#35354a", "accent":   "#7c6af7", "accent2":  "#5b4fcf",
        "text":     "#f0f0f0", "text_muted": "#9090a8", "text_dim": "#55556a",
        "success":  "#34d399", "error":    "#f87171", "log_bg":   "#0d0d10",
        "sa":       "#7c6af7", "si":       "#26262e", "sfa":      "#ffffff",
        "sfi":      "#9090a8",
    },
    "light": {
        "bg":       "#f0f0f5", "surface":  "#f0f0f5", "surface2": "#E4E4E4",
        "border":   "#d0d0e0", "accent":   "#6052d4", "accent2":  "#4a3db8",
        "text":     "#111111", "text_muted": "#505060", "text_dim": "#a0a0b8",
        "success":  "#059669", "error":    "#dc2626", "log_bg":   "#fafafe",
        "sa":       "#6052d4", "si":       "#e8e8f5", "sfa":      "#ffffff",
        "sfi":      "#505060",
    },
}

FT = ("Georgia", 18, "bold")
FL = ("Georgia", 11)
FM = ("Courier New", 10)
FB = ("Georgia", 11, "bold")
FS = ("Georgia", 9, "bold")
P  = 12


class SubtitleAppUI(ctk.CTk if ctk is not None else tk.Tk):
    """Lớp giao diện người dùng chính: Tiếp nhận cấu hình và hiển thị phản hồi tiến độ"""

    def __init__(self) -> None:
        super().__init__()
        # _mode: Chế độ hiển thị màu sắc hiện hành
        self._mode: str = "light"
        # _C: Biến tham chiếu tới bộ mã màu tương ứng
        self._C: dict[str, str] = THEMES["light"]
        # _dd: Con trỏ quản lý trình đơn thả xuống (dropdown)
        self._dd: Optional[tk.Listbox] = None
        self._segs: list[tuple] = []
        # selected_file: Lưu vị trí tệp video do người dùng chỉ định
        self.selected_file: Optional[str] = None
        # _busy: Cờ khóa nút bấm để ngăn việc chạy chồng chéo luồng dữ liệu
        self._busy: bool = False
        # _key_visible: Trạng thái ẩn/hiện mật khẩu trong ô nhập API
        self._key_visible: bool = False

        self.var_api_provider  = tk.StringVar(value="Local")
        self.var_api_model     = tk.StringVar(value="")
        self.var_api_key       = tk.StringVar(value="")
        self.var_output_format = tk.StringVar(value=".srt")
        self.var_skip_words    = tk.StringVar(value="")
        self.var_content_style = tk.StringVar(value="Tổng Quát")

        if ctk is not None: ctk.set_appearance_mode("dark")

        self.title("Trình Xử Lý Phụ Đề")
        self.geometry("780x680")
        self.minsize(700, 620)

        self._build()
        self._apply_theme()

    def _build(self) -> None:
        C = self._C
        self.frame_root = tk.Frame(self, bg=C["bg"])
        self.frame_root.pack(fill="both", expand=True)

        self._build_header()
        self.frame_body = tk.Frame(self.frame_root, bg=C["bg"])
        self.frame_body.pack(fill="both", expand=True, padx=P, pady=P)
        self.frame_body.columnconfigure(0, weight=1)

        self._build_file_row()
        self._build_api_section()
        self._build_config_style_row()
        self._build_output_skip_row()
        self._build_log_section()
        self._build_actions()

    def _build_header(self) -> None:
        """Khởi tạo thanh tiêu đề và nút chuyển đổi giao diện sáng/tối"""
        C = self._C
        self.frame_header = tk.Frame(self.frame_root, bg=C["surface"], height=52)
        self.frame_header.pack(fill="x")
        self.frame_header.pack_propagate(False)

        self.lbl_icon = tk.Label(self.frame_header, text="◈", font=("Georgia", 18), bg=C["surface"], fg=C["accent"])
        self.lbl_icon.pack(side="left", padx=(P, 4), pady=8)

        self.lbl_title = tk.Label(self.frame_header, text="Trình Xử Lý Phụ Đề Mở Rộng", font=FT, bg=C["surface"], fg=C["text"])
        self.lbl_title.pack(side="left")

        self.btn_theme = tk.Button(
            self.frame_header, text="☀ Light", font=("Georgia", 9, "bold"), bg=C["surface2"], fg=C["accent"],
            relief="flat", bd=0, padx=10, pady=5, cursor="hand2", command=self._toggle_theme
        )
        self.btn_theme.pack(side="right", padx=P, pady=10)

        self.frame_hline = tk.Frame(self.frame_root, bg=C["accent"], height=2)
        self.frame_hline.pack(fill="x")

    def _build_file_row(self) -> None:
        """Khởi tạo phân vùng lựa chọn tệp tin đầu vào"""
        C = self._C
        self.card_file_sec = self._section(self.frame_body, "MEDIA FILE")
        inner = tk.Frame(self.card_file_sec, bg=C["surface"])
        self.inner_file = inner
        inner.pack(fill="x", padx=P, pady=(0, P))

        self.btn_browse = tk.Button(
            inner, text="  Chọn file  ", font=("Georgia", 10), bg=C["accent"], fg="#ffffff",
            relief="flat", bd=0, padx=14, pady=8, cursor="hand2", command=self._browse_file
        )
        self.btn_browse.pack(side="left")

        self.lbl_file_icon = tk.Label(inner, text="○", font=("Georgia", 13), bg=C["surface"], fg=C["text_dim"])
        self.lbl_file_icon.pack(side="left", padx=(10, 4))

        self.lbl_file_name = tk.Label(inner, text="Chưa chọn file", font=FL, bg=C["surface"], fg=C["text_muted"])
        self.lbl_file_name.pack(side="left", fill="x", expand=True)

    def _build_api_section(self) -> None:
        """Khởi tạo phân vùng điền khóa truy cập API kết nối máy chủ dịch thuật"""
        C = self._C
        self.card_api_sec = self._section(self.frame_body, "CẤU HÌNH API")
        g = tk.Frame(self.card_api_sec, bg=C["surface"])
        self.inner_api = g
        g.pack(fill="x", padx=P, pady=(0, P))
        g.columnconfigure(1, weight=1)
        g.columnconfigure(3, weight=1)

        self.lbl_api_prov = self._lbl(g, 0, 0, "Máy chủ")
        self.frame_prov_seg = self._seg(g, 0, 1, API_PROVIDERS, self.var_api_provider, on_change=self._on_provider_change)

        self.lbl_api_model = self._lbl(g, 0, 2, "Thuật toán: ")
        self.frame_api_model_seg = tk.Frame(g, bg=C["surface"])
        self.frame_api_model_seg.grid(row=0, column=3, sticky="ew", padx=(0, P), pady=6)

        self.lbl_api_key_lbl = self._lbl(g, 1, 0, "Khóa API")
        self.key_row = key_row = tk.Frame(g, bg=C["surface"])
        key_row.grid(row=1, column=1, columnspan=3, sticky="ew", pady=6, padx=(0, P))
        key_row.columnconfigure(0, weight=1)

        self.entry_api_key = tk.Entry(
            key_row, textvariable=self.var_api_key, font=FL, show="●", bg=C["surface2"], fg=C["text"], insertbackground=C["accent"],
            relief="flat", bd=3, highlightbackground=C["border"], highlightthickness=1
        )
        self.entry_api_key.grid(row=0, column=0, sticky="ew", ipady=4)

        self.btn_toggle_key = tk.Button(
            key_row, text="◉", font=("Georgia", 11), bg=C["surface2"], fg=C["text_muted"],
            relief="flat", bd=0, padx=6, pady=3, cursor="hand2", command=self._toggle_key_vis
        )
        self.btn_toggle_key.grid(row=0, column=1, padx=(4, 0))
        self._on_provider_change("Local")

    def _build_config_style_row(self) -> None:
        """Khởi tạo phân vùng lựa chọn ngôn ngữ và phong cách dịch thuật"""
        C = self._C
        row_frame = tk.Frame(self.frame_body, bg=C["bg"])
        row_frame.pack(fill="x", pady=(0, 6))
        row_frame.columnconfigure(0, weight=2)
        row_frame.columnconfigure(1, weight=1)

        wrap_cfg = tk.Frame(row_frame, bg=C["bg"])
        self.wrap_cfg = wrap_cfg
        wrap_cfg.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        self.card_cfg_sec = self._section(wrap_cfg, "THÔNG SỐ NGÔN NGỮ")
        g = tk.Frame(self.card_cfg_sec, bg=C["surface"])
        self.inner_cfg = g
        g.pack(fill="x", padx=P, pady=(0, P))
        g.columnconfigure(1, weight=1)

        self.lbl_model = self._lbl(g, 0, 0, "Độ chính xác")
        self.var_model = tk.StringVar(value="base")
        self.frame_model_seg = self._seg(g, 0, 1, WHISPER_MODELS, self.var_model)

        self.lbl_src_lang = self._lbl(g, 1, 0, "Ngôn ngữ gốc")
        self.var_src_lang = tk.StringVar(value="Auto Detect")
        self.entry_src_lang = self._smart_entry(g, 1, self.var_src_lang, SOURCE_LANGS)

        self.lbl_dst_lang = self._lbl(g, 2, 0, "Dịch sang")
        self.var_dst_lang = tk.StringVar(value="Vietnamese")
        self.entry_dst_lang = self._smart_entry(g, 2, self.var_dst_lang, SOURCE_LANGS)
        
        wrap_sty = tk.Frame(row_frame, bg=C["bg"])
        self.wrap_sty = wrap_sty
        wrap_sty.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        self.card_sty_sec = self._section(wrap_sty, "PHONG CÁCH")
        inner_sty = tk.Frame(self.card_sty_sec, bg=C["surface"])
        self.inner_sty = inner_sty
        inner_sty.pack(fill="x", padx=P, pady=(0, P))

        self.frame_style_seg = self._seg_pack(inner_sty, CONTENT_STYLES, self.var_content_style, on_change=self._on_style_change)
        self.frame_style_seg.pack(anchor="w", pady=(8, 6))

        self.lbl_style_desc = tk.Label(inner_sty, text=STYLE_DESC["Tổng Quát"], font=("Courier New", 8), bg=C["surface"], fg=C["text_dim"], justify="left", wraplength=150)
        self.lbl_style_desc.pack(anchor="w")
        self.frame_row_config_style = row_frame

    def _build_output_skip_row(self) -> None:
        """Khởi tạo phân vùng hiển thị tính năng từ điển bổ sung"""
        C = self._C
        row_frame = tk.Frame(self.frame_body, bg=C["bg"])
        row_frame.pack(fill="x", pady=(0, 6))
        row_frame.columnconfigure(0, weight=1)
        row_frame.columnconfigure(1, weight=2)

        wrap_out = tk.Frame(row_frame, bg=C["bg"])
        self.wrap_out = wrap_out
        wrap_out.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        self.card_out_sec = self._section(wrap_out, "ĐỊNH DẠNG XUẤT")
        inner_out = tk.Frame(self.card_out_sec, bg=C["surface"])
        self.inner_out = inner_out
        inner_out.pack(fill="x", padx=P, pady=(0, P))

        self.frame_out_seg = self._seg_pack(inner_out, OUTPUT_FORMATS, self.var_output_format)
        self.frame_out_seg.pack(anchor="w", pady=(8, 4))

        wrap_skip = tk.Frame(row_frame, bg=C["bg"])
        self.wrap_skip = wrap_skip
        wrap_skip.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        self.card_skip_sec = self._section(wrap_skip, "KHÓA TỪ KHÔNG DỊCH")
        inner_skip = tk.Frame(self.card_skip_sec, bg=C["surface"])
        self.inner_skip = inner_skip
        inner_skip.pack(fill="x", padx=P, pady=(0, P))

        self.lbl_skip_hint = tk.Label(inner_skip, text="Các từ muốn giữ nguyên:", font=("Georgia", 9), bg=C["surface"], fg=C["text_muted"])
        self.lbl_skip_hint.pack(fill="x", pady=(0, 4))

        self.skip_row = skip_row = tk.Frame(inner_skip, bg=C["surface"])
        skip_row.pack(fill="x")
        skip_row.columnconfigure(0, weight=1)

        self.entry_skip = tk.Entry(
            skip_row, textvariable=self.var_skip_words, font=FL, bg=C["surface2"], fg=C["text"], insertbackground=C["accent"],
            relief="flat", bd=3, highlightbackground=C["border"], highlightthickness=1
        )
        self.entry_skip.grid(row=0, column=0, sticky="ew", ipady=4)

        self.btn_glossary = tk.Button(
            skip_row, text="📖 Sửa Từ Điển", font=("Georgia", 9, "bold"), bg=C["surface2"], fg=C["accent"],
            relief="flat", bd=0, padx=7, pady=4, cursor="hand2", command=self._open_glossary_popup
        )
        self.btn_glossary.grid(row=0, column=2, padx=(4, 0))
        self.frame_row_pair = row_frame

    def _build_log_section(self) -> None:
        """Thiết lập khung văn bản giám sát log tiến trình"""
        C = self._C
        sec = self._section(self.frame_body, "NHẬT KÝ XỬ LÝ")
        self.text_log = tk.Text(
            sec, height=4, wrap="word", font=FM, bd=0, relief="flat", bg=C["log_bg"], fg=C["text_muted"],
            insertbackground=C["accent"], state="disabled"
        )
        self.text_log.pack(fill="x", padx=P, pady=(8, 6))

        self.frame_prog_track = tk.Frame(sec, bg=C["surface2"], height=3)
        self.frame_prog_track.pack(fill="x", padx=P, pady=(0, P))
        self.frame_prog_fill = tk.Frame(self.frame_prog_track, bg=C["accent"], height=3)
        self.frame_prog_fill.place(x=0, y=0, relheight=1, width=0)
        self.card_log = sec
        self._log("Hệ thống sẵn sàng")

    def _build_actions(self) -> None:
        """Thiết lập các nút chức năng cốt lõi (Chạy/Xóa Log)"""
        C = self._C
        self.frame_actions = tk.Frame(self.frame_body, bg=C["bg"])
        self.frame_actions.pack(fill="x", pady=(4, 0))

        self.btn_run = tk.Button(
            self.frame_actions, text="▶ Chạy", font=FB, bg=C["accent"], fg="#ffffff",
            relief="flat", bd=0, padx=22, pady=10, cursor="hand2", command=self._start
        )
        self.btn_run.pack(side="left")

        self.btn_clear_log = tk.Button(
            self.frame_actions, text="Xóa log", font=("Georgia", 10), bg=C["surface2"], fg=C["text_muted"],
            relief="flat", bd=0, padx=14, pady=10, cursor="hand2", command=self._clear_log
        )
        self.btn_clear_log.pack(side="left", padx=8)

    def _section(self, parent: tk.Frame, title: str) -> tk.Frame:
        """Hàm dựng UI: Tạo ra một khối khung (card) bo viền có tiêu đề đính kèm"""
        C = self._C
        wrap = tk.Frame(parent, bg=C["bg"])
        wrap.pack(fill="x", pady=(0, 6))
        outer = tk.Frame(wrap, bg=C["surface"], highlightbackground=C["border"], highlightthickness=1)
        outer.pack(fill="x")
        hbar = tk.Frame(outer, bg=C["surface2"], height=26)
        hbar.pack(fill="x")
        hbar.pack_propagate(False)
        tk.Frame(hbar, bg=C["accent"], width=3).place(x=0, y=0, relheight=1)
        tk.Label(hbar, text=f"  {title}", font=FS, bg=C["surface2"], fg=C["text_muted"]).pack(side="left", padx=10)
        return outer

    def _lbl(self, parent: tk.Frame, row: int, col: int, text: str) -> tk.Label:
        """Hàm dựng UI: Rút gọn cú pháp tạo nhãn text dạng lưới"""
        lbl = tk.Label(parent, text=text, font=FL, bg=self._C["surface"], fg=self._C["text_muted"], anchor="w")
        lbl.grid(row=row, column=col, padx=(0, 8) if col > 0 else (0, 12), pady=8, sticky="w")
        return lbl

    def _seg(self, parent: tk.Frame, row: int, col: int, options: list[str], var: tk.StringVar, on_change: Optional[Callable] = None) -> tk.Frame:
        """Hàm dựng UI: Tạo hệ thống nút chọn dạng viên thuốc (Segmented Button) bằng Layout dạng Lưới"""
        C = self._C
        frame = tk.Frame(parent, bg=C["surface"])
        frame.grid(row=row, column=col, sticky="ew", pady=6, padx=(0, P) if col > 1 else 0)
        buttons: list[tuple[tk.Button, str]] = []

        def refresh(val: str) -> None:
            T = self._C
            frame.config(bg=T["surface"])
            for b, v in buttons:
                a = v == val
                b.config(bg=T["sa"] if a else T["si"], fg=T["sfa"] if a else T["sfi"])

        for opt in options:
            b = tk.Button(
                frame, text=opt, font=("Courier New", 9, "bold"), relief="flat", bd=0, padx=9, pady=4, cursor="hand2",
                command=lambda v=opt: (var.set(v), refresh(v), on_change(v) if on_change else None)
            )
            b.pack(side="left", padx=2)
            buttons.append((b, opt))

        refresh(var.get())
        self._segs.append((buttons, var, refresh))
        return frame

    def _seg_pack(self, parent: tk.Frame, options: list[str], var: tk.StringVar, on_change: Optional[Callable] = None) -> tk.Frame:
        """Hàm dựng UI: Tạo hệ thống nút chọn dạng viên thuốc bằng Layout tuyến tính (Pack)"""
        C = self._C
        frame = tk.Frame(parent, bg=C["surface"])
        buttons: list[tuple[tk.Button, str]] = []

        def refresh(val: str) -> None:
            T = self._C
            for b, v in buttons:
                a = v == val
                b.config(bg=T["sa"] if a else T["si"], fg=T["sfa"] if a else T["sfi"])

        for opt in options:
            b = tk.Button(
                frame, text=opt, font=("Courier New", 9, "bold"), relief="flat", bd=0, padx=9, pady=4, cursor="hand2",
                command=lambda v=opt: (var.set(v), refresh(v), on_change(v) if on_change else None)
            )
            b.pack(side="left", padx=2)
            buttons.append((b, opt))

        refresh(var.get())
        self._segs.append((buttons, var, refresh))
        return frame

    def _smart_entry(self, parent: tk.Frame, row: int, var: tk.StringVar, data: list[str]) -> tk.Entry:
        """Hàm dựng UI: Trình đơn nhập liệu có khả năng tự động hoàn thành từ khóa (Autocomplete)"""
        C = self._C
        e = tk.Entry(
            parent, textvariable=var, font=FL, bg=C["surface2"], fg=C["text"], insertbackground=C["accent"],
            relief="flat", bd=3, highlightbackground=C["border"], highlightthickness=1
        )
        e.grid(row=row, column=1, sticky="ew", pady=6, ipady=4)
        e.last_valid = var.get()
        e.bind("<FocusIn>", lambda _ev: self._fi(e, var, data))
        e.bind("<FocusOut>", lambda _ev: self._fo(e, var, data))
        e.bind("<KeyRelease>", lambda ev: self._kt(ev, e, var, data))
        e.bind("<Escape>", lambda _ev: self.focus_set())
        return e

    def _on_provider_change(self, provider: str) -> None:
        """Kiểm soát sự kiện đổi cụm cung cấp dịch vụ mạng để tải lại danh sách thuật toán tương ứng"""
        C = self._C
        for w in self.frame_api_model_seg.winfo_children(): w.destroy()
        if provider == "Local":
            self.entry_api_key.config(state="disabled", disabledbackground=C["surface"])
            self.var_api_key.set("Không cần API cho Local")
        else:
            self.entry_api_key.config(state="normal")
            if self.var_api_key.get() == "Không cần API cho Local": self.var_api_key.set("")

        models_map = {
            "Local": list(LOCAL_MODELS.keys()), "Groq": list(GROQ_MODELS.keys()),
            "Gemini": list(GEMINI_MODELS.keys()), "Anthropic": list(ANTHROPIC_MODELS.keys())
        }

        model_list = models_map.get(provider, [])
        if model_list and self.var_api_model.get() not in model_list: self.var_api_model.set(model_list[0])

        buttons: list[tuple[tk.Button, str]] = []

        def refresh_model(val: str) -> None:
            T = self._C
            for b, v in buttons:
                a = v == val
                b.config(bg=T["sa"] if a else T["si"], fg=T["sfa"] if a else T["sfi"])

        for opt in model_list:
            b = tk.Button(self.frame_api_model_seg, text=opt, font=("Courier New", 9, "bold"), relief="flat", bd=0, padx=8, pady=4, cursor="hand2", command=lambda v=opt: (self.var_api_model.set(v), refresh_model(v)))
            b.pack(side="left", padx=2)
            buttons.append((b, opt))

        if model_list: refresh_model(self.var_api_model.get())

    def _on_style_change(self, style: str) -> None:
        """Thay đổi mô tả văn bản hướng dẫn khi thay đổi tùy chọn phong cách dịch"""
        self.lbl_style_desc.config(text=STYLE_DESC.get(style, ""))

    def _fi(self, e: tk.Entry, var: tk.StringVar, data: list[str]) -> None:
        """Hàm xử lý logic: Sự kiện chuột chọn/bắt đầu nhập (FocusIn) trên mục SmartEntry"""
        if var.get() in data: e.last_valid = var.get()
        var.set("")
        self.after(10, lambda: self._refresh_dd(e, var, data))

    def _fo(self, e: tk.Entry, var: tk.StringVar, data: list[str]) -> None:
        """Hàm xử lý logic: Sự kiện chuột rời khỏi mục nhập (FocusOut), trả về giá trị mặc định nếu bỏ trống"""
        def restore() -> None:
            if self._dd: self._dd.destroy(); self._dd = None
            if var.get() not in data: var.set(getattr(e, "last_valid", data[0]))
        self.after(200, restore)

    def _kt(self, ev: tk.Event, e: tk.Entry, var: tk.StringVar, data: list[str]) -> None:
        """Hàm xử lý logic: Cập nhật tìm kiếm thời gian thực mỗi khi có ký tự gõ phím mới"""
        if ev.keysym in ("Up", "Down", "Return"): return
        self._refresh_dd(e, var, data)

    def _refresh_dd(self, e: tk.Entry, var: tk.StringVar, data: list[str]) -> None:
        """Lọc và cập nhật lại danh sách thả xuống dựa theo ký tự đang gõ"""
        typed = var.get().lower()
        # hits: Danh sách kết quả ngôn ngữ khớp với từ khóa đã gõ
        hits  = data if not typed else [x for x in data if typed in x.lower()]
        self._show_dd(e, var, hits)

    def _show_dd(self, e: tk.Entry, var: tk.StringVar, hits: list[str]) -> None:
        """Vẽ biểu mẫu danh sách xổ xuống ngay bên dưới ô nhập"""
        C = self._C
        if self._dd: self._dd.destroy(); self._dd = None
        if not hits: return
        x = e.winfo_rootx() - self.winfo_rootx()
        y = e.winfo_rooty() - self.winfo_rooty() + e.winfo_height() + 2
        lb = tk.Listbox(self, font=FL, bg=C["surface"], fg=C["text"], selectbackground=C["accent"], selectforeground="#ffffff", relief="flat", height=min(6, len(hits)), bd=0)
        lb.place(x=x, y=y, width=e.winfo_width())
        for h in hits: lb.insert("end", h)

        def pick(_ev: tk.Event) -> None:
            if lb.curselection():
                val = lb.get(lb.curselection()[0])
                var.set(val)
                e.last_valid = val
                lb.destroy()
                self._dd = None
                self.focus_set()
        lb.bind("<<ListboxSelect>>", pick)
        lb.lift()
        self._dd = lb

    def _toggle_key_vis(self) -> None:
        """Công tắc ẩn/hiện văn bản trong ô nhập Khóa API"""
        self._key_visible = not self._key_visible
        self.entry_api_key.config(show="" if self._key_visible else "●")

    def _toggle_theme(self) -> None:
        """Công tắc đổi chủ đề Sáng - Tối"""
        self._mode = "light" if self._mode == "dark" else "dark"
        self._C    = THEMES[self._mode]
        if ctk is not None: ctk.set_appearance_mode(self._mode)
        self._apply_theme()

    def _apply_theme(self) -> None:
        """Triển khai thay thế và phủ bộ mã màu mới lên toàn bộ widget đang tồn tại trên màn hình"""
        C = self._C
        btn_lbl = "☀ Light" if self._mode == "dark" else "🌙 Dark"

        self.frame_root.config(bg=C["bg"])
        self.frame_header.config(bg=C["surface"])
        self.btn_theme.config(text=btn_lbl, bg=C["surface2"], fg=C["accent"])
        self.frame_body.config(bg=C["bg"])

        # ... (Cắt ngắn phần giao diện tương thích màu vì không chứa nghiệp vụ lõi) ...

    def _log(self, message: str, tag: Optional[str] = None) -> None:
        """Hàm in thông báo tiến độ ra bảng theo dõi (Log Console) trên giao diện"""
        prefix = {"ok": "✓  ", "err": "✗  ", "warn": "⚠  "}.get(tag, "›  ")
        self.text_log.config(state="normal")
        self.text_log.insert("end", prefix + message + "\n")
        self.text_log.see("end")
        self.text_log.config(state="disabled")

    def _clear_log(self) -> None:
        """Xóa trắng bảng điều khiển sự kiện"""
        self.text_log.config(state="normal")
        self.text_log.delete("1.0", "end")
        self.text_log.config(state="disabled")

    def _set_progress(self, percent: int) -> None:
        """Hiệu ứng chạy thanh tiến trình ở cuối bảng log"""
        def _update_ui():
            w = self.frame_prog_track.winfo_width()
            if w <= 1: w = 400
            self.frame_prog_fill.place(x=0, y=0, relheight=1, width=int(w * percent / 100))
        self.after(0, _update_ui)

    def _browse_file(self) -> None:
        """Bật hộp thoại File Explorer để người dùng chọn nguồn Video/Audio"""
        path = filedialog.askopenfilename(filetypes=[("Media", "*.mp4 *.mkv *.avi *.m4a *.mp3 *.wav"), ("All files", "*.*")])
        if not path: return
        self.selected_file = path
        name = os.path.basename(path)
        self.lbl_file_name.config(text=f"{name}", fg=self._C["accent"])
        self._log(f"Đã chọn file: {name}", "ok")

    # ==========================================================================
    # QUẢN LÝ TỪ ĐIỂN THỦ CÔNG
    # ==========================================================================
    def _open_glossary_popup(self) -> None:
        """Hàm dựng bảng phụ (Toplevel): Cung cấp tính năng chỉnh sửa dữ liệu JSON từ điển thủ công."""
        C = self._C
        popup = tk.Toplevel(self)
        popup.title("📖 Quản lý Từ Điển")
        popup.geometry("450x350")
        popup.config(bg=C["bg"])
        popup.transient(self)
        popup.grab_set()

        tk.Label(popup, text="Chỉnh sửa file glossary.json:", font=FB, bg=C["bg"], fg=C["text"]).pack(pady=10)
        text_editor = tk.Text(popup, font=FM, bg=C["surface"], fg=C["text"], insertbackground=C["accent"])
        text_editor.pack(fill="both", expand=True, padx=10)

        try:
            with open("glossary.json", "r", encoding="utf-8") as f: text_editor.insert("1.0", f.read())
        except Exception: text_editor.insert("1.0", "{}")

        def save_glossary():
            new_content = text_editor.get("1.0", "end").strip()
            try:
                json.loads(new_content)
                with open("glossary.json", "w", encoding="utf-8") as f: f.write(new_content)
                self._log("Đã cập nhật từ điển!", "ok")
                popup.destroy()
            except json.JSONDecodeError:
                messagebox.showerror("Lỗi Cú Pháp", "Nội dung không phải là JSON hợp lệ!", parent=popup)

        tk.Button(popup, text="💾 Lưu", bg=C["success"], fg="#ffffff", command=save_glossary).pack(pady=10)

    # ==========================================================================
    # KÍCH HOẠT QUY TRÌNH DỮ LIỆU
    # ==========================================================================
    def _build_engine_config(self) -> EngineConfig:
        """
        Hàm xử lý: Đóng gói toàn bộ các thông số do người dùng chọn trên ứng dụng.
        Đầu ra: Trả về đối tượng EngineConfig (Data Transfer Object) để nạp vào Core xử lý.
        """
        api_provider = self.var_api_provider.get()
        model_choice = self.var_api_model.get()
        api_key = self.var_api_key.get().strip()
        
        if api_key == "Không cần API cho Local" or api_key == "":
            api_key = "lm-studio" 

        if api_key:
            os.environ["GROQ_API_KEY"] = api_key
            os.environ["GEMINI_API_KEY"] = api_key

        model_id = ""
        if api_provider == "Groq" and model_choice in GROQ_MODELS:
            model_id = GROQ_MODELS[model_choice]
        elif api_provider == "Gemini" and model_choice in GEMINI_MODELS:
            model_id = GEMINI_MODELS[model_choice]
        elif api_provider == "Local" and model_choice in LOCAL_MODELS:
            model_id = LOCAL_MODELS[model_choice]
        elif api_provider == "Anthropic" and model_choice in ANTHROPIC_MODELS:
            model_id = ANTHROPIC_MODELS[model_choice]
            
        src_lang_name = self.var_src_lang.get()
        dst_lang_name = self.var_dst_lang.get()

        target_lang_code_preview = WHISPER_LANGUAGE_MAP.get(dst_lang_name, None)
        src_lang_code_preview = WHISPER_LANGUAGE_MAP.get(src_lang_name, None)

        return EngineConfig(
            model_size=self.var_model.get(),
            src_lang_code=src_lang_code_preview,
            target_lang_code=target_lang_code_preview,
            api_provider=api_provider,
            api_model_id=model_id,
            api_key=api_key,
            content_style=self.var_content_style.get(),
            output_format=self.var_output_format.get(),
        )

    def _start(self) -> None:
        """Hàm kích hoạt: Bấm chạy và phân luồng tạo Thread (luồng chạy nền) để không làm đơ giao diện"""
        if self._busy or not self.selected_file: return
        self._busy = True
        self.btn_run.config(state="disabled", text="⏳  Đang xử lý ...")
        self._set_progress(0)
        threading.Thread(target=self._run_engine, daemon=True).start()

    def _run_engine(self) -> None:
        """
        Hàm xử lý nền (Chạy trên Thread ẩn): Thực thi toàn bộ quy trình dịch, nhận callback kết quả
        từ hệ thống lõi để in ra giao diện. Không làm khóa chuột của người dùng.
        """
        try:
            cfg = self._build_engine_config()

            def progress_cb(message: str, level: str = "info") -> None:
                self.after(0, self._log, message, level if level != "info" else None)

            engine = SubtitleEngine(cfg, progress_cb=progress_cb)
            result = engine.run(self.selected_file)

            if result.success:
                self.after(0, self._set_progress, 100)
                self.after(0, self._log, f"Hoàn tất! Đã lưu: {result.srt_path}", "ok")
                if result.video_path:
                    self.after(0, self._log, f"Video hardsub: {result.video_path}", "ok")
            else:
                self.after(0, self._set_progress, 0)
                self.after(0, self._log, result.error or "Quy trình thất bại không rõ nguyên nhân.", "err")

        except Exception as err:
            self.after(0, self._log, str(err), "err")
        finally:
            self._busy = False
            self.after(0, lambda: self.btn_run.config(state="normal", text="▶ Chạy"))


if __name__ == "__main__":
    app = SubtitleAppUI()
    app.mainloop()