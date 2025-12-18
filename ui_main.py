import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
import os
import threading
from datetime import datetime

# ★ 환경 변수 로드 라이브러리 추가
from dotenv import load_dotenv

# ★ UI 개선을 위한 라이브러리 변경
import ttkbootstrap as ttk
from ttkbootstrap.constants import *

# ★ 작성한 로직 모듈 임포트 (기존 유지)
from audit_logic import AuditController 
from trace_logic import TraceabilityManager 

# ★ 드래그 앤 드롭 라이브러리
from tkinterdnd2 import DND_FILES, TkinterDnD

# =======================================================
# 설정 (환경 변수 로드)
# =======================================================
# 현재 폴더의 .env 파일 내용을 환경 변수로 로드합니다.
load_dotenv()

# 환경 변수에서 가져오기 (없으면 None 반환)
POE_API_KEY = os.getenv("POE_API_KEY")

class QA_Audit_App:
    def __init__(self, root):
        self.root = root
        self.root.title("QA Auto Auditor (Pro)")
        # self.root.geometry("820x900") # 스크롤바 공간 고려하여 폭을 조금 넓힘
        self.root.geometry("800x800") # UI가 예뻐지면서 조금 더 넓은 공간이 필요할 수 있어 조정
        # self.root.resizable(False, False) # 반응형 동작을 위해 주석 처리 (원하시면 해제 가능)

        # 로직 컨트롤러 초기화 (기존 유지)
        self.controller = AuditController(api_key=POE_API_KEY)
        # 추적성 매니저 초기화 추가
        self.trace_manager = TraceabilityManager(api_key=POE_API_KEY)

        # 스타일 및 변수 설정
        self.init_variables()
        self.setup_styles() # 폰트 설정 등
        
        # UI 구성
        self.create_widgets()

    def setup_styles(self):
        self.style = ttk.Style()
        
        # 폰트 설정
        base_font = "맑은 고딕" 
        self.style.configure(".", font=(base_font, 10))
        self.style.configure("TButton", font=(base_font, 10, "bold"))
        
        # ★ [핵심] 모든 카드 테두리를 '옅은 회색'으로 통일
        # bootstyle 색상을 쓰지 않고, 여기서 지정한 bordercolor를 씁니다.
        self.style.configure("Card.TFrame", 
                             background="white", 
                             relief="solid", 
                             borderwidth=1, 
                             bordercolor="#e0e0e0") # 옅은 회색
        
        # 섹션 제목 스타일
        self.style.configure("SectionTitle.TLabel", font=(base_font, 12, "bold"), foreground="#213242", background="white")
        
        # 콤보박스 스타일
        self.style.map('TCombobox', 
                       fieldbackground=[('readonly', 'white')],
                       background=[('readonly', 'white')])
                       
        # 프로그레스 바 두께
        self.style.configure("TProgressbar", thickness=25)

    def init_variables(self):
        # =========================================================
        # [수정됨] 기본 저장 경로를 'results' 폴더로 고정
        # =========================================================
        default_output_path = os.path.join(os.getcwd(), "results")
        
        # 폴더가 없으면 미리 생성 (안전장치)
        if not os.path.exists(default_output_path):
            try:
                os.makedirs(default_output_path)
            except Exception as e:
                print(f"폴더 생성 실패: {e}")
                default_output_path = os.getcwd() # 실패시 그냥 현재 폴더 사용

        self.path_srs_doc = tk.StringVar()
        self.path_srs_chk = tk.StringVar()
        self.path_sdd_doc = tk.StringVar()
        self.path_sdd_chk = tk.StringVar()
        self.output_dir = tk.StringVar(value=os.path.join(os.getcwd(), "results"))
        self.output_name = tk.StringVar(value="Audit_Result")

        # ★ 여기가 변경되었습니다: 기본값이 results 폴더 경로
        self.output_dir = tk.StringVar(value=default_output_path)

        self.output_name = tk.StringVar(value="Audit_Result")
        self.auto_open_var = tk.BooleanVar(value=True)
        self.selected_model = tk.StringVar(value="GPT-4o")
        self.status_text = tk.StringVar(value="대기 중...")


    def create_widgets(self):
        # 전체 배경
        container = ttk.Frame(self.root, bootstyle="light")
        container.pack(fill="both", expand=True)

        # 캔버스
        self.canvas = tk.Canvas(container, background="#f8f9fa", highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(container, orient="vertical", command=self.canvas.yview)
        scrollbar.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=scrollbar.set)

        # 메인 프레임
        main_frame = ttk.Frame(self.canvas, padding=30, bootstyle="light")
        self.canvas_frame_id = self.canvas.create_window((0, 0), window=main_frame, anchor="nw")

        main_frame.bind("<Configure>", self.on_frame_configure)
        self.canvas.bind("<Configure>", self.on_canvas_configure)
        self.root.bind_all("<MouseWheel>", self._on_mousewheel)

        # =================================================================
        # 1. 헤더 (왼쪽 정렬 + 로고 작게 + 구분선)
        # =================================================================
        header_frame = ttk.Frame(main_frame, bootstyle="light")
        header_frame.pack(fill="x", pady=(0, 20))

        # (1) 로고 (작게 줄임 + 왼쪽 정렬)
        try:
            # subsample(5, 5) 정도로 작게 설정
            self.logo_img = tk.PhotoImage(file="logo.png").subsample(5, 5) 
            ttk.Label(header_frame, image=self.logo_img, background="#f8f9fa").pack(side="top", anchor="center", pady=(0, 10))
        except:
            # 로고 없을 때 텍스트
            ttk.Label(header_frame, text="SURESOFT", font=("Arial", 14, "bold"), foreground="#0054FF", background="#f8f9fa").pack(anchor="w", pady=(0, 5))

        # (2) 타이틀 (왼쪽 정렬)
        ttk.Label(header_frame, text="개발 산출물 품질 검토 자동화 시스템", 
                  font=("맑은 고딕", 15, "bold"), foreground="#656869", background="#f8f9fa").pack(anchor="w")

        # (3) ★ 구분선 추가
        ttk.Separator(header_frame, orient="horizontal").pack(fill="x", pady=(15, 5))

        # =================================================================
        # 섹션들
        # =================================================================
        self.create_model_section(main_frame)
        self.create_input_section(main_frame, "SRS (요구사항 명세서)", self.path_srs_doc, self.path_srs_chk)
        self.create_input_section(main_frame, "SDD (상세 설계서)", self.path_sdd_doc, self.path_sdd_chk)
        self.create_output_section(main_frame)

        # =================================================================
        # 하단 실행 영역
        # =================================================================
        footer_frame = ttk.Frame(main_frame, bootstyle="light")
        footer_frame.pack(fill="x", pady=(10, 0))

        # 1. 진행 상태 텍스트
        status_frame = ttk.Frame(footer_frame, bootstyle="light")
        status_frame.pack(fill="x", pady=(0, 5))
        
        ttk.Label(status_frame, text="진행 상태: ", font=("맑은 고딕", 10, "bold"), background="#f8f9fa").pack(side="left")
        self.status_label = ttk.Label(status_frame, textvariable=self.status_text, font=("맑은 고딕", 8), foreground="black", background="#f8f9fa")
        self.status_label.pack(side="left")
        
        ttk.Checkbutton(status_frame, text="완료 후 파일 열기", variable=self.auto_open_var, bootstyle="round-toggle").pack(side="right")

        # 2. ★ 프로그레스 바 (테두리 추가)
        # Card.TFrame 스타일을 가진 프레임을 만들고 그 안에 바를 넣습니다.
        prog_container = ttk.Frame(footer_frame, style="Card.TFrame", padding=2)
        prog_container.pack(fill="x", pady=(5, 15))
        
        self.progress = ttk.Progressbar(prog_container, mode='indeterminate', bootstyle="primary-striped")
        self.progress.pack(fill="x", expand=True) # 프레임 안을 꽉 채움

        # 3. ★ 버튼들 (꽉 채우기 복구)
        btn_frame = ttk.Frame(footer_frame, bootstyle="light")
        btn_frame.pack(fill="x")
        
        # width 옵션을 제거하고 expand=True, fill="x"를 사용하여 균등 분할
        btn_padding = 5
        ttk.Button(btn_frame, text="① SRS 평가 실행", bootstyle="primary", command=self.start_srs_thread).pack(side="left", expand=True, fill="x", padx=(0, btn_padding))
        ttk.Button(btn_frame, text="② SDD 평가 실행", bootstyle="info", command=self.start_sdd_thread).pack(side="left", expand=True, fill="x", padx=(0, btn_padding))
        ttk.Button(btn_frame, text="③ 추적성 매트릭스", bootstyle="success", command=self.start_trace_thread).pack(side="left", expand=True, fill="x")

        # 로그창
        log_card = ttk.Frame(main_frame, style="Card.TFrame", padding=15)
        log_card.pack(fill="both", expand=True, pady=(30, 0))
        ttk.Label(log_card, text="시스템 로그", style="SectionTitle.TLabel").pack(anchor="w", pady=(0, 10))

        self.log_area = scrolledtext.ScrolledText(log_card, height=8, state='disabled', font=("Consolas", 9), relief="flat")
        self.log_area.pack(fill="both", expand=True)
        
        self.log_area.tag_config("INFO", foreground="black")
        self.log_area.tag_config("ERROR", foreground="#d9534f")
        self.log_area.tag_config("SUCCESS", foreground="#28a745")
        
        self.log("시스템 준비 완료.", "INFO")
   # -------------------------------------------------------------------------
    # ★ [핵심] 카드 프레임 생성 헬퍼 함수
    # -------------------------------------------------------------------------
    # -------------------------------------------------------------------------
    # ★ [핵심] 카드 프레임 생성 헬퍼 함수 (Grid/Pack 충돌 방지 수정됨)
    # -------------------------------------------------------------------------
    def _make_card(self, parent, title):
        # 1. 바깥 여백용 투명 프레임
        outer = ttk.Frame(parent, padding=(0, 0, 0, 20), bootstyle="light")
        outer.pack(fill="x")
        
        # 2. 실제 카드(테두리) 프레임 -> 여기는 Pack으로 관리됨
        card_border = ttk.Frame(outer, style="Card.TFrame", padding=20)
        card_border.pack(fill="x")
        
        # 3. 섹션 제목 (Pack 사용)
        ttk.Label(card_border, text=title, style="SectionTitle.TLabel").pack(anchor="w", pady=(0, 15))
        
        # 4. ★ [오류 해결의 핵심] 내용물을 담을 '내부 프레임' 생성
        # 이 프레임 자체는 Pack으로 배치되지만,
        # 이 프레임의 '자식들(입력창 등)'은 Grid를 마음껏 쓸 수 있습니다.
        content_frame = ttk.Frame(card_border)
        content_frame.pack(fill="x", expand=True)
        
        return content_frame # 제목이 아닌, 이 '내부 프레임'을 반환

    # --- 스크롤 관련 필수 함수들 ---
    def on_frame_configure(self, event):
        """내부 프레임 크기가 변할 때 스크롤 영역(scrollregion) 업데이트"""
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def on_canvas_configure(self, event):
        """창 크기를 조절할 때 내부 프레임 너비를 캔버스에 맞춤"""
        self.canvas.itemconfig(self.canvas_frame_id, width=event.width)

    def _on_mousewheel(self, event):
        """마우스 휠 스크롤 이벤트 처리"""
        self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")

    # -------------------------------------------------------------------------
    # 2. 입력 섹션 (SRS, SDD 공용)
    # -------------------------------------------------------------------------
    def create_input_section(self, parent, title, var_doc, var_chk):
        card = self._make_card(parent, title)
        card.columnconfigure(2, weight=1) # 2번 컬럼 늘리기
        
        rows_data = [
            (0, "문서 파일", var_doc, [("Doc", "*.docx *.pdf")]),
            (1, "체크리스트", var_chk, [("Sheet", "*.xlsx *.json")])
        ]

        for r_idx, lbl, var, ftype in rows_data:
            # 아이콘
            stat = ttk.Label(card, text="⬜", font=("Arial", 12), background="white", foreground="#cccccc")
            stat.grid(row=r_idx, column=0, padx=(0, 10), sticky="w", pady=4)
            
            # 라벨
            ttk.Label(card, text=lbl, width=12, anchor="w", background="white").grid(row=r_idx, column=1, sticky="w", pady=4)
            
            # 입력창
            entry = ttk.Entry(card, textvariable=var, state="readonly")
            entry.grid(row=r_idx, column=2, sticky="ew", padx=(10, 5), pady=4)
            self.setup_dnd(entry, var)
            
            # 버튼
            cmd = lambda v=var, t=ftype: self.browse(v, t)
            ttk.Button(card, text="선택", bootstyle="outline", width=8, command=cmd).grid(row=r_idx, column=3, sticky="e", pady=4)

            # 상태 로직
            def _chk(v=var, s=stat):
                if v.get(): s.config(text="✅", foreground="#28a745")
                else: s.config(text="⬜", foreground="#cccccc")
            var.trace_add("write", lambda *a, v=var, s=stat: _chk(v, s))
            _chk()

    # -------------------------------------------------------------------------
    # 3. 저장 설정 섹션
    # -------------------------------------------------------------------------
    def create_output_section(self, parent):
        card = self._make_card(parent, "저장 설정")
        
        # Grid 설정
        card.columnconfigure(2, weight=1)
        
        # ---------------------------------------------------------
        # Row 0: 저장 폴더
        # ---------------------------------------------------------
        # 아이콘
        stat = ttk.Label(card, text="⬜", font=("Arial", 12), background="white", foreground="#cccccc")
        stat.grid(row=0, column=0, padx=(0, 10), sticky="w")
        
        # 라벨
        ttk.Label(card, text="저장 폴더", width=12, anchor="w", background="white").grid(row=0, column=1, sticky="w")
        
        # 입력창
        e_dir = ttk.Entry(card, textvariable=self.output_dir, state="readonly")
        e_dir.grid(row=0, column=2, sticky="ew", padx=(10, 5))
        self.setup_dnd(e_dir, self.output_dir)
        
        # 버튼 (Col 3)
        ttk.Button(card, text="폴더", bootstyle="outline", width=8, command=self.browse_folder).grid(row=0, column=3, sticky="e")

        # 상태 업데이트
        def _chk_dir(*a):
            if self.output_dir.get(): stat.config(text="✅", foreground="#28a745")
            else: stat.config(text="⬜", foreground="#cccccc")
        self.output_dir.trace_add("write", _chk_dir)
        _chk_dir()

        # ---------------------------------------------------------
        # Row 1: 파일명 접두어 (위치 문제 해결)
        # ---------------------------------------------------------
        # ★ [핵심] 위랑 똑같은 아이콘을 넣되 색깔만 흰색(안보임)으로 설정 -> 공간 확보 확실함
        ttk.Label(card, text="⬜", font=("Arial", 12), background="white", foreground="white").grid(row=1, column=0, padx=(0, 10), sticky="w", pady=(8, 0))
        
        ttk.Label(card, text="파일명 접두어", width=12, anchor="w", background="white").grid(row=1, column=1, sticky="w", pady=(8, 0))
        
        ttk.Entry(card, textvariable=self.output_name).grid(row=1, column=2, sticky="ew", padx=(10, 5), pady=(8, 0))
        
        # 버튼 자리는 비워둠

    def create_model_section(self, parent):
        card = self._make_card(parent, "AI 모델 설정")
        
        # ★ Grid 레이아웃 설정 (2번째 컬럼이 늘어나도록)
        card.columnconfigure(2, weight=1)

        # ---------------------------------------------------------
        # Row 0: 아이콘 | 라벨 | 콤보박스
        # ---------------------------------------------------------
        # (Col 0) 아이콘
        ttk.Label(card, text="✅", font=("Arial", 12), background="white", foreground="#28a745").grid(row=0, column=0, padx=(0, 10), sticky="w")
        
        # (Col 1) 라벨
        ttk.Label(card, text="사용 모델", width=12, anchor="w", background="white", font=("맑은 고딕", 10)).grid(row=0, column=1, sticky="w")
        
        # (Col 2) 콤보박스
        combo = ttk.Combobox(card, textvariable=self.selected_model, state="normal", font=("맑은 고딕", 10))
        combo.grid(row=0, column=2, sticky="ew", padx=(10, 0)) # sticky="ew"로 가로 꽉 채움
        combo.bind("<Key>", lambda e: "break")
        
        combo['values'] = ["GPT-4o", "Claude-3.5-Sonnet", "Grok-4.1-Fast-Reasoning"]
        combo.current(0)

        # ---------------------------------------------------------
        # Row 1: (비움) | (비움) | 설명 라벨
        # ---------------------------------------------------------
        # 콤보박스 바로 아래(Col 2)에 설명 배치
        desc_lbl = ttk.Label(card, text="", font=("맑은 고딕", 9), foreground="#666666", background="white")
        desc_lbl.grid(row=1, column=2, sticky="w", padx=(10, 0), pady=(5, 0))

        # 설명 업데이트 로직
        descriptions = {
            "GPT-4o": "균형 잡힌 성능과 속도 (추천)",
            "Claude-3.5-Sonnet": "문맥 이해와 작문 능력 우수",
            "Grok-4.1-Fast-Reasoning": "빠른 추론 속도"
        }
        
        def _update(*args): 
            desc_lbl.config(text=f"💡 {descriptions.get(self.selected_model.get(), '')}")
        self.selected_model.trace_add("write", _update)
        _update()
        
        def _clear_sel(e): 
            combo.selection_clear()
            card.focus()
        combo.bind("<<ComboboxSelected>>", _clear_sel)

    # --- ★ [핵심] Drag & Drop 처리 로직 ---
    def setup_dnd(self, widget, string_var):
        """위젯에 파일을 드롭했을 때 경로를 변수에 넣는 함수"""
        # tkinterdnd2 기능: Drop 이벤트 등록
        widget.drop_target_register(DND_FILES)
        
        def _drop(event):
            # 윈도우 경로에 포함된 중괄호 {} 제거 및 정리
            path = event.data
            if path.startswith('{') and path.endswith('}'):
                path = path[1:-1]
            string_var.set(path)
            
        widget.dnd_bind('<<Drop>>', _drop)

    # --- 유틸리티 ---
    def browse(self, var, types):
        f = filedialog.askopenfilename(filetypes=types)
        if f: var.set(f)

    def browse_folder(self):
        f = filedialog.askdirectory()
        if f: self.output_dir.set(f)

    def log(self, msg, level="INFO"):
        """
        UI 로그 출력 (스레드 안전)
        기존 코드 호환성을 위해 level 파라미터를 추가하되 기본값 설정
        """
        def _update():
            self.log_area.config(state='normal')
            ts = datetime.now().strftime("%H:%M:%S")
            # 레벨에 따른 색상 태그 적용
            self.log_area.insert(tk.END, f"[{ts}] {msg}\n", level)
            self.log_area.see(tk.END)
            self.log_area.config(state='disabled')
        self.root.after(0, _update)

    def get_save_path(self, suffix):
        base = self.output_name.get().strip() or "Result"
        return os.path.join(self.output_dir.get(), f"{base}_{suffix}")

    # --- ★ [핵심] 스레드 실행 및 완료 시각화 ---
    def run_thread_with_progress(self, target_func, save_path, *args):
        # 1. 시작 전 초기화
        self.progress.stop()
        # 모드를 'indeterminate'(왔다갔다)로 설정
        self.progress.configure(mode='indeterminate', value=0) 
        self.progress.start(10) # 속도 설정
        
        # ★ [추가] 시작할 땐 다시 검은색으로 리셋 & 텍스트 변경
        self.status_text.set("분석 진행 중입니다... 잠시만 기다려주세요.")
        self.status_label.configure(foreground="black") # 검은색
        
        def _wrapper():
            try:
                # 실제 로직 실행 (오래 걸림)
                target_func(*args)
                
                # ===================================================
                # ★ [완료 시각화 3단계]
                # ===================================================
                
                # 1. 프로그레스 바 100% 채우기
                self.root.after(0, lambda: self.progress.stop())
                self.root.after(0, lambda: self.progress.configure(mode='determinate', value=100))
                
                # 2. 텍스트 변경 및 ★ [색상 변경] (파란색)
                self.root.after(0, lambda: self.status_text.set("✅ 작업이 성공적으로 완료되었습니다!"))
                # #0054FF는 Suresoft 로고와 비슷한 쨍한 파란색입니다.
                self.root.after(0, lambda: self.status_label.configure(foreground="#0054FF"))

                # 3. 결과 파일 열기 및 알림 팝업
                def _show_success():
                    # 파일 자동 열기 옵션 확인
                    if self.auto_open_var.get() and os.path.exists(save_path):
                        self.log(f"결과 파일 자동 실행: {os.path.basename(save_path)}", "SUCCESS")
                        os.startfile(save_path)
                    
                    # ★ [확실한 알림] 팝업창 띄우기
                    messagebox.showinfo("완료", "분석이 완료되었습니다!\n결과 파일을 확인해주세요.")

                # UI 스레드에서 팝업 실행
                self.root.after(100, _show_success)

            except Exception as e:
                self.log(f"오류 발생: {e}", "ERROR")
                self.root.after(0, lambda: self.progress.stop())
                self.root.after(0, lambda: self.status_text.set("❌ 오류가 발생했습니다."))
                self.root.after(0, lambda: messagebox.showerror("오류", f"작업 중 문제가 발생했습니다.\n{e}"))

        t = threading.Thread(target=_wrapper)
        t.daemon = True
        t.start()

    def start_srs_thread(self):
        doc, chk = self.path_srs_doc.get(), self.path_srs_chk.get()
        if not doc or not chk:
            messagebox.showwarning("입력 오류", "SRS 문서와 체크리스트를 모두 선택해주세요.")
            return
        
        save_path = self.get_save_path("SRS_Report.docx")

        # 1. 현재 콤보박스에 선택된 모델 이름 가져오기
        model_name = self.selected_model.get()
        
        # [수정됨] save_path를 두 번째 인자로 넣어주어야 합니다.
        # 순서: (실제함수, 래퍼가_쓸_경로, [실제함수에게_보낼_인자들...])
        self.run_thread_with_progress(
            self.controller.run_audit_process, 
            save_path,      # <--- 여기! (자동 열기 기능을 위해 래퍼가 사용)
            doc, chk, save_path, "SRS", self.log, model_name # <--- 여기서부터 실제 로직으로 전달됨
        )

    def start_sdd_thread(self):
        doc, chk = self.path_sdd_doc.get(), self.path_sdd_chk.get()
        if not doc or not chk:
            messagebox.showwarning("입력 오류", "SDD 문서와 체크리스트를 모두 선택해주세요.")
            return
        
        # ★ 1. 선택된 모델명 가져오기
        model_name = self.selected_model.get()
        
        save_path = self.get_save_path("SDD_Report.docx")
        
        # ★ 2. 맨 뒤에 model_name 추가해서 전달
        self.run_thread_with_progress(
            self.controller.run_audit_process, 
            save_path, 
            doc, chk, save_path, "SDD", self.log, model_name # <--- 추가!
        )

    def start_trace_thread(self):
            srs_doc = self.path_srs_doc.get()
            sdd_doc = self.path_sdd_doc.get()
            
            if not srs_doc or not sdd_doc:
                messagebox.showwarning("입력 오류", "추적성 분석을 위해 SRS와 SDD 문서가 모두 필요합니다.")
                return

            # 엑셀 파일(.xlsx)로 저장 경로 설정
            save_path = self.get_save_path("Trace_Matrix.xlsx")
            
            # 래퍼 함수를 통해 실행 (버튼 잠금 기능 활용)
            self.run_thread_with_progress(
                self.trace_manager.run_traceability_process, # TraceManager의 함수 호출
                save_path,
                srs_doc,
                sdd_doc, 
                save_path, 
                self.log
            )
