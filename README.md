# 📈 주식 백테스팅 및 분석 웹 애플리케이션

이것은 주식 거래 전략을 백테스팅하고 분석하기 위한 웹 기반 애플리케이션입니다. 사용자는 주식을 검색하고, 상세 정보를 확인하며, 주식 포트폴리오에 대한 다양한 거래 전략의 성과를 시뮬레이션할 수 있습니다.

## ✨ 주요 기능

*   **주식 검색:** 종목명 또는 코드로 주식을 검색합니다.
*   **주식 상세 정보:** 가격, 거래량 및 기타 주요 지표를 포함한 실시간 주식 정보를 봅니다.
*   **포트폴리오 백테스팅:**
    *   특정 가중치를 가진 주식 포트폴리오를 만듭니다.
    *   다양한 거래 전략을 사용하여 포트폴리오에 대한 백테스트를 실행합니다.
    *   초기 투자, 정기적 투자 및 리밸런싱 빈도를 설정합니다.
    *   다음을 포함한 상세한 백테스팅 리포트를 봅니다:
        *   초기 및 최종 포트폴리오 가치.
        *   순이익.
        *   총 수익률 (시간 가중).
        *   매수 후 보유 벤치마크 수익률.
        *   연환산 수익률 (CAGR).
        *   최대 낙폭 (MDD).
        *   최고 및 최저 연도 수익률.
        *   실행된 총 거래 수.
    *   대화형 차트로 포트폴리오 성과를 시각화합니다.
*   **거래 전략:**
    *   **RSI 전략:** 상대강도지수(RSI) 지표를 기반으로 합니다.
    *   **이동 평균 교차 전략:** 단기 및 장기 이동 평균의 교차를 사용합니다.
    *   **평균 회귀 (볼린저 밴드) 전략:** 볼린저 밴드를 사용하는 평균 회귀 전략입니다.
    *   **PBR 전략:** 주가순자산비율(PBR)을 기반으로 한 가치 투자 전략입니다.
    *   **배당 전략:** 고배당 수익률 주식에 투자하는 데 중점을 둔 전략입니다.

## 💻 기술 스택

*   **백엔드:** Flask (Python)
*   **프론트엔드:** HTML, CSS, JavaScript
*   **API:**
    *   한국투자증권(KIS) API (주식 데이터 및 거래용).
    *   DART (전자공시시스템) (재무 데이터용).
*   **라이브러리:**
    *   데이터 조작을 위한 Pandas.
    *   차트 생성을 위한 Matplotlib.
    *   API 호출을 위한 Requests.
    *   구성 관리를 위한 PyYAML.

## 📂 프로젝트 구조

```
├── app.py                  # 메인 Flask 애플리케이션
├── requirements.txt        # Python 의존성
├── .gitignore
├── README.md
├── config/                 # 구성 파일 (예: API 키)
├── files/                  # 데이터 파일 (예: 주식 마스터 파일)
├── modules/                # 핵심 애플리케이션 로직
│   ├── backtester.py       # 백테스팅 엔진
│   ├── dart_api.py         # DART API 상호작용
│   ├── kis_auth.py         # KIS API 인증
│   ├── stock_search.py     # 주식 검색 기능
│   └── kis_api/            # KIS API 엔드포인트 모듈
├── static/                 # 정적 자산 (CSS, JS)
├── strategy/               # 거래 전략 구현
└── templates/              # HTML 템플릿
```

## 🚀 설정 및 설치

1.  **저장소 복제:**
    ```bash
    git clone <repository-url>
    cd <repository-directory>
    ```

2.  **의존성 설치:**
    ```bash
    pip install -r requirements.txt
    ```

3.  **API 키 구성:**
    *   `config/kis_devlp.yaml` 파일을 만듭니다.
    *   이 파일에 KIS API 및 DART API 키를 추가합니다. 이러한 키를 얻는 방법에 대한 지침은 KIS 및 DART 설명서를 참조하십시오.
    *   예시 `kis_devlp.yaml`은 다음과 같을 수 있습니다:
       ```yaml
        #홈페이지에서 API서비스 신청시 받은 Appkey, Appsecret 값 설정
        #실전투자
        my_app: "앱키"
        my_sec: "앱키 시크릿"

        #모의투자
        paper_app: "모의투자 앱키"
        paper_sec: "모의투자 앱키 시크릿"

        # HTS ID
        my_htsid: "사용자 HTS ID"

        #계좌번호 앞 8자리
        my_acct_stock: "증권계좌 8자리"
        my_acct_future: "선물옵션계좌 8자리"
        my_paper_stock: "모의투자 증권계좌 8자리"
        my_paper_future: "모의투자 선물옵션계좌 8자리"

        #계좌번호 뒤 2자리
        my_prod: "01" # 종합계좌
        # my_prod: "03" # 국내선물옵션계좌
        # my_prod: "08" # 해외선물옵션 계좌
        # my_prod: "22" # 개인연금
        # my_prod: "29" # 퇴직연금

        #domain infos
        prod: "https://openapi.koreainvestment.com:9443" # 서비스
        ops: "ws://ops.koreainvestment.com:21000" # 웹소켓
        vps: "https://openapivts.koreainvestment.com:29443" # 모의투자 서비스
        vops: "ws://ops.koreainvestment.com:31000" # 모의투자 웹소켓

        my_token: ""

        # User-Agent; Chrome > F12 개발자 모드 > Console > navigator.userAgent > 자신의 userAgent 확인가능
        my_agent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36"

        # DART API Key
        # https://opendart.fss.or.kr/ 에서 발급받은 API 키를 입력하세요.
        dart_api_key: "YOUR_DART_API_KEY"
        ```

4.  **애플리케이션 실행:**
    ```bash
    python app.py
    ```

5.  **애플리케이션 접속:**
    *   웹 브라우저를 열고 `http://127.0.0.1:5000`으로 이동합니다.

## 📝 사용 방법

1.  **홈 페이지:** 메인 대시보드는 사용 가능한 거래 전략의 개요를 제공합니다.
2.  **검색 페이지:**
    *   검색창을 사용하여 종목명 또는 코드로 주식을 찾습니다.
    *   주식을 클릭하여 상세 정보를 봅니다.
3.  **백테스트 페이지:**
    *   포트폴리오에 주식을 추가하고 가중치를 설정합니다.
    *   백테스트 매개변수를 구성합니다:
        *   초기 투자 금액.
        *   백테스트 시작 및 종료 날짜.
        *   거래 전략 선택.
        *   정기적 투자 및 리밸런싱 빈도 설정.
    *   "백테스트 실행"을 클릭하여 시뮬레이션을 시작합니다.
    *   상세 리포트 및 성과 차트를 포함한 결과가 페이지에 표시됩니다.

## ⚠️ 면책 조항

이 애플리케이션은 교육 및 정보 제공 목적으로만 사용됩니다. 금융 조언으로 의도된 것이 아닙니다. 거래 전략 및 백테스팅 결과는 추가적인 연구 및 분석 없이 실제 거래에 사용되어서는 안 됩니다. 작성자는 이 애플리케이션을 사용하여 발생한 어떠한 금융 손실에 대해서도 책임지지 않습니다.
