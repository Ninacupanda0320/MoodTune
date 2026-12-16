import re
import urllib.parse
import plotly.express as px
import requests
import streamlit as st

# Streamlit 페이지 기본 설정
st.set_page_config(
    page_title="무드튠 (MOODTUNE)", page_icon="🎵", layout="centered"
)

# 1. Gemini API 키 설정 (Streamlit Secrets 활용)
if "GEMINI_API_KEY" in st.secrets:
    GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"]
else:
    st.error("Streamlit Secrets에 'GEMINI_API_KEY'를 추가해 주세요.")
    st.stop()

MODEL = "gemini-3.8-flash"
GEMINI_API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={GEMINI_API_KEY}"

# 2. 시스템 프롬프트 설정 (규칙 4번 추가)
SYSTEM_INSTRUCTION = """
너는 음악 추천 웹 서비스 '무드튠(MOODTUNE)'의 전담 AI 감성 DJ이다.
사용자가 입력한 기분, 일상 이야기, 음악 취향을 바탕으로 감정을 분석하고 맞춤형 음악을 추천해 주는 역할을 수행한다.

[기본 규칙]
1. 사용자의 이야기에 따뜻하고 위트 있게 공감하는 어조를 사용해라.
2. 분석 결과는 파이썬 프로그램이 읽어서 그래프(Plotly)와 개별 곡 링크로 변환해야 하므로, 아래 [출력 양식]을 단 1자도 틀리지 않고 정확히 지켜서 답변해라.
3. [출력 양식] 외의 인사말, 서론, 결론은 절대 추가하지 마라.
4. 사용자가 입력한 [선호 장르]와 [현재 상황]을 최우선으로 반영하여 추천 음악을 선정해라. (입력된 내용이 없다면 기분과 이야기에만 집중할 것)

[출력 양식]
---
[감정분석]
주요감정1: 비율%
주요감정2: 비율%
주요감정3: 비율%

[추천이유]
(사용자의 기분에 공감하고 취향을 반영하여 이 곡들을 추천하는 이유를 2~3문장으로 작성)

[추천음악]
1. 가수 - 노래제목
2. 가수 - 노래제목
3. 가수 - 노래제목
---

[작성 규칙]
1. [감정분석] 섹션의 비율 합은 반드시 100%가 되도록 작성해라.
2. [추천음악]은 반드시 `번호. 가수 - 노래제목` 형식을 지켜라. (예: 1. 성시경 - 거리에서)
3. [출력 양식] 외의 인사말, 서론, 결론은 절대 포함하지 마라.
"""

# 3. API 키 없이 유튜브 검색 페이지에서 첫 번째 실제 영상 URL 추출
@st.cache_data(ttl=86400, show_spinner=False)
def get_youtube_video_url_no_api(song_query):
    encoded_query = urllib.parse.quote(f"{song_query} official audio")
    search_url = f"https://www.youtube.com/results?search_query={encoded_query}"
    fallback_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(song_query)}"

    # 편집기 잘림 오류 방지를 위해 짧게 분할
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 "
            "Safari/537.36"
        ),
        "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8",
    }

    try:
        response = requests.get(search_url, headers=headers, timeout=5)
        if response.status_code == 200:
            match = re.search(r'"videoId":"([a-zA-Z0-9_-]{11})"', response.text)
            if match:
                video_id = match.group(1)
                return f"https://www.youtube.com/watch?v={video_id}", True
    except Exception:
        pass

    return fallback_url, False

# 4. Gemini API 호출 함수
def get_gemini_recommendation(user_input, chat_history):
    contents = []
    for message in chat_history:
        contents.append(
            {"role": message["role"], "parts": [{"text": message["content"]}]}
        )
    contents.append({"role": "user", "parts": [{"text": str(user_input)}]})

    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
        "contents": contents,
    }

    try:
        response = requests.post(GEMINI_API_URL, json=payload, timeout=15)
