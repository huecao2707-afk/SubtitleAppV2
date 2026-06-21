import re
from typing import Any, Dict, List
import logging

logger = logging.getLogger(__name__)

def safe_float(val, default=0.0):
    try: return float(val)
    except Exception: return default

def semantic_chunking(raw_segments: List[Dict[str, Any]], 
                      max_gap: float = 0.5,     # Khoảng lặng tối đa để ngắt câu (0.5 giây)
                      max_chars: int = 80,      # Giới hạn ký tự tối đa (chống tràn màn hình)
                      max_dur: float = 7.0) -> List[Dict[str, Any]]: # Giới hạn thời gian (chống sub hiện quá lâu)
    """
    Thuật toán phân mảnh phụ đề theo ngữ nghĩa và khoảng lặng.
    """
    all_words = []
    
    # 1. Trải phẳng toàn bộ dữ liệu thành một danh sách các từ (Word-level)
    for seg in raw_segments:
        if 'words' in seg and seg['words']:
            for w in seg['words']:
                s_t = safe_float(w.get('start', -1))
                e_t = safe_float(w.get('end', -1))
                word_clean = w.get('word', '').strip().replace('\n', ' ')
                # Bỏ qua các từ bị WhisperX nhận diện thiếu thời gian
                if word_clean and s_t >= 0 and e_t >= 0:
                    all_words.append({'start': s_t, 'end': e_t, 'word': word_clean})
        else:
            # Fallback nếu Whisper không có alignment
            seg_start = safe_float(seg.get('start', 0.0))
            seg_end = safe_float(seg.get('end', seg_start + 1.0))
            text = seg.get('text', '').strip()
            if text:
                all_words.append({'start': seg_start, 'end': seg_end, 'word': text})

    if not all_words: return []
    
    # Đảm bảo thứ tự thời gian luôn tuyến tính
    all_words.sort(key=lambda x: x['start'])

    blocks = []
    cur_words = []
    
    # Regex nhận diện dấu câu kết thúc (chấm, hỏi, than, hoặc dấu phẩy đi kèm khoảng lặng)
    strong_punct_re = re.compile(r"[.!?。！？]+\s*$")
    weak_punct_re = re.compile(r"[,،、]+\s*$")

    def flush_block():
        """Đóng gói khối từ vựng hiện tại thành một dòng phụ đề."""
        if not cur_words: return
        start_t = cur_words[0]['start']
        end_t = cur_words[-1]['end'] + 0.1 # Cộng thêm 0.1s đuôi để sub không tắt quá gắt
        text = " ".join([w['word'] for w in cur_words]).strip()
        if text:
            blocks.append({"Start_time": start_t, "End_time": end_t, "Original_Text": text})
        cur_words.clear()

    for i, w in enumerate(all_words):
        if not cur_words:
            cur_words.append(w)
            continue
            
        prev_w = cur_words[-1]
        gap = w['start'] - prev_w['end']
        
        # Đánh giá các điều kiện hiện tại của khối
        current_text = " ".join([cw['word'] for cw in cur_words])
        current_dur = w['end'] - cur_words[0]['start']
        
        has_strong_punct = bool(strong_punct_re.search(prev_w['word']))
        has_weak_punct = bool(weak_punct_re.search(prev_w['word']))

        # -------------------------------------------------------------
        # LOGIC NGẮT CÂU (CHUNKING RULES)
        # -------------------------------------------------------------
        # Rule 1: Ngắt nếu khoảng lặng đủ lớn (> max_gap) VÀ khối hiện tại đã có ý nghĩa (không quá ngắn)
        if gap >= max_gap and len(current_text) > 10:
            flush_block()
            
        # Rule 2: Ngắt nếu gặp dấu câu kết thúc rõ ràng (chấm, chấm hỏi)
        elif has_strong_punct:
            flush_block()
            
        # Rule 3: Dấu phẩy + Khoảng lặng nhẹ (0.2s) -> Nghỉ lấy hơi rõ ràng -> Ngắt
        elif has_weak_punct and gap >= 0.2:
            flush_block()
            
        # Rule 4: Chống tràn (Bảo vệ dự phòng) - Nếu quá dài hoặc quá lâu, buộc phải ngắt
        elif len(current_text) + len(w['word']) > max_chars or current_dur > max_dur:
            flush_block()

        # Đưa từ hiện tại vào khối tiếp theo
        cur_words.append(w)

    # Đóng gói những từ còn sót lại cuối cùng
    flush_block()
    
    return blocks