import os
import json
import pandas as pd
from openai import OpenAI
from make_report import read_docx_text 
from ai_api import call_ai_api

def save_styled_excel(df_matrix, srs_items, sdd_items, output_path):
    """
    깔끔하게 정제된 데이터만 엑셀로 저장
    Sheet 1: Traceability Matrix (메인) - [Section 컬럼 제거됨]
    Sheet 2: SRS Reference (원본 대조용)
    Sheet 3: SDD Reference (원본 대조용)
    """
    writer = pd.ExcelWriter(output_path, engine='xlsxwriter')
    workbook = writer.book

    # === 스타일 정의 ===
    header_fmt = workbook.add_format({
        'bold': True, 'font_color': 'white', 'bg_color': '#4472C4',
        'border': 1, 'align': 'center', 'valign': 'vcenter'
    })
    ref_header_fmt = workbook.add_format({
        'bold': True, 'font_color': 'white', 'bg_color': '#548235', 
        'border': 1, 'align': 'center', 'valign': 'vcenter'
    })
    
    # 본문 스타일 (줄바꿈 필수)
    srs_fmt = workbook.add_format({'text_wrap': True, 'valign': 'top', 'border': 1, 'bg_color': '#D9E1F2'}) # SRS: 파랑
    sdd_fmt = workbook.add_format({'text_wrap': True, 'valign': 'top', 'border': 1, 'bg_color': '#FCE4D6'}) # SDD: 주황
    body_fmt = workbook.add_format({'text_wrap': True, 'valign': 'top', 'border': 1})
    
    # 경고 스타일 (매칭 없음)
    warning_fmt = workbook.add_format({'font_color': 'red', 'bold': True, 'bg_color': '#FCE4D6', 'border': 1, 'valign': 'top', 'text_wrap': True})

    # === Sheet 1: Traceability Matrix ===
    if not df_matrix.empty:
        df_matrix.to_excel(writer, sheet_name='Traceability Matrix', index=False)
        ws_main = writer.sheets['Traceability Matrix']

        # [수정됨] 컬럼 너비 최적화 (Section 제거로 인해 한 칸씩 당김)
        ws_main.set_column('A:A', 15)  # SRS_ID
        ws_main.set_column('B:B', 60)  # SRS Content (기존 Section 자리 -> Content가 차지)
        ws_main.set_column('C:C', 20)  # Mapped IDs
        ws_main.set_column('D:D', 60)  # SDD Details

        # 헤더 적용
        for col, value in enumerate(df_matrix.columns.values):
            ws_main.write(0, col, value, header_fmt)

        # 내용 적용 (행별 스타일링)
        for row_idx, row_data in df_matrix.iterrows():
            excel_row = row_idx + 1
            
            # [수정됨] 인덱스 조정 (0: ID, 1: Content, 2: Mapped, 3: Details)
            
            # SRS 쪽 스타일
            ws_main.write(excel_row, 0, row_data['SRS_ID'], srs_fmt)
            ws_main.write(excel_row, 1, row_data['SRS_Content'], srs_fmt) # Section 빠지고 Content가 1번
            
            # SDD 쪽 스타일 (매칭 없으면 빨간 글씨)
            mapping_val = str(row_data['Mapped_SDD_IDs'])
            if "None" in mapping_val:
                ws_main.write(excel_row, 2, mapping_val, warning_fmt)
                ws_main.write(excel_row, 3, row_data['SDD_Details'], warning_fmt)
            else:
                ws_main.write(excel_row, 2, mapping_val, sdd_fmt)
                ws_main.write(excel_row, 3, row_data['SDD_Details'], sdd_fmt)

    # === Sheet 2 & 3: Reference Lists (데이터 검증용) ===
    # SRS (참고용 시트에는 Section 정보 유지 - 원본 확인용)
    if srs_items:
        pd.DataFrame(srs_items).to_excel(writer, sheet_name='SRS Reference', index=False)
        ws = writer.sheets['SRS Reference']
        for i, col in enumerate(['ID', 'Section', 'Content', 'Source']): ws.write(0, i, col, ref_header_fmt)
        ws.set_column('C:C', 60, body_fmt)

    # SDD
    if sdd_items:
        pd.DataFrame(sdd_items).to_excel(writer, sheet_name='SDD Reference', index=False)
        ws = writer.sheets['SDD Reference']
        for i, col in enumerate(['ID', 'Section', 'Content', 'Source']): ws.write(0, i, col, ref_header_fmt)
        ws.set_column('C:C', 60, body_fmt)

    writer.close()


