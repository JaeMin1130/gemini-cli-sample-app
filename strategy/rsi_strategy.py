import pandas as pd

class RsiStrategy:
    """
    **RSI(상대강도지수) 전략**

    이 전략은 RSI(Relative Strength Index) 지표를 사용하여 주식의 과매수 또는 과매도 상태를 판단하고, 이를 기반으로 매매 시점을 결정합니다. RSI는 주가 상승과 하락의 상대적인 강도를 나타내는 모멘텀 지표입니다.

    **전략 로직:**
    1.  **RSI 계산:**
        *   특정 기간(예: 14일) 동안의 주가 상승폭과 하락폭을 비교하여 계산합니다.
        *   RSI 값은 0과 100 사이에서 움직입니다.
    2.  **매수 신호:** RSI가 특정 기준(예: 30) 이하로 떨어질 때. 이는 주가가 과매도 상태에 있다고 판단하고, 곧 반등할 가능성이 높다고 보아 매수하는 신호입니다.
    3.  **매도 신호:** RSI가 특정 기준(예: 70) 이상으로 올라갈 때. 이는 주가가 과매수 상태에 있다고 판단하고, 곧 하락할 가능성이 높다고 보아 매도하는 신호입니다.

    이 전략은 단기적인 가격 변동을 포착하는 데 유용하지만, 강한 추세가 지속될 경우 너무 일찍 매도하거나 매수하는 실수를 범할 수 있습니다.
    """
    
    def __init__(self, rsi_period=14, buy_threshold=30, sell_threshold=70):
        self.rsi_period = rsi_period
        self.buy_threshold = buy_threshold
        self.sell_threshold = sell_threshold

    def prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        """Calculate RSI indicator"""
        delta = data['stck_clpr'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=self.rsi_period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=self.rsi_period).mean()
        rs = gain / loss
        data['rsi'] = 100 - (100 / (1 + rs))
        return data

    def generate_signal(self, day_data: pd.Series, holdings: dict, stock_code: str) -> dict:
        """Generate BUY/SELL signal"""
        if day_data['rsi'] < self.buy_threshold and stock_code not in holdings:
            return {'type': 'BUY', 'stock': stock_code}
        if day_data['rsi'] > self.sell_threshold and stock_code in holdings:
            return {'type': 'SELL', 'stock': stock_code}
        return {'type': 'HOLD'}
