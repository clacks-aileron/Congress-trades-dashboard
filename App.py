import streamlit as st
import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(
    page_title="Congressional Trade Tracker",
    page_icon="🏛️",
    layout="wide"
)

st.title("🏛️ Congressional Trade Tracker")
st.caption("Data via Quiver Quantitative · STOCK Act disclosures")

# ── Data fetching ──────────────────────────────────────────
@st.cache_data(ttl=3600)
def load_data():
    url = "https://api.quiverquant.com/beta/live/congresstrading"
    headers = {
        "User-Agent": "Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X)",
        "Accept": "application/json",
        "Referer": "https://www.quiverquant.com/"
    }
    r = requests.get(url, headers=headers)
    df = pd.DataFrame(r.json())

    df['ReportDate']      = pd.to_datetime(df['ReportDate'],      errors='coerce')
    df['TransactionDate'] = pd.to_datetime(df['TransactionDate'], errors='coerce')
    df['LagDays']         = (df['ReportDate'] - df['TransactionDate']).dt.days
    df['PriceChange']     = pd.to_numeric(df['PriceChange'],  errors='coerce')
    df['SPYChange']       = pd.to_numeric(df['SPYChange'],    errors='coerce')
    df['ExcessReturn']    = pd.to_numeric(df['ExcessReturn'], errors='coerce')

    df = df[(df['LagDays'] >= 0) & (df['LagDays'] <= 365)]
    return df

with st.spinner("Loading congressional trades..."):
    df = load_data()

st.success(f"✓ {len(df)} trades loaded · Last updated: {df['ReportDate'].max().strftime('%b %d, %Y')}")

# ── Sidebar filters ────────────────────────────────────────
st.sidebar.header("Filters")

parties = ["All"] + sorted(df['Party'].dropna().unique().tolist())
party   = st.sidebar.selectbox("Party", parties)

politicians = ["All"] + sorted(df['Representative'].dropna().unique().tolist())
politician  = st.sidebar.selectbox("Politician", politicians)

tx_types = ["All"] + sorted(df['Transaction'].dropna().unique().tolist())
tx_type  = st.sidebar.selectbox("Transaction Type", tx_types)

tickers = ["All"] + sorted(df['Ticker'].dropna().unique().tolist())
ticker  = st.sidebar.selectbox("Ticker", tickers)

lag_max = st.sidebar.slider("Max Lag Days", 0, 365, 365)

# Apply filters
dff = df.copy()
if party      != "All": dff = dff[dff['Party']         == party]
if politician != "All": dff = dff[dff['Representative'] == politician]
if tx_type    != "All": dff = dff[dff['Transaction']    == tx_type]
if ticker     != "All": dff = dff[dff['Ticker']         == ticker]
dff = dff[dff['LagDays'] <= lag_max]

# ── Tab layout ─────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs([
    "📋 Recent Trades",
    "⏱️ Lag Analysis",
    "📈 Price Impact",
    "🚨 Violations"
])

