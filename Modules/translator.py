import os
import time
import re
import json
import logging
import copy
from deep_translator import GoogleTranslator
from typing import Any, Dict, List
from openai import OpenAI
import google.generativeai as genai

logger = logging.getLogger(__name__)

def _extract_json(text: str) -> Any:
    """
    Hàm xử lý: Bóc tách đối tượng JSON hợp lệ từ một khối văn bản bất kỳ.
    Giải quyết vấn đề: Lọc bỏ các dấu thừa (như ```json) để trả về đúng cấu trúc Dictionary/List.
    - Tham số đầu vào: text (str) - Văn bản thô đầu vào.
    - Đầu ra: Any - Cấu trúc dữ liệu đã phân tích, hoặc None nếu lỗi cú pháp.
    """
    # cleaned: Văn bản đã được xóa bỏ các thẻ format đánh dấu
    cleaned = re.sub(r"```json|```", "", text).strip()
    try: return json.loads(cleaned)
    except Exception: pass

    # open_ch, close_ch: Cặp ký hiệu định hình cho một mảng hoặc chuỗi JSON ({}, [])
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        # start: Vị trí index bắt đầu của khối ngoặc đầu tiên
        start = cleaned.find(open_ch)
        if start == -1: continue
        # depth: Bộ đếm theo dõi độ lồng sâu của các cặp ngoặc
        depth = 0
        # in_str: Cờ nhận biết con trỏ đang quét bên trong một giá trị chuỗi (text)
        in_str = False
        # escape: Cờ xác định ký tự hiện tại là ký tự thoát đặc biệt (escape backslash)
        escape = False

        # i: Con trỏ duyệt từng ký tự một trong chuỗi
        for i in range(start, len(cleaned)):
            # ch: Ký tự đang được quét hiện tại
            ch = cleaned[i]
            if in_str:
                if escape: escape = False
                elif ch == "\\": escape = True
                elif ch == '"': in_str = False
                continue
            if ch == '"':
                in_str = True
                continue
            if ch == open_ch: depth += 1
            elif ch == close_ch:
                depth -= 1
                if depth == 0:
                    # span: Chuỗi con trích xuất thành công chứa JSON thô
                    span = cleaned[start : i + 1]
                    try: return json.loads(span)
                    except Exception: break
    return None

