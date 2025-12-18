import os
import json
import openai
import threading
from datetime import datetime

# 사용자가 업로드한 모듈 import
from convert2json import extract_checklist_auto, load_checklist_from_json
from make_report import read_docx_text, create_pretty_report
from ai_api import call_ai_api

class AuditController:
    def __init__(self, api_key):
        pass
        # # API 설정
        # self.client = openai.OpenAI(
        #     api_key=api_key,
        #     base_url="https://api.poe.com/v1",
        # )
        self.model_name = "Claude-Sonnet-4.5" # 또는 "grok-4.1-fast-reasoning"

    # ★ [수정 1] model_name 인자 추가
    def evaluate_item_with_llm(self, doc_context, item, doc_type="SRS", model_name=None):
        """LLM에게 단일 항목 평가 요청"""

        # 모델 이름이 없으면 기본값 사용
        target_model = model_name if model_name else self.default_model

        system_prompt = f"""
당신은 까다롭고 원칙을 중시하는 'SW 품질 보증(QA) 감사관'입니다. 
        제공된 {doc_type} 내용을 점검 기준과 대조하여 엄격하게 심사하세요.

        [분석 지침]
        1. **증거 기반 평가**: 내용이 막연하거나 추상적이면 'Satisfied'를 주지 마세요. 명확한 문구나 단락이 있어야 합니다.
        2. **목차 함정 주의**: 목차에 제목이 있어도, 실제 내용이 비어있거나 'TBD(작성 예정)'라면 'Not Satisfied'입니다.
        3. **근거 명시**: 평가 의견(evaluation)의 **맨 마지막**에만 근거 위치를 표기하세요. (형식: " ... (참고: 3.1절 시스템 개요)")

        [상태 정의]
        - Satisfied: 요구사항이 명확하고 구체적으로 기술됨.
        - Modification Required: 내용은 있으나 모호하거나, 구체성이 부족함.
        - Not Satisfied: 해당 내용이 아예 없거나, 요구사항과 틀린 내용임.
        - Not Applicable: 이 프로젝트의 성격상 해당 항목이 불필요함.

        [응답 필수 규칙]
        1. 설명, 인사말, 마크다운 코드블럭(```json)을 절대 포함하지 마세요.
        2. 오직 아래 JSON 포맷의 텍스트만 반환하세요.
        
        {{
            "status": "위 상태 정의 중 택1",
            "evaluation": "평가 내용 (한글). 문장 중간에 근거를 섞지 말고, 분석 내용만 서술한 뒤 문장 끝에 참고 위치를 붙일 것.",
            "improvement": "구체적인 보완 가이드 (한글). 만약 Satisfied라면 '현행 유지'라고 적을 것."
        }}
        """
        
        # 토큰 절약을 위해 글자수 제한
        context_snippet = doc_context[:20000]

        user_prompt = f"""
        [점검 항목] 
        ID: {item.get('id', 'N/A')}
        기준: {item.get('criteria', '')}

        [{doc_type} 내용 일부] 
        {context_snippet}
        """
        
        try:
            # response = self.client.chat.completions.create(
            #     model=self.model_name,
            #     messages=[
            #         {"role":"system", "content":system_prompt},
            #         {"role":"user", "content":user_prompt}
            #     ],
            #     temperature=0.1
            # )
            # content = response.choices[0].message.content.strip()
            content = call_ai_api(system_prompt, user_prompt, self.model_name)
            
            # JSON 파싱 보정
            if content.startswith("```"):
                content = content.replace("```json", "").replace("```", "")
            
            # 괄호 찾아서 JSON만 추출 (오류 방지)
            start = content.find('{')
            end = content.rfind('}')
            if start != -1 and end != -1:
                content = content[start:end+1]

            return json.loads(content)
        except Exception as e:
            return {"status": "Error", "evaluation": f"API Error: {e}", "improvement": "-"}

    # ★ [수정 3] model_name 인자 받기 (기본값 설정)
    def run_audit_process(self, doc_path, checklist_path, output_path, doc_type, log_callback, model_name="GPT-4o"):
        """
        전체 평가 프로세스 실행 (스레드에서 실행됨)
        """
        try:
            log_callback(f"🚀 분석 시작 (선택된 모델: {model_name})...")
            log_callback(f"🚀 [{doc_type}] 평가 프로세스 시작...")

            # 1. 체크리스트 준비 (Excel -> JSON 변환 포함)
            final_json_path = checklist_path
            
            if checklist_path.lower().endswith(('.xlsx', '.xls', '.csv')):
                log_callback("📥 엑셀 체크리스트 감지 -> JSON 변환 중...")
                temp_json = "temp_checklist.json"
                msg = extract_checklist_auto(checklist_path, temp_json)
                if "오류" in msg:
                    log_callback(msg)
                    return
                final_json_path = temp_json
                log_callback(f"✅ JSON 변환 완료: {msg}")

            # 2. 체크리스트 로드
            checklist_items = load_checklist_from_json(final_json_path)
            if not checklist_items:
                log_callback("❌ 체크리스트 항목을 불러올 수 없습니다.")
                return

            # 3. 문서(SRS/SDD) 읽기
            if not os.path.exists(doc_path):
                log_callback(f"❌ 문서 파일이 없습니다: {doc_path}")
                return
            
            log_callback(f"📖 {doc_type} 문서를 읽는 중...")
            doc_text = read_docx_text(doc_path)
            if not doc_text:
                log_callback("❌ 문서 내용을 읽는데 실패했습니다.")
                return

            # 4. LLM 평가 루프
            results = []
            total = len(checklist_items)
            log_callback(f"🔍 총 {total}개 항목에 대해 평가를 시작합니다.")

            for idx, item in enumerate(checklist_items):
                chk_id = item.get('id', 'N/A')
                log_callback(f"   [{idx+1}/{total}] 평가 중: {chk_id}...")
                
                # ★ [수정 4] evaluate 함수 호출 시 model_name 전달!
                res = self.evaluate_item_with_llm(doc_text, item, doc_type, model_name=model_name)
                
                results.append({
                    "category": item.get('category', 'General'),
                    "id": chk_id,
                    "criteria": item.get('criteria', ''),
                    "status": res.get("status", "-"),
                    "evaluation": res.get("evaluation", "-"),
                    "improvement": res.get("improvement", "-")
                })

            # 5. 보고서 생성
            log_callback("📝 최종 보고서 생성 중...")
            create_pretty_report(results, output_path, doc_path)
            
            log_callback(f"🎉 완료! 결과 파일: {output_path}")
            log_callback("-" * 50)

        except Exception as e:
            log_callback(f"❌ 치명적 오류 발생: {e}")