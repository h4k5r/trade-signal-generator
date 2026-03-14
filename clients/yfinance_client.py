import yfinance as yf

def get_ticker(symbol: str) -> yf.Ticker:
    """Initialize and return a yfinance Ticker object."""
    return yf.Ticker(symbol)
