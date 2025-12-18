import pandas as pd
import json
import os

# 기본 샘플 (JSON 파일이 없을 경우 대비)
DEFAULT_CHECKLIST = [
    {
        "category": "1. 문서 목적 및 범위",
        "id": "CHK-01",
        "criteria": "SRS의 목적과 범위가 명확히 정의되었는가?"
    }
]

def extract_checklist_auto(input_file_path, output_file_path, target_header="점검항목", prefix="REQ"):
    """
    엑셀 파일에서 '점검 항목' 헤더를 자동으로 찾아
    그 아래 데이터를 JSON으로 변환하는 함수 (병합된 셀 처리 포함)
    """
    
    # 1. 파일 읽기 (헤더 없이 읽어들임)
    try:
        if input_file_path.endswith(('.csv', '.CSV')):
            df = pd.read_csv(input_file_path, header=None)
        elif input_file_path.endswith(('.xlsx', '.XLSX', '.xls', '.XLS')):
            df = pd.read_excel(input_file_path, header=None)
        else:
            return "오류: 지원하지 않는 파일 형식입니다."
    except Exception as e:
        return f"파일 읽기 오류: {e}"

    print(f"📂 파일 로드 완료: {input_file_path}")

    # 2. 헤더 위치 ('점검 항목') 찾기
    header_row_idx = -1
    criteria_col_idx = -1
    category_col_idx = -1 # 장절 컬럼
    
    # # 찾고자 하는 헤더 키워드 (띄어쓰기 무시하고 비교할 예정)
    # target_header = "점검항목" 

    # 데이터프레임 전체를 순회하며 헤더 위치 탐색
    for r_idx, row in df.iterrows():
        for c_idx, cell_value in enumerate(row):
            # 문자열로 변환 후 공백 제거하여 비교 ('점검 항목' == '점검항목')
            cell_str = str(cell_value).replace(" ", "").strip()
            
            if target_header in cell_str:
                header_row_idx = r_idx
                criteria_col_idx = c_idx
                # '장절' 컬럼은 보통 '점검 항목' 바로 왼쪽이라고 가정
                # (이미지상: 번호(A) | 장절(B) | 점검항목(C))
                if c_idx > 0:
                    category_col_idx = c_idx - 1
                else:
                    category_col_idx = -1 # 왼쪽에 없으면 없는 것으로 처리
                break
        if header_row_idx != -1:
            break
            
    if header_row_idx == -1:
        return "❌ 오류: 엑셀에서 '점검 항목'이라는 헤더를 찾을 수 없습니다."

    print(f"✅ 헤더 발견 위치: {header_row_idx + 1}행, {criteria_col_idx + 1}열")

    # 3. 데이터 정제 (헤더 다음 줄부터 자르기)
    # 헤더 행 바로 다음부터 끝까지 데이터로 사용
    data_df = df.iloc[header_row_idx + 1:].copy()
    
    # 컬럼 인덱스로 필요한 데이터만 남기기
    if category_col_idx != -1:
        data_df = data_df[[category_col_idx, criteria_col_idx]]
        data_df.columns = ['category', 'criteria']
    else:
        data_df = data_df[[criteria_col_idx]]
        data_df.columns = ['criteria']

    # 4. **핵심**: 병합된 셀(Merged Cells) 처리 - Forward Fill
    # '장절' 부분은 엑셀에서 병합되어 있으면 첫 줄만 값이 있고 나머지는 NaN입니다.
    # ffill()을 사용하여 위에 있는 값을 아래 빈 칸(NaN)에 채워 넣습니다.
    if 'category' in data_df.columns:
        data_df['category'] = data_df['category'].ffill()

    # 5. JSON 데이터 생성
    checklist_data = []
    chk_id_counter = 1

    for _, row in data_df.iterrows():
        criteria_text = row['criteria']
        
        # 점검 내용이 비어있으면(NaN) 건너뜀
        if pd.isna(criteria_text) or str(criteria_text).strip() == "":
            continue
            
        category_text = ""
        if 'category' in data_df.columns and not pd.isna(row['category']):
            category_text = str(row['category']).strip()

        item = {
            # ★ [핵심 변경] 전달받은 prefix 변수를 사용해 ID 생성
            # 예: SRR_REQ-01, SDD_REQ-01 등
            "id": f"{prefix}-{chk_id_counter:02d}", 
            "category": category_text,
            "criteria": str(criteria_text).strip()
        }
        checklist_data.append(item)
        chk_id_counter += 1

    # 6. JSON 파일 저장
    try:
        with open(output_file_path, 'w', encoding='utf-8') as f:
            json.dump(checklist_data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        return f"파일 저장 오류: {e}"

    return f"🎉 변환 성공! 총 {len(checklist_data)}개의 항목을 추출하여 '{output_file_path}'에 저장했습니다."


def load_checklist_from_json(file_path):
    """JSON 파일에서 체크리스트를 읽어옵니다."""
    if not os.path.exists(file_path):
        print(f"⚠️ 경고: '{file_path}' 파일을 찾을 수 없습니다. 기본 샘플을 사용합니다.")
        return DEFAULT_CHECKLIST
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            print(f"✅ '{file_path}'에서 총 {len(data)}개의 점검 항목을 로드했습니다.")
            return data
    except Exception as e:
        print(f"❌ JSON 로드 중 오류 발생: {e}")
        return DEFAULT_CHECKLIST
    
    
    
if __name__ == "__main__":
    # 1. 파일 경로 설정 (본인의 파일 경로로 수정하세요)
    input_excel_path = r"C:/Users/USER/Documents/SURESOFTMessenger/공채교육/공채교육/20240710_표준 기반 문서 적합성 체크리스트.xlsx"
    output_json_path = 'checklist_result.json'

    # 2. 함수 실행
    target_header = "점검항목" 
    result_msg = extract_checklist_auto(input_excel_path, output_json_path, target_header)
    print(result_msg)