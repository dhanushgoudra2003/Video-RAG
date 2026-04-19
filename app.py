import streamlit as st
import re
import uuid
from rag_core import extract_video_id, get_video_transcript, chunk_transcript, setup_chromadb, query_rag, generate_suggested_questions, generate_video_chapters
from export_utils import create_pdf, create_docx

# Hardcoded API Key
# API Key Handling (Cloud & Local)
def get_api_key():
    # Try getting from Streamlit Secrets (for Cloud Deployment)
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return st.secrets["GEMINI_API_KEY"]
    except:
        pass
    # Fallback to hardcoded key (for Local Testing)
    return "PASTE_YOUR_GEMINI_API_KEY_HERE"

api_key = get_api_key()

# ── Helper Functions for Timestamps ────────────────────────────────
def extract_timestamps(text):
    """Finds all mm:ss timestamps in a string."""
    pattern = r'(?<!\d)(\d+):(\d{2})(?!\d)'
    matches = re.findall(pattern, text)
    timestamps = []
    for m, s in matches:
        ts_str = f"{m}:{s}"
        if ts_str not in timestamps:
            timestamps.append(ts_str)
    return timestamps

def time_to_seconds(ts_str):
    """Converts mm:ss string to total seconds."""
    parts = ts_str.split(':')
    return int(parts[0]) * 60 + int(parts[1])

def render_video_players(text, video_id):
    """Renders video expanders for any timestamps found in the text."""
    if not video_id:
        return
    timestamps = extract_timestamps(text)
    if timestamps:
        for ts in timestamps:
            seconds = time_to_seconds(ts)
            with st.expander(f"▶️ Watch Source Video at {ts}"):
                st.video(f"https://www.youtube.com/watch?v={video_id}", start_time=seconds, end_time=seconds + 60)

st.set_page_config(page_title="Video RAG AI", page_icon="🎬", layout="centered")

