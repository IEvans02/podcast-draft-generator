"""
Podcast Weekly Draft Generator
==============================
Aggregates AI/marketing content sources and generates a weekly podcast draft.
Designed for Streamlit Cloud deployment.
"""

import streamlit as st
import os
from datetime import datetime
from typing import Optional

# Optional: RSS feed support
try:
    import feedparser
    RSS_AVAILABLE = True
except ImportError:
    RSS_AVAILABLE = False

# Optional: URL scraping
try:
    import requests
    from bs4 import BeautifulSoup
    from urllib.parse import urlparse, parse_qs, urlunparse
    URL_AVAILABLE = True
except ImportError:
    URL_AVAILABLE = False

# --- Page config ---
st.set_page_config(
    page_title="Podcast Draft Generator | Simmons & Schmid",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- Custom styling (Simmons & Schmid) ---
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
    
    .stApp {
        font-family: 'Inter', sans-serif;
        background-color: #fafafa;
    }
    
    /* Simmons & Schmid header - indigo, purple, cyan, emerald gradient */
    .podcast-header {
        background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 30%, #06b6d4 70%, #10b981 100%);
        padding: 2.5rem 2rem;
        border-radius: 20px;
        margin-bottom: 2rem;
        color: white;
        text-align: center;
        box-shadow: 0 20px 40px rgba(99, 102, 241, 0.25),
                    0 10px 20px rgba(0, 0, 0, 0.08),
                    inset 0 1px 0 rgba(255, 255, 255, 0.2);
        position: relative;
        overflow: hidden;
    }
    
    .podcast-header::before {
        content: '';
        position: absolute;
        top: 0; left: 0; right: 0; bottom: 0;
        background: linear-gradient(45deg, rgba(255,255,255,0.12) 0%, transparent 50%, rgba(255,255,255,0.05) 100%);
        pointer-events: none;
    }
    
    .podcast-header .brand {
        font-size: 0.85rem;
        font-weight: 600;
        letter-spacing: 0.2em;
        text-transform: uppercase;
        opacity: 0.9;
        margin-bottom: 0.5rem;
    }
    
    .podcast-header h1 {
        font-size: 2.5rem;
        font-weight: 800;
        margin: 0 0 0.5rem 0;
        letter-spacing: -0.02em;
        text-shadow: 0 2px 4px rgba(0, 0, 0, 0.2);
        position: relative;
        z-index: 1;
    }
    
    .podcast-header p {
        opacity: 0.95;
        font-size: 1.05rem;
        margin: 0;
        font-weight: 400;
        position: relative;
        z-index: 1;
    }
    
    /* Content cards */
    .source-card, [data-testid="stVerticalBlock"] > div {
        border-radius: 12px;
    }
    
    /* S&S gradient buttons */
    .stButton > button {
        background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 50%, #06b6d4 100%) !important;
        color: white !important;
        border: none !important;
        border-radius: 12px !important;
        padding: 0.6rem 1.5rem !important;
        font-weight: 600 !important;
        font-family: 'Inter', sans-serif !important;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
        box-shadow: 0 4px 15px rgba(99, 102, 241, 0.25) !important;
    }
    
    .stButton > button:hover {
        transform: translateY(-2px) !important;
        box-shadow: 0 8px 25px rgba(99, 102, 241, 0.35) !important;
        background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 50%, #0891b2 100%) !important;
    }
    
    /* Primary generate button emphasis */
    .stButton > button[kind="primary"] {
        box-shadow: 0 6px 20px rgba(99, 102, 241, 0.4) !important;
        padding: 0.75rem 2rem !important;
    }
    
    /* Sidebar */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, rgba(255,255,255,0.98) 0%, rgba(248,250,252,0.98) 100%) !important;
        border-right: 1px solid rgba(226, 232, 240, 0.8) !important;
    }
    
    /* Text areas & inputs - clean S&S style */
    .stTextArea textarea, .stTextInput input {
        border-radius: 10px !important;
        border: 1px solid #e2e8f0 !important;
    }
    
    /* Info/warning boxes - softer */
    .stAlert {
        border-radius: 12px !important;
        border: 1px solid rgba(99, 102, 241, 0.2) !important;
    }
    
    /* Section dividers */
    hr {
        border-color: rgba(226, 232, 240, 0.8) !important;
    }