class TraceabilityManager:
    def __init__(self, api_key, model_name="GPT-4o"):
        pass
        # self.client = OpenAI(api_key=api_key, base_url="https://api.poe.com/v1")
        self.model_name = model_name

    def _extract_items(self, doc_text, doc_type):
        """
        프롬프트에서 '개요/목차/인사말'을 강력하게 필터링하여
        오직 '개발/검증 가능한 항목'만 JSON으로 리턴하게 함.
        """
        
        # 문서 타입에 따른 맞춤형 지시사항
        if doc_type == "SRS":
            definition = "시스템이 수행해야 할 '기능적 요구사항(Functional Requirement)'과 '제약사항'"
            exclusion = "단순 인사말, 프로젝트 배경, 용어 정의, 목차, 표지, 개정 이력"
        else: # SDD
            definition = "실제 구현될 '클래스(Class)', '함수(Function)', '데이터베이스 테이블(DB Schema)', 'API 명세'"
            exclusion = "추상적인 아키텍처 개요, 서론, 다이어그램 설명 캡션, 목차"

        system_prompt = f"""
        당신은 깐깐한 'Requirement Analyst'입니다. 
        제공된 {doc_type} 문서에서 **{definition}**에 해당하는 항목만 정밀하게 추출하십시오.

        [Strict Exclusion Rules - 절대 추출하지 말 것]
        다음 내용은 결과 JSON에 포함하지 마십시오. 과감하게 버리십시오.
        - **{exclusion}**
        - "이 장에서는 ~를 다룬다" 같은 설명문
        - Section 제목만 있고 내용이 없는 경우

        [Extraction Rules]
        1. **ID Preservation:** 문서에 'REQ-001', 'SDD-Auth-01' 같은 명시적 ID가 있으면 `explicit_id`에 적으십시오. 없으면 빈 문자열("")로 두십시오.
        2. **Condense:** 내용은 핵심만 요약하여 `content`에 적으십시오.
        3. **Traceability:** 해당 내용이 위치한 목차 번호(`section`)와 원문 문장(`source_text`)을 반드시 포함하십시오.

        [Output Format - JSON List Only]
        [
            {{ 
                "explicit_id": "", 
                "section": "3.1.2", 
                "content": "로그인 시 비밀번호는 SHA-256으로 해싱해야 한다.",
                "source_text": "비밀번호 저장 보안 규격..."
            }},
            ...
        ]
        """
        
        user_prompt = f"다음 문서를 분석하여 알맹이만 추출하시오 (최대 25000자 처리):\n\n{doc_text[:25000]}"

        try:
            # response = self.client.chat.completions.create(
            #     model=self.model_name,
            #     messages=[
            #         {"role": "system", "content": system_prompt},
            #         {"role": "user", "content": user_prompt}
            #     ],
            #     temperature=0.1
            # )
            # content = response.choices[0].message.content.strip()
            content = call_ai_api(system_prompt, user_prompt, self.model_name)
            
            # JSON 파싱 (마크다운 제거 및 괄호 찾기)
            if "```" in content:
                content = content.replace("```json", "").replace("```", "")
            
            start = content.find('[')
            end = content.rfind(']')
            
            if start != -1 and end != -1:
                items = json.loads(content[start:end+1])
                
                # === Python Auto-Increment ===
                auto_counter = 1
                final_items = []
                
                for item in items:
                    if len(item.get("content", "")) < 5: 
                        continue

                    if item.get("explicit_id") and str(item["explicit_id"]).strip() != "":
                        final_id = item["explicit_id"]
                    else:
                        final_id = f"{doc_type}-AUTO-{auto_counter:03d}"
                        auto_counter += 1
                    
                    final_items.append({
                        "id": final_id,
                        "section": item.get("section", "N/A"),
                        "content": item.get("content", ""),
                        "source_text": item.get("source_text", "")
                    })
                return final_items
            else:
                return []
        except Exception as e:
            print(f"Extraction Error: {e}")
            return []

    def _find_matches(self, srs_item, sdd_items_json):
        """
        순수하게 '어떤 SDD와 연결되는가?'만 집중합니다.
        """
        prompt = f"""
        [Role] Traceability Expert
        
        [Target Requirement]
        ID: {srs_item['id']}
        Content: {srs_item['content']}

        [Design Candidates (SDD)]
        {sdd_items_json}

        [Task]
        위 SRS 항목을 기술적으로 구현하거나 구체화한 SDD 항목을 찾으시오.
        
        [Rules]
        1. 관련 있는 SDD ID를 콤마(,)로 구분하여 나열하십시오.
        2. 만약 직접적으로 연관된 설계가 없다면 **'None'**이라고만 출력하십시오.
        
        [Output Example]
        SDD-AUTO-005, SDD-AUTO-008
        """
        try:
            return call_ai_api("_", prompt, self.model_name)
            # response = self.client.chat.completions.create(
            #     model=self.model_name,
            #     messages=[{"role": "user", "content": prompt}],
            #     temperature=0.1
            # )
            # return response.choices[0].message.content.strip()
        except:
            return "Error"

    def run_traceability_process(self, srs_path, sdd_path, output_csv_path, log_callback):
        try:
            log_callback("🔗 정밀 추적성 분석 프로세스 시작...")

            srs_text = read_docx_text(srs_path)
            sdd_text = read_docx_text(sdd_path)
            
            if not srs_text or not sdd_text:
                log_callback("❌ 문서를 읽을 수 없습니다.")
                return

            # 2. 정제된 추출 (Extraction)
            log_callback("📑 SRS 핵심 요구사항 추출 중...")
            srs_items = self._extract_items(srs_text, "SRS")
            log_callback(f"   -> 유효 SRS 항목 {len(srs_items)}개 식별.")

            log_callback("📑 SDD 상세 설계 항목 추출 중...")
            sdd_items = self._extract_items(sdd_text, "SDD")
            log_callback(f"   -> 유효 SDD 항목 {len(sdd_items)}개 식별.")

            if not srs_items:
                log_callback("⚠️ 추출된 요구사항이 없습니다. 문서를 확인해주세요.")
                return

            sdd_json_str = json.dumps(sdd_items, ensure_ascii=False)
            results = []

            # 3. 매핑 (Mapping)
            log_callback("🔍 매핑 분석 시작...")
            
            for idx, req in enumerate(srs_items):
                log_callback(f"   [{idx+1}/{len(srs_items)}] 매핑 중: {req['id']}...")
                
                response_text = self._find_matches(req, sdd_json_str)
                
                # 결과 처리
                if "None" in response_text or "Error" in response_text:
                    matched_ids_str = "None"
                    match_details = "-"
                else:
                    cleaned_text = response_text.replace('\n', '')
                    matched_ids_list = [x.strip() for x in cleaned_text.split(',')]
                    
                    valid_matches = [mid for mid in matched_ids_list if any(s['id'] == mid for s in sdd_items)]
                    
                    if not valid_matches:
                        matched_ids_str = "None"
                        match_details = "-"
                    else:
                        matched_ids_str = ", ".join(valid_matches)
                        details_list = []
                        for s_item in sdd_items:
                            if s_item['id'] in valid_matches:
                                details_list.append(f"[{s_item['id']}] {s_item['content']}")
                        match_details = "\n\n".join(details_list)

                # [수정] results에 'SRS_Section' 키를 제외
                results.append({
                    "SRS_ID": req['id'],
                    # "SRS_Section": req['section'],  <-- 삭제됨
                    "SRS_Content": req['content'],
                    "Mapped_SDD_IDs": matched_ids_str,
                    "SDD_Details": match_details
                })

            # 4. 저장
            log_callback("💾 엑셀 파일 생성 중...")
            df_matrix = pd.DataFrame(results)
            
            if not output_csv_path.endswith('.xlsx'):
                output_csv_path = output_csv_path.replace('.csv', '.xlsx')
            
            save_styled_excel(df_matrix, srs_items, sdd_items, output_csv_path)
            log_callback(f"🎉 완료! ({output_csv_path})")

        except Exception as e:
            log_callback(f"❌ 오류 발생: {e}")