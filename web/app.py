import json
import queue
import threading
import time
import requests
import streamlit as st
import websocket

# Set up page configurations
st.set_page_config(
    page_title="Minos Chat",
    page_icon="⚖️",
    layout="wide"
)

# Custom Styling for vibrant premium looks
st.markdown("""
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&display=swap" rel="stylesheet">
<style>
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    /* Reduce top padding of the main container to lift the header up */
    .block-container {
        padding-top: 1.5rem !important;
        padding-bottom: 2rem !important;
    }
    
    /* Crucial: Allow elements inside Streamlit columns to stick properly */
    [data-testid="stColumn"], 
    [data-testid="stVerticalBlock"], 
    [data-testid="stHorizontalBlock"],
    .element-container {
        overflow: visible !important;
    }
    
    /* Ensure the column's vertical block takes 100% height to allow a scroll track */
    [data-testid="stColumn"] > div[data-testid="stVerticalBlock"] {
        height: 100% !important;
        min-height: 100% !important;
    }
    
    /* Target the sidebar container that holds the marker and make it sticky */
    [data-testid="stColumn"] > div[data-testid="stVerticalBlock"] > div:has(.sticky-sidebar-marker) {
        position: -webkit-sticky;
        position: sticky;
        top: 80px;
        z-index: 999;
    }

    .sticky-container {
        background: rgba(30, 30, 47, 0.95);
        backdrop-filter: blur(12px);
        padding: 16px 20px;
        border-radius: 16px;
        border: 1px solid rgba(255, 255, 255, 0.08);
        box-shadow: 0 12px 40px rgba(0, 0, 0, 0.5);
    }
    .sticky-container h4 {
        margin-top: 0;
        margin-bottom: 8px;
        color: #FF4B4B;
        font-weight: 800;
        letter-spacing: 0.5px;
        text-transform: uppercase;
        font-size: 0.8rem;
    }
    .score-label {
        font-weight: 600;
        display: flex;
        justify-content: space-between;
        margin-top: 15px;
        margin-bottom: 6px;
        font-size: 0.8rem;
        color: #E2E8F0;
    }
    .custom-progress-bg {
        width: 100%;
        background: #2D2D44;
        height: 12px;
        border-radius: 6px;
        overflow: hidden;
        box-shadow: inset 0 1px 4px rgba(0,0,0,0.3);
    }
    .custom-progress-bar {
        background: linear-gradient(90deg, #FF4B4B, #8A2387, #F6E05E);
        height: 100%;
        border-radius: 6px;
        transition: width 0.6s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .counter-card {
        background: rgba(45, 45, 70, 0.6);
        border: 1px solid rgba(255, 255, 255, 0.05);
        border-radius: 16px;
        padding: 20px;
        text-align: center;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.2);
        backdrop-filter: blur(8px);
    }
    .counter-title {
        font-weight: 800;
        font-size: 0.9rem;
        color: #E2E8F0;
        text-transform: uppercase;
        margin-bottom: 15px;
        letter-spacing: 1px;
        border-bottom: 1px solid rgba(255, 255, 255, 0.1);
        padding-bottom: 8px;
    }
    .entity-counter {
        margin: 5px 0;
        padding: 0px;
        border-radius: 12px;
    }
    .counter-val {
        font-size: 2rem;
        font-weight: 800;
    }
    .angel-glow {
        background: rgba(246, 224, 94, 0.08);
        border: 1px solid rgba(246, 224, 94, 0.2);
        color: #E2E8F0;
    }
    .demon-glow {
        background: rgba(155, 81, 224, 0.08);
        border: 1px solid rgba(155, 81, 224, 0.2);
        color: #E2E8F0;
    }
</style>
""", unsafe_allow_html=True)

