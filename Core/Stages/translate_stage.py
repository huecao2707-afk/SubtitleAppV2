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
    Kịch bản mới: Giao toàn quyền cho Siêu Dịch Giả (2 Agents) xử lý ngầm.
    Không còn hiện Popup, không còn Google Translate.
    """
    logger.info("--- [STAGE 4 & 5] KHỞI ĐỘNG SIÊU DỊCH GIẢ AI (2 AGENTS) ---")
    
    # 1. Khởi tạo LLM Processor
    translator = LLMProcessor(
        provider=provider, 
        model_name=model_id, 
        api_key=api_key, 
        glossary_path=glossary_path
    )
    
    # 2. Chạy quy trình 2 Nhân viên (Tự đọc lướt lấy ngữ cảnh -> Tự chia khối 30 câu -> Tự Dịch)
    logger.info("AI đang phân tích ngữ cảnh và dịch thuật...")
    translated_blocks = translator.correct_transcript(
        raw_transcript=blocks,
        src_lang=src_lang,
        target_lang=target_lang_code,
        style=style
    )
    
    # 3. Tối ưu thời lượng hiển thị (Chống sub nhấp nháy quá nhanh làm mỏi mắt)
    logger.info("Đang tối ưu thời lượng hiển thị (CPS)...")
    final_blocks = translator.merge_fast_subtitles(translated_blocks, max_cps=max_cps)
    
    # Do quá trình này đã tự động hóa ngầm, không còn trả về từ vựng thủ công nữa
    learned_glossary = {} 
    
    return final_blocks, learned_glossary