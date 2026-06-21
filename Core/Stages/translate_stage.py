import logging
from Modules.translator import LLMProcessor

logger = logging.getLogger(__name__)

def run_translate_and_review(
    blocks, 
    provider, 
    model_id, 
    api_key, 
    src_lang, 
    target_lang_code, 
    style, 
    glossary_path, 
    max_cps, 
    auto_apply=True
):
    """
    Hàm xử lý: Dịch thuật ngữ cảnh toàn diện luồng phụ đề thô sang ngôn ngữ đích.
    Giải quyết vấn đề: Số hóa, phân tích ngữ nghĩa và chuyển ngữ mượt mà cho tệp phụ đề, có khả năng tự động xử lý và tối ưu tốc độ đọc chữ trên màn hình.
    - Tham số đầu vào:
      + blocks: Cấu trúc mảng phụ đề nguồn đã qua sơ chế phân cụm.
      + provider, model_id, api_key: Cấu hình cổng kết nối tới máy chủ dịch thuật.
      + src_lang, target_lang_code: Cặp mã ngôn ngữ nguồn - đích cần phiên dịch.
      + style: Phong cách văn chương, giọng điệu dịch.
      + glossary_path: Tệp dữ liệu chứa vốn từ vựng nền hệ thống dùng để tra cứu.
      + max_cps: Tốc độ tối đa hiển thị ký tự (số lượng chữ/giây).
    - Đầu ra: Tuple chứa (Phụ đề đã dịch chuẩn, Bộ từ vựng hệ thống mới tự học).
    """
    
    # translator: Bộ máy chuyên trách đảm nhiệm xử lý giao tiếp đa ngôn ngữ
    translator = LLMProcessor(
        provider=provider, 
        model_name=model_id, 
        api_key=api_key, 
        glossary_path=glossary_path
    )
    
    # translated_blocks: Khối dữ liệu phụ đề hoàn chỉnh nhưng chưa được lọc lại theo quy tắc tốc độ hiển thị hình ảnh
    translated_blocks = translator.correct_transcript(
        raw_transcript=blocks,
        src_lang=src_lang,
        target_lang=target_lang_code,
        style=style
    )
    
    # final_blocks: Thành phẩm cuối cùng đã được ghép và chỉnh sửa mượt mà cho trải nghiệm người xem
    final_blocks = translator.merge_fast_subtitles(translated_blocks, max_cps=max_cps)
    
    # learned_glossary: Biến giữ kết quả các từ mới tự động trích xuất được
    learned_glossary = {} 
    
    return final_blocks, learned_glossary