# ── Custom CSS for a polished, premium look ──────────────────────────
st.markdown("""
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
    /* ── Keyframe Animations ── */
    @keyframes gradientShift {
        0% { background-position: 0% 50%; }
        50% { background-position: 100% 50%; }
        100% { background-position: 0% 50%; }
    }
    @keyframes fadeSlideUp {
        from { opacity: 0; transform: translateY(12px); }
        to { opacity: 1; transform: translateY(0); }
    }
    @keyframes pulseGlow {
        0%, 100% { box-shadow: 0 0 15px rgba(102, 126, 234, 0.3); }
        50% { box-shadow: 0 0 25px rgba(118, 75, 162, 0.5); }
    }
    @keyframes float {
        0%, 100% { transform: translateY(0px); }
        50% { transform: translateY(-8px); }
    }
    @keyframes shimmer {
        0% { background-position: -200% 0; }
        100% { background-position: 200% 0; }
    }

    /* ── Typography ── */
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }
    
    /* ── Hide default Streamlit chrome & Input Instructions ── */
    #MainMenu, footer, header {visibility: hidden;}
    div[data-testid="InputInstructions"] { display: none !important; }
    
    /* ── Hero banner with animated gradient ── */
    .hero-banner {
        background: linear-gradient(-45deg, #667eea, #764ba2, #f093fb, #5ee7df);
        background-size: 400% 400%;
        animation: gradientShift 8s ease infinite;
        border-radius: 20px;
        padding: 2.5rem 2rem;
        margin-bottom: 1.5rem;
        text-align: center;
        box-shadow: 0 12px 40px rgba(102, 126, 234, 0.3);
        position: relative;
        overflow: hidden;
    }
    .hero-banner::before {
        content: '';
        position: absolute;
        top: -50%;
        left: -50%;
        width: 200%;
        height: 200%;
        background: radial-gradient(circle, rgba(255,255,255,0.1) 0%, transparent 60%);
        animation: float 6s ease-in-out infinite;
        pointer-events: none;
    }
    .hero-banner h1 {
        color: #ffffff !important;
        font-size: 2.2rem;
        font-weight: 800;
        margin: 0 0 0.5rem 0;
        letter-spacing: -0.5px;
        -webkit-text-fill-color: #ffffff;
        text-shadow: 0 2px 10px rgba(0,0,0,0.15);
        position: relative;
    }
    .hero-banner p {
        color: rgba(255,255,255,0.9);
        font-size: 1rem;
        margin: 0;
        position: relative;
        font-weight: 400;
        letter-spacing: 0.2px;
    }
    
    /* ── Sidebar with glassmorphism ── */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0f0c29 0%, #1a1a2e 40%, #16213e 100%);
    }
    [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3, [data-testid="stSidebar"] p {
        color: #e0e0e0 !important;
    }
    [data-testid="stSidebar"] h3 {
        font-size: 0.95rem !important;
        letter-spacing: 0.3px;
    }
    [data-testid="stSidebar"] input {
        color: #e0e0ee !important;
        background-color: rgba(255,255,255,0.08) !important;
        border-radius: 10px !important;
        border: 1px solid rgba(102, 126, 234, 0.3) !important;
        transition: all 0.3s ease;
    }
    [data-testid="stSidebar"] input:focus {
        border-color: #667eea !important;
        box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.15) !important;
    }
    [data-testid="stSidebar"] .stTextInput label {
        color: #a0a0c0 !important;
        font-weight: 600;
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 1px;
    }
    
    /* ── Sidebar Button with glow ── */
    [data-testid="stSidebar"] .stButton>button {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white !important;
        border: none;
        border-radius: 12px;
        padding: 0.7rem 1.2rem;
        font-weight: 700;
        font-size: 0.9rem;
        width: 100%;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        box-shadow: 0 4px 15px rgba(102, 126, 234, 0.3);
        letter-spacing: 0.3px;
    }
    [data-testid="stSidebar"] .stButton>button:hover {
        transform: translateY(-3px) scale(1.02);
        box-shadow: 0 8px 25px rgba(102, 126, 234, 0.5);
    }
    [data-testid="stSidebar"] .stButton>button:active {
        transform: translateY(0) scale(0.98);
    }
    
    /* ── Chat messages with entrance animation ── */
    [data-testid="stChatMessage"] {
        border-radius: 16px;
        padding: 1.1rem 1.3rem;
        margin-bottom: 0.85rem;
        border: 1px solid rgba(102, 126, 234, 0.12);
        background: rgba(26, 26, 46, 0.6) !important;
        box-shadow: 0 2px 12px rgba(0,0,0,0.2);
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        animation: fadeSlideUp 0.4s ease-out;
        backdrop-filter: blur(10px);
    }
    [data-testid="stChatMessage"]:hover {
        box-shadow: 0 6px 24px rgba(102, 126, 234, 0.2);
        border-color: rgba(102, 126, 234, 0.25);
        transform: translateY(-1px);
    }
    
    /* ── Status cards ── */
    .status-card {
        background: rgba(102, 126, 234, 0.1);
        border-left: 4px solid #667eea;
        border-radius: 12px;
        padding: 0.8rem 1rem;
        margin-bottom: 0.5rem;
        font-size: 0.9rem;
        animation: fadeSlideUp 0.3s ease-out;
    }
    .status-card.success {
        background: rgba(34, 197, 94, 0.1);
        border-left-color: #22c55e;
    }
    .status-card.error {
        background: rgba(239, 68, 68, 0.1);
        border-left-color: #ef4444;
    }
    
    /* ── Video info pill with shimmer ── */
    .video-pill {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: linear-gradient(135deg, rgba(102,126,234,0.15), rgba(118,75,162,0.15));
        border: 1px solid rgba(102,126,234,0.3);
        border-radius: 24px;
        padding: 8px 18px;
        font-size: 0.85rem;
        color: #a0b4ff;
        font-weight: 600;
        margin-bottom: 1rem;
        animation: fadeSlideUp 0.5s ease-out;
        transition: all 0.3s ease;
    }
    .video-pill:hover {
        background: linear-gradient(135deg, rgba(102,126,234,0.22), rgba(118,75,162,0.22));
        border-color: rgba(102,126,234,0.5);
    }
    
    /* ── Section divider ── */
    .section-label {
        font-size: 0.75rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 1.5px;
        color: #999;
        margin: 1.5rem 0 0.75rem 0;
    }
    
    /* ── Empty state ── */
    .empty-state {
        text-align: center;
        padding: 4rem 1.5rem;
        animation: fadeSlideUp 0.6s ease-out;
    }
    .empty-state .icon {
        font-size: 4rem;
        margin-bottom: 1rem;
        animation: float 3s ease-in-out infinite;
        filter: drop-shadow(0 4px 8px rgba(102, 126, 234, 0.3));
    }
    .empty-state .title {
        font-size: 1.2rem;
        font-weight: 700;
        color: #c0c8e8;
        margin-bottom: 0.5rem;
    }
    .empty-state .subtitle {
        font-size: 0.9rem;
        color: #7a7f9a;
        line-height: 1.5;
    }

    /* ── Suggested Questions styling ── */
    .suggested-label {
        margin-bottom: 0.75rem;
        color: #667eea;
        font-weight: 700;
        font-size: 0.9rem;
        animation: fadeSlideUp 0.4s ease-out;
        letter-spacing: 0.3px;
    }
    
    /* ── Main area suggested question buttons ── */
    .stMainBlockContainer .stButton>button {
        border: 1px solid rgba(102, 126, 234, 0.25) !important;
        border-radius: 12px !important;
        background: rgba(102, 126, 234, 0.08) !important;
        color: #c0c8e8 !important;
        font-size: 0.82rem !important;
        font-weight: 500 !important;
        padding: 0.7rem 0.8rem !important;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
        line-height: 1.4 !important;
    }
    .stMainBlockContainer .stButton>button:hover {
        border-color: #667eea !important;
        background: rgba(102, 126, 234, 0.18) !important;
        transform: translateY(-2px) !important;
        box-shadow: 0 4px 20px rgba(102, 126, 234, 0.25) !important;
    }

    /* ── Chat input styling ── */
    [data-testid="stChatInput"] {
        border-radius: 16px !important;
    }
    [data-testid="stChatInput"] textarea {
        border-radius: 14px !important;
    }
    
    /* ── Expander styling ── */
    .streamlit-expanderHeader {
        border-radius: 12px !important;
        font-weight: 600 !important;
        font-size: 0.9rem !important;
    }
    
    /* ── Instruction steps in sidebar ── */
    .step-item {
        display: flex;
        align-items: flex-start;
        gap: 10px;
        margin-bottom: 12px;
    }
    .step-num {
        background: linear-gradient(135deg, #667eea, #764ba2);
        color: white !important;
        font-weight: 700;
        font-size: 0.75rem;
        width: 22px;
        height: 22px;
        min-width: 22px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
    }
    .step-text {
        font-size: 0.85rem;
        line-height: 1.4;
        color: #c0c0d0 !important;
    }

    /* ── Sidebar divider ── */
    [data-testid="stSidebar"] hr {
        border-color: rgba(255,255,255,0.08) !important;
        margin: 1.2rem 0 !important;
    }

    /* ── Download button in sidebar ── */
    [data-testid="stSidebar"] .stDownloadButton>button {
        background: linear-gradient(135deg, #22c55e 0%, #16a34a 100%) !important;
        color: white !important;
        border: none !important;
        border-radius: 12px !important;
        font-weight: 600 !important;
        transition: all 0.3s ease !important;
    }
    [data-testid="stSidebar"] .stDownloadButton>button:hover {
        transform: translateY(-2px) !important;
        box-shadow: 0 6px 20px rgba(34, 197, 94, 0.35) !important;
    }

    /* ── Mobile Responsiveness ── */
    @media (max-width: 768px) {
        .hero-banner {
            padding: 1.5rem 1rem;
            margin-bottom: 1rem;
            border-radius: 14px;
        }
        .hero-banner h1 {
            font-size: 1.4rem;
        }
        .hero-banner p {
            font-size: 0.8rem;
        }
        [data-testid="stChatMessage"] {
            padding: 0.8rem;
            border-radius: 12px;
        }
        .empty-state {
            padding: 2.5rem 1rem;
        }
        .empty-state .icon {
            font-size: 3rem;
        }
    }
</style>
""", unsafe_allow_html=True)

