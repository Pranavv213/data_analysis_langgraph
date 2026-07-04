import streamlit as st
import requests
import time
import base64
from streamlit.components.v1 import html

# Cyberpunk theme CSS
CYBERPUNK_CSS = """
<style>
    /* Import cyberpunk font */
    @import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Rajdhani:wght@300;400;600;700&display=swap');
    
    /* Global styles */
    .stApp {
        background: linear-gradient(135deg, #0a0a0f 0%, #1a0a2e 50%, #0a0a1a 100%);
        font-family: 'Rajdhani', sans-serif;
    }
    
    /* Animated background grid */
    .stApp::before {
        content: '';
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background-image: 
            linear-gradient(rgba(0, 255, 255, 0.03) 1px, transparent 1px),
            linear-gradient(90deg, rgba(0, 255, 255, 0.03) 1px, transparent 1px);
        background-size: 50px 50px;
        pointer-events: none;
        z-index: 0;
        animation: gridMove 20s linear infinite;
    }
    
    @keyframes gridMove {
        0% { transform: translate(0, 0); }
        100% { transform: translate(50px, 50px); }
    }
    
    /* Neon glow effect for headers */
    h1, h2, h3 {
        font-family: 'Orbitron', sans-serif !important;
        background: linear-gradient(90deg, #00ffff, #ff00ff, #00ffff);
        background-size: 300% 300%;
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        animation: neonPulse 3s ease-in-out infinite;
        text-shadow: 0 0 30px rgba(0, 255, 255, 0.3);
        letter-spacing: 2px;
    }
    
    @keyframes neonPulse {
        0% { background-position: 0% 50%; }
        50% { background-position: 100% 50%; }
        100% { background-position: 0% 50%; }
    }
    
    /* Cyberpunk sidebar */
    .css-1d391kg, .css-1lcbmhc {
        background: rgba(10, 10, 31, 0.95) !important;
        border-right: 2px solid #00ffff !important;
        box-shadow: 0 0 30px rgba(0, 255, 255, 0.1) !important;
        backdrop-filter: blur(10px);
    }
    
    /* Glowing buttons */
    .stButton > button {
        font-family: 'Orbitron', sans-serif !important;
        background: linear-gradient(135deg, #00ffff, #ff00ff) !important;
        color: #000 !important;
        border: none !important;
        border-radius: 5px !important;
        padding: 10px 20px !important;
        font-weight: 700 !important;
        text-transform: uppercase !important;
        letter-spacing: 2px !important;
        transition: all 0.3s !important;
        box-shadow: 0 0 20px rgba(0, 255, 255, 0.3) !important;
        position: relative !important;
        overflow: hidden !important;
    }
    
    .stButton > button::before {
        content: '';
        position: absolute;
        top: -2px;
        left: -2px;
        right: -2px;
        bottom: -2px;
        background: linear-gradient(45deg, #00ffff, #ff00ff, #00ffff);
        background-size: 400% 400%;
        z-index: -1;
        animation: borderGlow 3s ease-in-out infinite;
        border-radius: 5px;
    }
    
    @keyframes borderGlow {
        0% { background-position: 0% 50%; }
        50% { background-position: 100% 50%; }
        100% { background-position: 0% 50%; }
    }
    
    .stButton > button:hover {
        transform: scale(1.05) !important;
        box-shadow: 0 0 40px rgba(0, 255, 255, 0.5) !important;
    }
    
    /* Chat messages with cyberpunk styling */
    .stChatMessage {
        background: rgba(0, 255, 255, 0.05) !important;
        border: 1px solid rgba(0, 255, 255, 0.2) !important;
        border-radius: 10px !important;
        margin: 10px 0 !important;
        backdrop-filter: blur(5px);
        box-shadow: 0 0 20px rgba(0, 255, 255, 0.05) !important;
        animation: messageIn 0.5s ease-out;
    }
    
    @keyframes messageIn {
        from {
            opacity: 0;
            transform: translateX(-20px);
        }
        to {
            opacity: 1;
            transform: translateX(0);
        }
    }
    
    /* User messages - cyan glow */
    .stChatMessage[data-testid="user"] {
        border-color: #00ffff !important;
        background: linear-gradient(135deg, rgba(0, 255, 255, 0.05), rgba(0, 255, 255, 0.02)) !important;
    }
    
    /* Assistant messages - purple/magenta glow */
    .stChatMessage[data-testid="assistant"] {
        border-color: #ff00ff !important;
        background: linear-gradient(135deg, rgba(255, 0, 255, 0.05), rgba(255, 0, 255, 0.02)) !important;
    }
    
    /* Input field cyberpunk style */
    .stChatInput textarea {
        background: rgba(0, 0, 0, 0.8) !important;
        border: 2px solid #00ffff !important;
        border-radius: 10px !important;
        color: #00ffff !important;
        font-family: 'Rajdhani', sans-serif !important;
        box-shadow: 0 0 20px rgba(0, 255, 255, 0.1) !important;
    }
    
    .stChatInput textarea:focus {
        border-color: #ff00ff !important;
        box-shadow: 0 0 30px rgba(255, 0, 255, 0.2) !important;
    }
    
    /* Metrics with cyberpunk styling */
    [data-testid="metric-container"] {
        background: rgba(0, 255, 255, 0.05) !important;
        border: 1px solid rgba(0, 255, 255, 0.2) !important;
        border-radius: 10px !important;
        padding: 20px !important;
        box-shadow: 0 0 20px rgba(0, 255, 255, 0.05) !important;
        backdrop-filter: blur(5px);
    }
    
    [data-testid="metric-container"] label {
        color: #00ffff !important;
        font-family: 'Orbitron', sans-serif !important;
        text-transform: uppercase;
        letter-spacing: 1px;
    }
    
    [data-testid="metric-container"] .metric-value {
        color: #ff00ff !important;
        font-family: 'Orbitron', sans-serif !important;
        text-shadow: 0 0 20px rgba(255, 0, 255, 0.3);
    }
    
    /* File uploader cyberpunk */
    .stFileUploader {
        background: rgba(0, 255, 255, 0.05) !important;
        border: 2px dashed #00ffff !important;
        border-radius: 10px !important;
        padding: 20px !important;
    }
    
    .stFileUploader > div {
        color: #00ffff !important;
        font-family: 'Rajdhani', sans-serif !important;
    }
    
    /* Info boxes with cyberpunk glow */
    .stAlert {
        background: rgba(0, 255, 255, 0.1) !important;
        border: 1px solid #00ffff !important;
        border-radius: 10px !important;
        color: #00ffff !important;
        font-family: 'Rajdhani', sans-serif !important;
        box-shadow: 0 0 20px rgba(0, 255, 255, 0.1) !important;
    }
    
    /* Success messages */
    .stAlert[data-baseweb="notification"] {
        background: rgba(0, 255, 255, 0.1) !important;
        border-color: #00ffff !important;
        color: #00ffff !important;
    }
    
    /* Error messages */
    .stAlert[data-baseweb="notification"][kind="error"] {
        background: rgba(255, 0, 0, 0.1) !important;
        border-color: #ff0044 !important;
        color: #ff0044 !important;
    }
    
    /* Image containers with neon frame */
    .stImage {
        border: 2px solid #ff00ff !important;
        border-radius: 10px !important;
        box-shadow: 0 0 30px rgba(255, 0, 255, 0.2) !important;
        animation: imageGlow 2s ease-in-out infinite;
    }
    
    @keyframes imageGlow {
        0%, 100% { box-shadow: 0 0 30px rgba(255, 0, 255, 0.2); }
        50% { box-shadow: 0 0 50px rgba(0, 255, 255, 0.3); }
    }
    
    /* Divider cyberpunk */
    hr {
        border: 1px solid rgba(0, 255, 255, 0.2) !important;
        box-shadow: 0 0 20px rgba(0, 255, 255, 0.05) !important;
    }
    
    /* Scrollbar cyberpunk */
    ::-webkit-scrollbar {
        width: 10px;
        background: #0a0a1a;
    }
    
    ::-webkit-scrollbar-thumb {
        background: linear-gradient(180deg, #00ffff, #ff00ff);
        border-radius: 5px;
        box-shadow: 0 0 20px rgba(0, 255, 255, 0.3);
    }
    
    ::-webkit-scrollbar-track {
        background: rgba(0, 255, 255, 0.05);
    }
    
    /* Spinner cyberpunk */
    .stSpinner {
        border: 3px solid rgba(0, 255, 255, 0.2) !important;
        border-top: 3px solid #00ffff !important;
        box-shadow: 0 0 30px rgba(0, 255, 255, 0.2) !important;
    }
    
    /* Column headers */
    .css-1offfwp {
        color: #00ffff !important;
        font-family: 'Orbitron', sans-serif !important;
    }
    
    /* Custom cyberpunk cursor */
    * {
        cursor: default;
    }
    
    button, a, .stButton > button {
        cursor: pointer !important;
    }
    
    /* Tabs cyberpunk */
    .stTabs [data-baseweb="tab-list"] {
        background: rgba(0, 255, 255, 0.05) !important;
        border-radius: 10px !important;
    }
    
    .stTabs [data-baseweb="tab"] {
        color: #00ffff !important;
        font-family: 'Orbitron', sans-serif !important;
    }
    
    .stTabs [data-baseweb="tab"][aria-selected="true"] {
        background: linear-gradient(135deg, #00ffff, #ff00ff) !important;
        color: #000 !important;
        border-radius: 5px !important;
    }
    
    /* Loading animation text */
    .stSpinner > div {
        color: #00ffff !important;
        font-family: 'Orbitron', sans-serif !important;
        text-shadow: 0 0 20px rgba(0, 255, 255, 0.3);
    }
</style>
"""

