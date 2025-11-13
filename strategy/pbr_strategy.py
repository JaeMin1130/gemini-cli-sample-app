import pandas as pd
import logging
from typing import Dict, Any

from modules.kis_api.inquire_price import inquire_price
from modules.stock_search import get_all_stocks

logger = logging.getLogger(__name__)

class PBRStrategy:
    """
    **PBR (Price-to-Book Ratio) 전략**

    이 전략은 주가순자산비율(PBR)을 사용하여 기업의 가치를 평가하고, 저평가된 주식을 찾아 투자하는 가치 투자 전략입니다. PBR은 주가를 주당순자산으로 나눈 값으로, 기업의 순자산 대비 주가가 얼마나 되는지를 나타냅니다. 일반적으로 PBR이 낮을수록 기업의 자산 가치에 비해 주가가 저평가되어 있다고 판단합니다.

    **전략 로직:**
    1.  **종목 선정:** 전체 시장(예: 코스피, 코스닥)의 종목들을 대상으로 합니다.
    2.  **PBR 데이터 수집:** 각 종목의 현재 PBR 값을 조회합니다.
    3.  **종목 랭킹:** PBR이 낮은 순서대로 종목들을 정렬합니다. (PBR이 낮을수록 저평가된 것으로 간주)
    4.  **매수 신호:** PBR이 가장 낮은 상위 N개 종목을 매수 대상으로 선정합니다. (예: 상위 20% 또는 상위 10개 종목)
    5.  **매도 신호:**
        *   보유 종목의 PBR이 상승하여 더 이상 저평가 구간이 아니라고 판단될 때 (예: PBR이 특정 기준 이상으로 상승)
        *   또는 주기적인 리밸런싱 시점에 새로운 저PBR 종목으로 교체할 때 매도합니다.

    **장점:**
    *   기업의 내재 가치에 기반한 투자로, 장기적인 관점에서 안정적인 수익을 추구할 수 있습니다.
    *   시장 변동성에 비교적 덜 민감할 수 있습니다.

    **단점:**
    *   PBR이 낮다고 해서 반드시 좋은 기업은 아니며, 성장성이 낮거나 사업 모델에 문제가 있는 경우일 수도 있습니다.
    *   가치주가 시장에서 소외되는 기간이 길어질 경우 장기간 수익을 내지 못할 수 있습니다.
    *   PBR 외에 다른 재무 지표나 정성적 분석이 병행되어야 더욱 효과적입니다.
    """
    def __init__(self, top_n_stocks=20):
        self.top_n_stocks = top_n_stocks
        self.current_holdings = {} # To keep track of holdings for signal generation

    def prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        PBR 전략은 주로 종목 선정 단계에서 PBR 값을 활용하므로,
        시계열 데이터 자체에 PBR을 추가하는 대신,
        generate_signal 단계에서 PBR을 조회하여 사용합니다.
        """
        return data

    def generate_signal(self, day_data: pd.Series, holdings: Dict[str, Any], stock_code: str) -> Dict[str, Any]:
        """
        PBR을 기반으로 매수/매도 신호를 생성합니다.
        이 예시에서는 단순화를 위해 특정 시점에 PBR이 낮은 종목을 매수하고,
        보유 중인 종목이 매수 대상에서 벗어나면 매도하는 로직을 가정합니다.
        실제 백테스팅에서는 전체 종목의 PBR을 주기적으로 재평가하여 포트폴리오를 리밸런싱해야 합니다.
        """
        # 이 부분은 백테스터의 전체 로직과 통합될 때 더 정교하게 구현되어야 합니다.
        # 여기서는 단일 종목에 대한 PBR 조회 및 신호 생성 예시를 보여줍니다.

        # PBR 값을 가져옵니다. (inquire_price 함수를 통해)
        try:
            # inquire_price는 실시간 데이터를 가져오므로, 백테스팅 시점의 과거 PBR을 가져오기 어렵습니다.
            # 실제 백테스팅에서는 과거 특정 시점의 PBR 데이터를 조회하는 메커니즘이 필요합니다.
            # 여기서는 예시를 위해 현재 시점의 inquire_price를 사용하지만,
            # 백테스터는 과거 데이터를 기반으로 동작해야 함을 인지해야 합니다.
            stock_details = inquire_price(
                env_dv="demo", # 백테스팅이므로 demo 환경 사용
                fid_cond_mrkt_div_code="J", # KRX 시장
                fid_input_iscd=stock_code
            )
            
            if not stock_details.empty and 'pbr' in stock_details.columns:
                current_pbr = float(stock_details.iloc[0]['pbr'])
                # logger.debug(f"Stock {stock_code} PBR: {current_pbr}")

                # 단순화된 매수/매도 로직 (실제 리밸런싱 로직은 백테스터에서 구현)
                # PBR이 낮으면 매수 (예: PBR < 1.0)
                if current_pbr < 1.0 and stock_code not in holdings:
                    return {'type': 'BUY', 'stock': stock_code}
                # PBR이 높으면 매도 (예: PBR > 2.0)
                elif current_pbr > 2.0 and stock_code in holdings:
                    return {'type': 'SELL', 'stock': stock_code}
            else:
                logger.warning(f"Could not retrieve PBR for stock {stock_code}")

        except Exception as e:
            logger.error(f"Error fetching PBR for {stock_code}: {e}")
        
        return {'type': 'HOLD'}

    def get_ranked_stocks(self, stock_list: list) -> pd.DataFrame:
        """
        주어진 종목 리스트에서 PBR이 낮은 순서대로 종목을 랭킹합니다.
        이 함수는 백테스터의 초기 종목 선정 및 주기적인 리밸런싱에 사용될 수 있습니다.
        """
        pbr_data = []
        for stock_info in stock_list:
            stock_code = stock_info['code']
            try:
                stock_details = inquire_price(
                    env_dv="demo",
                    fid_cond_mrkt_div_code="J",
                    fid_input_iscd=stock_code
                )
                if not stock_details.empty and 'pbr' in stock_details.columns:
                    pbr_value = float(stock_details.iloc[0]['pbr'])
                    pbr_data.append({'code': stock_code, 'name': stock_info['name'], 'pbr': pbr_value})
            except Exception as e:
                logger.warning(f"Could not retrieve PBR for {stock_code}: {e}")
        
        pbr_df = pd.DataFrame(pbr_data)
        if pbr_df.empty:
            return pd.DataFrame()
        
        # PBR이 낮은 순서대로 정렬
        pbr_df.sort_values(by='pbr', ascending=True, inplace=True)
        
        # 상위 N개 종목 선택
        return pbr_df.head(self.top_n_stocks)