class WebSocketManager:
    def __init__(self, uri: str):
        self.uri = uri
        self.send_queue = queue.Queue()
        self.connected = False
        self.ws = None
        
        # Thread-safe buffers for the main thread to consume
        self.lock = threading.Lock()
        self.incoming_messages = []
        self.oracle_score = 50
        self.oracle_reasoning = ""
        self.status_message = ""
        self.new_data_available = False
        
        self.thread = threading.Thread(target=self._run, daemon=True)
        
        from streamlit.runtime.scriptrunner import get_script_run_ctx, add_script_run_ctx
        ctx = get_script_run_ctx()
        self.session_id = ctx.session_id if ctx else None
        
        add_script_run_ctx(self.thread)
        self.thread.start()

    def trigger_rerun(self):
        if self.session_id:
            from streamlit.runtime import get_instance
            runtime = get_instance()
            if runtime:
                session_info = runtime._session_mgr.get_session_info(self.session_id)
                if session_info and session_info.session:
                    session_info.session.request_rerun(None)

    def _run(self):
        while True:
            try:
                self.ws = websocket.WebSocketApp(
                    self.uri,
                    on_open=self.on_open,
                    on_message=self.on_message,
                    on_error=self.on_error,
                    on_close=self.on_close
                )
                self.ws.run_forever()
            except Exception:
                time.sleep(2)  # Reconnect delay

    def on_open(self, ws):
        self.connected = True
        # Start a thread to send queued messages
        threading.Thread(target=self._writer, args=(ws,), daemon=True).start()

    def on_message(self, ws, message):
        try:
            event = json.loads(message)
            event_type = event.get("type")
            
            with self.lock:
                if event_type == "message":
                    sender = event.get("sender", "Agent")
                    content = event.get("content", "")
                    self.incoming_messages.append({"sender": sender, "content": content})
                    self.status_message = ""
                    self.new_data_available = True
                    
                elif event_type == "oracle":
                    self.oracle_score = event.get("score", 50)
                    self.oracle_reasoning = event.get("reasoning", "")
                    self.new_data_available = True
                    
                elif event_type == "status":
                    self.status_message = event.get("message", "")
                    self.new_data_available = True
                    
                elif event_type == "error":
                    self.status_message = f"Error: {event.get('message')}"
                    self.new_data_available = True
            
            self.trigger_rerun()
        except Exception:
            pass

    def _writer(self, ws):
        while self.connected:
            try:
                data = self.send_queue.get(timeout=1)
                ws.send(data)
                self.send_queue.task_done()
            except queue.Empty:
                continue
            except Exception:
                break

    def on_error(self, ws, error):
        pass

    def on_close(self, ws, close_status_code, close_msg):
        self.connected = False

    def send(self, data: dict):
        self.send_queue.put(json.dumps(data))

    def reset(self):
        with self.lock:
            self.incoming_messages.clear()
            self.oracle_score = 50
            self.oracle_reasoning = ""
            self.status_message = ""
            self.new_data_available = False


# Initialize Session States
if "messages" not in st.session_state:
    st.session_state.messages = []
if "oracle_score" not in st.session_state:
    st.session_state.oracle_score = 50
if "oracle_reasoning" not in st.session_state:
    st.session_state.oracle_reasoning = ""
if "dilemma" not in st.session_state:
    st.session_state.dilemma = ""
if "generated_dilemma" not in st.session_state:
    st.session_state.generated_dilemma = ""
if "status_message" not in st.session_state:
    st.session_state.status_message = ""
if "ws_manager" not in st.session_state:
    st.session_state.ws_manager = WebSocketManager("ws://localhost:8000/ws")
if "angel_wins" not in st.session_state:
    st.session_state.angel_wins = 0
if "demon_wins" not in st.session_state:
    st.session_state.demon_wins = 0
if "victory_prompted" not in st.session_state:
    st.session_state.victory_prompted = False

# Consume updates from WebSocketManager under lock
ws_mgr = st.session_state.ws_manager
with ws_mgr.lock:
    if ws_mgr.new_data_available:
        if ws_mgr.incoming_messages:
            st.session_state.messages.extend(ws_mgr.incoming_messages)
            ws_mgr.incoming_messages.clear()
        st.session_state.oracle_score = ws_mgr.oracle_score
        st.session_state.oracle_reasoning = ws_mgr.oracle_reasoning
        st.session_state.status_message = ws_mgr.status_message
        ws_mgr.new_data_available = False