# Add a cyberpunk header animation
CYBERPUNK_HEADER = """
<div style="text-align: center; padding: 10px; margin-bottom: 20px;">
    <div style="font-family: 'Orbitron', sans-serif; font-size: 0.8em; color: #00ffff; letter-spacing: 4px; text-shadow: 0 0 20px rgba(0, 255, 255, 0.5);">
        ⚡ SYSTEM ONLINE ⚡
    </div>
</div>
"""

# Apply custom CSS
st.markdown(CYBERPUNK_CSS, unsafe_allow_html=True)
st.markdown(CYBERPUNK_HEADER, unsafe_allow_html=True)

BACKEND_URL = "http://localhost:8000"

st.set_page_config(
    page_title="⚡ NEURAL DATA AGENT ⚡", 
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Cyberpunk title with glitch effect
st.markdown("""
    <div style="text-align: center; margin-bottom: 30px;">
        <h1 style="font-family: 'Orbitron', sans-serif; font-size: 3em; background: linear-gradient(90deg, #00ffff, #ff00ff, #00ffff); background-size: 300% 300%; -webkit-background-clip: text; -webkit-text-fill-color: transparent; animation: neonPulse 3s ease-in-out infinite; text-shadow: 0 0 40px rgba(0, 255, 255, 0.5);">
            ⚡ NEURAL DATA AGENT ⚡
        </h1>
        <div style="font-family: 'Rajdhani', sans-serif; color: #00ffff; opacity: 0.7; letter-spacing: 8px; font-size: 0.9em;">
            ██▓▓▒▒░░ MULTI-TURN DATASET INTERFACE ░░▒▒▓▓██
        </div>
    </div>
""", unsafe_allow_html=True)

# Initialize session state
if "session_id" not in st.session_state:
    st.session_state["session_id"] = None
if "chat_history" not in st.session_state:
    st.session_state["chat_history"] = []
if "image_loaded" not in st.session_state:
    st.session_state["image_loaded"] = False

# ==========================================
# Sidebar - Cyberpunk File Processing
# ==========================================
with st.sidebar:
    st.markdown("""
        <div style="text-align: center; font-family: 'Orbitron', sans-serif; color: #ff00ff; letter-spacing: 2px; margin-bottom: 20px; text-shadow: 0 0 20px rgba(255, 0, 255, 0.3);">
            🖥️ DATA UPLOAD NODE
        </div>
    """, unsafe_allow_html=True)
    
    uploaded_file = st.file_uploader(
        "📂 SELECT DATA FILE (.CSV)",
        type=["csv"],
        help="Upload your dataset for neural analysis"
    )
    
    col1, col2 = st.columns(2)
    with col1:
        if uploaded_file is not None and st.button("⚡ PROCESS & CLEAN", type="primary", use_container_width=True):
            with st.spinner("🌀 NEURAL ANALYSIS IN PROGRESS..."):
                files = {"file": (uploaded_file.name, uploaded_file.getvalue(), "text/csv")}
                response = requests.post(f"{BACKEND_URL}/upload", files=files)
                
                if response.status_code == 200:
                    res_data = response.json()
                    st.session_state["session_id"] = res_data["session_id"]
                    st.session_state["chat_history"] = []
                    st.session_state["image_loaded"] = False
                    st.success("✅ DATA UPLOAD SUCCESSFUL")
                    st.rerun()
                else:
                    st.error(f"⚠️ UPLOAD FAILED: {response.text}")
    
    with col2:
        if st.button("🗑️ CLEAR SESSION", type="secondary", use_container_width=True):
            if st.session_state["session_id"]:
                try:
                    requests.delete(f"{BACKEND_URL}/session/{st.session_state['session_id']}")
                except:
                    pass
                st.session_state["session_id"] = None
                st.session_state["chat_history"] = []
                st.session_state["image_loaded"] = False
                st.rerun()
    
    # Session status with cyberpunk styling
    if st.session_state["session_id"]:
        st.markdown(f"""
            <div style="background: rgba(0, 255, 255, 0.05); border: 1px solid #00ffff; border-radius: 10px; padding: 15px; margin: 10px 0; box-shadow: 0 0 20px rgba(0, 255, 255, 0.1);">
                <div style="font-family: 'Rajdhani', sans-serif; color: #00ffff; font-size: 0.8em; letter-spacing: 1px;">
                    SESSION ID: <span style="color: #ff00ff; font-family: 'Orbitron', sans-serif;">{st.session_state['session_id'][:8]}...</span>
                </div>
                <div style="font-family: 'Rajdhani', sans-serif; color: #00ffff; font-size: 0.8em; margin-top: 5px;">
                    STATUS: <span style="color: #00ff00;">● ACTIVE</span>
                </div>
            </div>
        """, unsafe_allow_html=True)
        
        # Download button with cyberpunk style
        if st.button("⬇️ DOWNLOAD DASHBOARD", use_container_width=True):
            try:
                img_response = requests.get(f"{BACKEND_URL}/get-image/{st.session_state['session_id']}")
                if img_response.status_code == 200:
                    st.download_button(
                        label="📥 DOWNLOAD IMAGE",
                        data=img_response.content,
                        file_name=f"dashboard_{st.session_state['session_id'][:8]}.png",
                        mime="image/png",
                        use_container_width=True
                    )
                else:
                    st.warning("⚠️ NO DASHBOARD AVAILABLE")
            except Exception as e:
                st.error(f"⚠️ ERROR: {str(e)}")
    
    # System status
    st.markdown("""
        <div style="margin-top: 30px; padding: 10px; border-top: 1px solid rgba(0, 255, 255, 0.2);">
            <div style="font-family: 'Rajdhani', sans-serif; color: #00ffff; font-size: 0.7em; opacity: 0.5; letter-spacing: 1px; text-align: center;">
                ⚡ NEURAL ENGINE v2.0.1<br>
                SYSTEM STATUS: <span style="color: #00ff00;">● ONLINE</span>
            </div>
        </div>
    """, unsafe_allow_html=True)

# ==========================================
# Main Workspace - Interactive Chat
# ==========================================
if st.session_state["session_id"] is None:
    st.markdown("""
        <div style="text-align: center; padding: 50px 20px; background: rgba(0, 255, 255, 0.03); border: 2px dashed rgba(0, 255, 255, 0.2); border-radius: 20px;">
            <div style="font-family: 'Orbitron', sans-serif; color: #00ffff; font-size: 1.5em; margin-bottom: 20px; text-shadow: 0 0 30px rgba(0, 255, 255, 0.2);">
                ⚡ INITIALIZE CONNECTION
            </div>
            <div style="font-family: 'Rajdhani', sans-serif; color: #ff00ff; font-size: 1.1em; opacity: 0.8;">
                👈 UPLOAD A CSV FILE TO ESTABLISH<br>
                NEURAL DATA LINK
            </div>
            <div style="font-family: 'Rajdhani', sans-serif; color: #00ffff; font-size: 0.8em; margin-top: 20px; opacity: 0.5;">
                █▓▒░ AWAITING DATA INPUT ░▒▓█
            </div>
        </div>
    """, unsafe_allow_html=True)
else:
    # Display chat history with cyberpunk styling
    chat_container = st.container()
    with chat_container:
        for idx, chat in enumerate(st.session_state["chat_history"]):
            with st.chat_message(chat["role"]):
                # Add role icon - fixed string escaping
                if chat["role"] == "user":
                    st.markdown('<span style="font-family: Orbitron, sans-serif; color: #00ffff; font-size: 0.7em;">👤 USER</span>', unsafe_allow_html=True)
                else:
                    st.markdown('<span style="font-family: Orbitron, sans-serif; color: #ff00ff; font-size: 0.7em;">🤖 AGENT</span>', unsafe_allow_html=True)
                
                st.write(chat["message"])
                
                if chat.get("image") and chat.get("show_image", False):
                    try:
                        image_key = f"img_{idx}_{st.session_state['session_id']}"
                        st.image(chat["image"], caption="📊 NEURAL DASHBOARD", use_container_width=True)
                    except Exception as e:
                        st.warning(f"⚠️ IMAGE LOAD ERROR: {str(e)}")

    # Chat input with cyberpunk styling
    user_query = st.chat_input("💬 TYPE YOUR QUERY OR 'plot' TO VISUALIZE...")
    
    if user_query:
        # Add user message
        with st.chat_message("user"):
            st.markdown('<span style="font-family: Orbitron, sans-serif; color: #00ffff; font-size: 0.7em;">👤 USER</span>', unsafe_allow_html=True)
            st.write(user_query)
        
        st.session_state["chat_history"].append({
            "role": "user", 
            "message": user_query,
            "show_image": False
        })
        
        # Process request
        payload = {"session_id": st.session_state["session_id"], "message": user_query}
        with st.spinner("🌀 NEURAL PROCESSING..."):
            try:
                response = requests.post(f"{BACKEND_URL}/chat", data=payload, timeout=30)
                
                if response.status_code == 200:
                    result = response.json()
                    bot_msg = result["answer"]
                    img_url = None
                    show_image = result.get("show_image", False)
                    
                    if show_image:
                        img_url = f"{BACKEND_URL}/get-image/{st.session_state['session_id']}"
                        time.sleep(0.5)
                        
                        try:
                            img_check = requests.head(img_url)
                            if img_check.status_code != 200:
                                st.warning("⚠️ IMAGE GENERATION IN PROGRESS")
                                show_image = False
                        except:
                            st.warning("⚠️ UNABLE TO VERIFY IMAGE")
                            show_image = False
                    
                    # Display assistant response
                    with st.chat_message("assistant"):
                        st.markdown('<span style="font-family: Orbitron, sans-serif; color: #ff00ff; font-size: 0.7em;">🤖 AGENT</span>', unsafe_allow_html=True)
                        st.write(bot_msg)
                        
                        if show_image and img_url:
                            try:
                                img_response = requests.get(img_url)
                                if img_response.status_code == 200:
                                    st.image(img_url, caption="📊 NEURAL DASHBOARD", use_container_width=True)
                                else:
                                    st.warning("⚠️ IMAGE NOT AVAILABLE")
                                    show_image = False
                            except Exception as e:
                                st.warning(f"⚠️ IMAGE ERROR: {str(e)}")
                                show_image = False
                    
                    # Store in history
                    st.session_state["chat_history"].append({
                        "role": "assistant", 
                        "message": bot_msg, 
                        "image": img_url if show_image else None,
                        "show_image": show_image
                    })
                    
                    if show_image:
                        st.session_state["image_loaded"] = True
                        
                else:
                    st.error(f"⚠️ BACKEND ERROR: {response.text}")
                    
            except requests.exceptions.Timeout:
                st.error("⚠️ REQUEST TIMEOUT - ANALYSIS TAKING TOO LONG")
            except requests.exceptions.ConnectionError:
                st.error("⚠️ BACKEND CONNECTION FAILED")
            except Exception as e:
                st.error(f"⚠️ UNEXPECTED ERROR: {str(e)}")
        
        st.rerun()

# ==========================================
# Footer - Cyberpunk Stats
# ==========================================
if st.session_state["session_id"]:
    st.divider()
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("📊 MESSAGES", len(st.session_state["chat_history"]))
    with col2:
        st.metric("🔄 SESSION", "ACTIVE" if st.session_state["session_id"] else "INACTIVE")
    with col3:
        st.metric("📈 DASHBOARD", "GENERATED" if st.session_state.get("image_loaded", False) else "PENDING")
    with col4:
        st.metric("⚡ STATUS", "ONLINE", delta="NEURAL LINK")
    
    # Cyberpunk footer
    st.markdown("""
        <div style="text-align: center; margin-top: 20px; padding: 10px; font-family: 'Rajdhani', sans-serif; color: rgba(0, 255, 255, 0.3); font-size: 0.7em; letter-spacing: 4px;">
            █▓▒░ NEURAL DATA AGENT v2.0.1 ░▒▓█<br>
            <span style="opacity: 0.5;">⚡ POWERED BY CYBERPUNK AI ⚡</span>
        </div>
    """, unsafe_allow_html=True)