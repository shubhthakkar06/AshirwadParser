import streamlit as st
import json
import os
import base64
import textwrap
from dotenv import load_dotenv
from media_downloader import (
    download_and_trim_ashirwad,
    fetch_video_info,
    format_mmss,
    DownloadError,
)

load_dotenv()

st.set_page_config(
    page_title="Guruhari Ashirwad Knowledge Base",
    page_icon="🙏",
    layout="wide",
    initial_sidebar_state="expanded"
)

INDEX_FILE = "baps_video_index.json"

# Helper to encode images as base64 for reliable HTML embedding
def get_base64_image(image_path):
    if os.path.exists(image_path):
        with open(image_path, "rb") as img_file:
            ext = os.path.splitext(image_path)[1].replace('.', '')
            if ext == 'jpg': ext = 'jpeg'
            return f"data:image/{ext};base64,{base64.b64encode(img_file.read()).decode()}"
    return None

# Load image paths
img_mandir = get_base64_image("assets/swami_mandir.jpg")
img_portrait = get_base64_image("assets/swami_portrait_1.png")
img_prarthana = get_base64_image("assets/swami_prarthana.png")
img_meditation = get_base64_image("assets/swami_meditation.png")
img_reading = get_base64_image("assets/swami_reading.png")

# Dynamic / Cached translation function with multi-model rotation
@st.cache_data(show_spinner=False)
def translate_on_the_fly(summary_en):
    if not summary_en: return ""
    # 1. Try Groq fast models (qwen3.8-27b has full unmetered quota)
    try:
        from groq import Groq
        raw_groq = st.secrets.get("GROQ_API_KEYS", "") if hasattr(st, "secrets") else ""
        if not raw_groq:
            raw_groq = os.getenv("GROQ_API_KEYS", "")
        keys = [k.strip() for k in str(raw_groq).split(",") if k.strip()]
        if keys:
            for k in keys:
                for model_name in ['qwen/qwen3.8-27b', 'openai/gpt-oss-120b', 'openai/gpt-oss-20b']:
                    try:
                        client = Groq(api_key=k)
                        resp = client.chat.completions.create(
                            model=model_name,
                            messages=[{'role': 'user', 'content': f'Translate this spiritual discourse summary into fluent, natural Gujarati. Return ONLY the Gujarati translation text with no English:\n\n{summary_en}'}],
                            temperature=0.1
                        )
                        text = resp.choices[0].message.content.strip()
                        if text: return text
                    except:
                        continue
    except Exception:
        pass

    # 2. Try Gemini Fallback
    try:
        from google import genai
        raw_gemini = st.secrets.get("GEMINI_API_KEYS", "") if hasattr(st, "secrets") else ""
        if not raw_gemini:
            raw_gemini = os.getenv("GEMINI_API_KEYS", "")
        g_keys = [k.strip() for k in str(raw_gemini).split(",") if k.strip()]
        if g_keys:
            for gk in g_keys:
                try:
                    client = genai.Client(api_key=gk)
                    resp = client.models.generate_content(
                        model='gemini-3.5-flash',
                        contents=f'Translate this spiritual discourse summary into fluent, natural Gujarati. Return ONLY the Gujarati translation text:\n\n{summary_en}'
                    )
                    text = resp.text.strip()
                    if text: return text
                except:
                    continue
    except Exception:
        pass

    return summary_en