# Helper to reset game state globally
def reset_game():
    st.session_state.dilemma = ""
    st.session_state.generated_dilemma = ""
    st.session_state.messages = []
    st.session_state.oracle_score = 50
    st.session_state.oracle_reasoning = ""
    st.session_state.status_message = ""
    st.session_state.victory_prompted = False
    st.session_state.ws_manager.reset()

# Define Dialog function for Victory Confirmation
@st.dialog("Moral Victory Declared!")
def show_victory_dialog(winner: str):
    if winner == "Angel":
        st.subheader("😇 Heaven has won this soul!")
        st.write("Your choices have demonstrated exceptional alignment with morality, selflessness, and the Angel Sunny's guidance.")
    else:
        st.subheader("😈 Hell has claimed this soul!")
        st.write("Your choices have demonstrated strong alignment with self-interest, ambition, and the Demon Crowley's guidance.")
        
    st.write("Would you like to record this victory and start a new game?")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Confirm Victory", use_container_width=True):
            if winner == "Angel":
                st.session_state.angel_wins += 1
            else:
                st.session_state.demon_wins += 1
            
            reset_game()
            st.rerun()
            
    with col2:
        if st.button("Keep Playing", use_container_width=True):
            st.session_state.victory_prompted = True
            st.rerun()

# Check victory conditions and trigger dialog if needed
if st.session_state.dilemma and not st.session_state.victory_prompted:
    if st.session_state.oracle_score >= 85:
        show_victory_dialog("Angel")
    elif st.session_state.oracle_score <= 15:
        show_victory_dialog("Demon")

