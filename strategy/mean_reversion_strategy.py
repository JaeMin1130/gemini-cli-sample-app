import pandas as pd

class MeanReversionBollingerBandsStrategy:
    """
    **볼린저 밴드 평균 회귀 전략**

    이 전략은 주가가 단기적으로 평균 가격에서 벗어나더라도, 장기적으로는 평균 가격으로 돌아오려는 '평균 회귀' 경향을 이용합니다. 이를 위해 볼린저 밴드를 기술적 지표로 사용합니다.

    **전략 로직:**
    1.  **볼린저 밴드 계산:**
        *   중심선: 특정 기간(예: 20일)의 이동평균선
        *   상단 밴드: 중심선 + (표준편차 * 2)
        *   하단 밴드: 중심선 - (표준편차 * 2)
    2.  **매수 신호:** 주가가 하단 밴드 아래로 떨어질 때. 이는 주가가 과매도 상태에 있다고 판단하고, 곧 평균으로 반등할 것을 기대하여 매수하는 신호입니다.
    3.  **매도 신호:** 주가가 상단 밴드 위로 올라갈 때. 이는 주가가 과매수 상태에 있다고 판단하고, 곧 평균으로 하락할 것을 기대하여 매도하는 신호입니다.

    이 전략은 변동성이 큰 시장에서 유용할 수 있지만, 추세가 강하게 형성되는 시장에서는 손실을 볼 수 있습니다.
    """
    
    def __init__(self, window=20, std_dev=2):
        self.window = window
        self.std_dev = std_dev

    def prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """Calculate Bollinger Bands"""
        data['middle_band'] = data['stck_clpr'].rolling(window=self.window).mean()
        data['std_dev'] = data['stck_clpr'].rolling(window=self.window).std()
        data['upper_band'] = data['middle_band'] + (data['std_dev'] * self.std_dev)
        data['lower_band'] = data['middle_band'] - (data['std_dev'] * self.std_dev)
        return data

    def generate_signal(self, day_data: pd.Series, holdings: dict, stock_code: str) -> dict:
        """Generate BUY/SELL signal"""
        if day_data['stck_clpr'] < day_data['lower_band'] and stock_code not in holdings:
            return {'type': 'BUY', 'stock': stock_code}
        elif day_data['stck_clpr'] > day_data['upper_band'] and stock_code in holdings:
            return {'type': 'SELL', 'stock': stock_code}
        return {'type': 'HOLD'}
