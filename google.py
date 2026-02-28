import tkinter as tk
from tkinter import scrolledtext, messagebox
import urllib.request
import urllib.parse
import json
import re
import threading
import sys
import os

# ------------------------------------------------------------
# 0. 라이브러리 및 환경 변수 설정
# ------------------------------------------------------------
try:
    from dotenv import load_dotenv
    load_dotenv()  # .env 파일에서 환경변수 로드
except ImportError:
    pass

# ============================================================
# [설정] 환경변수 혹은 .env 파일에서 로드합니다.
# ============================================================
NAVER_CLIENT_ID = os.getenv("NAVER_CLIENT_ID", "")
NAVER_CLIENT_SECRET = os.getenv("NAVER_CLIENT_SECRET", "")
GOOGLE_SEARCH_API_KEY = os.getenv("GOOGLE_SEARCH_API_KEY", "")
GOOGLE_SEARCH_CX = os.getenv("GOOGLE_SEARCH_CX", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
SEARCH_LIMIT = 5  # 검색 결과 개수 (엔진당 5개 = 총 15개)

# ------------------------------------------------------------
# 라이브러리 로드
# ------------------------------------------------------------
os.environ['GRPC_VERBOSITY'] = 'ERROR'
os.environ['GLOG_minloglevel'] = '2'

try:
    import google.generativeai as genai
    from tkinterweb import HtmlFrame
    from duckduckgo_search import DDGS
except ImportError:
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("설치 필요", "파이참에서 다음 패키지를 설치하세요:\n\n1. google-generativeai\n2. tkinterweb\n3. duckduckgo-search\n4. python-dotenv (환경변수 관리용)")
    sys.exit(1)


# ------------------------------------------------------------
# 1. 검색 로직 (네이버 + 구글 + 덕덕고)
# ------------------------------------------------------------
def clean_html(text):
    return re.sub(re.compile('<.*?>'), '', text)


def search_naver(query):
    try:
        enc = urllib.parse.quote(query)
        url = f"https://openapi.naver.com/v1/search/webkr.json?query={enc}&display={SEARCH_LIMIT}"
        req = urllib.request.Request(url)
        req.add_header("X-Naver-Client-Id", NAVER_CLIENT_ID)
        req.add_header("X-Naver-Client-Secret", NAVER_CLIENT_SECRET)
        res = urllib.request.urlopen(req)
        if res.getcode() == 200:
            data = json.loads(res.read().decode('utf-8'))
            items = []
            for item in data['items']:
                items.append({
                    'source': 'Naver',
                    'title': clean_html(item['title']),
                    'link': item['link'],
                    'desc': clean_html(item['description'])
                })
            return items
    except:
        return []
    return []


def search_google(query):
    try:
        params = {'key': GOOGLE_SEARCH_API_KEY, 'cx': GOOGLE_SEARCH_CX, 'q': query, 'num': SEARCH_LIMIT}
        url = f"https://www.googleapis.com/customsearch/v1?{urllib.parse.urlencode(params)}"
        res = urllib.request.urlopen(url)
        if res.getcode() == 200:
            data = json.loads(res.read().decode('utf-8'))
            if 'items' not in data: return []
            items = []
            for item in data['items']:
                items.append({
                    'source': 'Google',
                    'title': item.get('title', 'No Title'),
                    'link': item.get('link', ''),
                    'desc': item.get('snippet', '').replace('\n', '')
                })
            return items
    except:
        return []
    return []


def search_duckduckgo(query):
    try:
        results = DDGS().text(query, max_results=SEARCH_LIMIT)
        items = []
        if results:
            for res in results:
                items.append({
                    'source': 'DuckDuckGo',
                    'title': res['title'],
                    'link': res['href'],
                    'desc': res['body']
                })
        return items
    except:
        return []
    return []


# ------------------------------------------------------------
# 2. AI 로직 (자동 모델 감지 기능 추가!)
# ------------------------------------------------------------
def find_working_model():
    """
    [핵심] 작동하는 모델을 자동으로 찾아서 반환하는 함수
    404 오류를 방지하기 위해 사용 가능한 모델 리스트를 직접 확인합니다.
    """
    try:
        genai.configure(api_key=GEMINI_API_KEY)

        # 1. 사용 가능한 모델 목록 조회
        for m in genai.list_models():
            if 'generateContent' in m.supported_generation_methods:
                # 1.5-flash가 있으면 최우선으로 선택
                if 'flash' in m.name: return m.name

        # 2. 없으면 gemini-pro 사용
        return 'models/gemini-pro'
    except:
        # 3. 목록 조회 실패시 안전하게 gemini-pro 반환
        return 'models/gemini-pro'


def get_ai_response(query, context):
    try:
        # 자동으로 작동하는 모델 이름을 가져옴
        model_name = find_working_model()

        model = genai.GenerativeModel(model_name)
        prompt = f"""
        당신은 최고의 검색 비서입니다.
        질문: "{query}"

        [수집된 정보]:
        {context}

        위 정보를 종합하여 질문에 대해 핵심만 명확하게 답변해주세요.
        """
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        return f"AI 응답 실패: {e}"


# ------------------------------------------------------------
# 3. GUI 앱 (Tkinter + Browser)
# ------------------------------------------------------------
class UltimateBrowser(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Ultimate AI Browser (Auto-Fix Ver)")
        self.geometry("1200x900")
        self.configure(bg="white")

        self.container = tk.Frame(self, bg="white")
        self.container.pack(fill=tk.BOTH, expand=True)

        # A. 검색 화면
        self.frame_search = tk.Frame(self.container, bg="white")
        self.frame_search.place(relwidth=1, relheight=1)

        self.lbl_logo = tk.Label(self.frame_search, text="Ultimate Search", font=("Product Sans", 36, "bold"),
                                 bg="white", fg="#333")
        self.lbl_logo.pack(pady=20)

        frame_bar = tk.Frame(self.frame_search, bg="white")
        frame_bar.pack(pady=10)
        self.entry_query = tk.Entry(frame_bar, width=60, font=("Arial", 14), bd=2, relief="solid")
        self.entry_query.pack(side=tk.LEFT, ipady=5)
        self.entry_query.bind("<Return>", self.start_search)

        btn_go = tk.Button(frame_bar, text="Search", command=self.start_search, bg="#4285F4", fg="white",
                           font=("Arial", 11, "bold"), padx=15)
        btn_go.pack(side=tk.LEFT, padx=10)

        self.text_result = scrolledtext.ScrolledText(self.frame_search, width=90, height=35, font=("Arial", 11),
                                                     padx=20, pady=20)
        self.text_result.pack(fill=tk.BOTH, expand=True, padx=30, pady=20)

        self.text_result.tag_config("header", foreground="#EA4335", font=("Arial", 16, "bold"))
        self.text_result.tag_config("link", foreground="#1a0dab", font=("Arial", 13, "bold", "underline"))
        self.text_result.tag_config("desc", foreground="#4d5156", spacing2=10)
        self.text_result.tag_config("src_n", foreground="white", background="#03C75A", font=("Arial", 9, "bold"))
        self.text_result.tag_config("src_g", foreground="white", background="#4285F4", font=("Arial", 9, "bold"))
        self.text_result.tag_config("src_d", foreground="white", background="#DE5833", font=("Arial", 9, "bold"))

        # B. 브라우저 화면
        self.frame_web = tk.Frame(self.container, bg="#f0f0f0")
        toolbar = tk.Frame(self.frame_web, bg="#e0e0e0", pady=5)
        toolbar.pack(fill=tk.X)
        btn_back = tk.Button(toolbar, text="◀ 결과로 돌아가기", command=self.hide_browser, bg="#EA4335", fg="white",
                             font=("Arial", 10, "bold"))
        btn_back.pack(side=tk.LEFT, padx=10)
        self.lbl_url = tk.Label(toolbar, text="", bg="#e0e0e0", fg="#333", font=("Arial", 10))
        self.lbl_url.pack(side=tk.LEFT, padx=10)

        self.html_frame = HtmlFrame(self.frame_web, horizontal_scrollbar="auto", messages_enabled=False)
        self.html_frame.pack(fill=tk.BOTH, expand=True)

    def start_search(self, event=None):
        query = self.entry_query.get()
        if not query.strip(): return

        self.text_result.config(state=tk.NORMAL)
        self.text_result.delete(1.0, tk.END)
        self.text_result.insert(tk.END, f"\n  🔍 '{query}' 검색 중... (Naver + Google + DuckDuckGo)\n")
        self.text_result.config(state=tk.DISABLED)

        threading.Thread(target=self.run_logic, args=(query,), daemon=True).start()

    def run_logic(self, query):
        # 1. 검색
        items = search_naver(query) + search_google(query) + search_duckduckgo(query)

        # 2. AI 요약 (자동 모델 감지)
        if not items:
            ai_ans = "검색 결과가 없습니다. 키를 확인하거나 인터넷 연결을 확인하세요."
        else:
            context = "\n".join([f"[{i['source']}] {i['title']}: {i['desc']}" for i in items])
            ai_ans = get_ai_response(query, context)

        # 3. 출력
        self.text_result.config(state=tk.NORMAL)
        self.text_result.delete(1.0, tk.END)

        self.text_result.insert(tk.END, "💡 AI Summary\n", "header")
        self.text_result.insert(tk.END, "-" * 80 + "\n")
        self.text_result.insert(tk.END, ai_ans + "\n\n")

        if items:
            self.text_result.insert(tk.END, f"📚 Search Results (Total {len(items)})\n", "header")
            self.text_result.insert(tk.END, "-" * 80 + "\n")

            for item in items:
                if item['source'] == 'Naver':
                    tag = "src_n"
                elif item['source'] == 'Google':
                    tag = "src_g"
                else:
                    tag = "src_d"

                self.text_result.insert(tk.END, f" {item['source']} ", tag)
                self.text_result.insert(tk.END, " " + item['link'][:60] + "...\n")
                self.text_result.insert(tk.END, item['title'] + "\n", ("link", item['link']))
                self.text_result.insert(tk.END, item['desc'] + "\n\n", "desc")

                self.text_result.tag_bind(item['link'], "<Button-1>",
                                          lambda e, url=item['link']: self.open_browser(url))
                self.text_result.tag_bind(item['link'], "<Enter>", lambda e: self.text_result.config(cursor="hand2"))
                self.text_result.tag_bind(item['link'], "<Leave>", lambda e: self.text_result.config(cursor="arrow"))

        self.text_result.config(state=tk.DISABLED)

    def open_browser(self, url):
        if not url.startswith("http"): url = "https://" + url
        self.frame_web.place(relwidth=1, relheight=1)
        self.lbl_url.config(text=url)
        self.html_frame.load_website(url)

    def hide_browser(self):
        self.frame_web.place_forget()


if __name__ == "__main__":
    app = UltimateBrowser()
    app.mainloop()