# Custom CSS for dark spiritual aesthetic, collage, and glassmorphism
st.markdown("""
<style>
/* App background with ambient temple gradient */
.stApp {
    background: radial-gradient(circle at 15% 15%, #1e1b4b 0%, #0b0f19 55%, #05070d 100%);
    color: #f8fafc;
}

/* Headings */
h1, h2, h3, h4 {
    color: #f8fafc !important;
    font-weight: 700 !important;
    letter-spacing: -0.02em;
}

/* Hero Collage Grid */
.hero-collage {
    display: grid;
    grid-template-columns: 1.4fr 1fr 1fr 1fr 1fr;
    gap: 14px;
    margin-bottom: 24px;
    border-radius: 20px;
    background: rgba(15, 23, 42, 0.6);
    border: 1px solid rgba(245, 158, 11, 0.25);
    padding: 14px;
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.5);
}

.collage-item {
    position: relative;
    border-radius: 14px;
    overflow: hidden;
    height: 220px;
    border: 1px solid rgba(255, 255, 255, 0.1);
    box-shadow: 0 6px 16px rgba(0, 0, 0, 0.35);
    transition: transform 0.3s ease, border-color 0.3s ease, box-shadow 0.3s ease;
}

.collage-item:hover {
    transform: translateY(-4px) scale(1.02);
    border-color: #f59e0b;
    box-shadow: 0 12px 28px rgba(245, 158, 11, 0.25);
}

.collage-item img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: top center;
    transition: transform 0.4s ease;
}

.collage-item:hover img {
    transform: scale(1.05);
}

.collage-caption {
    position: absolute;
    bottom: 0;
    left: 0;
    right: 0;
    background: linear-gradient(to top, rgba(0, 0, 0, 0.85) 0%, rgba(0, 0, 0, 0) 100%);
    color: #fbbf24;
    font-size: 0.78rem;
    font-weight: 600;
    padding: 16px 10px 8px 10px;
    text-align: center;
}

/* Video Card Design */
.video-card {
    background: rgba(30, 41, 59, 0.65);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 14px;
    padding: 16px;
    margin-bottom: 16px;
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
    transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
}

.video-card:hover {
    border-color: #f59e0b;
    box-shadow: 0 8px 24px rgba(245, 158, 11, 0.18);
    transform: translateY(-2px);
}

/* Category Badge */
.category-badge {
    display: inline-block;
    background: rgba(245, 158, 11, 0.16);
    color: #fbbf24;
    border: 1px solid rgba(245, 158, 11, 0.38);
    border-radius: 9999px;
    padding: 3px 12px;
    font-size: 0.82rem;
    font-weight: 600;
    margin-right: 6px;
    margin-bottom: 6px;
}

/* Summary Box */
.summary-box {
    background: rgba(15, 23, 42, 0.75);
    border-left: 3px solid #f59e0b;
    padding: 14px 18px;
    border-radius: 8px;
    margin: 12px 0;
    font-size: 0.96rem;
    line-height: 1.65;
    color: #e2e8f0;
}

/* YouTube Button */
.watch-btn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    background: linear-gradient(135deg, #dc2626 0%, #b91c1c 100%);
    color: #ffffff !important;
    font-weight: 600;
    padding: 7px 16px;
    border-radius: 8px;
    text-decoration: none;
    font-size: 0.88rem;
    box-shadow: 0 4px 12px rgba(220, 38, 38, 0.3);
    transition: all 0.2s ease;
}

.watch-btn:hover {
    background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%);
    box-shadow: 0 6px 18px rgba(220, 38, 38, 0.45);
    transform: translateY(-1px);
    text-decoration: none;
}
</style>
""", unsafe_allow_html=True)

GITHUB_INDEX_URL = "https://raw.githubusercontent.com/shubhthakkar06/AshirwadParser/main/baps_video_index.json"