# ── Tab 1: Recent Trades ───────────────────────────────────
with tab1:
    st.subheader("Recent Congressional Trades")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Trades",   len(dff))
    col2.metric("Purchases",      len(dff[dff['Transaction'].str.lower().str.contains('purchase', na=False)]))
    col3.metric("Sales",          len(dff[dff['Transaction'].str.lower().str.contains('sale',     na=False)]))
    col4.metric("Unique Tickers", dff['Ticker'].nunique())

    st.divider()

    # Most active politicians bar chart
    top_pols = dff['Representative'].value_counts().head(15).reset_index()
    top_pols.columns = ['Politician', 'Trades']
    fig = px.bar(top_pols, x='Trades', y='Politician', orientation='h',
                 title='Most Active Politicians', color='Trades',
                 color_continuous_scale='Blues')
    fig.update_layout(yaxis={'categoryorder':'total ascending'}, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

    # Most traded tickers
    top_tickers = dff['Ticker'].value_counts().head(15).reset_index()
    top_tickers.columns = ['Ticker', 'Trades']
    fig2 = px.bar(top_tickers, x='Ticker', y='Trades',
                  title='Most Traded Tickers', color='Trades',
                  color_continuous_scale='Greens')
    st.plotly_chart(fig2, use_container_width=True)

    # Raw table
    st.subheader("Trade Detail")
    display_cols = ['ReportDate','TransactionDate','Representative',
                    'Ticker','Transaction','Range','Party','LagDays',
                    'ExcessReturn','PriceChange','SPYChange']
    display_cols = [c for c in display_cols if c in dff.columns]
    st.dataframe(
        dff[display_cols].sort_values('ReportDate', ascending=False),
        use_container_width=True,
        height=400
    )

# ── Tab 2: Lag Analysis ────────────────────────────────────
with tab2:
    st.subheader("Reporting Lag Analysis")
    st.caption("STOCK Act requires disclosure within 45 days of transaction")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Mean Lag",   f"{dff['LagDays'].mean():.1f} days")
    col2.metric("Median Lag", f"{dff['LagDays'].median():.1f} days")
    col3.metric("Within 45d", f"{(dff['LagDays'] <= 45).mean()*100:.1f}%")
    col4.metric("Within 7d",  f"{(dff['LagDays'] <= 7).mean()*100:.1f}%")

    st.divider()

    # Lag distribution histogram
    fig3 = px.histogram(dff, x='LagDays', nbins=45,
                        title='Distribution of Reporting Lag (days)',
                        color_discrete_sequence=['steelblue'])
    fig3.add_vline(x=45, line_dash='dash', line_color='red',
                   annotation_text='45-day limit')
    fig3.add_vline(x=dff['LagDays'].median(), line_dash='dot',
                   line_color='green', annotation_text='Median')
    st.plotly_chart(fig3, use_container_width=True)

    # Avg lag by politician
    lag_pol = (dff.groupby('Representative')['LagDays']
               .agg(['mean','median','count'])
               .query('count >= 3')
               .sort_values('mean', ascending=False)
               .reset_index())
    lag_pol.columns = ['Politician','AvgLag','MedianLag','Trades']

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Slowest Reporters")
        fig4 = px.bar(lag_pol.head(10), x='AvgLag', y='Politician',
                      orientation='h', color='AvgLag',
                      color_continuous_scale='Reds')
        fig4.update_layout(yaxis={'categoryorder':'total ascending'})
        st.plotly_chart(fig4, use_container_width=True)
    with col2:
        st.subheader("Fastest Reporters")
        fig5 = px.bar(lag_pol.tail(10).sort_values('AvgLag'), 
                      x='AvgLag', y='Politician',
                      orientation='h', color='AvgLag',
                      color_continuous_scale='Greens_r')
        fig5.update_layout(yaxis={'categoryorder':'total ascending'})
        st.plotly_chart(fig5, use_container_width=True)

    # Lag by party
    if 'Party' in dff.columns:
        st.subheader("Lag by Party")
        lag_party = (dff.groupby('Party')['LagDays']
                     .agg(['mean','median','count'])
                     .reset_index())
        lag_party.columns = ['Party','AvgLag','MedianLag','Trades']
        fig6 = px.bar(lag_party, x='Party', y='AvgLag',
                      color='Party', title='Average Lag by Party')
        st.plotly_chart(fig6, use_container_width=True)

# ── Tab 3: Price Impact ────────────────────────────────────
with tab3:
    st.subheader("Price Impact Analysis")
    st.caption("How did stocks move after congressional trades were disclosed?")

    col1, col2, col3 = st.columns(3)
    col1.metric("Avg Price Change",   f"{dff['PriceChange'].mean():.2f}%")
    col2.metric("Avg SPY Change",     f"{dff['SPYChange'].mean():.2f}%")
    col3.metric("Avg Excess Return",  f"{dff['ExcessReturn'].mean():.2f}%")

    st.divider()

    # Excess return by lag bucket
    bins   = [0, 7, 14, 30, 45, 365]
    labels = ['0-7d','8-14d','15-30d','31-45d','45d+']
    dff = dff.copy()
    dff['LagBucket'] = pd.cut(dff['LagDays'], bins=bins, labels=labels)

    lag_price = (dff.groupby('LagBucket', observed=True)
                 .agg(
                     AvgPriceChg     = ('PriceChange',  'mean'),
                     AvgSPYChg       = ('SPYChange',    'mean'),
                     AvgExcessReturn = ('ExcessReturn', 'mean'),
                     Count           = ('PriceChange',  'count')
                 ).reset_index())

    fig7 = px.bar(lag_price, x='LagBucket', y='AvgExcessReturn',
                  title='Avg Excess Return (vs SPY) by Reporting Lag Window',
                  color='AvgExcessReturn',
                  color_continuous_scale='RdYlGn',
                  text='Count')
    fig7.add_hline(y=0, line_dash='dash', line_color='gray')
    st.plotly_chart(fig7, use_container_width=True)

    # Best/worst individual trades by excess return
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Top Excess Returns")
        best = (dff.nlargest(10, 'ExcessReturn')
                [['Representative','Ticker','Transaction',
                  'TransactionDate','ExcessReturn','LagDays']])
        st.dataframe(best, use_container_width=True)
    with col2:
        st.subheader("Worst Excess Returns")
        worst = (dff.nsmallest(10, 'ExcessReturn')
                 [['Representative','Ticker','Transaction',
                   'TransactionDate','ExcessReturn','LagDays']])
        st.dataframe(worst, use_container_width=True)

# ── Tab 4: Violations ──────────────────────────────────────
with tab4:
    st.subheader("🚨 Potential STOCK Act Violations")
    st.caption("Trades reported more than 45 days after transaction date")

    violations = dff[dff['LagDays'] > 45].sort_values('LagDays', ascending=False)

    col1, col2 = st.columns(2)
    col1.metric("Trades Over 45 Days", len(violations))
    col2.metric("Politicians Involved", violations['Representative'].nunique())

    if len(violations) > 0:
        # Violations by politician
        viol_by_pol = violations['Representative'].value_counts().reset_index()
        viol_by_pol.columns = ['Politician', 'Violations']
        fig8 = px.bar(viol_by_pol, x='Violations', y='Politician',
                      orientation='h', color='Violations',
                      color_continuous_scale='Reds',
                      title='Violation Count by Politician')
        fig8.update_layout(yaxis={'categoryorder':'total ascending'})
        st.plotly_chart(fig8, use_container_width=True)

        st.subheader("Violation Detail")
        vcols = ['Representative','TransactionDate','ReportDate',
                 'LagDays','Ticker','Transaction','Range','Party']
        vcols = [c for c in vcols if c in violations.columns]
        st.dataframe(violations[vcols], use_container_width=True, height=400)
    else:
        st.info("No violations found in current filtered dataset.")

st.divider()
st.caption("⚠️ Not financial advice. Data from Quiver Quantitative. "
           "For educational purposes only.")
