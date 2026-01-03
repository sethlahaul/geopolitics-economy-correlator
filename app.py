import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import yfinance as yf
from duckduckgo_search import DDGS
from datetime import datetime, timedelta
import random
import google.generativeai as genai
import os
from dotenv import load_dotenv

load_dotenv()

# Gemini Configuration
st.sidebar.title("🔑 Configuration")
sidebar_api_key = st.sidebar.text_input("Enter Gemini API Key", type="password", help="Get your key from [Google AI Studio](https://aistudio.google.com/app/apikey)")

env_api_key = os.getenv("GEMINI_API_KEY")
final_api_key = sidebar_api_key if sidebar_api_key else env_api_key

if final_api_key:
    genai.configure(api_key=final_api_key)
    model = genai.GenerativeModel('gemini-2.5-flash-lite')


else:
    model = None
    if not sidebar_api_key and not env_api_key:
        st.sidebar.warning("⚠️ Gemini API key missing. AI insights will be limited.")

# Page Configuration
st.set_page_config(
    page_title="GeoEco Correlator",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for Premium Look
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    .main {
        background: radial-gradient(circle at top right, #1a1c2c, #0e1117);
    }
    
    .stMetric {
        background: rgba(255, 255, 255, 0.05);
        backdrop-filter: blur(10px);
        padding: 20px;
        border-radius: 15px;
        border: 1px solid rgba(255, 255, 255, 0.1);
        transition: transform 0.3s ease;
    }
    
    .stMetric:hover {
        transform: translateY(-5px);
        border: 1px solid rgba(0, 123, 255, 0.5);
    }
    
    .news-card {
        background: rgba(255, 255, 255, 0.03);
        padding: 24px;
        border-radius: 16px;
        margin-bottom: 20px;
        border: 1px solid rgba(255, 255, 255, 0.05);
        border-left: 4px solid #007bff;
        transition: all 0.3s ease;
    }
    
    .news-card:hover {
        background: rgba(255, 255, 255, 0.06);
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.3);
    }
    
    .news-title {
        color: #60a5fa;
        font-weight: 600;
        font-size: 1.2rem;
        margin-bottom: 8px;
    }
    
    .news-impact {
        display: inline-block;
        background: rgba(255, 193, 7, 0.1);
        color: #ffc107;
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 0.8rem;
        margin-top: 10px;
        border: 1px solid rgba(255, 193, 7, 0.2);
    }
    
    .stTabs [data-baseweb="tab-list"] {
        gap: 24px;
    }

    .stTabs [data-baseweb="tab"] {
        height: 50px;
        white-space: pre-wrap;
        background-color: transparent;
        border-radius: 4px 4px 0px 0px;
        gap: 1px;
        padding-top: 10px;
        padding-bottom: 10px;
    }

    .stTabs [aria-selected="true"] {
        color: #007bff;
        border-bottom: 2px solid #007bff;
    }
    </style>
""", unsafe_allow_html=True)

# Helper Functions
@st.cache_data(ttl=3600)
def get_economic_data(ticker, period="1y"):
    try:
        data = yf.download(ticker, period=period)
        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)
        return data
    except Exception as e:
        return None

def fetch_intelligence(country, query_type="general"):
    # Targeted queries to avoid generic hardware release dates
    queries = {
        "general": f"{country} economy geopolitical impact 2025 English news",
        "past": f"{country} major geopolitical events impact on economy 2024 English",
        "future": f"{country} economic strategic outlook geopolitical risks 2026 English",
        "sentiment": f"{country} stock market economic sentiment 2025 English"
    }
    try:
        with DDGS() as ddgs:
            if query_type in ["past", "future"]:
                # Use text search for broader context, but increase initial sampling
                results = list(ddgs.text(queries.get(query_type), max_results=20))
                for r in results:
                    r['body'] = r.get('body', r.get('snippet', ''))
            else:
                results = list(ddgs.news(queries.get(query_type), max_results=20))
            
            # Heuristic filter for language contamination
            filtered_results = []
            for r in results:
                text_to_check = (r.get('title', '') + r.get('body', ''))
                if not text_to_check: continue
                non_ascii = len([c for c in text_to_check if ord(c) > 127])
                # Relaxed threshold (0.25) to account for some unicode symbols
                if non_ascii / len(text_to_check) < 0.25:
                    filtered_results.append(r)
            
            return filtered_results[:5]
    except Exception as e:
        return []

def get_gemini_reasoning(country, context_news, focus="general"):
    if not model:
        return "Gemini API key not configured. Enable in sidebar for deep analysis."
    
    news_snippet = "\n".join([f"- {n['title']}: {n['body'][:120]}" for n in context_news])
    
    prompts = {
        "general": f"Based on these headlines for {country}, provide a 2-sentence summary of how geopolitics is currently shaping the economy:\n{news_snippet}",
        "sector": f"Analyze how recent events in {country} impact Tech, Energy, and Finance. Provide concise bullet points.\nContext:\n{news_snippet}",
        "risks": f"List the 2 biggest geopolitical risks for {country} in the next 6 months.\nContext:\n{news_snippet}"
    }
    
    try:
        response = model.generate_content(prompts.get(focus, prompts["general"]))
        return response.text
    except Exception as e:
        return f"Intelligence node offline: {str(e)}"

def analyze_sentiment_and_risk(country):
    news = fetch_intelligence(country, "sentiment")
    positive_words = ["growth", "surge", "recovery", "positive", "strong", "bullish", "expansion"]
    negative_words = ["slump", "risk", "decline", "crisis", "tension", "uncertainty", "bearish", "contraction"]
    
    text = " ".join([n['title'].lower() for n in news])
    pos_count = sum(1 for w in positive_words if w in text)
    neg_count = sum(1 for w in negative_words if w in text)
    
    sentiment = "Bullish" if pos_count > neg_count else "Bearish" if neg_count > pos_count else "Neutral"
    risk = "High" if neg_count > 2 else "Moderate" if neg_count > 0 else "Low"
    
    return sentiment, risk

# Global Economies (Top 25 by GDP)
COUNTRIES = {
    "USA": {"ticker": "^GSPC", "name": "United States"},
    "China": {"ticker": "000001.SS", "name": "China"},
    "Germany": {"ticker": "^GDAXI", "name": "Germany"},
    "Japan": {"ticker": "^N225", "name": "Japan"},
    "India": {"ticker": "^BSESN", "name": "India"},
    "UK": {"ticker": "^FTSE", "name": "United Kingdom"},
    "France": {"ticker": "^FCHI", "name": "France"},
    "Italy": {"ticker": "FTSEMIB.MI", "name": "Italy"},
    "Brazil": {"ticker": "^BVSP", "name": "Brazil"},
    "Canada": {"ticker": "^GSPTSE", "name": "Canada"},
    "Russia": {"ticker": "IMOEX.ME", "name": "Russia"},
    "South Korea": {"ticker": "^KS11", "name": "South Korea"},
    "Australia": {"ticker": "^AXJO", "name": "Australia"},
    "Mexico": {"ticker": "^MXX", "name": "Mexico"},
    "Spain": {"ticker": "^IBEX", "name": "Spain"},
    "Indonesia": {"ticker": "^JKSE", "name": "Indonesia"},
    "Netherlands": {"ticker": "^AEX", "name": "Netherlands"},
    "Saudi Arabia": {"ticker": "^TASI.SR", "name": "Saudi Arabia"},
    "Turkey": {"ticker": "XU100.IS", "name": "Turkey"},
    "Switzerland": {"ticker": "^SSMI", "name": "Switzerland"},
    "Poland": {"ticker": "^WIG20", "name": "Poland"},
    "Argentina": {"ticker": "^MERV", "name": "Argentina"},
    "Sweden": {"ticker": "^OMX", "name": "Sweden"},
    "Belgium": {"ticker": "^BFX", "name": "Belgium"},
    "Thailand": {"ticker": "^SET.BK", "name": "Thailand"},
}

# Sidebar
st.sidebar.title("🌍 Geo-Eco Navigator")
selected_country_name = st.sidebar.selectbox("Select Target Country", list(COUNTRIES.keys()))
country_info = COUNTRIES[selected_country_name]

# Intelligence Synthesis
with st.spinner(f"Synthesizing live intelligence..."):
    sentiment, risk = analyze_sentiment_and_risk(country_info['name'])
    live_news = fetch_intelligence(country_info['name'], "general")
    past_events = fetch_intelligence(country_info['name'], "past")
    future_outlook = fetch_intelligence(country_info['name'], "future")

st.sidebar.markdown("---")
st.sidebar.markdown("**Live Indicators**")
st.sidebar.caption(f"Status: {sentiment}")
st.sidebar.caption(f"Risk Profile: {risk}")

# Main App
st.title(f"Country Intelligence: {country_info['name']}")
st.markdown(f"**Geopolitical Correlation Engine** | Live Update: {datetime.now().strftime('%H:%M %p')}")

# Data Fetching
ticker = country_info["ticker"]
df = get_economic_data(ticker)

if df is not None and not df.empty:
    col1, col2, col3 = st.columns(3)
    
    with col1:
        current_price = float(df['Close'].iloc[-1])
        prev_price = float(df['Close'].iloc[-30]) if len(df) > 30 else float(df['Close'].iloc[0])
        delta = ((current_price - prev_price) / prev_price) * 100
        st.metric("Market Index", f"{current_price:,.2f}", f"{delta:+.2f}% (30d)")
    
    with col2:
        st.metric("Sentiment", sentiment, delta=None)
    
    with col3:
        st.metric("Risk Level", risk, delta=None)

    # Performance Chart
    st.subheader("Market Dynamics & Event Correlation")
    fig = go.Figure()
    
    fig.add_trace(go.Scatter(
        x=df.index, 
        y=df['Close'], 
        fill='tozeroy', 
        name='Index Value',
        line=dict(color='#007bff', width=3),
        fillcolor='rgba(0, 123, 255, 0.1)'
    ))
    
    if len(past_events) > 0:
        event_dates = []
        event_labels = []
        event_prices = []
        timeline_points = [len(df)//4, len(df)//2, 3*len(df)//4, len(df)-5]
        for i, idx in enumerate(timeline_points):
            if i < len(past_events):
                date = df.index[idx]
                price = float(df['Close'].iloc[idx])
                event_dates.append(date)
                event_labels.append(past_events[i]['title'][:30] + "...")
                event_prices.append(price)

        fig.add_trace(go.Scatter(
            x=event_dates,
            y=event_prices,
            mode='markers+text',
            name='Geopolitical Triggers',
            text=event_labels,
            textposition="top center",
            marker=dict(color='#ffc107', size=12, symbol='diamond', line=dict(color='white', width=1))
        ))

    fig.update_layout(
        template="plotly_dark",
        margin=dict(l=20, r=20, t=40, b=20),
        height=450,
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    st.plotly_chart(fig, use_container_width=True)

else:
    st.error(f"Waiting for market connectivity ({country_info['ticker']})...")

# News and Correlation Analysis
st.markdown("---")
tab_ai, tab1, tab2, tab3 = st.tabs(["🧠 AI Hub", "🕒 Historical Impacts", "📍 News Stream", "🚀 Strategy & Risks"])

with tab_ai:
    if model:
        st.markdown("### 🧠 Strategic Intelligence Pulse")
        st.info(get_gemini_reasoning(country_info['name'], live_news, "general"))
        
        st.markdown("#### 🔍 Structural Impacts")
        col_s1, col_s2 = st.columns(2)
        with col_s1:
            st.markdown("**Core Dynamics**")
            st.write(get_gemini_reasoning(country_info['name'], live_news, "sector"))
        with col_s2:
            st.markdown("**Risk Vectors**")
            st.write(get_gemini_reasoning(country_info['name'], live_news, "risks"))
    else:
        st.warning("⚠️ Enter a valid Gemini API Key in the sidebar to activate the AI Hub.")

with tab1:
    st.markdown("### Past Geopolitical Triggers")
    if past_events:
        for ev in past_events[:4]:
            st.markdown(f"""<div class="news-card"><div class="news-title">{ev['title']}</div><p>{ev['body'][:200]}...</p><div class="news-impact">Historical Marker</div></div>""", unsafe_allow_html=True)
    else:
        st.info("Searching historical archives...")

with tab2:
    st.markdown("### Real-time Event Stream")
    if live_news:
        for item in live_news:
            st.markdown(f"""<div class="news-card"><div class="news-title">{item['title']}</div><p>{item['body'][:250]}...</p><a href="{item.get('url', '#')}" target="_blank" style="color: #60a5fa; text-decoration: none;">Full Analysis →</a></div>""", unsafe_allow_html=True)
    else:
        st.info("Monitoring global news wires...")

with tab3:
    st.markdown("### Forward Looking Analysis")
    if future_outlook:
        col_f1, col_f2 = st.columns(2)
        for i, outlook in enumerate(future_outlook[:4]):
            with (col_f1 if i%2==0 else col_f2):
                st.markdown(f"""<div class="news-card" style="border-left: 4px solid #fd7e14;"><div class="news-title" style="color: #fd7e14;">Future Vector: {outlook['title']}</div><p>{outlook['body'][:200]}...</p></div>""", unsafe_allow_html=True)
    else:
        st.info("Projecting future trajectories...")
    
    if model:
        st.markdown("---")
        st.markdown("### 🔍 Critical Risk Forecast (AI Powered)")
        st.markdown(get_gemini_reasoning(country_info['name'], live_news, "risks"))

# Footer
st.markdown("---")
st.markdown(f"**Geo-Eco Navigator** | Strategic Intelligence Support")