</style>
""", unsafe_allow_html=True)

# --- API key setup ---
openai_api_key = os.environ.get("OPENAI_API_KEY")
try:
    if not openai_api_key and "OPENAI_API_KEY" in st.secrets:
        openai_api_key = st.secrets["OPENAI_API_KEY"]
except Exception:
    pass

if not openai_api_key:
    openai_api_key = st.sidebar.text_input("OpenAI API Key", type="password", help="Required for draft generation")

try:
    import openai
    OPENAI_AVAILABLE = True
    if openai_api_key:
        openai.api_key = openai_api_key
except ImportError:
    OPENAI_AVAILABLE = False
    st.error("OpenAI package required. Run: pip install openai")


# Tracking params to strip (common ad/analytics params)
TRACKING_PARAMS = {"utm_", "gclid", "gbraid", "gclsrc", "ef_id", "s_kwcid", "s_cid", "sdid", "mv", "mv2", "gad_source", "gad_campaignid", "ved", "usg", "opi"}


def _clean_url(url: str) -> str:
    """Strip tracking params and resolve Google redirect URLs."""
    url = url.strip()
    # Extract real URL from Google redirect
    if "google.com/url" in url or "google.co.uk/url" in url:
        parsed = urlparse(url)
        params = parse_qs(parsed.query)
        if "url" in params:
            url = params["url"][0]
    # Strip tracking query params
    parsed = urlparse(url)
    if parsed.query:
        kept = []
        for pair in parsed.query.split("&"):
            key = pair.split("=")[0] if "=" in pair else pair
            k = key.lower()
            if not any(k == p or k.startswith(p) for p in TRACKING_PARAMS):
                kept.append(pair)
        new_query = "&".join(kept) if kept else ""
        url = urlunparse(parsed._replace(query=new_query))
    return url


def fetch_url_content(url: str) -> Optional[str]:
    """Fetch and extract main text content from a URL."""
    if not URL_AVAILABLE:
        return None
    url = _clean_url(url)
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-GB,en;q=0.9",
        }
        r = requests.get(url, timeout=30, headers=headers, allow_redirects=True)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer"]):
            tag.decompose()
        text = soup.get_text(separator="\n", strip=True)
        return text[:8000] if text else None  # Limit to avoid token overflow
    except requests.exceptions.Timeout:
        st.warning(f"Timeout fetching {url[:60]}... (try again or paste content manually)")
        return None
    except Exception as e:
        st.warning(f"Could not fetch {url[:60]}... : {e}")
        return None


def fetch_rss_content(url: str, max_items: int = 5) -> Optional[str]:
    """Fetch content from an RSS/Atom feed."""
    if not RSS_AVAILABLE:
        return None
    try:
        feed = feedparser.parse(url)
        parts = []
        for i, entry in enumerate(feed.entries[:max_items]):
            title = entry.get("title", "Untitled")
            summary = entry.get("summary", entry.get("description", ""))
            if summary and hasattr(summary, "replace"):
                try:
                    from bs4 import BeautifulSoup
                    summary = BeautifulSoup(summary, "html.parser").get_text()
                except Exception:
                    pass
            parts.append(f"## {title}\n{summary}\n")
        return "\n".join(parts) if parts else None
    except Exception as e:
        st.warning(f"Could not parse RSS {url}: {e}")
        return None


def generate_weekly_draft(sources_text: str, podcast_theme: str, tone: str) -> str:
    """Use OpenAI to generate a weekly podcast draft from aggregated sources."""
    if not OPENAI_AVAILABLE or not openai_api_key:
        return "⚠️ OpenAI API key required for draft generation."
    
    client = openai.OpenAI(api_key=openai_api_key)
    
    prompt = f"""You are helping create a weekly podcast script/draft. The podcast focuses on: {podcast_theme}

Below is aggregated content from AI/marketing sources this week. Create a compelling weekly draft that:
1. Highlights the most interesting or timely themes
2. Adds structure: intro, main segments, closing
3. Suggests discussion points or questions to explore
4. Uses a {tone} tone
5. Feels conversational and suitable for podcast delivery

Keep it concise (around 800-1200 words) - this is a draft to refine, not a final script.