@st.cache_data(ttl=60)
def load_index():
    # 1. Try to fetch the latest live index directly from GitHub repository
    try:
        import urllib.request
        req = urllib.request.Request(GITHUB_INDEX_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=4) as response:
            if response.status == 200:
                raw_data = json.loads(response.read().decode('utf-8'))
                if raw_data and isinstance(raw_data, dict):
                    return raw_data
    except Exception:
        pass

    # 2. Fallback to local file
    if os.path.exists(INDEX_FILE):
        try:
            with open(INDEX_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {}

index_data = load_index()

# Extract unique categories
all_categories = set()
for vid in index_data.values():
    all_categories.update(vid.get('categories', []))
all_categories = sorted(list(all_categories))

# Sidebar Configuration
if img_portrait:
    st.sidebar.markdown(f"""
    <div style="display: flex; align-items: center; gap: 14px; margin-bottom: 14px;">
        <img src="{img_portrait}" style="width: 76px; height: 76px; border-radius: 50%; object-fit: cover; border: 2px solid #f59e0b; box-shadow: 0 4px 16px rgba(245, 158, 11, 0.4);" alt="Mahant Swami Maharaj" />
        <div>
            <h3 style="margin: 0; font-size: 1.15rem; color: #f8fafc; font-weight: 700;">Ashirwad Archive</h3>
            <p style="margin: 0; font-size: 0.8rem; color: #fbbf24;">મહંત સ્વામી મહારાજ</p>
        </div>
    </div>
    """, unsafe_allow_html=True)
else:
    st.sidebar.title("Ashirwad Archive")
st.sidebar.caption("Continuous Intelligent Indexer & Spiritual Explorer")

st.sidebar.divider()
st.sidebar.header("📊 Archive Statistics")
st.sidebar.metric(label="Total Discourses", value=len(index_data))
st.sidebar.metric(label="Spiritual Concepts", value=len(all_categories))

gujarati_count = sum(1 for v in index_data.values() if v.get('summary_gu'))
st.sidebar.metric(label="Gujarati Summaries", value=f"{gujarati_count} / {len(index_data)}")

if st.sidebar.button("🔄 Refresh Database", width="stretch"):
    st.cache_data.clear()
    st.rerun()

st.sidebar.divider()
st.sidebar.header("⚙️ Display Preferences")

# Language Choice
lang_choice = st.sidebar.radio(
    "Summary Language / સારાંશ ભાષા:",
    options=["English", "ગુજરાતી (Gujarati)"],
    index=0
)

# View Mode
summary_display_mode = st.sidebar.radio(
    "Summary View Mode:",
    options=["Expanded (Always Visible)", "Compact (Click to Read)"],
    index=0
)

st.sidebar.divider()
st.sidebar.info(
    "🤖 **24/7 Cloud Engine**\n\n"
    "Continuously scanning playlist for new discourses. Any missed videos are automatically re-indexed."
)

# ----------------- Hero Collage Section -----------------
collage_html = f"""
<div class="hero-collage">
    <div class="collage-item" style="grid-column: span 1;">
        <img src="{img_mandir or ''}" alt="Mahant Swami Maharaj in Mandir" />
        <div class="collage-caption">મંદિર દર્શન • Sarangpur Mandir</div>
    </div>
    <div class="collage-item">
        <img src="{img_portrait or ''}" alt="Mahant Swami Maharaj Portrait" />
        <div class="collage-caption">સ્મિત દર્શન • Divyabhav</div>
    </div>
    <div class="collage-item">
        <img src="{img_prarthana or ''}" alt="Mahant Swami Maharaj Prarthana" />
        <div class="collage-caption">પ્રાર્થના • Deep Devotion</div>
    </div>
    <div class="collage-item">
        <img src="{img_meditation or ''}" alt="Mahant Swami Maharaj Meditation" />
        <div class="collage-caption">ધ્યાન • Spiritual Stillness</div>
    </div>
    <div class="collage-item">
        <img src="{img_reading or ''}" alt="Mahant Swami Maharaj Reading Letters" />
        <div class="collage-caption">સત્સંગ કાળજી • Devotee Care</div>
    </div>
</div>
"""
st.markdown(collage_html, unsafe_allow_html=True)

# Main Title & Description
st.title("🙏 પરમ પૂજ્ય મહંત સ્વામી મહારાજ આશીર્વાદ સંગ્રહ")
st.markdown(
    "An autonomous spiritual knowledge base indexing **1,500+ discourses** by **Guruhari Mahant Swami Maharaj**. "
    "Every discourse is deeply analyzed into core BAPS Akshar-Purushottam virtues."
)

if not index_data:
    st.warning("⚠️ The database is currently empty. The background indexer is active. Click Refresh in a few moments!")
    st.stop()

st.divider()

def _get_youtube_cookies():
    try:
        if hasattr(st, "secrets") and "YOUTUBE_COOKIES" in st.secrets:
            return str(st.secrets["YOUTUBE_COOKIES"])
    except Exception:
        pass
    return os.getenv("YOUTUBE_COOKIES", "")


def render_download_trim_widget(video_url, video_title, key_prefix, show_duration_btn=False):
    """Shared UI widget for downloading and trimming an Ashirwad into MP3 or MP4."""
    state_dl_key = f"dl_ready_{key_prefix}"
    state_dur_key = f"dur_info_{key_prefix}"

    if show_duration_btn:
        if st.button("⏱️ Check Length", key=f"chk_len_{key_prefix}"):
            with st.spinner("Checking video length..."):
                try:
                    info = fetch_video_info(video_url, cookie_text=_get_youtube_cookies())
                    st.session_state[state_dur_key] = info
                except DownloadError as err:
                    st.error(str(err))
        if state_dur_key in st.session_state:
            dur = st.session_state[state_dur_key].get("duration", 0)
            if dur > 0:
                st.info(f"Total Duration: **{format_mmss(dur)}** ({dur}s)")

    media_choice = st.radio(
        "Format:",
        options=["🎵 MP3 (Audio)", "🎬 MP4 (Video)"],
        horizontal=True,
        key=f"fmt_{key_prefix}",
    )
    media_format = "MP3" if media_choice.startswith("🎵") else "MP4"

    trim_enabled = st.checkbox(
        "✂️ Trim specific part (Min:Sec → Min:Sec)",
        value=False,
        key=f"trim_{key_prefix}",
    )

    start_sec = 0
    end_sec = 0
    if trim_enabled:
        t_c1, t_c2, t_c3, t_c4 = st.columns(4)
        with t_c1:
            s_min = st.number_input("From Min", min_value=0, max_value=600, value=0, step=1, key=f"smin_{key_prefix}")
        with t_c2:
            s_sec = st.number_input("From Sec", min_value=0, max_value=59, value=0, step=1, key=f"ssec_{key_prefix}")
        with t_c3:
            e_min = st.number_input("To Min", min_value=0, max_value=600, value=1, step=1, key=f"emin_{key_prefix}")
        with t_c4:
            e_sec = st.number_input("To Sec", min_value=0, max_value=59, value=0, step=1, key=f"esec_{key_prefix}")

        start_sec = int(s_min) * 60 + int(s_sec)
        end_sec = int(e_min) * 60 + int(e_sec)
        if end_sec <= start_sec:
            st.warning("⚠️ End time (`To`) must be strictly after Start time (`From`).")
        else:
            clip_len = end_sec - start_sec
            st.caption(f"Selected segment: **{format_mmss(start_sec)} → {format_mmss(end_sec)}** (Clip length: {format_mmss(clip_len)})")

    current_sig = (video_url, media_format, trim_enabled, start_sec, end_sec)
    can_prepare = (not trim_enabled) or (end_sec > start_sec)
    if st.button(
        f"⚡ Prepare {media_format} Download",
        key=f"prep_{key_prefix}",
        disabled=not can_prepare,
        width="stretch",
    ):
        with st.spinner(f"Processing & {'trimming ' if trim_enabled else ''}preparing {media_format}... This may take a few seconds."):
            try:
                file_bytes, fname, mime = download_and_trim_ashirwad(
                    url=video_url,
                    title=video_title,
                    media_format=media_format,
                    trim_enabled=trim_enabled,
                    start_sec=start_sec,
                    end_sec=end_sec,
                    cookie_text=_get_youtube_cookies(),
                )
                st.session_state[state_dl_key] = {
                    "sig": current_sig,
                    "bytes": file_bytes,
                    "filename": fname,
                    "mime": mime,
                    "size_mb": len(file_bytes) / (1024 * 1024),
                }
            except DownloadError as err:
                st.error(str(err))
            except Exception as err:
                st.error(f"Unexpected error: {err}")

    if state_dl_key in st.session_state:
        ready = st.session_state[state_dl_key]
        if ready.get("sig") == current_sig:
            st.success(f"Ready: `{ready['filename']}` ({ready['size_mb']:.2f} MB)")
            st.download_button(
                label=f"📥 Save {ready['filename']}",
                data=ready["bytes"],
                file_name=ready["filename"],
                mime=ready["mime"],
                key=f"save_{key_prefix}",
                type="primary",
                width="stretch",
            )


tab_browse, tab_studio = st.tabs([
    "📚 Browse & Search Ashirwads",
    "✂️ Download & Trim Studio (MP3 / MP4)",
])

with tab_browse:
    # Search & Filter Controls
    col1, col2, col3 = st.columns([1.2, 2, 1])
    with col1:
        selected_cats = st.multiselect(
            "🏷️ Filter by Spiritual Concept",
            options=all_categories,
            placeholder="e.g. Samp, Ekta, Mahima, Satsang"
        )
    with col2:
        search_query = st.text_input(
            "🔍 Search Discourses (English / ગુજરાતી)",
            placeholder="e.g. youth, unity, London, Paris, forgiveness, seva, katha"
        )
    with col3:
        sort_order = st.selectbox(
            "🔃 Sort Order",
            options=["Latest Added First", "Archive Order", "Title (A → Z)"],
            index=0,
        )

    # Filtering logic
    results = []
    for vid_id, data in index_data.items():
        match_cat = True
        match_text = True
        
        if selected_cats:
            match_cat = any(c in data.get('categories', []) for c in selected_cats)
            
        if search_query:
            q = search_query.lower()
            title_match = q in data.get('title', '').lower()
            summary_en_match = q in data.get('summary', '').lower()
            summary_gu_match = q in data.get('summary_gu', '').lower()
            match_text = title_match or summary_en_match or summary_gu_match
            
        if match_cat and match_text:
            data_copy = dict(data)
            data_copy['id'] = vid_id
            results.append(data_copy)

    if sort_order == "Latest Added First":
        results.reverse()
    elif sort_order == "Title (A → Z)":
        results.sort(key=lambda x: x.get("title", "").lower())

    # Pagination for snappy browsing
    RESULTS_PER_PAGE = 20
    total_pages = max(1, (len(results) + RESULTS_PER_PAGE - 1) // RESULTS_PER_PAGE)

    p_col1, p_col2 = st.columns([2, 1])
    with p_col1:
        st.write(f"Showing **{len(results)}** discourses matching your criteria")
    with p_col2:
        current_page = st.number_input(f"Page (of {total_pages})", min_value=1, max_value=total_pages, value=1, step=1)

    start_idx = (current_page - 1) * RESULTS_PER_PAGE
    page_results = results[start_idx : start_idx + RESULTS_PER_PAGE]

    # Render Results
    for res in page_results:
        vid_id = res.get('id', '')
        categories_html = "".join([f'<span class="category-badge">{cat}</span>' for cat in res.get('categories', [])])
        if not categories_html:
            categories_html = '<span class="category-badge" style="color:#94a3b8; border-color:#64748b;">Uncategorized</span>'
            
        is_gujarati = (lang_choice == "ગુજરાતી (Gujarati)")
        
        if is_gujarati:
            if res.get('summary_gu'):
                summary_text = res['summary_gu']
            else:
                summary_text = translate_on_the_fly(res.get('summary', ''))
                res['summary_gu'] = summary_text
            lang_badge = "🇮🇳 ગુજરાતી સારાંશ"
        else:
            summary_text = res.get('summary', 'No summary available.')
            lang_badge = "🇬🇧 English Summary"

        thumbnail_url = f"https://img.youtube.com/vi/{vid_id}/mqdefault.jpg" if vid_id else ""

        card_cols = st.columns([1, 3])
        
        with card_cols[0]:
            if thumbnail_url:
                st.image(thumbnail_url, width="stretch")
                
        with card_cols[1]:
            st.markdown(f"""
            <h4 style="margin-top:0; margin-bottom:8px; color:#f8fafc;">
                {res.get('title', 'Untitled Discourse')}
            </h4>
            <div style="margin-bottom: 8px;">
                {categories_html}
            </div>
            """, unsafe_allow_html=True)
            
            if summary_display_mode.startswith("Expanded"):
                st.markdown(f"""
                <div class="summary-box">
                    <strong style="color:#fbbf24;">{lang_badge}:</strong><br>
                    {summary_text}
                </div>
                """, unsafe_allow_html=True)
            else:
                with st.expander(f"📖 Read {lang_badge} / સારાંશ વાંચો"):
                    st.write(summary_text)
                    
            st.markdown(f"""
            <div style="margin-top: 8px; margin-bottom: 10px;">
                <a href="{res.get('link', '#')}" target="_blank" class="watch-btn">▶ Watch on YouTube</a>
            </div>
            """, unsafe_allow_html=True)

        with st.expander("✂️ Download / Trim (MP3 & MP4)"):
            render_download_trim_widget(
                video_url=res.get('link', f"https://www.youtube.com/watch?v={vid_id}"),
                video_title=res.get('title', vid_id),
                key_prefix=f"card_{vid_id}",
                show_duration_btn=True,
            )
            
        st.divider()

with tab_studio:
    st.subheader("✂️ Ashirwad Downloader & Trimmer (MP3 / MP4)")
    st.caption(
        "Pick any Ashirwad from the archive or paste any YouTube link, preview the video to note exact timestamps, "
        "choose MP3 or MP4, and download either the full discourse or a specific trimmed clip (From Min:Sec → To Min:Sec)."
    )

    studio_source = st.radio(
        "Select Source:",
        options=["📖 Pick from Ashirwad Archive", "🔗 Paste Custom YouTube URL"],
        horizontal=True,
        key="studio_source_mode",
    )

    studio_url = ""
    studio_title = "Guruhari_Ashirwad"

    if studio_source.startswith("📖"):
        ordered_items = list(reversed(list(index_data.items())))
        option_labels = [f"{info.get('title', vid_id)} [{vid_id}]" for vid_id, info in ordered_items]
        if option_labels:
            selected_label = st.selectbox(
                "Search & Choose Ashirwad Discourse:",
                options=option_labels,
                index=0,
                key="studio_select_ashirwad",
            )
            sel_vid_id = selected_label.rsplit("[", 1)[-1].rstrip("]")
            sel_info = index_data.get(sel_vid_id, {})
            studio_url = sel_info.get("link") or f"https://www.youtube.com/watch?v={sel_vid_id}"
            studio_title = sel_info.get("title") or sel_vid_id
    else:
        custom_url = st.text_input(
            "Paste YouTube Video URL:",
            placeholder="https://www.youtube.com/watch?v=...",
            key="studio_custom_url",
        ).strip()
        custom_title = st.text_input(
            "Custom Output Filename (Optional):",
            value="Guruhari_Ashirwad",
            key="studio_custom_title",
        ).strip()
        if custom_url:
            studio_url = custom_url
            studio_title = custom_title or "Guruhari_Ashirwad"

    if studio_url:
        with st.expander("📺 Preview Video (Check Timestamps)", expanded=True):
            st.video(studio_url)
            st.caption("Tip: Play or scrub the video above to check the exact Minute & Second you want to trim.")
        st.markdown(f"**Selected Ashirwad:** {studio_title}")
        render_download_trim_widget(
            video_url=studio_url,
            video_title=studio_title,
            key_prefix="studio_main",
            show_duration_btn=True,
        )
