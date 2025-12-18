from itertools import groupby
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.enum.section import WD_ORIENT
import os

def set_korean_font(run, font_size=10, bold=False):
    """한글 폰트(맑은 고딕) 강제 적용"""
    run.font.name = '맑은 고딕'
    run.font.size = Pt(font_size)
    run.bold = bold
    
    r = run._element
    rPr = r.get_or_add_rPr()
    fonts = rPr.get_or_add_rFonts()
    fonts.set(qn('w:eastAsia'), '맑은 고딕')
    fonts.set(qn('w:ascii'), '맑은 고딕')
    fonts.set(qn('w:hAnsi'), '맑은 고딕')
    fonts.set(qn('w:hint'), 'eastAsia')

def read_docx_text(file_path):
    if not os.path.exists(file_path): return None
    try:
        doc = Document(file_path)
        full_text = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                full_text.append(" | ".join([c.text.strip() for c in row.cells]))
        return "\n".join(full_text)
    except Exception as e:
        print(f"Error reading docx: {e}")
        return None
      
# ============================================================
# 5. 보고서 생성 함수 (가로 모드)
# ============================================================

def create_pretty_report(results, output_filename, SRS_FILE_PATH):
    doc = Document()
    
    # 1. 섹션 가로 방향 설정
    section = doc.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width = Inches(11.69)
    section.page_height = Inches(8.27)
    
    # 2. 여백 좁히기
    section.left_margin = Inches(0.5)
    section.right_margin = Inches(0.5)
    section.top_margin = Inches(0.5)
    section.bottom_margin = Inches(0.5)

    # 제목
    head = doc.add_heading('SRS 상세 점검 보고서', level=0)
    head.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in head.runs: set_korean_font(run, 18, True)
    
    doc.add_paragraph(f"점검 파일: {os.path.basename(SRS_FILE_PATH)}")
    doc.add_paragraph("-" * 100)

    # 결과 정렬
    results.sort(key=lambda x: x['category'])
    
    for category, items in groupby(results, key=lambda x: x['category']):
        
        # 카테고리 제목
        doc.add_paragraph() 
        sec_head = doc.add_heading(category, level=1)
        for run in sec_head.runs: set_korean_font(run, 14, True)
        
        # 표 생성
        table = doc.add_table(rows=1, cols=5)
        table.style = 'Table Grid'
        table.autofit = False 
        
        widths = [0.7, 2.0, 0.9, 3.5, 3.5]
        headers = ['ID', '점검 항목', '상태', '상세 평가', '개선 방향']
        hdr_cells = table.rows[0].cells
        
        for i, text in enumerate(headers):
            cell = hdr_cells[i]
            cell.width = Inches(widths[i])
            cell.paragraphs[0].clear()
            run = cell.paragraphs[0].add_run(text)
            set_korean_font(run, 10, True) 
            cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            
        # 데이터 채우기
        for item in items:
            row_cells = table.add_row().cells
            contents = [
                item['id'], item['criteria'], item['status'], 
                item['evaluation'], item['improvement']
            ]
            
            for i, content in enumerate(contents):
                cell = row_cells[i]
                cell.width = Inches(widths[i])
                p = cell.paragraphs[0]
                p.clear()
                
                # 상태 열 스타일링
                if i == 2: 
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    run = p.add_run(str(content))
                    set_korean_font(run, 9, True)
                    val = str(content).lower()
                    if "not" in val or "modification" in val or "error" in val:
                        run.font.color.rgb = RGBColor(255, 0, 0) # Red
                    elif "satisfied" in val:
                        run.font.color.rgb = RGBColor(0, 128, 0) # Green
                else:
                    run = p.add_run(str(content))
                    set_korean_font(run, 9, False)

    doc.save(output_filename)
    print(f"\n✅ 가로 모드 보고서 생성 완료: {output_filename}")