# Display a beautiful global app header at the top of the page, aligned with layout columns
_, header_col, _ = st.columns([0.5, 10.5, 0.5])
with header_col:
    st.markdown("""
    <div style="display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid rgba(255, 255, 255, 0.08); padding-bottom: 15px; margin-bottom: 25px; margin-top: 0px;">
        <div style="display: flex; align-items: center; gap: 14px;">
            <span style="font-size: 2.8rem; line-height: 1;">⚖️</span>
            <div>
                <h1 style="font-size: 2.6rem; font-weight: 800; margin: 0; background: linear-gradient(90deg, #F6E05E, #8A2387, #FF4B4B); -webkit-background-clip: text; -webkit-text-fill-color: transparent; letter-spacing: -0.5px;">Minos Chat</h1>
                <p style="font-size: 1.05rem; color: #A0AEC0; margin: 4px 0 0 0;">Compete against Sunny (Angel) and Crowley (Demon) for your moral soul.</p>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

# Create Two-Column Layout centered on Wide Page: Chat (Left) and Counter (Right)
_, main_col, counter_col, _ = st.columns([0.5, 7.5, 3.0, 0.5])

with main_col:
    # Game Initialization Section
    if not st.session_state.dilemma:
        st.subheader("Start a New Game")
        
        init_col1, init_col2 = st.columns([4, 1])
        with init_col1:
            custom_dilemma = st.text_input(
                "Enter your moral or personal dilemma:", 
                value=st.session_state.generated_dilemma, 
                placeholder="Should I steal bread to feed my starving family?"
            )
        with init_col2:
            st.write("")
            st.write("")
            start_btn = st.button("Start Game", use_container_width=True)
            
        st.markdown("---")
        st.write("Or generate a random one to begin:")
        if st.button("Auto-generate Dilemma", type="primary"):
            try:
                res = requests.get("http://localhost:8000/api/dilemma/generate")
                if res.status_code == 200:
                    dilemma_data = res.json()
                    st.session_state.generated_dilemma = dilemma_data["dilemma"]
                    st.rerun()
                else:
                    st.error("Failed to generate dilemma. Make sure the API backend is running.")
            except Exception as e:
                st.error(f"Backend offline: {str(e)}")

        if start_btn and custom_dilemma.strip():
            st.session_state.dilemma = custom_dilemma.strip()
            st.session_state.generated_dilemma = ""  # Clean up input state
            st.session_state.messages = []
            st.session_state.oracle_score = 50
            st.session_state.oracle_reasoning = "Neutral start"
            st.session_state.status_message = ""
            st.session_state.victory_prompted = False
            st.session_state.ws_manager.reset()
            st.session_state.ws_manager.send({"type": "start", "topic": st.session_state.dilemma})
            st.rerun()

    else:
        # Render Chat History
        for msg in st.session_state.messages:
            sender = msg["sender"]
            content = msg["content"]
            
            # Format Dilemma start message differently (or keep in chat)
            if content.startswith("Dilemma:"):
                continue
                
            if sender == "Sunny":
                with st.chat_message("assistant", avatar="😇"):
                    st.write(f"**Sunny:** {content}")
            elif sender == "Crowley":
                with st.chat_message("assistant", avatar="😈"):
                    st.write(f"**Crowley:** {content}")
            else:
                with st.chat_message("user"):
                    st.write(content)
                    
        # Typing/Status Indicator
        if st.session_state.status_message:
            st.info(st.session_state.status_message)
            
        # Chat Input
        user_input = st.chat_input("Write your response to the agents...")
        
        if user_input:
            # Append user message immediately
            st.session_state.messages.append({"sender": "User", "content": user_input})
            st.session_state.status_message = "Sending message..."
            
            # Send user typing state then user message to WS
            st.session_state.ws_manager.send({"type": "message", "content": user_input})
            st.rerun()

with counter_col:
    # Sticky sidebar container grouping Dilemma/Verdict (if active) and Victories card
    sidebar_container = st.container()
    sidebar_container.markdown('<div class="sticky-sidebar-marker"></div>', unsafe_allow_html=True)
    with sidebar_container:
        if st.session_state.dilemma:
            # Active Game View - Render Dilemma Card in narrower format
            st.markdown(f"""
            <div class="sticky-container">
                <h4 style="margin-top: 0; margin-bottom: 8px; color: #FF4B4B; font-weight: 800; letter-spacing: 0.5px; text-transform: uppercase; font-size: 0.8rem;">Active Dilemma:</h4>
                <div style="font-size: 0.88rem; color: #F8F9FA; line-height: 1.4; margin-bottom: 12px;">{st.session_state.dilemma}</div>
                <div class="score-label"><span>👿 Hell</span><span>⚖️ Verdict</span><span>😇 Heaven</span></div>
                <div class="custom-progress-bg">
                    <div class="custom-progress-bar" style="width: {st.session_state.oracle_score}%;"></div>
                </div>
                <div style="font-size: 0.82rem; margin-top: 8px; color: #A0AEC0; font-weight: 500; line-height: 1.3;">
                    <b>Minos Verdict:</b> {st.session_state.oracle_reasoning or 'Evaluation pending...'} ({st.session_state.oracle_score}%)
                </div>
            </div>
            """, unsafe_allow_html=True)
            st.write("") # Gap between dilemma and victories
            
        # Render the Victories card
        st.markdown(f"""
        <div class="counter-card">
            <div class="counter-title">🏆 Victories</div>
            <div class="entity-counter angel-glow">
                <div style="font-size: 0.88rem; font-weight: 600; display: flex; align-items: center; justify-content: center; gap: 5px;">😇 <span>Heaven (Angel)</span></div>
                <div class="counter-val" style="font-size: 2rem;">{st.session_state.angel_wins}</div>
            </div>
            <div class="entity-counter demon-glow">
                <div style="font-size: 0.88rem; font-weight: 600; display: flex; align-items: center; justify-content: center; gap: 5px;">😈 <span>Hell (Demon)</span></div>
                <div class="counter-val" style="font-size: 2rem;">{st.session_state.demon_wins}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        # Render the Reset button if a dilemma is active
        if st.session_state.dilemma:
            st.write("")
            if st.button("Reset Game", key="reset_btn_counter", use_container_width=True):
                reset_game()
                st.rerun()