if __name__ == "__main__":
    # 검사결과 저장할 폴더 생성
    output_folder = os.path.join(os.getcwd(), "results")
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)
        print(f"📂 새 폴더를 생성했습니다: {output_folder}")
    else:
        print(f"ℹ️ 폴더가 이미 존재하여 생성을 건너뜁니다: {output_folder}")
    
    # ★ themename 설정: 'flatly', 'cosmo', 'yeti', 'superhero' 등 사용 가능
    # root = ttk.Window(themename="flatly")
    # ★ 핵심 변경 사항: TkinterDnD.Tk()를 루트로 사용해야 DND 작동
    root = TkinterDnD.Tk()

    # ★ [추가] 회사 로고 적용하기
    # icon.png 파일이 같은 폴더에 있어야 합니다.
    try:
        # PhotoImage는 png, gif 등을 지원합니다.
        logo_img = tk.PhotoImage(file="logo.png") 
        
        # True: 모든 자식 윈도우(팝업 등)에도 이 아이콘 적용
        # False: 메인 윈도우에만 적용
        root.iconphoto(True, logo_img) 
    except Exception as e:
        # 파일이 없거나 오류가 나도 프로그램은 켜지게 함 (기본 깃털 아이콘 사용)
        print(f"로고 로드 실패: {e}")

    # ★ ttkbootstrap 스타일 수동 적용
    style = ttk.Style(theme="cosmo")

    app = QA_Audit_App(root)
    root.mainloop()