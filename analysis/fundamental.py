"""
Fundamental analysis module for calculating key financial indicators.
"""
import pandas as pd
from clients.yfinance_client import get_ticker

# Weights for each fundamental indicator used in calculate_fundamental_signal.
# Higher weight = more influence on the final fundamental_score.
# Weights should sum to any value; the score is normalised automatically.
# Rationale:
#   Profitability (ROE, ROA, Net Profit Margin) and valuation (PE, PEG) are
#   the most critical drivers for long-term equity quality.
#   Liquidity and dividend metrics are helpful but secondary signals.
INDICATOR_WEIGHTS: dict[str, float] = {
    # --- Valuation (total weight: 25) ---
    # PE and PEG are given the highest weight because they directly correlate earnings to price
    # and adjust for growth, which are primary drivers of long-term value.
    'pe_ratio':           8.0,   # High weight: Most widely accepted baseline valuation metric.
    'pb_ratio':           4.0,   # Lower weight: Less relevant for tech/asset-light companies.
    'ps_ratio':           3.0,   # Lowest weight: Sales don't equal profit; mainly useful for pre-earnings companies.
    'peg_ratio':          6.0,   # High weight: Crucial context for P/E by factoring in expected growth.
    'ev_ebitda':          4.0,   # Moderate weight: Good for acquisition value, but less relevant for retail investors.
    
    # --- Profitability (total weight: 35) ---
    # Profitability is the most critical driver for long-term equity quality, hence the highest total weight.
    'roe':               12.0,   # Highest weight overall: The ultimate measure of management efficiency at compounding shareholder capital.
    'roa':                8.0,   # High weight: Shows raw operational efficiency before leverage.
    'gross_margin':       5.0,   # Moderate weight: Good indicator of pricing power and moats.
    'operating_margin':   6.0,   # Higher than gross/net: Shows pure business profitability before taxes/interest.
    'net_profit_margin':  4.0,   # Lower weight: Can be skewed by one-time tax events or non-operating income.
    
    # --- Liquidity / Solvency (total weight: 20) ---
    # Solvency is a pass/fail safety check; it prevents blowups but doesn't drive upside.
    'current_ratio':      5.0,   # Moderate weight: Standard measure of near-term survival.
    'quick_ratio':        5.0,   # Moderate weight: Stricter than current ratio, removes illiquid inventory.
    'debt_to_equity':    10.0,   # High weight: Leverage is a major risk factor; high debt can wipe out equity in downturns.
    
    # --- Cash Flow / Dividends (total weight: 15) ---
    # Cash flow confirms earnings are real, while dividends are just one way to allocate capital.
    'free_cashflow':      8.0,   # High weight: Profits can be manipulated; free cash flow is harder to fake and funds growth/returns.
    'dividend_yield':     4.0,   # Lower weight: High yields can sometimes indicate distressed price drops (value traps); many great companies pay zero dividends.
    'payout_ratio':       3.0,   # Lowest weight: Only matters if the company pays a dividend to check sustainability.
}