---
AGGREGATED SOURCES:
{sources_text}
---
"""
    
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7
    )
    return response.choices[0].message.content


# --- UI ---
st.markdown('''
<div class="podcast-header">
    <div class="brand">Simmons & Schmid</div>
    <h1>🎙️ Podcast Weekly Draft Generator</h1>
    <p>Pull together AI/marketing content sources and generate a weekly draft to review</p>
</div>''', unsafe_allow_html=True)

with st.sidebar:
    st.header("⚙️ Settings")
    podcast_theme = st.text_input(
        "Podcast theme / focus",
        value="AI and marketing trends",
        help="e.g. AI in B2B marketing, automation, content strategy"
    )
    tone = st.selectbox(
        "Tone",
        ["professional yet conversational", "casual and friendly", "insightful and analytical", "energetic and punchy"],
        index=0
    )
    st.divider()
    st.caption("Add content sources below, then generate your weekly draft.")

# --- Content sources ---
st.subheader("📚 Content Sources")

st.info(
    "**Tip:** Sites like Forbes, ScienceDirect, and some paywalled pages often block automated fetching (403). "
    "For those, open the article in your browser, copy the text, and paste it in the box below."
)

col1, col2 = st.columns(2)

with col1:
    st.markdown("**Add URLs** (articles, blog posts)")
    urls_input = st.text_area(
        "URLs (one per line)",
        placeholder="https://example.com/article1\nhttps://example.com/article2",
        height=100,
        key="urls"
    )
    
    if st.button("Fetch URL content") and urls_input and URL_AVAILABLE:
        urls = [u.strip() for u in urls_input.split("\n") if u.strip() and u.strip().startswith("http")]
        fetched = []
        for url in urls[:10]:  # Limit to 10
            with st.spinner(f"Fetching {url[:50]}..."):
                content = fetch_url_content(url)
                if content:
                    fetched.append(f"--- Source: {url} ---\n{content[:2000]}\n")
        if fetched:
            st.session_state["url_content"] = "\n".join(fetched)
            st.success(f"Fetched {len(fetched)} URLs")
        else:
            st.warning(
                "No content could be fetched from the URLs. "
                "Many sites (Forbes, ScienceDirect, BCG, paywalled content) block automated access. "
                "**→ Open each article in your browser, copy the text, and paste it below.**"
            )

with col2:
    st.markdown("**Add RSS feeds** (newsletters, blogs)")
    rss_input = st.text_area(
        "RSS feed URLs (one per line)",
        placeholder="https://feeds.example.com/rss",
        height=100,
        key="rss"
    )
    
    if st.button("Fetch RSS content") and rss_input and RSS_AVAILABLE:
        feeds = [f.strip() for f in rss_input.split("\n") if f.strip() and f.strip().startswith("http")]
        fetched = []
        for feed_url in feeds[:5]:
            with st.spinner(f"Fetching feed..."):
                content = fetch_rss_content(feed_url)
                if content:
                    fetched.append(f"--- RSS: {feed_url} ---\n{content}\n")
        if fetched:
            st.session_state["rss_content"] = "\n".join(fetched)
            st.success(f"Fetched {len(fetched)} feeds")
        else:
            st.warning("No content could be parsed from the feeds.")

# Manual paste (always available)
st.markdown("**Or paste content directly**")
manual_content = st.text_area(
    "Paste articles, notes, or excerpts",
    placeholder="Paste or type content from newsletters, articles, notes...",
    height=150,
    key="manual"
)

# Aggregate all sources
all_sources = []
if st.session_state.get("url_content"):
    all_sources.append(st.session_state["url_content"])
if st.session_state.get("rss_content"):
    all_sources.append(st.session_state["rss_content"])
if manual_content.strip():
    all_sources.append(f"--- Manual input ---\n{manual_content}")

sources_combined = "\n\n".join(all_sources) if all_sources else ""

if sources_combined:
    with st.expander("Preview aggregated content", expanded=False):
        st.text(sources_combined[:3000] + ("..." if len(sources_combined) > 3000 else ""))

st.divider()
st.subheader("📝 Generate weekly draft")

if sources_combined and OPENAI_AVAILABLE and openai_api_key:
    if st.button("Generate draft", type="primary"):
        with st.spinner("Generating your weekly podcast draft..."):
            draft = generate_weekly_draft(sources_combined, podcast_theme, tone)
            st.session_state["draft"] = draft
            st.session_state["editable_draft"] = draft  # Sync widget state for new draft
            st.session_state["draft_generated"] = True

if st.session_state.get("draft_generated"):
    st.markdown("### Draft")
    editable_draft = st.text_area(
        "Review and edit your draft",
        value=st.session_state.get("draft", ""),
        height=400,
        key="editable_draft"
    )
    
    col_a, col_b = st.columns(2)
    with col_a:
        if st.download_button(
            "Download as .txt",
            editable_draft,
            file_name=f"podcast_draft_{datetime.now().strftime('%Y%m%d')}.txt",
            mime="text/plain"
        ):
            st.success("Downloaded!")
    with col_b:
        st.caption(f"Generated: {datetime.now().strftime('%d %b %Y %H:%M')}")
elif not sources_combined:
    st.info("👆 Add at least one content source above (URLs, RSS, or paste) to generate a draft.")
elif not (OPENAI_AVAILABLE and openai_api_key):
    st.warning("Add your OpenAI API key in the sidebar to generate drafts.")

# Footer
st.divider()
st.caption("Simmons & Schmid • Podcast Draft Generator • Pilot prototype")
