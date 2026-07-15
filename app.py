import os
import time
from collections import Counter

import pandas as pd
import psutil
import streamlit as st
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm

import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from konlpy.tag import Okt
from wordcloud import WordCloud

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_PATH = os.path.join(BASE_DIR, "BMDOHYEON_ttf.ttf")
KOREAN_FONT = fm.FontProperties(fname=FONT_PATH)

DEFAULT_STOPWORDS = [
    "정도", "느낌", "생각", "매장", "방문", "사진", "오늘", "저희", "우리",
    "여기", "거기", "저기", "이거", "저거", "그거", "시간", "사람", "이번",
    "다음", "후기", "리뷰", "추천", "내돈", "내돈내산", "완전", "진짜", "정말",
]


def scrape_naver_map(driver, query, target_count=10, max_review=15, on_progress=None):
    """0715.ipynb의 scrape_naver_map을 그대로 가져와 tag 없이 (title, contents)만 반환하도록 정리."""
    driver.get(f"https://map.naver.com/p/search/{query}")
    time.sleep(5)

    result = []
    seen_titles = set()
    page = 1

    while len(result) < target_count:
        driver.switch_to.default_content()
        driver.switch_to.frame("searchIframe")

        try:
            WebDriverWait(driver, 10).until(
                EC.presence_of_all_elements_located((By.CSS_SELECTOR, "li.UEzoS.rTjJo"))
            )
        except Exception:
            break

        prev_count = -1
        items = driver.find_elements(By.CSS_SELECTOR, "li.UEzoS.rTjJo")
        while len(items) != prev_count:
            prev_count = len(items)
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(1.5)
            items = driver.find_elements(By.CSS_SELECTOR, "li.UEzoS.rTjJo")

        for idx in range(len(items)):
            if len(result) >= target_count:
                break

            driver.switch_to.default_content()
            driver.switch_to.frame("searchIframe")
            items = driver.find_elements(By.CSS_SELECTOR, "li.UEzoS.rTjJo")
            if idx >= len(items):
                break
            item = items[idx]

            blind = item.find_elements(By.CSS_SELECTOR, "span.place_blind")
            if any(b.text == "광고" for b in blind):
                continue

            try:
                name_el = item.find_element(By.CSS_SELECTOR, "span.TYaxT")
                title = name_el.text
            except Exception:
                continue

            if title in seen_titles:
                continue
            seen_titles.add(title)

            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", name_el)
            time.sleep(1)
            try:
                name_el.click()
            except Exception:
                driver.execute_script("arguments[0].click();", name_el)
            time.sleep(5)

            driver.switch_to.default_content()
            try:
                WebDriverWait(driver, 20).until(
                    EC.frame_to_be_available_and_switch_to_it((By.ID, "entryIframe"))
                )
                WebDriverWait(driver, 20).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR, "span.I2hj8"))
                )
            except Exception:
                continue

            review_list = []
            try:
                tabs = driver.find_elements(By.CSS_SELECTOR, "span.I2hj8")
                for tab in tabs:
                    if tab.text == "리뷰":
                        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", tab)
                        time.sleep(1)
                        tab.click()
                        break
                time.sleep(10)

                reviews = driver.find_elements(By.CSS_SELECTOR, "li.place_apply_pui.EjjAW")
                prev = -1
                while len(reviews) < max_review and len(reviews) != prev:
                    prev = len(reviews)
                    driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
                    time.sleep(1.5)
                    reviews = driver.find_elements(By.CSS_SELECTOR, "li.place_apply_pui.EjjAW")

                for r in reviews[:max_review]:
                    try:
                        more = r.find_elements(By.CSS_SELECTOR, "span.TeItc")
                        if more:
                            more[0].click()
                            time.sleep(1)
                        review_list.append(
                            r.find_element(By.CSS_SELECTOR, "div.pui__vn15t2").text.replace("\n", " ")
                        )
                    except Exception:
                        continue
            except Exception:
                pass

            contents = " / ".join(review_list)
            result.append([title, contents])
            if on_progress:
                on_progress(len(result), target_count, title)

        if len(result) < target_count:
            try:
                driver.switch_to.default_content()
                driver.switch_to.frame("searchIframe")
                page += 1
                page_box = driver.find_element(By.CSS_SELECTOR, "div.zRM9F")
                page_buttons = page_box.find_elements(By.TAG_NAME, "a")
                moved = False
                for btn in page_buttons:
                    if btn.text == str(page):
                        btn.click()
                        time.sleep(2)
                        moved = True
                        break
                if not moved:
                    break
            except Exception:
                break

    return result


