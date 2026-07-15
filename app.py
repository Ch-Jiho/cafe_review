import os
from collections import Counter

import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm

from konlpy.tag import Okt
from wordcloud import WordCloud

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_PATH = os.path.join(BASE_DIR, "BMDOHYEON_ttf.ttf")
DATA_PATH = os.path.join(BASE_DIR, "cafe_reviews.csv")
KOREAN_FONT = fm.FontProperties(fname=FONT_PATH)

DEFAULT_STOPWORDS = [
    "정도", "느낌", "생각", "매장", "방문", "사진", "오늘", "저희", "우리",
    "여기", "거기", "저기", "이거", "저거", "그거", "시간", "사람", "이번",
    "다음", "후기", "리뷰", "추천", "내돈", "내돈내산", "완전", "진짜", "정말",
]


@st.cache_data(show_spinner=False)
def load_data():
    df = pd.read_csv(DATA_PATH)
    df["contents"] = df["contents"].fillna("")
    return df


@st.cache_resource(show_spinner=False)
def get_okt():
    return Okt()


def extract_nouns(text: str, stopwords: set):
    okt = get_okt()
    nouns = okt.nouns(text)
    return [n for n in nouns if len(n) >= 2 and n not in stopwords]


def find_region(input_region: str, available_regions: list):
    normalized = input_region.strip()
    for r in available_regions:
        if r == normalized:
            return r
    for r in available_regions:
        if normalized in r or r in normalized:
            return r
    return None


st.set_page_config(page_title="지역 카페 리뷰 워드클라우드", page_icon="☕", layout="wide")

st.title("☕ 지역 카페 리뷰 워드클라우드")
st.caption("지역명을 입력하면 미리 수집된 카페 리뷰 데이터로 워드클라우드를 보여줍니다.")

if not os.path.exists(DATA_PATH):
    st.error(
        "cafe_reviews.csv 데이터 파일을 찾을 수 없습니다. "
        "로컬에서 crawl_cafes.py로 리뷰를 수집한 뒤 이 앱과 같은 폴더에 CSV를 올려주세요."
    )
    st.stop()

data = load_data()
available_regions = sorted(data["region"].dropna().unique().tolist())

with st.sidebar:
    st.header("검색 설정")
    with st.expander("현재 수집된 지역 목록"):
        st.write(", ".join(available_regions) if available_regions else "없음")
    region = st.text_input("지역명", placeholder="예: " + (available_regions[0] if available_regions else "해운대"))
    use_stopwords = st.checkbox("불용어 제거", value=True)
    stopwords_text = st.text_area(
        "불용어 목록 (쉼표로 구분)",
        value=", ".join(DEFAULT_STOPWORDS),
        disabled=not use_stopwords,
        height=100,
    )
    run = st.button("검색", type="primary", use_container_width=True)

if run:
    if not region.strip():
        st.warning("지역명을 입력해주세요.")
    else:
        matched = find_region(region, available_regions)
        if matched is None:
            st.warning(
                f"'{region}'에 대한 데이터가 없습니다. "
                f"수집된 지역: {', '.join(available_regions) if available_regions else '없음'}"
            )
            st.session_state.pop("df", None)
        else:
            st.session_state["df"] = data[data["region"] == matched].reset_index(drop=True)
            st.session_state["region"] = matched

if "df" in st.session_state:
    df = st.session_state["df"]
    result_region = st.session_state["region"]

    st.subheader(f"'{result_region}' 카페 검색 결과 ({len(df)}곳)")
    st.dataframe(df[["title", "contents"]], use_container_width=True)

    all_text = " ".join(df["contents"].astype(str))

    if not all_text.strip():
        st.info("수집된 리뷰가 없습니다.")
    else:
        stopwords = set()
        if use_stopwords:
            stopwords = {w.strip() for w in stopwords_text.split(",") if w.strip()}

        try:
            nouns = extract_nouns(all_text, stopwords)
        except Exception as e:
            st.error(f"형태소 분석 중 오류가 발생했습니다 (Java 설치를 확인해주세요): {e}")
            nouns = []

        if nouns:
            counter = Counter(nouns)

            wc = WordCloud(background_color="white", font_path=FONT_PATH, width=1000, height=600)
            cloud = wc.generate_from_frequencies(counter)

            fig, ax = plt.subplots(figsize=(10, 6))
            ax.imshow(cloud)
            ax.axis("off")
            ax.set_title(result_region, fontproperties=KOREAN_FONT, fontsize=16)
            st.pyplot(fig)

            st.subheader("자주 언급된 단어 Top 20")
            top_words = counter.most_common(20)
            top_df = pd.DataFrame(top_words, columns=["단어", "빈도"]).set_index("단어")
            st.bar_chart(top_df)
        else:
            st.info("추출된 명사가 없습니다.")
else:
    st.info("왼쪽 사이드바에서 지역명을 입력하고 '검색'을 눌러주세요.")