def get_fundamental_data(symbol: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Fetch raw fundamental data and compute fundamental indicators for a given symbol.
    Returns three pandas DataFrames:
        - First DataFrame: symbol and indicator values.
        - Second DataFrame: symbol and 'Pass'/'Fail' for indicators based on simple predefined thresholds.
        - Third DataFrame: symbol, fundamental_score (%), and pipeline_status (QUALIFIED/WATCHLIST/REJECT).
    """
    ticker = get_ticker(symbol)
    
    # Get basic info
    info = ticker.info
    price = info.get('currentPrice') or info.get('regularMarketPrice')
    eps = info.get('trailingEps')
    book_value_per_share = info.get('bookValue')
    annual_dividend = info.get('dividendRate', 0.0)
    
    # Get balance sheet data
    bs = ticker.balance_sheet
    shareholder_equity = None
    total_debt = None
    current_assets = None
    current_liabilities = None
    inventory = None
    total_assets = None
    
    if bs is not None and not bs.empty:
        if 'Stockholders Equity' in bs.index:
            shareholder_equity = bs.loc['Stockholders Equity'].iloc[0]
        if 'Total Debt' in bs.index:
            total_debt = bs.loc['Total Debt'].iloc[0]
        if 'Current Assets' in bs.index:
            current_assets = bs.loc['Current Assets'].iloc[0]
        if 'Current Liabilities' in bs.index:
            current_liabilities = bs.loc['Current Liabilities'].iloc[0]
        if 'Inventory' in bs.index:
            inventory = bs.loc['Inventory'].iloc[0]
        if 'Total Assets' in bs.index:
            total_assets = bs.loc['Total Assets'].iloc[0]
            
    # Get income statement data
    inc = ticker.income_stmt
    net_income = None
    
    if inc is not None and not inc.empty:
        if 'Net Income' in inc.index:
            net_income = inc.loc['Net Income'].iloc[0]
            
    # Extract revenue per share from info (fallback for PS ratio)
    revenue_per_share = info.get('revenuePerShare')
    
    # Pre-calculated metrics from yfinance info
    pe_ratio = get_pe_ratio(info)
    pb_ratio = get_pb_ratio(info)
    ps_ratio = get_ps_ratio(info)
    peg_ratio = get_peg_ratio(info)
    ev_ebitda = get_ev_ebitda(info)
    ev_revenue = get_ev_revenue(info)
    
    roe = get_roe(info)
    roa = get_roa(info)
    gross_margin = get_gross_margin(info)
    operating_margin = get_operating_margin(info)
    net_profit_margin = get_net_profit_margin(info)
    
    current_ratio = get_current_ratio(info)
    quick_ratio = get_quick_ratio(info)
    debt_to_equity = get_debt_to_equity(info)
    
    dividend_yield = get_dividend_yield(info)
    payout_ratio = get_payout_ratio(info)
    free_cashflow = get_free_cashflow(info)
    
    # Fallbacks for variables not directly present or needing manual calculation
    if pe_ratio is None and price and eps:
        pe_ratio = calculate_pe_ratio(price, eps)
        
    if pb_ratio is None and price and book_value_per_share:
        pb_ratio = calculate_pb_ratio(price, book_value_per_share)
        
    if ps_ratio is None and price and revenue_per_share:
        ps_ratio = calculate_ps_ratio(price, revenue_per_share)
        
    if dividend_yield is None and annual_dividend is not None and price:
        # yfinance dividendYield is typically a decimal (e.g. 0.05 for 5%),
        # if calculated manually we also return decimal or percentage.
        # Let's keep it consistent: manual calculates % by default, but we'll adapt.
        dividend_yield = calculate_dividend_yield(annual_dividend, price)
    else:
        if dividend_yield is not None:
            dividend_yield = dividend_yield * 100  # Convert to percentage
            
    if roe is None and net_income and shareholder_equity:
        roe = calculate_roe(net_income, shareholder_equity)
    else:
        if roe is not None: roe = roe * 100
        
    if roa is None and net_income and total_assets:
        roa = calculate_roa(net_income, total_assets)
    else:
        if roa is not None: roa = roa * 100
        
    if gross_margin is not None: gross_margin = gross_margin * 100
    if operating_margin is not None: operating_margin = operating_margin * 100
    if net_profit_margin is not None: net_profit_margin = net_profit_margin * 100
    if payout_ratio is not None: payout_ratio = payout_ratio * 100

    if debt_to_equity is None and total_debt is not None and shareholder_equity:
        debt_to_equity = calculate_debt_to_equity(total_debt, shareholder_equity)
        
    if current_ratio is None and current_assets is not None and current_liabilities:
        current_ratio = calculate_current_ratio(current_assets, current_liabilities)
        
    if quick_ratio is None and current_assets is not None and current_liabilities:
        quick_ratio = calculate_quick_ratio(current_assets, inventory, current_liabilities)

    # Prepare Flat Indicator Dictionary
    indicators = {
        'symbol': symbol,
        'price': price,
        'pe_ratio': pe_ratio,
        'pb_ratio': pb_ratio,
        'ps_ratio': ps_ratio,
        'peg_ratio': peg_ratio,
        'ev_ebitda': ev_ebitda,
        'ev_revenue': ev_revenue,
        'roe': roe,
        'roa': roa,
        'gross_margin': gross_margin,
        'operating_margin': operating_margin,
        'net_profit_margin': net_profit_margin,
        'current_ratio': current_ratio,
        'quick_ratio': quick_ratio,
        'debt_to_equity': debt_to_equity,
        'dividend_yield': dividend_yield,
        'payout_ratio': payout_ratio,
        'free_cashflow': free_cashflow
    }
    
    # Define thresholds
    # Note: These are standard textbook rules of thumb but may vary highly by sector
    criteria = {
        'pe_ratio': lambda x: x is not None and 0 < x <= 25,
        'pb_ratio': lambda x: x is not None and 0 < x <= 3,
        'ps_ratio': lambda x: x is not None and 0 < x <= 5,
        'peg_ratio': lambda x: x is not None and 0 < x <= 1.5,
        'ev_ebitda': lambda x: x is not None and 0 < x <= 15,
        'ev_revenue': lambda x: x is not None and 0 < x <= 5,
        'roe': lambda x: x is not None and x >= 15,
        'roa': lambda x: x is not None and x >= 5,
        'gross_margin': lambda x: x is not None and x >= 30,
        'operating_margin': lambda x: x is not None and x >= 15,
        'net_profit_margin': lambda x: x is not None and x >= 10,
        'current_ratio': lambda x: x is not None and x >= 1.0,
        'quick_ratio': lambda x: x is not None and x >= 1.0,
        'debt_to_equity': lambda x: x is not None and x <= 200, # If in percentage (e.g. 150 = 1.5) or 2.0 based on how data comes out. YFinance normally uses raw decimal for debtToEquity but occasionally percentage. Assuming percentage.
        'dividend_yield': lambda x: x is not None and x > 0,
        'payout_ratio': lambda x: x is not None and 0 <= x <= 60,
        'free_cashflow': lambda x: x is not None and x > 0,
    }
    
    # Adjust debt_to_equity rule of thumb if we know it's a percentage
    # yfinance often gives debtToEquity as a raw number like 115.0 meaning 115% or 1.15.
    # So we'll use <= 200 as a very rough bound.

    grades = {'symbol': symbol, 'price': price} # Price doesn't get graded
    
    for key, value in indicators.items():
        if key in ('symbol', 'price'):
            continue
            
        if value is None:
            grades[key] = 'N/A'
        elif key in criteria:
            grades[key] = 'Pass' if criteria[key](value) else 'Fail'
        else:
            grades[key] = 'N/A'

    # Convert None values to 'N/A' for the values DataFrame
    final_indicators = {}
    for k, v in indicators.items():
        if v is None:
            final_indicators[k] = 'N/A'
        else:
            final_indicators[k] = v
            
    # Create DataFrames
    df_values = pd.DataFrame([final_indicators])
    df_grades = pd.DataFrame([grades])
    
    # Calculate aggregate signal, creating a 3rd distinct DataFrame
    df_signal = calculate_fundamental_signal(df_grades)
    
    return df_values, df_grades, df_signal

def calculate_fundamental_signal(
    df_pass_fail: pd.DataFrame,
    weights: dict[str, float] | None = None,
) -> pd.DataFrame:
    """
    Calculate a **weighted** aggregate fundamental score and pipeline status
    signal based on the Pass/Fail grades of the fundamental indicators.

    Args:
        df_pass_fail: DataFrame returned by get_fundamental_data containing
                      Pass / Fail / N/A grades per indicator.
        weights: Optional custom weight mapping {indicator: weight}.  When
                 None (default) the module-level INDICATOR_WEIGHTS are used.

    Returns:
        A new DataFrame with columns: symbol, fundamental_score (0-100 %),
        pipeline_status (QUALIFIED / WATCHLIST / REJECT).

    Scoring:
        Only indicators present in *weights* and that have a 'Pass' or 'Fail'
        grade (i.e. not 'N/A') contribute to the score.  N/A indicators are
        excluded from both the earned-weight numerator and the total-weight
        denominator so that missing data doesn't unfairly penalise a stock.
    """
    if weights is None:
        weights = INDICATOR_WEIGHTS

    def _row_score(row: pd.Series) -> float:
        earned = 0.0
        total  = 0.0
        for indicator, w in weights.items():
            if indicator not in row.index:
                continue
            grade = row[indicator]
            if grade == 'N/A':   # skip missing indicators entirely
                continue
            total += w
            if grade == 'Pass':
                earned += w
        return (earned / total * 100) if total > 0 else 0.0

    fundamental_score = df_pass_fail.apply(_row_score, axis=1)

    def determine_status(score: float) -> str:
        if score >= 75: return "QUALIFIED"   # Move to Technical Filter
        if score >= 50: return "WATCHLIST"   # Borderline
        return "REJECT"                      # Fundamentals too weak

    pipeline_status = fundamental_score.apply(determine_status)

    return pd.DataFrame({
        'symbol':            df_pass_fail['symbol'],
        'fundamental_score': fundamental_score,
        'pipeline_status':   pipeline_status,
    })

def calculate_pe_ratio(price: float, eps: float) -> float | None:
    """
    Calculate Price-to-Earnings (P/E) Ratio.

    Args:
        price: Current stock price.
        eps: Earnings Per Share.

    Returns:
        P/E ratio, or None if EPS is zero or negative.
    """
    try:
        if eps is None or eps <= 0:
            return None
        return float(price) / float(eps)
    except Exception:
        return None

def calculate_pb_ratio(price: float, book_value_per_share: float) -> float | None:
    """
    Calculate Price-to-Book (P/B) Ratio.

    Args:
        price: Current stock price.
        book_value_per_share: Book value per share.

    Returns:
        P/B ratio, or None if book value is zero or negative.
    """
    try:
        if book_value_per_share is None or book_value_per_share <= 0:
            return None
        return float(price) / float(book_value_per_share)
    except Exception:
        return None

def calculate_dividend_yield(annual_dividend: float, price: float) -> float | None:
    """
    Calculate Dividend Yield as a percentage.

    Args:
        annual_dividend: Annual dividend paid per share.
        price: Current stock price.

    Returns:
        Dividend yield percentage, or None if price is zero or negative.
    """
    try:
        if price is None or price <= 0:
            return None
        return (float(annual_dividend) / float(price)) * 100
    except Exception:
        return None

def calculate_roe(net_income: float, shareholder_equity: float) -> float | None:
    """
    Calculate Return on Equity (ROE) as a percentage.
    
    Args:
        net_income: Net income.
        shareholder_equity: Total shareholder equity.
        
    Returns:
        ROE percentage, or None if equity is zero.
    """
    try:
        if shareholder_equity is None or shareholder_equity == 0:
            return None
        return (float(net_income) / float(shareholder_equity)) * 100
    except Exception:
        return None

def calculate_debt_to_equity(total_debt: float, shareholder_equity: float) -> float | None:
    """
    Calculate Debt-to-Equity (D/E) Ratio.
    
    Args:
        total_debt: Total liabilities or debt.
        shareholder_equity: Total shareholder equity.
        
    Returns:
        D/E ratio, or None if equity is zero.
    """
    try:
        if shareholder_equity is None or shareholder_equity == 0:
            return None
        return float(total_debt) / float(shareholder_equity)
    except Exception:
        return None

def calculate_current_ratio(current_assets: float, current_liabilities: float) -> float | None:
    """
    Calculate Current Ratio (Liquidity).
    
    Args:
        current_assets: Total current assets.
        current_liabilities: Total current liabilities.
        
    Returns:
        Current ratio, or None if liabilities are zero.
    """
    try:
        if current_liabilities is None or current_liabilities == 0:
            return None
        return float(current_assets) / float(current_liabilities)
    except Exception:
        return None

def calculate_quick_ratio(current_assets: float, inventory: float, current_liabilities: float) -> float | None:
    """
    Calculate Quick Ratio (Acid-Test).
    
    Args:
        current_assets: Total current assets.
        inventory: Total inventory.
        current_liabilities: Total current liabilities.
        
    Returns:
        Quick ratio, or None if liabilities are zero.
    """
    try:
        if current_liabilities is None or current_liabilities == 0:
            return None
        inventory_val = float(inventory) if inventory is not None else 0.0
        return (float(current_assets) - inventory_val) / float(current_liabilities)
    except Exception:
        return None

def calculate_roa(net_income: float, total_assets: float) -> float | None:
    """
    Calculate Return on Assets (ROA) as a percentage.
    
    Args:
        net_income: Net income.
        total_assets: Total assets.
        
    Returns:
        ROA percentage, or None if assets are zero.
    """
    try:
        if total_assets is None or total_assets == 0:
            return None
        return (float(net_income) / float(total_assets)) * 100
    except Exception:
        return None

def calculate_ps_ratio(price: float, revenue_per_share: float) -> float | None:
    """
    Calculate Price-to-Sales (P/S) Ratio.
    
    Args:
        price: Current stock price.
        revenue_per_share: Revenue per share.
        
    Returns:
        P/S ratio, or None if revenue per share is zero or negative.
    """
    try:
        if revenue_per_share is None or revenue_per_share <= 0:
            return None
        return float(price) / float(revenue_per_share)
    except Exception:
        return None


# --- Pre-calculated YFinance Field Accessors ---

def get_pe_ratio(info: dict) -> float | None:
    """
    Get the pre-calculated Price-to-Earnings (P/E) ratio.
    
    Represents how much investors are willing to pay per dollar of earnings.
    Generally, a LOWER P/E indicates the stock is relatively cheaper or undervalued,
    while a HIGHER P/E ratio indicates it may be overvalued or a high-growth stock.
    """
    return info.get('trailingPE')

def get_pb_ratio(info: dict) -> float | None:
    """
    Get the pre-calculated Price-to-Book (P/B) ratio.
    
    Represents the market's valuation of a company relative to its book value.
    A LOWER P/B ratio (under 1.0) could mean the stock is undervalued, while a
    HIGHER P/B ratio indicates investors expect more growth or intangibles.
    """
    return info.get('priceToBook')

def get_ps_ratio(info: dict) -> float | None:
    """
    Get the pre-calculated Price-to-Sales (P/S) ratio.
    
    Represents how much investors pay for each dollar of a company's sales.
    Generally, a LOWER P/S ratio indicates a potential undervaluation, while a
    HIGHER P/S ratio implies overvaluation compared to revenue generation.
    """
    return info.get('priceToSalesTrailing12Months')

def get_peg_ratio(info: dict) -> float | None:
    """
    Get the pre-calculated Price/Earnings-to-Growth (PEG) ratio.
    
    Adjusts the P/E ratio by taking into account the projected earnings growth rate.
    A LOWER PEG ratio (typically under 1.0) indicates a stock might be undervalued 
    given its growth potential.
    """
    return info.get('pegRatio')

def get_ev_ebitda(info: dict) -> float | None:
    """
    Get Enterprise Value-to-EBITDA.
    
    A comprehensive valuation measure that compares a company's total value (including debt) 
    to its cash earnings less non-cash expenses.
    A LOWER EV/EBITDA signifies a comparatively cheaper valuation.
    """
    return info.get('enterpriseToEbitda')

def get_ev_revenue(info: dict) -> float | None:
    """
    Get Enterprise Value-to-Revenue.
    
    Compares the total value of a business to its sales.
    A LOWER EV/Revenue multiple usually indicates the company is undervalued relative to sales.
    """
    return info.get('enterpriseToRevenue')

def get_roe(info: dict) -> float | None:
    """
    Get the Return on Equity (ROE).
    
    Measures how efficiently a company uses shareholders' equity to generate profit.
    A HIGHER ROE is generally better, indicating efficient capital use.
    """
    return info.get('returnOnEquity')

def get_roa(info: dict) -> float | None:
    """
    Get the Return on Assets (ROA).
    
    Measures how profitable a company is relative to its total assets.
    A HIGHER ROA is generally better, reflecting efficient asset utilization.
    """
    return info.get('returnOnAssets')

def get_gross_margin(info: dict) -> float | None:
    """
    Get the gross margin.
    
    The percentage of revenue left after deducting the cost of goods sold (COGS).
    A HIGHER gross margin is better, indicating more retained capital per dollar of sales.
    """
    return info.get('grossMargins')

def get_operating_margin(info: dict) -> float | None:
    """
    Get the operating margin.
    
    The profit a company makes on a dollar of sales after paying for variable production costs.
    A HIGHER operating margin is generally better and indicates a well-managed company.
    """
    return info.get('operatingMargins')

def get_net_profit_margin(info: dict) -> float | None:
    """
    Get the net profit margin.
    
    The percentage of revenue remaining after all operating expenses, interest, taxes, etc.
    A HIGHER net profit margin is better, signifying strong overall profitability.
    """
    return info.get('profitMargins')

def get_current_ratio(info: dict) -> float | None:
    """
    Get the current ratio.
    
    Measures a company's ability to pay short-term obligations (liquidity).
    A HIGHER ratio is typically better (ideally > 1.0), meaning assets exceed liabilities.
    """
    return info.get('currentRatio')

def get_quick_ratio(info: dict) -> float | None:
    """
    Get the quick ratio.
    
    A more conservative liquidity metric that excludes inventory from assets.
    A HIGHER quick ratio is better (ideally > 1.0), indicating strong short-term liquidity.
    """
    return info.get('quickRatio')

def get_debt_to_equity(info: dict) -> float | None:
    """
    Get the debt-to-equity ratio.
    
    Measures financial leverage by comparing total liabilities to shareholder equity.
    A LOWER ratio is generally better, signifying less reliance on debt financing (lower risk).
    """
    return info.get('debtToEquity')

def get_dividend_yield(info: dict) -> float | None:
    """
    Get the dividend yield.
    
    The financial ratio that shows how much a company pays out in dividends each year relative to its stock price.
    A HIGHER yield provides more passive income, though extremely high yields might signal financial distress.
    """
    return info.get('dividendYield')

def get_payout_ratio(info: dict) -> float | None:
    """
    Get the payout ratio.
    
    The proportion of earnings paid out as dividends to shareholders.
    A LOWER payout ratio suggests a sustainable dividend and room for growth, while
    a very HIGH ratio might indicate the dividend is at risk of being cut.
    """
    return info.get('payoutRatio')

def get_free_cashflow(info: dict) -> float | None:
    """
    Get the free cashflow.
    
    The cash a company generates after accounting for cash outflows to support operations and capital assets.
    A HIGHER free cashflow is better, providing more flexibility for dividends, debt reduction, or reinvestment.
    """
    return info.get('freeCashflow')
