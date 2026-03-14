"""
Stock Analysis Dashboard — Streamlit
Visualizes fundamental, technical, sentiment, and orchestrator analysis.

Run:  streamlit run dashboard.py
"""
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd

# ── Supported display currencies ─────────────────────────────────────────────
CURRENCIES: dict[str, str] = {
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "INR": "₹",
    "JPY": "¥",
    "AUD": "A$",
    "CAD": "C$",
    "SGD": "S$",
    "HKD": "HK$",
    "CHF": "Fr",
}

@st.cache_data(ttl=3600)
def get_fx_rate(from_ccy: str, to_ccy: str) -> float:
    """
    Fetch the FX rate from *from_ccy* to *to_ccy* using yfinance.
    Returns 1.0 when currencies match or on failure (graceful fallback).
    """
    if from_ccy == to_ccy:
        return 1.0
    try:
        import yfinance as yf
        pair   = f"{from_ccy}{to_ccy}=X"
        ticker = yf.Ticker(pair)
        info   = ticker.info
        rate   = info.get("regularMarketPrice") or info.get("bid")
        if rate and rate > 0:
            return float(rate)
    except Exception:
        pass
    return 1.0  # fallback: no conversion

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Stock Analyser",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700&display=swap');

    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

    .main { background: #0e1117; }

    /* Signal badge */
    .signal-badge {
        display: inline-block;
        padding: 10px 28px;
        border-radius: 50px;
        font-size: 1.4rem;
        font-weight: 700;
        letter-spacing: 1px;
        text-transform: uppercase;
        margin: 8px 0;
    }
    .STRONG\\ BUY  { background: #00c28833; color: #00c288; border: 2px solid #00c288; }
    .BUY          { background: #22c55e33; color: #22c55e; border: 2px solid #22c55e; }
    .HOLD         { background: #f59e0b33; color: #f59e0b; border: 2px solid #f59e0b; }
    .AVOID        { background: #ef444433; color: #ef4444; border: 2px solid #ef4444; }
    .REJECT       { background: #dc262633; color: #dc2626; border: 2px solid #dc2626; }

    /* Score card */
    .score-card {
        background: #1e2130;
        border-radius: 12px;
        padding: 18px 24px;
        text-align: center;
    }
    .score-card .label { font-size: 0.8rem; color: #94a3b8; text-transform: uppercase; letter-spacing: 1px; }
    .score-card .value { font-size: 2.2rem; font-weight: 700; }

    /* Grade pill */
    .pass { color: #22c55e; font-weight: 600; }
    .fail { color: #ef4444; font-weight: 600; }
    .na   { color: #64748b; }
</style>
""", unsafe_allow_html=True)


# ── Helpers ───────────────────────────────────────────────────────────────────

SIGNAL_COLOURS = {
    "STRONG BUY":  "#00c288",
    "BUY":         "#22c55e",
    "HOLD":        "#f59e0b",
    "AVOID":       "#ef4444",
    "REJECT":      "#dc2626",
    "POSITIVE":    "#22c55e",
    "NEUTRAL":     "#f59e0b",
    "NEGATIVE":    "#ef4444",
    "QUALIFIED":   "#22c55e",
    "WATCHLIST":   "#f59e0b",
    "ERROR":       "#64748b",
}

def signal_colour(signal: str) -> str:
    return SIGNAL_COLOURS.get(signal.upper(), "#94a3b8")

def gauge(value: float, title: str, colour: str) -> go.Figure:
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=value,
        title={"text": title, "font": {"size": 14, "color": "#94a3b8"}},
        number={"suffix": "%", "font": {"size": 28, "color": "#f1f5f9"}},
        gauge={
            "axis": {"range": [0, 100], "tickcolor": "#334155"},
            "bar":  {"color": colour, "thickness": 0.28},
            "bgcolor": "#1e2130",
            "bordercolor": "#334155",
            "steps": [
                {"range": [0,  30], "color": "#1e2130"},
                {"range": [30, 50], "color": "#1e2130"},
                {"range": [50, 75], "color": "#1e2130"},
                {"range": [75,100], "color": "#1e2130"},
            ],
            "threshold": {
                "line": {"color": colour, "width": 3},
                "thickness": 0.75,
                "value": value,
            },
        },
    ))
    fig.update_layout(
        height=220,
        margin=dict(t=40, b=10, l=20, r=20),
        paper_bgcolor="rgba(0,0,0,0)",
        font_color="#f1f5f9",
    )
    return fig

def radar_chart(scores: dict) -> go.Figure:
    categories = list(scores.keys())
    values = list(scores.values())
    fig = go.Figure(go.Scatterpolar(
        r=values + [values[0]],
        theta=categories + [categories[0]],
        fill="toself",
        fillcolor="rgba(99,102,241,0.2)",
        line=dict(color="#6366f1", width=2),
        marker=dict(color="#6366f1", size=6),
    ))
    fig.update_layout(
        polar=dict(
            bgcolor="#1e2130",
            radialaxis=dict(visible=True, range=[0, 100], tickfont_color="#94a3b8", gridcolor="#334155"),
            angularaxis=dict(tickfont_color="#f1f5f9", gridcolor="#334155"),
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=20, b=20, l=40, r=40),
        height=320,
        showlegend=False,
    )
    return fig

def grade_table(df_grades: pd.DataFrame, df_values: pd.DataFrame = None, exclude=("symbol", "last_close", "price")) -> go.Figure:
    """Render a colour-coded grade table."""
    skip = set(exclude)
    cols = [c for c in df_grades.columns if c not in skip]
    row = df_grades.iloc[0]
    row_val = df_values.iloc[0] if df_values is not None else None

    colours = []
    for c in cols:
        v = row[c]
        if v == "Pass":   colours.append("#22c55e")
        elif v == "Fail": colours.append("#ef4444")
        else:             colours.append("#64748b")

    vals_str = []
    for c in cols:
        if row_val is not None and c in row_val.index:
            val = row_val[c]
            if isinstance(val, (int, float)) and pd.notna(val):
                vals_str.append(f"{val:.2f}")
            else:
                vals_str.append(str(val))
        else:
            vals_str.append("")

    if df_values is not None:
        columnwidth = [2, 1, 1]
        header_values = ["<b>Indicator</b>", "<b>Value</b>", "<b>Grade</b>"]
        cells_values = [
            [c.replace("_", " ").title() for c in cols],
            vals_str,
            [row[c] for c in cols],
        ]
        fill_color_cells = ["#0e1117", "#0e1117", ["rgba(34,197,94,0.13)" if row[c] == "Pass"
                                else "rgba(239,68,68,0.13)" if row[c] == "Fail"
                                else "rgba(100,116,139,0.13)" for c in cols]]
        font_color_cells = ["#f1f5f9", "#f1f5f9", colours]
    else:
        columnwidth = [2, 1]
        header_values = ["<b>Indicator</b>", "<b>Grade</b>"]
        cells_values = [
            [c.replace("_", " ").title() for c in cols],
            [row[c] for c in cols],
        ]
        fill_color_cells = ["#0e1117", ["rgba(34,197,94,0.13)" if row[c] == "Pass"
                                else "rgba(239,68,68,0.13)" if row[c] == "Fail"
                                else "rgba(100,116,139,0.13)" for c in cols]]
        font_color_cells = ["#f1f5f9", colours]

    fig = go.Figure(go.Table(
        columnwidth=columnwidth,
        header=dict(
            values=header_values,
            fill_color="#1e2130",
            font=dict(color="#94a3b8", size=12),
            align="left",
            line_color="#334155",
        ),
        cells=dict(
            values=cells_values,
            fill_color=fill_color_cells,
            font=dict(color=font_color_cells, size=12),
            align="left",
            line_color="#334155",
            height=28,
        ),
    ))
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=4, b=4, l=0, r=0),
        height=max(240, 30 * len(cols) + 40),
    )
    return fig

def price_target_chart(df_targets: pd.DataFrame, current_price: float, ccy_sym: str = "$", fx: float = 1.0) -> go.Figure:
    df = df_targets[df_targets["method"] == "BLENDED (avg)"].copy()
    if df.empty:
        df = df_targets.tail(1)

    scenarios = ["conservative_target", "base_target", "optimistic_target"]
    labels    = ["Conservative", "Base", "Optimistic"]
    bar_cols  = ["#f59e0b", "#6366f1", "#22c55e"]
    values    = [float(df[s].iloc[0]) * fx for s in scenarios]
    cur_conv  = current_price * fx

    fig = go.Figure()
    for label, val, colour in zip(labels, values, bar_cols):
        fig.add_trace(go.Bar(
            name=label, x=[label], y=[val],
            marker_color=colour,
            text=[f"{ccy_sym}{val:,.2f}"],
            textposition="outside",
        ))
    fig.add_hline(
        y=cur_conv,
        line_dash="dash", line_color="#94a3b8",
        annotation_text=f"Current  {ccy_sym}{cur_conv:,.2f}",
        annotation_position="right",
        annotation_font_color="#94a3b8",
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#0e1117",
        font_color="#f1f5f9",
        margin=dict(t=30, b=10, l=10, r=10),
        height=300,
        showlegend=False,
        yaxis=dict(gridcolor="#334155", title=f"Price ({display_ccy if 'display_ccy' in dir() else ccy_sym})"),
        xaxis=dict(title=""),
        bargap=0.4,
    )
    return fig

def sentiment_articles_table(df: pd.DataFrame) -> go.Figure:
    if df.empty:
        return go.Figure()

    def colour_compound(c):
        if c >= 0.05:  return "#22c55e"
        if c <= -0.05: return "#ef4444"
        return "#94a3b8"

    font_colours = [colour_compound(c) for c in df["compound"].tolist()]

    fig = go.Figure(go.Table(
        columnwidth=[5, 1, 1, 1, 1],
        header=dict(
            values=["<b>Headline</b>", "<b>Compound</b>", "<b>Positive</b>", "<b>Negative</b>", "<b>Neutral</b>"],
            fill_color="#1e2130",
            font=dict(color="#94a3b8", size=12),
            align="left",
            line_color="#334155",
        ),
        cells=dict(
            values=[
                df["title"].str[:90].tolist(),
                df["compound"].round(3).tolist(),
                df["positive"].round(2).tolist(),
                df["negative"].round(2).tolist(),
                df["neutral"].round(2).tolist(),
            ],
            fill_color="#0e1117",
            font=dict(
                color=[["#f1f5f9"] * len(df), font_colours,
                       ["#f1f5f9"] * len(df), ["#f1f5f9"] * len(df), ["#f1f5f9"] * len(df)],
                size=11,
            ),
            align="left",
            line_color="#334155",
            height=26,
        ),
    ))
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=4, b=4, l=0, r=0),
        height=min(600, 30 * len(df) + 60),
    )
    return fig


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ⚙️ Settings")
    symbol = st.text_input("Ticker Symbol", value="AAPL", placeholder="e.g. MSFT, RELIANCE.NS").upper().strip()

    st.markdown("### Pipeline Weights")
    wf = st.slider("Fundamental", 0, 100, 50, step=5, format="%d%%")
    wt = st.slider("Technical",   0, 100, 30, step=5, format="%d%%")
    ws = st.slider("Sentiment",   0, 100, 20, step=5, format="%d%%")

    st.markdown("### History Period")
    period = st.selectbox("Technical History", ["3mo", "6mo", "1y", "2y"], index=2)

    st.markdown("### News")
    max_articles = st.slider("Max Articles", 10, 100, 50, step=10)

    st.markdown("### Currency")
    display_ccy = st.selectbox(
        "Display Currency",
        options=list(CURRENCIES.keys()),
        index=0,
        help="Prices are fetched in the stock's native currency and converted in real-time.",
    )

    run = st.button("🔍 Run Analysis", use_container_width=True, type="primary")


# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("# 📈 Stock Analysis Dashboard")
st.markdown("Fundamental · Technical · Sentiment · Orchestrator")
st.markdown("---")

if not run:
    st.info("👈 Enter a ticker symbol in the sidebar and click **Run Analysis** to get started.")
    st.stop()


# ── Run analysis ──────────────────────────────────────────────────────────────
with st.spinner(f"Analysing **{symbol}** … this may take 15–30 seconds"):
    try:
        from analysis.orchestrator   import analyse
        from analysis.sentiment      import get_scored_articles

        result   = analyse(
            symbol,
            weight_fundamental=wf,
            weight_technical=wt,
            weight_sentiment=ws,
            technical_period=period,
            max_news_articles=max_articles,
        )
        summary      = result["summary"].iloc[0]
        price_targets = result["price_targets"]
        fund_grades  = result["fundamental"]["grades"]
        fund_values  = result["fundamental"]["values"]
        tech_grades  = result["technical"]["grades"]
        tech_values  = result["technical"]["values"]
        sent_values  = result["sentiment"]["values"]
        sent_grades  = result["sentiment"]["grades"]
        articles_df  = get_scored_articles(symbol, max_articles=max_articles)
        error_flag   = False

        # ── Currency conversion ───────────────────────────────────────────
        # Detect native currency from yfinance; default to USD
        try:
            from clients.yfinance_client import get_ticker as _get_ticker
            _info = _get_ticker(symbol).info
            native_ccy = (_info.get("currency") or "USD").upper()
        except Exception:
            native_ccy = "USD"

        fx_rate  = get_fx_rate(native_ccy, display_ccy)
        ccy_sym  = CURRENCIES.get(display_ccy, display_ccy)

        def fmt_price(p) -> str:
            """Format a price value in the chosen display currency."""
            if p is None:
                return "N/A"
            try:
                converted = float(p) * fx_rate
                return f"{ccy_sym}{converted:,.2f}"
            except Exception:
                return str(p)

    except Exception as e:
        st.error(f"❌ Analysis failed: {e}")
        st.stop()


# ── Overall Signal ────────────────────────────────────────────────────────────
final_signal   = summary["final_signal"]
overall_score  = float(summary["overall_score"])
current_price  = summary.get("current_price")

col_signal, col_score = st.columns([1, 2])
with col_signal:
    colour = signal_colour(final_signal)
    native_label = f"Native: {native_ccy}" if native_ccy != display_ccy else ""
    ccy_note     = f"({display_ccy} @ {fx_rate:.4f}×) " if native_ccy != display_ccy else ""
    st.markdown(f"""
        <div style='background:#1e2130;border-radius:16px;padding:28px 24px;text-align:center;'>
            <p style='color:#94a3b8;font-size:0.8rem;text-transform:uppercase;letter-spacing:1px;margin:0'>Final Signal</p>
            <p style='font-size:2.4rem;font-weight:800;color:{colour};margin:8px 0'>{final_signal}</p>
            {"<p style='color:#94a3b8;font-size:1rem;margin:0'>Current Price: <b style='color:#f1f5f9'>" + fmt_price(current_price) + "</b></p>" if current_price else ""}
            {"<p style='color:#64748b;font-size:0.75rem;margin:4px 0'>" + ccy_note + native_label + "</p>" if native_ccy != display_ccy else ""}
        </div>
    """, unsafe_allow_html=True)

with col_score:
    fund_score = float(summary["fundamental_score"])
    tech_score = float(summary["technical_score"])
    sent_score = float(summary["sentiment_score"])
    scores = {
        "Fundamental": fund_score,
        "Technical":   tech_score,
        "Sentiment":   sent_score,
    }
    st.plotly_chart(radar_chart(scores), use_container_width=True)

st.markdown("---")

# ── Sub-score gauges ──────────────────────────────────────────────────────────
g1, g2, g3, g4 = st.columns(4)
with g1:
    st.plotly_chart(gauge(overall_score,  "Overall Score",       signal_colour(final_signal)), use_container_width=True)
with g2:
    st.plotly_chart(gauge(fund_score,     "Fundamental Score",   "#6366f1"), use_container_width=True)
with g3:
    st.plotly_chart(gauge(tech_score,     "Technical Score",     "#06b6d4"), use_container_width=True)
with g4:
    st.plotly_chart(gauge(sent_score,     "Sentiment Score",     "#f59e0b"), use_container_width=True)

st.markdown("---")

# ── Price Targets ─────────────────────────────────────────────────────────────
st.markdown("### 🎯 Price Targets")

if price_targets is not None and not price_targets.empty and current_price:
    pt_col1, pt_col2 = st.columns([3, 2])
    with pt_col1:
        st.plotly_chart(price_target_chart(price_targets, current_price, ccy_sym=ccy_sym, fx=fx_rate), use_container_width=True)
    with pt_col2:
        blended = price_targets[price_targets["method"] == "BLENDED (avg)"].iloc[0] if not price_targets.empty else None
        if blended is not None:
            for label, col, upside_col in [
                ("🟡 Conservative", "conservative_target", "conservative_upside_%"),
                ("🟣 Base",          "base_target",          "base_upside_%"),
                ("🟢 Optimistic",    "optimistic_target",    "optimistic_upside_%"),
            ]:
                price_val  = blended[col] * fx_rate
                upside_val = blended.get(upside_col, 0)
                up_colour  = "#22c55e" if upside_val >= 0 else "#ef4444"
                up_arrow   = "▲" if upside_val >= 0 else "▼"
                st.markdown(f"""
                    <div style='background:#1e2130;border-radius:10px;padding:14px 18px;margin-bottom:10px;display:flex;justify-content:space-between;align-items:center;'>
                        <span style='color:#94a3b8;font-size:0.85rem'>{label}</span>
                        <span style='font-size:1.1rem;font-weight:700;color:#f1f5f9'>{ccy_sym}{price_val:,.2f}
                            <span style='font-size:0.85rem;color:{up_colour}'> {up_arrow} {abs(upside_val):.1f}%</span>
                        </span>
                    </div>
                """, unsafe_allow_html=True)

        st.markdown("**All methods:**")
        display_cols = [c for c in price_targets.columns if c not in ("current_price",)]
        st.dataframe(price_targets[display_cols].set_index("method"), use_container_width=True)
else:
    st.info("Not enough fundamental data to calculate price targets.")

st.markdown("---")

# ── Fundamental & Technical Grades ───────────────────────────────────────────
st.markdown("### 🏦 Fundamental Grades")
if fund_grades is not None:
    f_sig = result["fundamental"]["signal"].iloc[0] if result["fundamental"]["signal"] is not None else None
    if f_sig is not None:
        fs = float(f_sig["fundamental_score"])
        fp = f_sig["pipeline_status"]
        st.markdown(f"Score: **{fs:.1f}%** &nbsp;|&nbsp; Status: <span style='color:{signal_colour(fp)};font-weight:700'>{fp}</span>", unsafe_allow_html=True)
    st.plotly_chart(grade_table(fund_grades, fund_values), use_container_width=True)

st.markdown("### 📊 Technical Grades")
if tech_grades is not None:
    t_sig = result["technical"]["signal"].iloc[0] if result["technical"]["signal"] is not None else None
    if t_sig is not None:
        ts = float(t_sig["technical_score"])
        tp = t_sig["pipeline_status"]
        st.markdown(f"Score: **{ts:.1f}%** &nbsp;|&nbsp; Status: <span style='color:{signal_colour(tp)};font-weight:700'>{tp}</span>", unsafe_allow_html=True)
    st.plotly_chart(grade_table(tech_grades, tech_values, exclude=("symbol","last_close")), use_container_width=True)

st.markdown("---")

# ── Sentiment Section ─────────────────────────────────────────────────────────
st.markdown("### 🗞️ News Sentiment")

if sent_values is not None:
    sv = sent_values.iloc[0]
    s_sig = result["sentiment"]["signal"].iloc[0] if result["sentiment"]["signal"] is not None else None

    sm1, sm2, sm3, sm4, sm5 = st.columns(5)
    def _metric_box(col, label, value, colour="#f1f5f9"):
        with col:
            st.markdown(f"""
                <div class='score-card'>
                    <div class='label'>{label}</div>
                    <div class='value' style='color:{colour}'>{value}</div>
                </div>
            """, unsafe_allow_html=True)

    avg_c = float(sv["avg_compound"]) if sv["avg_compound"] != "N/A" else 0
    rec_c = float(sv["recent_compound"]) if sv["recent_compound"] != "N/A" else 0
    _metric_box(sm1, "Articles",        sv["news_count"])
    _metric_box(sm2, "Avg Compound",    f"{avg_c:+.3f}", "#22c55e" if avg_c > 0 else "#ef4444")
    _metric_box(sm3, "Recent Compound", f"{rec_c:+.3f}", "#22c55e" if rec_c > 0 else "#ef4444")
    _metric_box(sm4, "% Positive",      f"{sv['pct_positive']}%",  "#22c55e")
    _metric_box(sm5, "% Negative",      f"{sv['pct_negative']}%",  "#ef4444")

    st.markdown("")  # spacer

    if s_sig is not None:
        ss = float(s_sig["sentiment_score"])
        sp = s_sig["pipeline_status"]
        st.markdown(f"Score: **{ss:.1f}%** &nbsp;|&nbsp; Status: <span style='color:{signal_colour(sp)};font-weight:700'>{sp}</span>", unsafe_allow_html=True)

    if not articles_df.empty:
        st.markdown("**Scored News Headlines**")
        st.plotly_chart(sentiment_articles_table(articles_df), use_container_width=True)

st.markdown("---")

# ── Weights & Errors ──────────────────────────────────────────────────────────
with st.expander("ℹ️ Run Details"):
    st.markdown(f"**Weights used:** {summary['weights_used']}")
    errors_val = summary.get("errors")
    if errors_val and str(errors_val) != "None":
        st.warning(f"⚠️ Some modules had errors: {errors_val}")
    else:
        st.success("✅ All modules completed without errors.")
