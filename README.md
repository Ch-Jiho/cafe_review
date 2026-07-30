# ☕ 지역 카페 리뷰 워드클라우드

네이버 지도에서 수집한 지역별 카페 리뷰 데이터를 형태소 분석하여, 각 지역에서 자주 언급되는 키워드를 워드클라우드와 막대그래프로 보여주는 Streamlit 웹 애플리케이션입니다.

## 주요 기능

- 지역 선택 시 해당 지역 카페들의 리뷰 목록 확인
- [KoNLPy(Okt)](https://konlpy.org/)를 이용한 한국어 명사 추출 및 불용어 제거
- [WordCloud](https://github.com/amueller/word_cloud)를 이용한 키워드 워드클라우드 시각화
- 자주 언급된 단어 Top 20 막대그래프
- 사용자 정의 불용어 목록 편집 기능

## 데이터 수집 구조

Streamlit Cloud 환경에는 Chrome 브라우저가 없어 Selenium 기반 크롤링을 직접 실행할 수 없습니다. 따라서 이 프로젝트는 크롤링과 서빙을 분리하는 구조로 되어 있습니다.

1. `crawl_cafes.py`를 **로컬 PC에서 실행**하여 네이버 지도 카페 정보를 수집하고 `cafe_reviews.csv`로 저장
2. 배포되는 `app.py`는 로컬에서 생성한 CSV 파일만 읽어서 화면을 그림

## 프로젝트 구조

```
.
├── app.py               # Streamlit 웹 앱 (워드클라우드 시각화)
├── crawl_cafes.py       # 로컬 전용 네이버 지도 카페 리뷰 크롤러
├── cafe_reviews.csv     # 수집된 카페 리뷰 데이터 (region, title, contents)
├── BMDOHYEON_ttf.ttf    # 워드클라우드/그래프에 사용되는 한글 폰트
├── requirements.txt     # Python 패키지 의존성
└── packages.txt         # Streamlit Cloud용 시스템 패키지 (Java 등)
```

## 기술 스택

- [Streamlit](https://streamlit.io/) — 웹 UI
- [pandas](https://pandas.pydata.org/) — 데이터 처리
- [KoNLPy](https://konlpy.org/) (Okt) — 한국어 형태소 분석
- [WordCloud](https://github.com/amueller/word_cloud), [matplotlib](https://matplotlib.org/) — 시각화
- [Selenium](https://www.selenium.dev/) / [undetected-chromedriver](https://github.com/ultrafunkamsterdam/undetected-chromedriver) — 로컬 크롤링

## 설치

KoNLPy(Okt)는 내부적으로 Java(JVM)를 사용하므로 사전에 JDK가 설치되어 있어야 합니다.

```bash
pip install -r requirements.txt
```

## 실행 방법

### 1) Streamlit 앱 실행

`cafe_reviews.csv`가 프로젝트 폴더에 있는 상태에서 다음 명령으로 실행합니다.

```bash
streamlit run app.py
```

### 2) 카페 리뷰 크롤링 (로컬 전용)

크롤링은 Chrome 브라우저가 설치된 로컬 환경에서만 동작합니다.

```bash
python crawl_cafes.py --regions 서면 부산대 광안리 해운대 --target-count 10 --max-review 15
```

주요 옵션:

| 옵션 | 설명 | 기본값 |
| --- | --- | --- |
| `--regions` | 크롤링할 지역명 목록 (필수) | - |
| `--target-count` | 지역당 검색할 카페 수 | 10 |
| `--max-review` | 카페당 수집할 최대 리뷰 수 | 15 |
| `--headless` | 브라우저 창을 띄우지 않고 크롤링 | False |
| `--out` | 결과 CSV 저장 경로 | `cafe_reviews.csv` |

수집된 결과는 기존 CSV와 병합되며, 동일 지역·카페명은 최신 데이터로 덮어씁니다.

## 데이터 형식

`cafe_reviews.csv`는 다음 컬럼으로 구성됩니다.

| 컬럼 | 설명 |
| --- | --- |
| `region` | 검색 지역명 |
| `title` | 카페 상호명 |
| `contents` | 수집된 리뷰 본문 (여러 리뷰를 `/`로 연결) |

## Streamlit Cloud 배포 시 참고사항

`packages.txt`에 정의된 `default-jdk`를 통해 배포 환경에도 Java가 설치되어 KoNLPy가 정상 동작합니다. 단, 크롤링(`crawl_cafes.py`)은 배포 환경이 아닌 로컬에서만 실행해 CSV를 생성한 뒤 함께 업로드해야 합니다.
