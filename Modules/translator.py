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
    if not text: return None
    cleaned = re.sub(r"```json|```", "", text).strip()
    try: return json.loads(cleaned)
    except Exception: pass

    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start = cleaned.find(open_ch)
        if start == -1: continue
        depth = 0
        in_str = False
        escape = False

        for i in range(start, len(cleaned)):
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
                    span = cleaned[start : i + 1]
                    try: return json.loads(span)
                    except Exception: break
    return None

class LLMProcessor:
    def __init__(self, provider: str = "DeepSeek", model_name: str = "deepseek-chat", api_key: str | None = None, glossary_path: str = "glossary.json"):
        self.provider = provider
        self.model_name = model_name
        self.glossary = self._load_glossary(glossary_path)
        self.is_gemini = False

        if provider == "Groq":
            self.client = OpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1")
        elif provider == "Local":
            self.client = OpenAI(api_key="lm-studio", base_url="http://localhost:1234/v1")
        elif provider == "Gemini":
            genai.configure(api_key=api_key)
            self.client = genai.GenerativeModel(self.model_name)
            self.is_gemini = True
        else: # OpenAI mặc định
            self.client = OpenAI(api_key=api_key)

        logger.info(f"--- [Module C] Khởi tạo LLM ({provider} - Model: {model_name}) ---")

    def _load_glossary(self, path: str) -> Dict[str, Any]:
        if not os.path.exists(path): return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception: return {}

    def _create_semantic_chunks(self, raw_transcript: List[Dict[str, Any]], target_lines=25, max_lines=40):
        """
        [NÂNG CẤP SCENE-SENSITIVE]: Thuật toán chia khối thông minh mô phỏng OpenLrc.
        Không cắt cứng ở số 30, mà linh hoạt tìm điểm kết thúc cảnh quay hoặc đoạn hội thoại.
        """
        chunks, current_chunk = [], []
        
        for i, item in enumerate(raw_transcript):
            current_chunk.append(item)
            
            # Chỉ bắt đầu rình rập tìm điểm cắt khi khối đã gom đủ lớn (đạt target_lines)
            if len(current_chunk) >= target_lines:
                text = str(item.get('Original_Text', '')).strip()
                
                # 1. Kiểm tra dấu câu: Dòng này có kết thúc trọn vẹn một câu không?
                has_end_punct = text.endswith(('.', '?', '!', '。', '？', '！'))
                
                # 2. Kiểm tra khoảng lặng (Scene Shift): Tìm khoảng cách thời gian với câu tiếp theo
                gap = 0.0
                if i + 1 < len(raw_transcript):
                    try:
                        curr_end = float(item.get('End_time', 0))
                        next_start = float(raw_transcript[i+1].get('Start_time', 0))
                        gap = next_start - curr_end
                    except ValueError:
                        pass
                
                # 3. QUYẾT ĐỊNH CẮT (SCENE CUT):
                # Cắt nếu đã hết câu HOẶC khoảng lặng > 1.5s (Chuyển cảnh) HOẶC đã dồn quá nhiều (max_lines)
                if has_end_punct or gap > 1.5 or len(current_chunk) >= max_lines:
                    chunks.append(current_chunk)
                    current_chunk = []
                    
        # Gom nốt những câu còn rớt lại ở cuối video
        if current_chunk: 
            chunks.append(current_chunk)
            
        return chunks

    # =========================================================================
    # NHÂN VIÊN 1: PRE-SCAN AGENT (Đọc lướt, Tóm tắt & Trích xuất nhân vật)
    # =========================================================================
    def _generate_global_context(self, raw_transcript: List[Dict[str, Any]], src_name: str, target_name: str) -> str:
        print("\n=> [Nhân viên 1] Đang đọc lướt video để tóm tắt...")
        full_text = "\n".join([str(item.get('Original_Text', '')).strip() for item in raw_transcript if item.get('Original_Text')])
        text_to_scan = full_text[:15000] 

        system_prompt = f"""You are an Expert Context Analyzer for video subtitles.
Read the following raw {src_name} transcript and extract key information.
YOU MUST RETURN THE RESPONSE IN {target_name.upper()}. DO NOT USE {src_name.upper()}.
OUTPUT STRICTLY IN THE FOLLOWING JSON FORMAT:
{{
    "summary": "Main plot summary of this video segment (3-5 sentences).",
    "characters": "List of characters, their genders, and relationships/pronouns used.",
    "glossary": "Difficult vocabulary, slang, or homophones to watch out for."
}}"""
        try:
            if self.is_gemini:
                prompt = f"{system_prompt}\n\nKịch bản thô:\n{text_to_scan}"
                res = self.client.generate_content(prompt, request_options={"timeout": 60})
                response_text = res.text
            else:
                res = self.client.chat.completions.create(
                    messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": text_to_scan}],
                    model=self.model_name, temperature=0.2, max_tokens=1000, timeout=60
                )
                response_text = res.choices[0].message.content.strip()

            parsed = _extract_json(response_text)
            if isinstance(parsed, dict):
                return json.dumps(parsed, ensure_ascii=False, indent=2)
            return "Không có ngữ cảnh bổ sung."
        except Exception as e:
            logger.warning(f"Lỗi khi quét ngữ cảnh toàn cục: {e}")
            return "Không có ngữ cảnh bổ sung do lỗi API."

    # =========================================================================
    # NHÂN VIÊN 2: TRANSLATOR AGENT (Dịch thuật chuyên sâu với khối 30 câu)
    # =========================================================================
    def correct_transcript(self, raw_transcript: List[Dict[str, Any]], src_lang: str = "Auto Detect", target_lang: str = "vi", style: str = "Tổng Quát"):
        print(f"[DEBUG][TRANSLATOR] received src_lang(raw) = {src_lang}")
        print(f"[DEBUG][TRANSLATOR] received target_lang(raw) = {target_lang}")

        chunks = self._create_semantic_chunks(raw_transcript, max_lines=30)
        final_corrected: List[Dict[str, Any]] = []
        glossary_str = json.dumps(self.glossary, ensure_ascii=False)
        max_retries = 3

        # Từ điển dịch ngược mã ISO sang Tên ngôn ngữ chuẩn
        ISO_TO_NAME = {
            "af": "Afrikaans", "am": "Amharic", "ar": "Arabic", "as": "Assamese", 
            "az": "Azerbaijani", "ba": "Bashkir", "be": "Belarusian", "bg": "Bulgarian", 
            "bn": "Bengali", "bo": "Tibetan", "br": "Breton", "bs": "Bosnian", 
            "ca": "Catalan", "cs": "Czech", "cy": "Welsh", "da": "Danish", 
            "de": "German", "el": "Greek", "en": "English", "es": "Spanish", 
            "et": "Estonian", "eu": "Basque", "fa": "Persian", "fi": "Finnish", 
            "fo": "Faroese", "fr": "French", "gl": "Galician", "gu": "Gujarati", 
            "ha": "Hausa", "haw": "Hawaiian", "he": "Hebrew", "hi": "Hindi", 
            "hr": "Croatian", "ht": "Haitian Creole", "hu": "Hungarian", "hy": "Armenian", 
            "id": "Indonesian", "is": "Icelandic", "it": "Italian", "ja": "Japanese", 
            "jw": "Javanese", "ka": "Georgian", "kk": "Kazakh", "km": "Khmer", 
            "kn": "Kannada", "ko": "Korean", "la": "Latin", "lb": "Luxembourgish", 
            "ln": "Lingala", "lo": "Lao", "lt": "Lithuanian", "lv": "Latvian", 
            "mg": "Malagasy", "mi": "Maori", "mk": "Macedonian", "ml": "Malayalam", 
            "mn": "Mongolian", "mr": "Marathi", "ms": "Malay", "mt": "Maltese", 
            "my": "Burmese", "ne": "Nepali", "nl": "Dutch", "nn": "Norwegian Nynorsk", 
            "no": "Norwegian", "oc": "Occitan", "pa": "Punjabi", "pl": "Polish", 
            "ps": "Pashto", "pt": "Portuguese", "ro": "Romanian", "ru": "Russian", 
            "sa": "Sanskrit", "sd": "Sindhi", "si": "Sinhala", "sk": "Slovak", 
            "sl": "Slovenian", "sn": "Shona", "so": "Somali", "sq": "Albanian", 
            "sr": "Serbian", "su": "Sundanese", "sv": "Swedish", "sw": "Swahili", 
            "ta": "Tamil", "te": "Telugu", "tg": "Tajik", "th": "Thai", "tk": "Turkmen", 
            "tl": "Tagalog", "tr": "Turkish", "tt": "Tatar", "uk": "Ukrainian", 
            "ur": "Urdu", "uz": "Uzbek", "vi": "Vietnamese", "yi": "Yiddish", 
            "yo": "Yoruba", "zh": "Chinese"
        }
        
        target_name = ISO_TO_NAME.get(target_lang, f"language code {target_lang}")
        src_name = ISO_TO_NAME.get(src_lang, "Auto-detected language")

        print(f"[DEBUG][TRANSLATOR] ISO mapped src_name = {src_name}")
        print(f"[DEBUG][TRANSLATOR] ISO mapped target_name = {target_name}")

        global_context = self._generate_global_context(raw_transcript, src_name, target_name)
        logger.info(f"Ngữ cảnh toàn cục đã thu thập:\n{global_context}")

        style_prompts = {
            "Tổng Quát": "Translate naturally, keeping the original meaning but phrasing it smoothly.",
            "Vui nhộn": "Use youthful, energetic, humorous language and slang if appropriate.",
            "Nghiêm túc": "Use formal, polite, and professional language.",
            "Học thuật": "Translate technical terms accurately. Use academic phrasing.",
            "Phim ảnh": "Use natural spoken language. Adapt pronouns (I, you, he, she) based on context perfectly. Good pacing for subtitles."
        }
        style_instruction = style_prompts.get(style, style_prompts["Tổng Quát"])

        for i, chunk in enumerate(chunks):
            raw_text_chunk = "\n".join([f"[{idx}] {item.get('Original_Text','')}" for idx, item in enumerate(chunk)])
            
            system_prompt = f"""You are "Agent 2" - an Expert Subtitle Translator.

--- GLOBAL CONTEXT (USE FOR PRONOUNS AND TONE) ---
{global_context}

--- USER GLOSSARY ---
{glossary_str}

Task: TRANSLATE the following {len(chunk)} sentences from {src_name} to {target_name}.
YOU MUST TRANSLATE 100% INTO {target_name}. DO NOT KEEP ANY {src_name} TEXT.

CORE CONSTRAINTS:
1. STRICT 1-TO-1 MAPPING: You received {len(chunk)} sentences. You MUST return EXACTLY {len(chunk)} translated sentences.
2. CONTEXT AWARENESS: Use the "Global Context" above to determine who is speaking to whom, and adjust the pronouns appropriately.
3. STYLE: {style_instruction}
4. CONCISE (CRITICAL): Subtitles must be easy to read quickly. DO NOT translate word-by-word. Translate the core meaning. Max 12-15 words per sentence.

YOU MUST RETURN A VALID JSON ARRAY EXACTLY LIKE THIS:
[
  {{"id": 0, "translated": "the translated {target_name} sentence for id 0"}},
  {{"id": 1, "translated": "the translated {target_name} sentence for id 1"}}
]"""
            last_err = None
            for attempt in range(1, max_retries + 1):
                try:
                    print(f"\n=> [Nhân viên 2] Đang dịch Chunk {i+1}/{len(chunks)} sang {target_name} (Thử lần {attempt})...")
                    
                    response_text = ""
                    if self.is_gemini:
                        # Đã sửa lại tiếng Anh hoàn toàn cho Prompt
                        prompt = f"{system_prompt}\n\nText to translate:\n{raw_text_chunk}"
                        res = self.client.generate_content(prompt, request_options={"timeout": 60})
                        try: response_text = res.text
                        except ValueError: raise ValueError("Gemini chặn nội dung.")
                    else:
                        res = self.client.chat.completions.create(
                            messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": raw_text_chunk}],
                            model=self.model_name, temperature=0.3, max_tokens=4000, timeout=60
                        )
                        response_text = res.choices[0].message.content.strip()

                    # LỆNH IN KẾT QUẢ ĐỂ KIỂM SOÁT AI
                    print(f"--- RAW OUTPUT TỪ LLM (Chunk {i+1}) ---\n{response_text[:800]}\n-------------------------------------")

                    parsed = _extract_json(response_text)
                    if not isinstance(parsed, list): raise ValueError("LLM không trả về JSON Array")
                    
                    temp_chunk = copy.deepcopy(chunk)
                    success_count = 0

                    for item in parsed:
                        if not isinstance(item, dict) or "id" not in item: continue
                        
                        idx_val = item.get("id")
                        if isinstance(idx_val, int): idx = idx_val
                        elif isinstance(idx_val, str) and idx_val.isdigit(): idx = int(idx_val)
                        else: continue 

                        if 0 <= idx < len(temp_chunk):
                            final_text = item.get("translated") or item.get("vi") or item.get("target", "")
                            if final_text: 
                                temp_chunk[idx]["Original_Text"] = str(final_text).strip().replace('\n', ' ')
                                success_count += 1
                    
                    # Nới lỏng điều kiện kiểm tra (Chỉ cần AI trả đủ 80% số câu là duyệt, tránh lỗi vòng lặp)
                    if success_count < len(chunk) * 0.8: 
                        raise ValueError(f"LLM trả thiếu quá nhiều câu ({success_count}/{len(chunk)}). Yêu cầu dịch lại.")
                    
                    chunk[:] = temp_chunk
                    last_err = None
                    break

                except Exception as e:
                    last_err = e
                    logger.warning(f"[Chunk {i+1}/{len(chunks)}] Lỗi attempt {attempt}: {e}")
                    print(f"[CẢNH BÁO] Lỗi dịch Chunk {i+1}: {e}")
                    time.sleep(3 * attempt)

            final_corrected.extend(chunk)

        return final_corrected

    def export_to_srt(self, transcript: List[Dict[str, Any]], output_path: str = "output.srt"):
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        prev_end = 0.0 
        
        with open(output_path, "w", encoding="utf-8") as f:
            for idx, item in enumerate(transcript, 1):
                start = float(item.get('Start_time', 0.0))
                end = float(item.get('End_time', 0.0))
                
                if end - start < 1.0:
                    end = start + 1.0
                
                if start < prev_end:
                    start = prev_end + 0.05
                    if end <= start:
                        end = start + 1.0
                
                prev_end = end 
                text = str(item.get('Original_Text', '')).strip()
                f.write(f"{idx}\n{self._fmt(start)} --> {self._fmt(end)}\n{text}\n\n")

    def _fmt(self, s: float) -> str:
        h, m, sec = int(s // 3600), int((s % 3600) // 60), float(s) % 60
        return f"{h:02d}:{m:02d}:{sec:06.3f}".replace(".", ",")

    def translate_with_nmt(self, corrected_transcript: List[Dict[str, Any]], target_lang_code: str = "en") -> List[Dict[str, Any]]:
        logger.info(f"--- [Module NMT] Bắt đầu dịch sang mã ngôn ngữ: {target_lang_code} ---")
        try:
            translator = GoogleTranslator(source='auto', target=target_lang_code)
        except Exception as e:
            logger.error(f"Lỗi khởi tạo NMT: {e}")
            return corrected_transcript

        final_translated = []
        for item in corrected_transcript:
            clean_text = str(item.get("Original_Text", "")).strip()
            if not clean_text:
                final_translated.append(item)
                continue
            
            success = False
            for attempt in range(3):
                try:
                    translated_text = translator.translate(clean_text)
                    if "Error 500" in translated_text or "Server Error" in translated_text:
                        raise ValueError("Bị Google chặn IP (Error 500)")
                        
                    item["Original_Text"] = translated_text
                    success = True
                    time.sleep(0.6)
                    break
                except Exception as e:
                    logger.warning(f"Lỗi Google Translate (Thử lại lần {attempt+1}/3): {e}")
                    time.sleep(2)
            
            if not success:
                logger.error(f"Thất bại khi dịch câu: {clean_text}. Giữ nguyên bản gốc.")
                
            final_translated.append(item)
            
        return final_translated

    def merge_fast_subtitles(self, transcript: List[Dict[str, Any]], max_cps: int = 22, max_dur: float = 6.0) -> List[Dict[str, Any]]:
        if not transcript: return []
            
        merged = []
        current = transcript[0].copy()
        
        for next_item in transcript[1:]:
            duration = current['End_time'] - current['Start_time']
            char_count = len(current['Original_Text'])
            cps = char_count / duration if duration > 0.1 else float('inf')
            gap = next_item['Start_time'] - current['End_time']
            new_total_duration = next_item['End_time'] - current['Start_time']
            
            if (cps > max_cps or duration < 1.5) and gap < 1.0 and new_total_duration <= max_dur:
                current['Original_Text'] += " " + next_item['Original_Text']
                current['End_time'] = next_item['End_time']
            else:
                merged.append(current)
                current = next_item.copy()
                
        merged.append(current)
        return merged