def force_kill_driver(driver):
    """undetected_chromedriver의 quit()이 Windows에서 브라우저 프로세스를 완전히
    종료하지 못하는 경우가 있어, user_data_dir을 참조하는 chrome.exe 프로세스를
    직접 찾아 강제 종료한다."""
    pids_to_kill = set()

    browser_pid = getattr(driver, "browser_pid", None)
    if browser_pid:
        pids_to_kill.add(browser_pid)

    user_data_dir = getattr(driver, "user_data_dir", None)
    if user_data_dir:
        for proc in psutil.process_iter(["pid", "name", "cmdline"]):
            try:
                cmdline = proc.info["cmdline"] or []
                if proc.info["name"] == "chrome.exe" and any(user_data_dir in arg for arg in cmdline):
                    pids_to_kill.add(proc.info["pid"])
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

    for pid in pids_to_kill:
        try:
            p = psutil.Process(pid)
            for child in p.children(recursive=True):
                try:
                    child.kill()
                except psutil.NoSuchProcess:
                    pass
            p.kill()
        except psutil.NoSuchProcess:
            pass


@st.cache_data(show_spinner=False)
def collect_reviews(region: str, target_count: int, max_review: int, headless: bool):
    options = uc.ChromeOptions()
    if headless:
        options.add_argument("--headless=new")

    driver = uc.Chrome(options=options)
    try:
        rows = scrape_naver_map(driver, f"{region} 카페", target_count=target_count, max_review=max_review)
    finally:
        try:
            driver.quit()
        except Exception:
            pass
        force_kill_driver(driver)

    df = pd.DataFrame(rows, columns=["title", "contents"])
    df = df[df["contents"].astype(str).str.strip() != ""].reset_index(drop=True)
    return df


@st.cache_resource(show_spinner=False)
def get_okt():
    return Okt()


def extract_nouns(text: str, stopwords: set):
    okt = get_okt()
    nouns = okt.nouns(text)
    return [n for n in nouns if len(n) >= 2 and n not in stopwords]


st.set_page_config(page_title="지역 카페 리뷰 워드클라우드", page_icon="☕", layout="wide")

st.title("☕ 지역 카페 리뷰 워드클라우드")
st.caption("지역명을 입력하면 네이버 지도에서 카페를 검색하고, 리뷰를 모아 워드클라우드로 보여줍니다.")
st.info("실제 Chrome 브라우저로 네이버 지도를 크롤링하기 때문에 카페 수에 따라 수 분이 걸릴 수 있어요.", icon="⏳")

with st.sidebar:
    st.header("검색 설정")
    region = st.text_input("지역명", placeholder="예: 해운대, 서면, 광안리, 부산대")
    target_count = st.slider("검색할 카페 수", min_value=3, max_value=30, value=10)
    max_review = st.slider("가게당 최대 리뷰 수", min_value=3, max_value=30, value=15)
    headless = st.checkbox("브라우저 창 숨기기 (headless)", value=False, help="일부 환경에서 크롤링이 실패할 수 있습니다.")
    use_stopwords = st.checkbox("불용어 제거", value=True)
    stopwords_text = st.text_area(
        "불용어 목록 (쉼표로 구분)",
        value=", ".join(DEFAULT_STOPWORDS),
        disabled=not use_stopwords,
        height=100,
    )
    run = st.button("검색 시작", type="primary", use_container_width=True)

if run:
    if not region.strip():
        st.warning("지역명을 입력해주세요.")
    else:
        with st.spinner(f"'{region}' 카페 검색 및 리뷰 수집 중..."):
            try:
                df = collect_reviews(region.strip(), target_count, max_review, headless)
                st.session_state["df"] = df
                st.session_state["region"] = region.strip()
            except Exception as e:
                st.error(f"크롤링 중 오류가 발생했습니다: {e}")

if "df" in st.session_state:
    df = st.session_state["df"]
    result_region = st.session_state["region"]

    st.subheader(f"'{result_region}' 카페 검색 결과 ({len(df)}곳)")
    st.dataframe(df, use_container_width=True)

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
            st.error(f"형태소 분석 중 오류가 발생했습니다 (Java 설치 및 JAVA_HOME 환경변수를 확인해주세요): {e}")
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
    st.info("왼쪽 사이드바에서 지역명을 입력하고 '검색 시작'을 눌러주세요.")
