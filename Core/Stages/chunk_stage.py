import re
from typing import Any, Dict, List
import logging

logger = logging.getLogger(__name__)

def safe_float(val, default=0.0):
    try: return float(val)
    except Exception: return default

def semantic_chunking(raw_segments: List[Dict[str, Any]], 
                      max_gap: float = 0.5,     
                      max_chars: int = 80,      
                      max_dur: float = 7.0) -> List[Dict[str, Any]]: 
    """
    Hàm xử lý: Gom nhóm các từ đơn lẻ thành từng dòng phụ đề hoàn chỉnh.
    Giải quyết vấn đề: Tối ưu hóa việc hiển thị chữ trên màn hình dựa vào ngữ pháp, thời gian nghỉ và độ dài ký tự để người xem dễ đọc nhất.
    - Tham số đầu vào:
      + raw_segments: Dữ liệu thô chứa thông tin từng từ và thời gian do máy quét trả về.
      + max_gap: Khoảng thời gian im lặng tối đa (giây) được phép tồn tại trước khi ép ngắt sang câu phụ đề mới.
      + max_chars: Số ký tự tối đa trên một dòng để tránh tràn viền màn hình.
      + max_dur: Thời gian tối đa (giây) một dòng phụ đề được phép hiển thị để tránh bị treo cứng màn hình.
    - Đầu ra: Danh sách các dòng phụ đề đã được phân đoạn hợp lý.
    """
    # all_words: Danh sách phẳng trải dài chứa toàn bộ các từ vựng đơn lẻ trong toàn video
    all_words = []
    
    for seg in raw_segments:
        if 'words' in seg and seg['words']:
            # w: Biến đại diện cho từng đối tượng từ vựng cụ thể
            for w in seg['words']:
                # s_t, e_t: Mốc thời gian bắt đầu và kết thúc của một từ (start_time, end_time)
                s_t = safe_float(w.get('start', -1))
                e_t = safe_float(w.get('end', -1))
                # word_clean: Từ vựng đã được xóa bỏ khoảng trắng và ký tự xuống dòng thừa
                word_clean = w.get('word', '').strip().replace('\n', ' ')
                
                if word_clean and s_t >= 0 and e_t >= 0:
                    all_words.append({'start': s_t, 'end': e_t, 'word': word_clean})
        else:
            # seg_start, seg_end: Cặp thời gian fallback trường hợp hệ thống không chia được từng từ
            seg_start = safe_float(seg.get('start', 0.0))
            seg_end = safe_float(seg.get('end', seg_start + 1.0))
            # text: Văn bản nguyên khối
            text = seg.get('text', '').strip()
            if text:
                all_words.append({'start': seg_start, 'end': seg_end, 'word': text})

    if not all_words: return []
    
    all_words.sort(key=lambda x: x['start'])

    # blocks: Mảng chứa kết quả đầu ra cuối cùng (các câu phụ đề hoàn chỉnh)
    blocks = []
    # cur_words: Ngăn xếp tạm thời để dồn các từ vựng lẻ lại với nhau cho tới khi thỏa mãn điều kiện ngắt câu
    cur_words = []
    
    # strong_punct_re: Biểu thức chính quy quét các dấu ngắt câu mạnh (chấm, chấm hỏi, chấm than)
    strong_punct_re = re.compile(r"[.!?。！？]+\s*$")
    # weak_punct_re: Biểu thức chính quy quét các dấu ngắt câu nhẹ (dấu phẩy, v.v...)
    weak_punct_re = re.compile(r"[,،、]+\s*$")

    def flush_block():
        """Đóng gói khối từ vựng hiện tại trong ngăn xếp thành một dòng phụ đề."""
        if not cur_words: return
        start_t = cur_words[0]['start']
        end_t = cur_words[-1]['end'] + 0.1 
        text = " ".join([w['word'] for w in cur_words]).strip()
        if text:
            blocks.append({"Start_time": start_t, "End_time": end_t, "Original_Text": text})
        cur_words.clear()

    for i, w in enumerate(all_words):
        if not cur_words:
            cur_words.append(w)
            continue
            
        # prev_w: Truy xuất từ vựng vừa được thêm vào ngăn xếp trước đó để tính toán độ trễ
        prev_w = cur_words[-1]
        # gap: Độ lệch thời gian giữa từ hiện tại và từ liền trước
        gap = w['start'] - prev_w['end']
        
        # current_text: Câu văn bản thô được ghép từ các từ hiện có trong ngăn xếp
        current_text = " ".join([cw['word'] for cw in cur_words])
        # current_dur: Tổng thời gian hiển thị thực tế của đoạn văn hiện có trong ngăn xếp
        current_dur = w['end'] - cur_words[0]['start']
        
        # has_strong_punct, has_weak_punct: Cờ luận lý kiểm tra xem từ liền trước có mang dấu chấm/phẩy hay không
        has_strong_punct = bool(strong_punct_re.search(prev_w['word']))
        has_weak_punct = bool(weak_punct_re.search(prev_w['word']))

        if gap >= max_gap and len(current_text) > 10:
            flush_block()
        elif has_strong_punct:
            flush_block()
        elif has_weak_punct and gap >= 0.2:
            flush_block()
        elif len(current_text) + len(w['word']) > max_chars or current_dur > max_dur:
            flush_block()

        cur_words.append(w)

    flush_block()
    
    return blocks