class LLMProcessor:
    def __init__(self, provider: str = "DeepSeek", model_name: str = "deepseek-chat", api_key: str | None = None, glossary_path: str = "glossary.json"):
        # provider: Tên nhà cung cấp dịch vụ máy chủ API
        self.provider = provider
        # model_name: Tên định danh của mô hình sẽ xử lý ngôn ngữ
        self.model_name = model_name
        # glossary: Từ điển tham chiếu bộ nhớ để dịch chính xác các từ đặc thù
        self.glossary = self._load_glossary(glossary_path)
        # is_gemini: Cờ báo hiệu quy trình cần dùng thư viện genai riêng biệt
        self.is_gemini = False

        if provider == "Groq":
            # client: Phiên giao tiếp HTTP duy trì với máy chủ xử lý
            self.client = OpenAI(api_key=api_key, base_url="[https://api.groq.com/openai/v1](https://api.groq.com/openai/v1)")
        elif provider == "Local":
            self.client = OpenAI(api_key="lm-studio", base_url="http://localhost:1234/v1")
        elif provider == "Gemini":
            genai.configure(api_key=api_key)
            self.client = genai.GenerativeModel(self.model_name)
            self.is_gemini = True
        else:
            self.client = OpenAI(api_key=api_key)

    def _load_glossary(self, path: str) -> Dict[str, Any]:
        """
        Hàm xử lý: Đọc và tải tệp từ vựng dạng JSON.
        Giải quyết vấn đề: Cung cấp dữ liệu vốn từ chuẩn cho quá trình xử lý dịch thuật.
        - Tham số đầu vào: path (str) - Đường dẫn đến file.
        - Đầu ra: Dict - Bộ từ điển key-value.
        """
        if not os.path.exists(path): return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                # data: Dữ liệu tải lên từ ổ cứng
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception: return {}

    def _create_semantic_chunks(self, raw_transcript: List[Dict[str, Any]], target_lines=25, max_lines=40):
        """
        Hàm xử lý: Nhóm các câu hội thoại rời rạc thành từng khối có độ dài vừa phải.
        Giải quyết vấn đề: Tránh tràn bộ nhớ xử lý văn bản dài, đồng thời không cắt đứt câu giữa chừng.
        - Tham số đầu vào: 
          + raw_transcript: Danh sách dòng phụ đề gốc.
          + target_lines/max_lines: Hạn mức số lượng dòng dự kiến và tối đa.
        - Đầu ra: List[List] - Mảng chứa các cụm phụ đề.
        """
        # chunks: Mảng hai chiều chứa danh sách các cụm đoạn văn
        chunks = []
        # current_chunk: Khối văn bản lưu trữ tạm đang được gom dồn
        current_chunk = []
        
        for i, item in enumerate(raw_transcript):
            current_chunk.append(item)
            if len(current_chunk) >= target_lines:
                # text: Nội dung chữ cần được kiểm tra ngữ pháp kết câu
                text = str(item.get('Original_Text', '')).strip()
                # has_end_punct: Cờ kiểm tra tính kết thúc của câu bằng các dấu ngắt chuẩn
                has_end_punct = text.endswith(('.', '?', '!', '。', '？', '！'))
                
                # gap: Khoảng lặng thời gian giữa 2 câu nói liên tiếp (s)
                gap = 0.0
                if i + 1 < len(raw_transcript):
                    try:
                        # curr_end, next_start: Mốc thời gian đối chiếu chuyển cảnh
                        curr_end = float(item.get('End_time', 0))
                        next_start = float(raw_transcript[i+1].get('Start_time', 0))
                        gap = next_start - curr_end
                    except ValueError: pass
                
                if has_end_punct or gap > 1.5 or len(current_chunk) >= max_lines:
                    chunks.append(current_chunk)
                    current_chunk = []
                    
        if current_chunk: 
            chunks.append(current_chunk)
            
        return chunks

    def _generate_global_context(self, raw_transcript: List[Dict[str, Any]], src_name: str, target_name: str) -> str:
        """
        Hàm xử lý: Quét nội dung để trích xuất cốt truyện và cấu trúc ngữ pháp.
        Giải quyết vấn đề: Cung cấp góc nhìn toàn cảnh về đại từ nhân xưng và hoàn cảnh để dịch chính xác.
        - Tham số: raw_transcript, src_name, target_name.
        - Đầu ra: str - Chuỗi JSON biểu diễn ngữ cảnh và từ điển.
        """
        # full_text: Toàn bộ phụ đề được gộp lại thành đoạn văn bản dài
        full_text = "\n".join([str(item.get('Original_Text', '')).strip() for item in raw_transcript if item.get('Original_Text')])
        # text_to_scan: Đoạn cắt đầu tiên (giới hạn dung lượng) đưa vào máy chủ xử lý
        text_to_scan = full_text[:15000] 

        # system_prompt: Tập lệnh chỉ dẫn cốt lõi truyền tới mô hình
        system_prompt = f"""Process the {src_name} text and extract key information in {target_name.upper()}.
OUTPUT STRICTLY IN JSON FORMAT:
{{
    "summary": "Main plot summary.",
    "characters": "List of characters.",
    "glossary": "Difficult terms."
}}"""
        try:
            if self.is_gemini:
                # prompt: Tổ hợp cấu trúc truyền lên máy chủ
                prompt = f"{system_prompt}\n\nText:\n{text_to_scan}"
                # res: Đối tượng kết quả trả về từ API
                res = self.client.generate_content(prompt, request_options={"timeout": 60})
                # response_text: Dữ liệu văn bản nguyên bản trong kết quả
                response_text = res.text
            else:
                res = self.client.chat.completions.create(
                    messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": text_to_scan}],
                    model=self.model_name, temperature=0.2, max_tokens=1000, timeout=60
                )
                response_text = res.choices[0].message.content.strip()

            # parsed: Biến giữ kết quả sau khi làm sạch và ép sang JSON chuẩn
            parsed = _extract_json(response_text)
            if isinstance(parsed, dict):
                return json.dumps(parsed, ensure_ascii=False, indent=2)
            return "{}"
        except Exception:
            return "{}"

    def correct_transcript(self, raw_transcript: List[Dict[str, Any]], src_lang: str = "Auto Detect", target_lang: str = "vi", style: str = "Tổng Quát"):
        """
        Hàm xử lý: Biên dịch trực tiếp hệ thống phụ đề.
        Giải quyết vấn đề: Dịch đúng ngữ cảnh và thời gian từng dòng phụ đề, bảo toàn tính đồng bộ.
        - Tham số: Mảng phụ đề gốc, cấu hình ngôn ngữ và văn phong.
        - Đầu ra: List[Dict] - Mảng phụ đề đã hoàn tất dịch thuật.
        """
        chunks = self._create_semantic_chunks(raw_transcript, max_lines=30)
        # final_corrected: Danh sách tập hợp kết quả cuối cùng tích lũy qua từng vòng lặp
        final_corrected: List[Dict[str, Any]] = []
        # glossary_str: Chuỗi JSON lưu vết từ điển tra cứu
        glossary_str = json.dumps(self.glossary, ensure_ascii=False)
        # max_retries: Số lần thử tải lại mạng tối đa nếu hệ thống lỗi
        max_retries = 3

        # iso_to_name: Bảng đối chiếu mã vùng ngôn ngữ (ISO code) thành ngôn ngữ thuần
        iso_to_name = {
            "en": "English", "vi": "Vietnamese", "ja": "Japanese", "ko": "Korean", "zh": "Chinese", "ru": "Russian", "fr": "French", "es": "Spanish"
        }
        
        target_name = iso_to_name.get(target_lang, f"language code {target_lang}")
        src_name = iso_to_name.get(src_lang, "Auto-detected language")
        # global_context: Bộ thông tin nền móng thu được từ hàm quét tổng thể
        global_context = self._generate_global_context(raw_transcript, src_name, target_name)

        # style_prompts: Bảng lưu cấu hình phong cách giao tiếp
        style_prompts = {
            "Tổng Quát": "Translate naturally, standard phrasing.",
            "Vui nhộn": "Use youthful, energetic language.",
            "Nghiêm túc": "Use formal, professional language.",
            "Học thuật": "Translate technical terms accurately.",
            "Phim ảnh": "Use natural spoken language."
        }
        # style_instruction: Dòng lệnh phong cách được chọn cuối cùng
        style_instruction = style_prompts.get(style, style_prompts["Tổng Quát"])

        for i, chunk in enumerate(chunks):
            # raw_text_chunk: Một đoạn văn chứa đủ lượng câu quy định truyền đi
            raw_text_chunk = "\n".join([f"[{idx}] {item.get('Original_Text','')}" for idx, item in enumerate(chunk)])
            system_prompt = f"""CONTEXT: {global_context}
GLOSSARY: {glossary_str}
Task: TRANSLATE {len(chunk)} sentences from {src_name} to {target_name}.
STYLE: {style_instruction}
CONSTRAINTS: You must return exactly {len(chunk)} translated sentences in JSON array:
[ {{"id": 0, "translated": "text"}}, ... ]"""

            for attempt in range(1, max_retries + 1):
                try:
                    if self.is_gemini:
                        prompt = f"{system_prompt}\n\nText:\n{raw_text_chunk}"
                        res = self.client.generate_content(prompt, request_options={"timeout": 60})
                        response_text = res.text
                    else:
                        res = self.client.chat.completions.create(
                            messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": raw_text_chunk}],
                            model=self.model_name, temperature=0.3, max_tokens=4000, timeout=60
                        )
                        response_text = res.choices[0].message.content.strip()

                    parsed = _extract_json(response_text)
                    if not isinstance(parsed, list): raise ValueError()
                    
                    # temp_chunk: Bản sao khối dữ liệu đang xử lý để thay đổi an toàn
                    temp_chunk = copy.deepcopy(chunk)
                    # success_count: Biến ghi nhận tiến độ dòng dịch khớp định dạng
                    success_count = 0

                    for item in parsed:
                        if not isinstance(item, dict) or "id" not in item: continue
                        # idx_val: Giá trị thứ tự dòng trích xuất từ phản hồi máy chủ
                        idx_val = item.get("id")
                        idx = int(idx_val) if str(idx_val).isdigit() else -1

                        if 0 <= idx < len(temp_chunk):
                            # final_text: Bản ghi câu dịch hoàn chỉnh
                            final_text = item.get("translated") or item.get("vi") or item.get("target", "")
                            if final_text: 
                                temp_chunk[idx]["Original_Text"] = str(final_text).strip().replace('\n', ' ')
                                success_count += 1
                    
                    if success_count < len(chunk) * 0.8: raise ValueError()
                    chunk[:] = temp_chunk
                    break

                except Exception:
                    time.sleep(3 * attempt)

            final_corrected.extend(chunk)

        return final_corrected

    def export_to_srt(self, transcript: List[Dict[str, Any]], output_path: str = "output.srt"):
        """
        Hàm xử lý: Ghi cấu trúc mảng Python thành tệp SubRip Text chuẩn (.srt).
        Giải quyết vấn đề: Xuất dữ liệu phụ đề thành file để ứng dụng xem video sử dụng.
        - Tham số: transcript (mảng phụ đề), output_path (nơi lưu).
        - Đầu ra: Không có (ghi file trực tiếp).
        """
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        # prev_end: Biến nhớ mốc thời gian kết thúc của dòng phụ đề liền trước để chống đè lấp
        prev_end = 0.0 
        
        with open(output_path, "w", encoding="utf-8") as f:
            for idx, item in enumerate(transcript, 1):
                # start, end: Thời gian bắt đầu và kết thúc của một dòng phụ đề
                start = float(item.get('Start_time', 0.0))
                end = float(item.get('End_time', 0.0))
                
                if end - start < 1.0: end = start + 1.0
                if start < prev_end:
                    start = prev_end + 0.05
                    if end <= start: end = start + 1.0
                
                prev_end = end 
                text = str(item.get('Original_Text', '')).strip()
                f.write(f"{idx}\n{self._fmt(start)} --> {self._fmt(end)}\n{text}\n\n")

    def _fmt(self, s: float) -> str:
        """Định dạng số thập phân thành khung thời gian HH:MM:SS,ms chuẩn SRT"""
        # h, m, sec: Các giá trị giờ, phút, giây tương ứng
        h, m, sec = int(s // 3600), int((s % 3600) // 60), float(s) % 60
        return f"{h:02d}:{m:02d}:{sec:06.3f}".replace(".", ",")

    def translate_with_nmt(self, corrected_transcript: List[Dict[str, Any]], target_lang_code: str = "en") -> List[Dict[str, Any]]:
        """Dịch máy dự phòng (Google Translate) khi các bộ não trên lỗi."""
        try:
            # translator: Trình điều khiển kết nối thư viện tra cứu Google Translate
            translator = GoogleTranslator(source='auto', target=target_lang_code)
        except Exception:
            return corrected_transcript

        # final_translated: Mảng dự phòng chứa đầu ra
        final_translated = []
        for item in corrected_transcript:
            # clean_text: Dữ liệu gốc đã được tước bỏ các khoảng trắng dư
            clean_text = str(item.get("Original_Text", "")).strip()
            if not clean_text:
                final_translated.append(item)
                continue
            
            # success: Cờ nhận biết trạng thái kết nối và dịch hoàn tất
            success = False
            for attempt in range(3):
                try:
                    # translated_text: Kết quả hoàn thiện trả về
                    translated_text = translator.translate(clean_text)
                    item["Original_Text"] = translated_text
                    success = True
                    time.sleep(0.6)
                    break
                except Exception:
                    time.sleep(2)
                
            final_translated.append(item)
            
        return final_translated

    def merge_fast_subtitles(self, transcript: List[Dict[str, Any]], max_cps: int = 22, max_dur: float = 6.0) -> List[Dict[str, Any]]:
        """
        Hàm xử lý: Gộp các câu ngắn và nhanh liền nhau lại.
        Giải quyết vấn đề: Tránh tình trạng phụ đề nhấp nháy liên tục do nói quá nhanh, làm mỏi mắt người xem.
        - Tham số: max_cps (tốc độ đọc), max_dur (thời gian lưu trữ giới hạn trên màn hình).
        - Đầu ra: List[Dict] cấu trúc mảng đã tối ưu phân dòng.
        """
        if not transcript: return []
            
        # merged: Danh sách phụ đề sau khi thực hiện việc kết dính
        merged = []
        # current: Đối tượng phụ đề đang chờ để xem có thể gắn với câu tiếp theo hay không
        current = transcript[0].copy()
        
        for next_item in transcript[1:]:
            # duration: Độ dài tồn tại trên màn hình của câu phụ đề (s)
            duration = current['End_time'] - current['Start_time']
            # char_count: Đếm số lượng ký tự trên một dòng
            char_count = len(current['Original_Text'])
            # cps: Characters Per Second - Tốc độ đọc ký tự trên mỗi giây
            cps = char_count / duration if duration > 0.1 else float('inf')
            # gap: Quãng lặng giữa hai câu kế cận
            gap = next_item['Start_time'] - current['End_time']
            # new_total_duration: Khoảng thời gian tổng ước tính nếu quyết định nối khối này
            new_total_duration = next_item['End_time'] - current['Start_time']
            
            if (cps > max_cps or duration < 1.5) and gap < 1.0 and new_total_duration <= max_dur:
                current['Original_Text'] += " " + next_item['Original_Text']
                current['End_time'] = next_item['End_time']
            else:
                merged.append(current)
                current = next_item.copy()
                
        merged.append(current)
        return merged