# ── Session State Initialization ─────────────────────────────────────
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "title" not in st.session_state:
    st.session_state.title = "New Chat"
if "youtube_url" not in st.session_state:
    st.session_state.youtube_url = ""
if "collection" not in st.session_state:
    st.session_state.collection = None
if "messages" not in st.session_state:
    st.session_state.messages = []
if "video_id" not in st.session_state:
    st.session_state.video_id = None
if "trigger_process" not in st.session_state:
    st.session_state.trigger_process = False
if "suggested_questions" not in st.session_state:
    st.session_state.suggested_questions = []
if "suggested_prompt" not in st.session_state:
    st.session_state.suggested_prompt = None
if "chapters" not in st.session_state:
    st.session_state.chapters = ""
if "response_language" not in st.session_state:
    st.session_state.response_language = "English"

# ── Helper to reset chat ──
def start_new_chat():
    st.session_state.session_id = str(uuid.uuid4())
    st.session_state.title = "New Chat"
    st.session_state.youtube_url = ""
    st.session_state.collection = None
    st.session_state.messages = []
    st.session_state.video_id = None
    st.session_state.trigger_process = False
    st.session_state.suggested_questions = []
    st.session_state.suggested_prompt = None
    st.session_state.chapters = ""

# ── Helper to load old chat ──
def load_chat(session_id, session_data):
    st.session_state.session_id = session_id
    st.session_state.title = session_data["title"]
    st.session_state.youtube_url = session_data["video_url"]
    st.session_state.messages = session_data["messages"]
    st.session_state.collection = None # Reset so it processes the video again
    st.session_state.video_id = None
    st.session_state.suggested_questions = []
    st.session_state.suggested_prompt = None
    st.session_state.chapters = ""
    st.session_state.trigger_process = True # Tell main loop to process the video



# ── Sidebar Configuration ──────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 1rem;">
        <h2 style="margin: 0; font-size: 1.5rem;">⚙️ Configuration</h2>
    </div>
    """, unsafe_allow_html=True)
    
    st.session_state.youtube_url = st.text_input(
        "VIDEO URL", 
        placeholder="https://youtube.com/watch?v=...",
        value=st.session_state.youtube_url
    )
    
    if st.button("🚀 Process Video", use_container_width=True, type="primary"):
        st.session_state.trigger_process = True
    
    st.markdown("---")
    
    st.session_state.response_language = st.selectbox(
        "🌐 Response Language",
        ["English", "Spanish", "French", "German", "Hindi", "Japanese", "Chinese"],
        index=0
    )
    
    st.markdown("---")
    if st.button("🗑️ Clear Chat History", use_container_width=True):
        start_new_chat()
        st.rerun()

# ── Hero Banner ──────────────────────────────────────────────────────
st.markdown("""
<div class="hero-banner">
    <h1>🎬 ScribeTube AI</h1>
    <p>Intelligent video analysis - Powered by Gemini AI</p>
</div>
""", unsafe_allow_html=True)


# ── Process Video Logic ──────────────────────────────────────────────
if st.session_state.trigger_process:
    if not api_key or api_key == "YOUR_GEMINI_API_KEY":
        st.error("⚠️ Please open `app.py` and replace 'YOUR_GEMINI_API_KEY' with your actual Gemini API Key.")
        st.session_state.trigger_process = False
    elif not st.session_state.youtube_url:
        st.error("⚠️ Please enter a YouTube URL.")
        st.session_state.trigger_process = False
    else:
        try:
            # 1. Extract Video ID
            video_id = extract_video_id(st.session_state.youtube_url)
            if not video_id:
                st.error("❌ Invalid YouTube URL. Please check and try again.")
                st.session_state.trigger_process = False
            else:
                progress = st.progress(0, text="🚀 Starting up...")
                
                # 2. Get Transcript
                progress.progress(20, text="📺 Loading video...")
                transcript = get_video_transcript(video_id)
                
                # 3. Chunk Transcript
                progress.progress(50, text="✂️ Processing content...")
                chunks = chunk_transcript(transcript)
                
                # 4. Setup ChromaDB
                progress.progress(75, text="🔍 Training AI...")
                collection = setup_chromadb(chunks, api_key)
                
                # 5. Generate Suggested Questions
                progress.progress(85, text="💡 Preparing questions...")
                suggested_qs = generate_suggested_questions(chunks, api_key)
                
                # 6. Generate Video Chapters
                progress.progress(90, text="📚 Building chapters...")
                chapters_md = generate_video_chapters(chunks, api_key)
                
                progress.progress(100, text="✅ All done!")
                
                # Store in session state
                st.session_state.collection = collection
                st.session_state.video_id = video_id
                st.session_state.suggested_questions = suggested_qs
                st.session_state.chapters = chapters_md
                # Only clear messages if this is a brand new chat (not loaded from history)
                if not st.session_state.messages:
                    st.session_state.messages = []
                    
                st.session_state.trigger_process = False
        except Exception as e:
            st.error(f"❌ {str(e)}")
            st.session_state.trigger_process = False

# ── Video Info Pill ──────────────────────────────────────────────────
if st.session_state.video_id:
    st.video(f"https://www.youtube.com/watch?v={st.session_state.video_id}")
    st.markdown("<br>", unsafe_allow_html=True)
    
    # Render Table of Contents if available
    if st.session_state.chapters:
        with st.expander("📚 Table of Contents", expanded=False):
            st.markdown(st.session_state.chapters)
            # Use the existing function to render playable dropdowns for each chapter!
            render_video_players(st.session_state.chapters, st.session_state.video_id)
            
elif st.session_state.collection is None:
    st.markdown("""
    <div class="empty-state">
        <div class="icon">🎬</div>
        <div class="title">Ready to explore a video</div>
        <div class="subtitle">Paste a YouTube link in the sidebar and hit Process Video to get started</div>
    </div>
    """, unsafe_allow_html=True)

# ── Chat Interface ───────────────────────────────────────────────────
# Display chat messages from history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message["role"] == "assistant" and st.session_state.video_id:
            render_video_players(message["content"], st.session_state.video_id)

# ── Suggested Questions ───────────────────────────────────────────────
if st.session_state.collection is not None and len(st.session_state.messages) == 0 and st.session_state.suggested_questions:
    st.markdown("<div class='suggested-label'>✨ Suggested Questions</div>", unsafe_allow_html=True)
    cols = st.columns(min(3, len(st.session_state.suggested_questions)))
    for i, q in enumerate(st.session_state.suggested_questions):
        if i < 3:
            # We use a custom key and a callback or just rerun
            if cols[i].button(q, key=f"sq_{i}", use_container_width=True):
                st.session_state.suggested_prompt = q
                st.rerun()

# ── Input Handling ───────────────────────────────────────────────────
# Accept user input from either chat_input or a clicked suggestion
prompt = st.chat_input("Ask a question about the video...")

if st.session_state.suggested_prompt:
    prompt = st.session_state.suggested_prompt
    st.session_state.suggested_prompt = None

if prompt:
    if st.session_state.collection is None:
        st.warning("⚠️ Please process a video first before asking questions.")
    elif not api_key or api_key == "YOUR_GEMINI_API_KEY":
        st.warning("⚠️ Please open `app.py` and replace 'YOUR_GEMINI_API_KEY' with your actual Gemini API Key.")
    else:
        # Add user message to chat history
        st.session_state.messages.append({"role": "user", "content": prompt})
        
        with st.chat_message("user"):
            st.markdown(prompt)

        # Generate assistant response
        with st.chat_message("assistant"):
            with st.spinner("💭 Thinking..."):
                try:
                    # Pass all messages EXCEPT the current prompt as history
                    chat_history = st.session_state.messages[:-1]
                    
                    response = query_rag(
                        collection=st.session_state.collection,
                        query=prompt,
                        api_key=api_key,
                        chat_history=chat_history,
                        language=st.session_state.response_language
                    )
                    st.markdown(response)
                    # Render embedded video players for the new response
                    render_video_players(response, st.session_state.video_id)
                    
                    st.session_state.messages.append({"role": "assistant", "content": response})
                except Exception as e:
                    st.error(f"❌ Error querying Gemini: {str(e)}")
                    
# ── Sidebar (Moved to bottom to ensure data is fresh) ────────────────
with st.sidebar:
    st.markdown("### ⚙️ Configuration")
    st.markdown("")
    
    # Text input bound to session state so it updates when loading old chats
    youtube_url = st.text_input("Video URL", value=st.session_state.youtube_url, placeholder="https://youtube.com/watch?v=...")
    if youtube_url != st.session_state.youtube_url:
        st.session_state.youtube_url = youtube_url
        
    st.markdown("")
    
    if st.button("🚀 Process Video"):
        st.session_state.trigger_process = True
        st.rerun()
    
    st.markdown("---")
    
    # ── Language Selector ──
    st.markdown("### 🌐 Response Language")
    languages = [
        "English", "Hindi", "Spanish", "French", "German",
        "Arabic", "Portuguese", "Japanese", "Chinese (Simplified)",
        "Korean", "Italian", "Russian"
    ]
    selected_lang = st.selectbox(
        "Language",
        languages,
        index=languages.index(st.session_state.response_language),
        label_visibility="collapsed"
    )
    if selected_lang != st.session_state.response_language:
        st.session_state.response_language = selected_lang
    
    st.markdown("---")
    
    # ── Export Chat Feature ──
    if st.session_state.video_id:
        st.markdown("### 📝 Export Study Guide")
        
        export_format = st.selectbox(
            "Format", 
            ["PDF Document", "Word Document (.docx)"], 
            label_visibility="collapsed"
        )
        
        if "PDF" in export_format:
            data = create_pdf(st.session_state.video_id, st.session_state.chapters, st.session_state.messages)
            file_name = f"study_guide_{st.session_state.video_id}.pdf"
            mime = "application/pdf"
            label = "📕 Download PDF"
        else:
            data = create_docx(st.session_state.video_id, st.session_state.chapters, st.session_state.messages)
            file_name = f"study_guide_{st.session_state.video_id}.docx"
            mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            label = "📘 Download Word"
            
        st.download_button(
            label=label,
            data=data,
            file_name=file_name,
            mime=mime,
            use_container_width=True
        )
        st.markdown("---")

    st.markdown("""
    <div style="text-align:center; font-size: 0.75rem; color: #5a5a7a; margin-top: 1rem;">
        Built with Streamlit 
    </div>
    """, unsafe_allow_html=True)
