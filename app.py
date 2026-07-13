import os, random, re, base64
from datetime import datetime
import streamlit as st

# ── Server-side poster fetcher → base64 data URI (no hotlink / CORS issues) ──
@st.cache_data(show_spinner=False, ttl=86400)
def fetch_poster_b64(url: str) -> str:
    try:
        import requests
        r = requests.get(url, timeout=6, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer":    "https://en.wikipedia.org/",
            "Accept":     "image/webp,image/*,*/*;q=0.8",
        })
        if r.status_code == 200:
            ct = r.headers.get("content-type", "image/jpeg").split(";")[0]
            return f"data:{ct};base64,{base64.b64encode(r.content).decode()}"
    except Exception:
        pass
    return ""

st.set_page_config(page_title="FlickFeel", page_icon="🎬", layout="wide")

# ── Try loading torch / transformers (optional) ──
try:
    import torch
    import torch.nn.functional as F
    from transformers import DistilBertTokenizer, DistilBertForSequenceClassification
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False

# ── Query param navigation ──
qp = st.query_params
if "page" in qp:
    val = qp["page"].replace("+", " ")
    st.session_state["page"] = val
    if "genre" in qp:
        st.session_state["selected_genre"] = qp["genre"]
    elif val != "Genre":
        st.session_state["selected_genre"] = None
    if "from" in qp:
        st.session_state["_toggle_return"] = qp["from"].replace("+", " ")
    st.query_params.clear()

# ── Session state ──
for k, v in {
    "logged_in": False, "username": "", "page": "Home",
    "home_review": "", "users_db": {"admin": "admin123"},
    "feedbacks": [], "selected_genre": None, "genre_review": "",
    "dark_mode": False, "review_history": [],
}.items():
    if k not in st.session_state:
        st.session_state[k] = v

cur_page = st.session_state.page
dark = st.session_state.dark_mode

if cur_page == "__logout__":
    st.session_state.logged_in = False
    st.session_state.username = ""
    st.session_state.page = "Home"
    st.rerun()

if cur_page == "__toggle__":
    st.session_state.dark_mode = not st.session_state.dark_mode
    st.session_state.page = st.session_state.pop("_toggle_return", "Home")
    st.rerun()

# ── Color tokens ──
if dark:
    BG="#07080f"; BG2="#0b0d18"; BG3="#10131f"; BG4="#161926"
    CARD_BDR="rgba(255,255,255,0.07)"; TEXT="#f0f2ff"; TEXT2="rgba(220,225,255,0.70)"
    TEXT3="rgba(180,190,255,0.45)"; TEXT4="rgba(180,190,255,0.22)"
    INP_BG="#10131f"; INP_CLR="#f0f2ff"; INP_BDR="rgba(100,120,255,0.25)"
    NAV_BG="rgba(7,8,15,0.97)"; FILM_BG="#0b0d18"
    HERO_BG="linear-gradient(135deg,#07080f 0%,#0f0a1e 40%,#07101a 100%)"
    ABOUT_BG="#0b0d18"; GRAIN_OP="0.025"
    ACC1="#e8294c"; ACC2="#f97316"; ACC3="#facc15"; ACC4="#22d3a5"; ACC5="#818cf8"
    OVERLAY="rgba(7,8,15,0.85)"; GLOW1="rgba(232,41,76,0.15)"; GLOW2="rgba(129,140,248,0.10)"
    STRIPE="rgba(255,255,255,0.02)"
else:
    BG="#ffffff"; BG2="#f5f5f7"; BG3="#ffffff"; BG4="#ebebed"
    CARD_BDR="rgba(0,0,0,0.08)"; TEXT="#111111"; TEXT2="rgba(17,17,17,0.65)"
    TEXT3="rgba(17,17,17,0.40)"; TEXT4="rgba(17,17,17,0.20)"
    INP_BG="#ffffff"; INP_CLR="#111111"; INP_BDR="rgba(0,0,0,0.15)"
    NAV_BG="rgba(255,255,255,0.97)"; FILM_BG="#f0f0f2"
    HERO_BG="linear-gradient(135deg,#ffffff 0%,#f7f5ff 40%,#f0f7ff 100%)"
    ABOUT_BG="#f5f5f7"; GRAIN_OP="0"
    ACC1="#e8294c"; ACC2="#f97316"; ACC3="#d97706"; ACC4="#059669"; ACC5="#4f46e5"
    OVERLAY="rgba(255,255,255,0.88)"; GLOW1="rgba(232,41,76,0.06)"; GLOW2="rgba(79,70,229,0.04)"
    STRIPE="rgba(0,0,0,0.015)"

# ──────────────────────────────────────────────────────────────────────────────
# CSS
# ──────────────────────────────────────────────────────────────────────────────
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Montserrat:wght@300;400;500;600;700;800;900&family=Crimson+Text:ital,wght@0,400;0,600;1,400;1,600&family=Playfair+Display:ital,wght@0,700;0,900;1,700&display=swap');
*,html,body,[class*="css"]{{font-family:'Montserrat',sans-serif;box-sizing:border-box;margin:0;padding:0;}}
#MainMenu,footer,header{{visibility:hidden;}}
.stApp>header,.stDeployButton{{display:none!important;}}
.stApp{{background:{BG}!important;}}
.block-container{{padding:0!important;margin:0!important;max-width:100%!important;}}
section[data-testid="stMain"]>div:first-child{{padding:0!important;}}
.stMainBlockContainer,
[data-testid="stAppViewBlockContainer"],
[data-testid="stVerticalBlock"],
[data-testid="stVerticalBlockSeparator"]{{padding:0!important;margin:0!important;gap:0!important;min-height:0!important;}}
[data-testid="stVerticalBlock"]>div,
[data-testid="stVerticalBlock"]>div>div{{padding:0!important;margin:0!important;gap:0!important;}}
.element-container,[data-testid="element-container"]{{margin:0!important;padding:0!important;min-height:0!important;}}
.stMarkdown{{margin:0!important;padding:0!important;}}
[data-testid="stMarkdownContainer"]{{overflow:visible!important;}}

/* === NAVBAR === */
.nb{{width:100%;background:{NAV_BG};border-bottom:1px solid {CARD_BDR};display:flex;align-items:center;padding:0 56px;height:64px;position:relative;z-index:1000;backdrop-filter:blur(20px);}}
.nb-logo{{font-family:'Bebas Neue',sans-serif;font-size:26px;letter-spacing:4px;background:linear-gradient(90deg,{ACC1},{ACC2});-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;text-decoration:none;margin-right:44px;flex-shrink:0;transition:opacity 0.2s;}}
.nb-logo:hover{{opacity:0.75;text-decoration:none;}}
.nb-links{{display:flex;align-items:center;flex:1;gap:0;}}
.nb-link{{color:{TEXT3};font-size:11px;font-weight:700;letter-spacing:2px;text-transform:uppercase;padding:8px 14px;white-space:nowrap;text-decoration:none;transition:color 0.2s;flex-shrink:0;}}
.nb-link:hover{{color:{TEXT};text-decoration:none;}}
.nb-link.act{{color:{ACC1};border-bottom:2px solid {ACC1};}}
.dd{{position:relative;display:inline-block;flex-shrink:0;}}
.dd-btn{{color:{TEXT3};font-size:11px;font-weight:700;letter-spacing:2px;text-transform:uppercase;padding:8px 14px;cursor:default;display:flex;align-items:center;gap:4px;transition:color 0.2s;user-select:none;}}
.dd:hover .dd-btn{{color:{TEXT};}}
.dd-arrow{{font-size:8px;transition:transform 0.2s;}}
.dd:hover .dd-arrow{{transform:rotate(180deg);}}
.dd-panel{{display:none;position:absolute;top:100%;left:0;padding-top:6px;z-index:9999;min-width:200px;}}
.dd-panel-inner{{background:{BG3};border:1px solid {CARD_BDR};border-top:2px solid {ACC1};border-radius:0 0 8px 8px;box-shadow:0 12px 32px rgba(0,0,0,0.18);padding:4px 0;}}
.dd:hover .dd-panel{{display:block;}}
.dd-item{{display:flex;align-items:center;gap:10px;padding:10px 16px;color:{TEXT2};font-size:11px;letter-spacing:1.5px;text-transform:uppercase;font-weight:600;text-decoration:none;transition:background 0.15s;}}
.dd-item:hover{{background:rgba(232,41,76,0.08);color:{TEXT};text-decoration:none;}}
.dd-ico{{font-size:14px;width:20px;text-align:center;flex-shrink:0;}}
.nb-auth{{display:flex;align-items:center;gap:8px;flex-shrink:0;margin-left:12px;}}
.nb-toggle{{background:transparent;border:1px solid {CARD_BDR};border-radius:2px;padding:6px 12px;font-size:14px;cursor:pointer;color:{TEXT};margin-left:8px;transition:all 0.2s;flex-shrink:0;line-height:1;}}
.nb-toggle:hover{{border-color:{ACC1};background:rgba(232,41,76,0.06);}}
.nb-login{{color:{TEXT3};font-size:11px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;padding:7px 18px;border-radius:2px;border:1px solid {CARD_BDR};background:transparent;text-decoration:none;transition:all 0.2s;}}
.nb-login:hover{{border-color:{TEXT3};color:{TEXT};text-decoration:none;}}
.nb-signup{{color:#fff;font-size:11px;font-weight:800;letter-spacing:1.5px;text-transform:uppercase;padding:8px 20px;border-radius:2px;background:{ACC1};text-decoration:none;transition:all 0.2s;}}
.nb-signup:hover{{background:#c91f3a;text-decoration:none;}}
.nb-badge{{background:rgba(232,41,76,0.1);border:1px solid rgba(232,41,76,0.3);border-radius:2px;padding:7px 14px;color:{ACC1};font-size:11px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;white-space:nowrap;flex-shrink:0;}}

/* === FILMSTRIP === */
.filmstrip{{background:{FILM_BG};border-top:2px solid {ACC1};border-bottom:2px solid {ACC1};overflow:hidden;height:36px;position:relative;}}
.filmstrip-track{{display:flex;align-items:center;height:100%;animation:filmscroll 32s linear infinite;white-space:nowrap;}}
@keyframes filmscroll{{0%{{transform:translateX(0)}}100%{{transform:translateX(-50%)}}}}
.filmstrip-item{{font-family:'Bebas Neue',sans-serif;font-size:13px;letter-spacing:4px;padding:0 20px;}}
.filmstrip-item:nth-child(5n+1){{color:{ACC1};}}
.filmstrip-item:nth-child(5n+2){{color:{ACC2};}}
.filmstrip-item:nth-child(5n+3){{color:{ACC3};}}
.filmstrip-item:nth-child(5n+4){{color:{ACC4};}}
.filmstrip-item:nth-child(5n+5){{color:{ACC5};}}
.filmstrip-dot{{color:{"rgba(255,255,255,0.2)" if dark else "rgba(0,0,0,0.2)"};font-size:8px;padding:0 6px;}}

/* === HERO === */
.hero-wrap{{position:relative;overflow:hidden;}}
.hero-video-frame{{position:relative;width:100%;background:{HERO_BG};min-height:560px;display:flex;align-items:center;overflow:hidden;}}
.hero-spotlight{{position:absolute;top:-10%;left:5%;width:700px;height:700px;background:radial-gradient(ellipse,{GLOW1} 0%,transparent 60%);animation:spotlight 7s ease-in-out infinite alternate;}}
.hero-spotlight2{{position:absolute;bottom:-10%;right:5%;width:500px;height:500px;background:radial-gradient(ellipse,{GLOW2} 0%,transparent 60%);animation:spotlight2 9s ease-in-out infinite alternate;}}
@keyframes spotlight{{0%{{transform:translate(0,0)}}100%{{transform:translate(60px,30px)}}}}
@keyframes spotlight2{{0%{{transform:translate(0,0)}}100%{{transform:translate(-50px,-25px)}}}}
.hero-content{{position:relative;z-index:10;padding:64px 72px;flex:1;}}
.hero-eyebrow{{font-size:10px;letter-spacing:5px;text-transform:uppercase;color:{ACC1};margin-bottom:20px;font-weight:700;display:flex;align-items:center;gap:12px;}}
.hero-eyebrow::before{{content:'';display:block;width:24px;height:1px;background:{ACC1};}}
.hero-chip-row{{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:18px;}}
.hero-chip{{display:inline-flex;align-items:center;gap:8px;padding:8px 12px;border:1px solid {CARD_BDR};border-radius:999px;background:rgba(255,255,255,0.04);backdrop-filter:blur(14px);font-size:10px;letter-spacing:1.8px;text-transform:uppercase;color:{TEXT2};font-weight:700;}}
.hero-title{{font-family:'Bebas Neue',sans-serif;font-size:100px;line-height:0.88;letter-spacing:2px;color:{TEXT};margin-bottom:10px;}}
.hero-title .red{{background:linear-gradient(90deg,{ACC1},{ACC2});-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;}}
.hero-sub{{font-family:'Crimson Text',serif;font-size:21px;font-style:italic;color:{TEXT2};margin-bottom:32px;line-height:1.6;max-width:460px;}}
.hero-cta{{display:flex;gap:14px;flex-wrap:wrap;margin-bottom:48px;}}
.btn-primary{{background:{ACC1};color:#fff!important;font-size:11px;font-weight:700;letter-spacing:2px;text-transform:uppercase;padding:13px 28px;border-radius:2px;text-decoration:none!important;transition:all 0.2s;border:none;cursor:pointer;display:inline-block;}}
.btn-primary:hover{{background:#c91f3a;transform:translateY(-1px);text-decoration:none!important;}}
.btn-secondary{{background:transparent;color:{TEXT2}!important;font-size:11px;font-weight:700;letter-spacing:2px;text-transform:uppercase;padding:12px 28px;border-radius:2px;text-decoration:none!important;border:1px solid {CARD_BDR};transition:all 0.2s;display:inline-block;}}
.btn-secondary:hover{{border-color:{TEXT2};color:{TEXT}!important;}}
.hero-stats{{display:flex;gap:40px;}}
.hero-stat-val{{font-family:'Bebas Neue',sans-serif;font-size:38px;background:linear-gradient(90deg,{ACC3},{ACC2});-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;letter-spacing:1px;line-height:1;}}
.hero-stat-lbl{{font-size:10px;letter-spacing:2px;text-transform:uppercase;color:{TEXT3};margin-top:3px;}}
.hero-note{{margin-top:24px;max-width:520px;padding:14px 16px;border:1px solid {CARD_BDR};border-radius:16px;background:rgba(255,255,255,0.04);backdrop-filter:blur(18px);color:{TEXT2};font-size:12px;line-height:1.7;}}

/* === POSTERS === */
.posters-panel{{position:relative;width:520px;flex-shrink:0;min-height:560px;overflow:hidden;display:flex;align-items:center;justify-content:center;}}
.poster-grid{{position:relative;width:480px;height:520px;}}
.poster{{position:absolute;border-radius:6px;overflow:hidden;box-shadow:0 24px 64px rgba(0,0,0,0.6);transition:transform 0.35s ease,z-index 0s;background:{BG4};cursor:pointer;}}
.poster:hover{{z-index:100!important;transform:scale(1.06) rotate(0deg)!important;}}
.poster img{{width:100%;height:100%;object-fit:cover;display:block;}}
.poster-overlay{{position:absolute;bottom:0;left:0;right:0;background:linear-gradient(0deg,rgba(0,0,0,0.75) 0%,transparent 100%);padding:16px 12px 10px;}}
.poster-title{{font-family:'Bebas Neue',sans-serif;font-size:13px;letter-spacing:1px;color:#fff;}}
.poster-year{{font-size:10px;color:rgba(255,255,255,0.45);letter-spacing:1px;}}
.poster-score{{position:absolute;top:8px;right:8px;background:{ACC1};color:#fff;font-size:10px;font-weight:800;padding:3px 6px;border-radius:2px;letter-spacing:0.5px;}}
.p1{{width:160px;height:240px;top:20px;left:20px;z-index:5;transform:rotate(-4deg);animation:float1 5s ease-in-out infinite;}}
.p2{{width:180px;height:268px;top:10px;left:160px;z-index:8;transform:rotate(2deg);animation:float2 6s ease-in-out infinite;}}
.p3{{width:150px;height:225px;top:40px;left:320px;z-index:4;transform:rotate(-2deg);animation:float3 7s ease-in-out infinite;}}
.p4{{width:175px;height:260px;top:250px;left:5px;z-index:6;transform:rotate(3deg);animation:float4 5.5s ease-in-out infinite;}}
.p5{{width:185px;height:275px;top:258px;left:165px;z-index:9;transform:rotate(-1deg);animation:float5 6.5s ease-in-out infinite;}}
.p6{{width:155px;height:232px;top:270px;left:330px;z-index:5;transform:rotate(4deg);animation:float6 5.8s ease-in-out infinite;}}
@keyframes float1{{0%,100%{{transform:rotate(-4deg) translateY(0)}}50%{{transform:rotate(-4deg) translateY(-10px)}}}}
@keyframes float2{{0%,100%{{transform:rotate(2deg) translateY(0)}}50%{{transform:rotate(2deg) translateY(-14px)}}}}
@keyframes float3{{0%,100%{{transform:rotate(-2deg) translateY(0)}}50%{{transform:rotate(-2deg) translateY(-9px)}}}}
@keyframes float4{{0%,100%{{transform:rotate(3deg) translateY(0)}}50%{{transform:rotate(3deg) translateY(-12px)}}}}
@keyframes float5{{0%,100%{{transform:rotate(-1deg) translateY(0)}}50%{{transform:rotate(-1deg) translateY(-16px)}}}}
@keyframes float6{{0%,100%{{transform:rotate(4deg) translateY(0)}}50%{{transform:rotate(4deg) translateY(-10px)}}}}

/* === SECTION LABELS === */
.section-label{{font-size:10px;letter-spacing:5px;text-transform:uppercase;color:{ACC1};margin-bottom:10px;font-weight:700;display:flex;align-items:center;gap:10px;}}
.section-label::after{{content:'';flex:1;height:1px;background:linear-gradient(90deg,rgba(232,41,76,0.4),transparent);}}
.section-title{{font-family:'Bebas Neue',sans-serif;font-size:48px;color:{TEXT};letter-spacing:2px;margin-bottom:28px;line-height:1;}}

/* === TRAILERS === */
.trailers-section{{background:{BG2};padding:56px 72px;border-top:1px solid {CARD_BDR};}}
.trailers-grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:18px;}}
.trailer-card{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;overflow:hidden;transition:all 0.25s;cursor:pointer;}}
.trailer-card:hover{{border-color:rgba(232,41,76,0.35);transform:translateY(-3px);box-shadow:0 16px 40px rgba(0,0,0,0.25);}}
.trailer-thumb{{position:relative;width:100%;padding-top:56.25%;overflow:hidden;}}
.trailer-thumb iframe{{position:absolute;top:0;left:0;width:100%;height:100%;border:none;}}
.trailer-info{{padding:14px 16px;}}
.trailer-title{{font-family:'Bebas Neue',sans-serif;font-size:17px;color:{TEXT};letter-spacing:1px;margin-bottom:3px;}}
.trailer-meta{{font-size:10px;color:{TEXT3};letter-spacing:1px;text-transform:uppercase;}}
.trailer-genre{{display:inline-block;border:1px solid rgba(232,41,76,0.35);border-radius:2px;color:{ACC1};font-size:10px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;padding:2px 8px;margin-top:6px;}}

/* === HOME SHOWCASE === */
.showcase-section{{background:{BG};padding:56px 72px 20px;}}
.showcase-shell{{display:grid;grid-template-columns:1.15fr 0.85fr;gap:22px;align-items:stretch;}}
.showcase-grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;}}
.showcase-card{{position:relative;background:linear-gradient(180deg,rgba(255,255,255,0.04),rgba(255,255,255,0.01));border:1px solid {CARD_BDR};border-radius:22px;padding:24px 22px;overflow:hidden;min-height:190px;box-shadow:0 20px 50px rgba(0,0,0,0.12);}}
.showcase-card::before{{content:'';position:absolute;inset:0;background:radial-gradient(circle at top right,rgba(255,255,255,0.10),transparent 45%);pointer-events:none;}}
.showcase-card:nth-child(1){{border-top:2px solid {ACC1};}}
.showcase-card:nth-child(2){{border-top:2px solid {ACC3};}}
.showcase-card:nth-child(3){{border-top:2px solid {ACC5};}}
.showcase-kicker{{font-size:10px;letter-spacing:3px;text-transform:uppercase;color:{TEXT3};margin-bottom:12px;font-weight:700;}}
.showcase-value{{font-family:'Bebas Neue',sans-serif;font-size:46px;line-height:0.95;letter-spacing:2px;color:{TEXT};margin-bottom:10px;}}
.showcase-copy{{font-family:'Crimson Text',serif;font-size:17px;line-height:1.65;color:{TEXT2};}}
.pulse-panel{{position:relative;background:linear-gradient(135deg,rgba(232,41,76,0.12),rgba(249,115,22,0.08) 35%,rgba(129,140,248,0.12) 100%);border:1px solid {CARD_BDR};border-radius:26px;padding:28px;overflow:hidden;min-height:100%;}}
.pulse-panel::before{{content:'';position:absolute;inset:auto -60px -120px auto;width:220px;height:220px;border-radius:50%;background:radial-gradient(circle,{GLOW1},transparent 65%);}}
.pulse-title{{font-family:'Bebas Neue',sans-serif;font-size:34px;letter-spacing:2px;color:{TEXT};line-height:0.95;margin-bottom:12px;position:relative;z-index:1;}}
.pulse-copy{{font-family:'Crimson Text',serif;font-size:19px;line-height:1.7;color:{TEXT2};margin-bottom:20px;position:relative;z-index:1;}}
.pulse-list{{display:grid;gap:12px;position:relative;z-index:1;}}
.pulse-item{{display:flex;gap:12px;align-items:flex-start;padding:14px 16px;border:1px solid {CARD_BDR};border-radius:16px;background:rgba(255,255,255,0.05);}}
.pulse-icon{{width:34px;height:34px;border-radius:10px;display:flex;align-items:center;justify-content:center;background:rgba(232,41,76,0.12);flex-shrink:0;font-size:16px;}}
.pulse-item-title{{font-size:11px;letter-spacing:2px;text-transform:uppercase;color:{TEXT3};font-weight:700;margin-bottom:5px;}}
.pulse-item-copy{{font-size:13px;line-height:1.7;color:{TEXT2};}}

/* === ANALYZER === */
.analyzer-section{{background:{BG2};padding:56px 72px;border-top:1px solid {CARD_BDR};}}
.analyzer-card{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:40px;position:relative;overflow:hidden;}}
.analyzer-card::before{{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,{ACC1},{ACC2},{ACC3},{ACC4},{ACC5});}}

/* === GENRE GRID === */
.genre-section{{background:{BG2};padding:0 72px 56px;}}
.genre-grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-top:0;}}
.genre-card{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:22px 18px;text-align:center;transition:all 0.25s;cursor:pointer;text-decoration:none!important;display:block;position:relative;overflow:hidden;}}
.genre-card:hover{{transform:translateY(-4px);text-decoration:none!important;}}
.genre-card:nth-child(1){{border-top:2px solid {ACC1};}}.genre-card:nth-child(1):hover{{box-shadow:0 12px 32px rgba(232,41,76,0.18);}}
.genre-card:nth-child(2){{border-top:2px solid #ec4899;}}.genre-card:nth-child(2):hover{{box-shadow:0 12px 32px rgba(236,72,153,0.18);}}
.genre-card:nth-child(3){{border-top:2px solid {ACC2};}}.genre-card:nth-child(3):hover{{box-shadow:0 12px 32px rgba(249,115,22,0.18);}}
.genre-card:nth-child(4){{border-top:2px solid {ACC1};}}.genre-card:nth-child(4):hover{{box-shadow:0 12px 32px rgba(232,41,76,0.18);}}
.genre-card:nth-child(5){{border-top:2px solid {ACC5};}}.genre-card:nth-child(5):hover{{box-shadow:0 12px 32px rgba(129,140,248,0.18);}}
.genre-card:nth-child(6){{border-top:2px solid {ACC4};}}.genre-card:nth-child(6):hover{{box-shadow:0 12px 32px rgba(34,211,165,0.18);}}
.genre-card:nth-child(7){{border-top:2px solid {ACC5};}}.genre-card:nth-child(7):hover{{box-shadow:0 12px 32px rgba(129,140,248,0.18);}}
.genre-card:nth-child(8){{border-top:2px solid {ACC3};}}.genre-card:nth-child(8):hover{{box-shadow:0 12px 32px rgba(250,204,21,0.18);}}
.genre-ico{{font-size:28px;margin-bottom:10px;line-height:1;}}
.genre-name{{font-family:'Bebas Neue',sans-serif;font-size:17px;letter-spacing:1.5px;color:{TEXT};margin-bottom:3px;}}
.genre-count{{font-size:10px;letter-spacing:2px;color:{TEXT3};text-transform:uppercase;}}

/* === RESULT === */
.result-wrap{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:28px;margin-top:20px;position:relative;overflow:hidden;}}
.result-pos::before{{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,{ACC4},#6ee7b7);}}
.result-neg::before{{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,{ACC1},{ACC2});}}
.result-emoji{{font-size:48px;text-align:center;margin-bottom:10px;}}
.result-label{{font-family:'Bebas Neue',sans-serif;font-size:40px;text-align:center;letter-spacing:3px;margin-bottom:8px;}}
.result-bar-wrap{{background:{BG4};border-radius:2px;height:6px;margin:12px 0;overflow:hidden;}}
.result-bar{{height:100%;border-radius:2px;transition:width 0.8s ease;}}
.conf-label{{font-size:10px;letter-spacing:2px;text-transform:uppercase;color:{TEXT3};text-align:center;margin-top:6px;}}
.result-detail{{margin-top:14px;padding-top:14px;border-top:1px solid {CARD_BDR};font-size:13px;color:{TEXT2};line-height:1.8;}}
.result-keywords{{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;}}
.kw-pos{{background:rgba(34,211,165,0.1);border:1px solid rgba(34,211,165,0.3);border-radius:2px;color:{ACC4};font-size:10px;font-weight:700;letter-spacing:1px;text-transform:uppercase;padding:3px 8px;}}
.kw-neg{{background:rgba(232,41,76,0.1);border:1px solid rgba(232,41,76,0.3);border-radius:2px;color:{ACC1};font-size:10px;font-weight:700;letter-spacing:1px;text-transform:uppercase;padding:3px 8px;}}

/* === REVIEW / HISTORY CARDS === */
.review-card{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:20px;margin-bottom:18px;transition:border-color 0.2s;}}
.review-card:hover{{border-color:rgba(232,41,76,0.3);}}
.history-card{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:18px 22px;margin-bottom:14px;border-left:3px solid transparent;}}
.history-pos{{border-left-color:{ACC4};}}
.history-neg{{border-left-color:{ACC1};}}

/* === STATS === */
.stats-panel{{display:flex;gap:18px;flex-wrap:wrap;margin:20px 0;}}
.stat-box{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:18px 22px;flex:1;min-width:110px;text-align:center;}}
.stat-val{{font-family:'Bebas Neue',sans-serif;font-size:30px;color:{ACC3};letter-spacing:1px;}}
.stat-lbl{{font-size:10px;letter-spacing:2px;text-transform:uppercase;color:{TEXT3};margin-top:2px;}}

/* === ABOUT / TEAM === */
.about-section{{background:{ABOUT_BG};padding:40px 72px 8px 72px;}}
.team-card{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:24px 18px;text-align:center;transition:all 0.25s;}}
.team-card:hover{{border-color:rgba(232,41,76,0.3);transform:translateY(-3px);}}
.team-avatar{{width:64px;height:64px;border-radius:50%;margin:0 auto 12px;display:flex;align-items:center;justify-content:center;font-family:'Bebas Neue',sans-serif;font-size:24px;color:#fff;letter-spacing:1px;}}
.team-name{{font-family:'Bebas Neue',sans-serif;font-size:18px;letter-spacing:1px;color:{TEXT};margin-bottom:3px;}}
.team-role{{font-size:10px;letter-spacing:2px;text-transform:uppercase;color:{TEXT3};}}
.tech-card{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:20px 14px;text-align:center;transition:all 0.25s;}}
.tech-card:hover{{border-color:rgba(129,140,248,0.35);transform:translateY(-3px);}}

/* === FEEDBACK / CONTACT === */
.fb-item{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:16px;margin-bottom:12px;transition:border-color 0.2s;}}
.fb-item:hover{{border-color:rgba(232,41,76,0.25);}}
.contact-card{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:28px;}}

/* === STREAMLIT INPUTS === */
.stTextInput input,.stTextArea textarea{{background:{INP_BG}!important;color:{INP_CLR}!important;border:1px solid {INP_BDR}!important;border-radius:4px!important;font-family:'Montserrat',sans-serif!important;font-size:14px!important;}}
.stTextInput input:focus,.stTextArea textarea:focus{{border-color:{ACC1}!important;box-shadow:0 0 0 2px rgba(232,41,76,0.15)!important;}}
.stTextInput label,.stTextArea label,.stSelectbox label,.stSelectSlider label{{color:{TEXT3}!important;font-size:10px!important;letter-spacing:2px!important;text-transform:uppercase!important;font-weight:700!important;}}
.stButton button{{background:{ACC1}!important;color:#fff!important;font-family:'Montserrat',sans-serif!important;font-weight:700!important;font-size:11px!important;letter-spacing:2px!important;text-transform:uppercase!important;border:none!important;border-radius:2px!important;transition:all 0.2s!important;padding:11px 22px!important;}}
.stButton button:hover{{background:#c91f3a!important;transform:translateY(-1px)!important;}}
.stSelectbox>div>div{{background:{INP_BG}!important;border:1px solid {INP_BDR}!important;color:{INP_CLR}!important;border-radius:4px!important;}}
[data-baseweb="select"]>div{{background:{INP_BG}!important;border-color:{INP_BDR}!important;}}
[data-baseweb="select"] *{{color:{INP_CLR}!important;}}
[role="listbox"]{{background:{BG3}!important;}}
[role="option"]{{background:{BG3}!important;color:{INP_CLR}!important;}}
[role="option"]:hover{{background:rgba(232,41,76,0.08)!important;}}

/* === PAGE SHELL === */
.page-wrap{{padding:40px 72px 8px 72px;background:{BG};}}
.page-content{{padding:0 72px 48px 72px;background:{BG};}}
.sec-title{{font-family:'Bebas Neue',sans-serif;font-size:52px;letter-spacing:2px;color:{TEXT};margin-bottom:8px;line-height:1;}}
.sec-sub{{font-family:'Crimson Text',serif;font-size:18px;font-style:italic;color:{TEXT3};margin-bottom:16px;}}
.char-counter{{text-align:right;color:{TEXT3};font-size:10px;letter-spacing:1px;text-transform:uppercase;margin-top:3px;}}
.stars{{color:{ACC3};font-size:17px;letter-spacing:2px;}}
.pill{{display:inline-block;border:1px solid {CARD_BDR};border-radius:2px;color:{TEXT3};font-size:10px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;padding:4px 10px;margin:2px 4px 2px 0;transition:all 0.2s;}}
.pill:hover{{border-color:{ACC1};color:{ACC1};}}

/* === CINEMATIC PAGE HERO (for sub-pages) === */
.cine-hero{{position:relative;padding:72px 72px 56px;overflow:hidden;background:{BG};}}
.cine-hero-bg{{position:absolute;inset:0;background:{HERO_BG};opacity:0.6;}}
.cine-hero-reel{{position:absolute;top:0;left:0;right:0;height:3px;background:linear-gradient(90deg,{ACC1},{ACC2},{ACC3},{ACC4},{ACC5},{ACC1});}}
.cine-hero-reel2{{position:absolute;bottom:0;left:0;right:0;height:1px;background:linear-gradient(90deg,transparent,{ACC1},transparent);}}
.cine-hero-glow{{position:absolute;top:-60%;left:-10%;width:600px;height:600px;background:radial-gradient(ellipse,{GLOW1} 0%,transparent 65%);animation:spotlight 8s ease-in-out infinite alternate;pointer-events:none;}}
.cine-hero-inner{{position:relative;z-index:2;}}
.cine-eyebrow{{font-size:10px;letter-spacing:6px;text-transform:uppercase;color:{ACC1};margin-bottom:14px;font-weight:700;display:flex;align-items:center;gap:14px;}}
.cine-eyebrow::before,.cine-eyebrow::after{{content:'';display:block;width:20px;height:1px;background:{ACC1};}}
.cine-page-title{{font-family:'Bebas Neue',sans-serif;font-size:88px;line-height:0.85;letter-spacing:3px;color:{TEXT};margin-bottom:12px;}}
.cine-page-title .accent{{background:linear-gradient(90deg,{ACC1},{ACC2});-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;}}
.cine-page-sub{{font-family:'Crimson Text',serif;font-size:22px;font-style:italic;color:{TEXT2};line-height:1.55;max-width:560px;}}
.cine-divider{{display:flex;align-items:center;gap:16px;margin:32px 0;}}
.cine-divider-line{{flex:1;height:1px;background:linear-gradient(90deg,{ACC1},transparent);}}
.cine-divider-dot{{width:6px;height:6px;background:{ACC1};border-radius:50%;flex-shrink:0;}}

/* === ANALYZE PAGE === */
.analyze-hero{{background:{BG2};position:relative;overflow:hidden;}}
.analyze-main{{padding:0 72px 64px;background:{BG};}}
.analyze-sidebar-title{{font-family:'Bebas Neue',sans-serif;font-size:14px;letter-spacing:3px;color:{TEXT3};text-transform:uppercase;margin-bottom:16px;display:flex;align-items:center;gap:8px;}}
.analyze-sidebar-title::after{{content:'';flex:1;height:1px;background:{CARD_BDR};}}
.ex-badge{{display:inline-flex;align-items:center;gap:6px;font-size:10px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;padding:3px 8px;border-radius:2px;}}
.ex-pos{{background:rgba(34,211,165,0.12);color:{ACC4};border:1px solid rgba(34,211,165,0.25);}}
.ex-neg{{background:rgba(232,41,76,0.10);color:{ACC1};border:1px solid rgba(232,41,76,0.25);}}
.tip-box{{background:{BG2};border:1px solid {CARD_BDR};border-radius:6px;padding:16px;margin-top:20px;}}
.tip-title{{font-family:'Bebas Neue',sans-serif;font-size:14px;letter-spacing:2px;color:{ACC3};margin-bottom:10px;}}
.tip-item{{font-size:12px;color:{TEXT2};line-height:1.8;display:flex;gap:8px;margin-bottom:4px;}}

/* === HISTORY PAGE === */
.history-hero-strip{{background:linear-gradient(90deg,{ACC1} 0%,{ACC2} 50%,{ACC3} 100%);height:3px;}}
.history-empty{{text-align:center;padding:80px 20px;}}
.history-empty-icon{{font-size:64px;margin-bottom:20px;opacity:0.4;}}
.history-empty-text{{font-family:'Bebas Neue',sans-serif;font-size:28px;letter-spacing:2px;color:{TEXT3};margin-bottom:10px;}}
.history-empty-sub{{font-family:'Crimson Text',serif;font-style:italic;color:{TEXT3};font-size:16px;}}
.stat-card-cin{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:20px;text-align:center;position:relative;overflow:hidden;}}
.stat-card-cin::before{{content:'';position:absolute;top:0;left:0;right:0;height:2px;}}
.stat-total::before{{background:{ACC5};}}
.stat-pos::before{{background:{ACC4};}}
.stat-neg::before{{background:{ACC1};}}
.stat-conf::before{{background:{ACC3};}}
.stat-cin-val{{font-family:'Bebas Neue',sans-serif;font-size:44px;letter-spacing:1px;line-height:1;}}
.stat-cin-lbl{{font-size:9px;letter-spacing:3px;text-transform:uppercase;color:{TEXT3};margin-top:4px;}}
.timeline-item{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:20px 24px;margin-bottom:16px;border-left:3px solid transparent;transition:all 0.2s;position:relative;}}
.timeline-item:hover{{transform:translateX(3px);box-shadow:0 4px 20px rgba(0,0,0,0.15);}}
.timeline-pos{{border-left-color:{ACC4};}}
.timeline-neg{{border-left-color:{ACC1};}}
.timeline-header{{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;}}
.timeline-badge{{font-size:10px;font-weight:800;letter-spacing:2px;text-transform:uppercase;display:flex;align-items:center;gap:6px;}}
.timeline-time{{font-size:10px;color:{TEXT4};letter-spacing:1px;text-transform:uppercase;}}
.timeline-text{{font-family:'Crimson Text',serif;font-size:15px;font-style:italic;color:{TEXT2};line-height:1.65;}}
.timeline-conf{{display:flex;align-items:center;gap:10px;margin-top:10px;}}
.timeline-bar-bg{{flex:1;height:3px;background:{CARD_BDR};border-radius:2px;overflow:hidden;}}
.timeline-bar-fill{{height:100%;border-radius:2px;transition:width 0.6s ease;}}

/* === GENRE PAGE === */
.genre-hero-badge{{display:inline-block;font-family:'Bebas Neue',sans-serif;font-size:64px;margin-bottom:8px;}}
.genre-carousel{{display:flex;flex-wrap:wrap;gap:14px;}}
.genre-pill-link{{display:inline-flex;align-items:center;gap:10px;padding:13px 20px;border-radius:4px;border:1px solid {CARD_BDR};background:{BG3};font-family:'Bebas Neue',sans-serif;font-size:14px;letter-spacing:1.5px;color:{TEXT2};text-decoration:none;transition:all 0.2s;}}
.genre-pill-link:hover,.genre-pill-link.active{{border-color:{ACC1};color:{TEXT};background:rgba(232,41,76,0.05);text-decoration:none;}}

/* === ABOUT PAGE === */
.about-cine-wrap{{background:{BG};}}
.about-banner{{position:relative;padding:64px 72px;background:{BG2};overflow:hidden;}}
.about-banner-bg{{position:absolute;inset:0;background:linear-gradient(135deg,{GLOW1},transparent 60%,{GLOW2});}}
.about-banner-title{{position:relative;z-index:2;font-family:'Bebas Neue',sans-serif;font-size:80px;letter-spacing:3px;color:{TEXT};line-height:0.9;margin-bottom:16px;}}
.about-banner-sub{{position:relative;z-index:2;font-family:'Crimson Text',serif;font-size:20px;font-style:italic;color:{TEXT2};line-height:1.6;max-width:560px;}}
.about-quote{{padding:40px 72px;background:{BG};border-top:1px solid {CARD_BDR};}}
.blockquote{{border-left:3px solid {ACC1};padding:16px 28px;font-family:'Crimson Text',serif;font-size:22px;font-style:italic;color:{TEXT2};line-height:1.7;}}
.about-stats-row{{display:flex;gap:0;}}
.about-stat{{flex:1;padding:32px;text-align:center;border-right:1px solid {CARD_BDR};}}
.about-stat:last-child{{border-right:none;}}
.about-stat-num{{font-family:'Bebas Neue',sans-serif;font-size:56px;line-height:1;letter-spacing:2px;}}
.about-stat-label{{font-size:9px;letter-spacing:3px;text-transform:uppercase;color:{TEXT3};margin-top:6px;}}
.about-content{{padding:48px 72px;background:{BG};}}
.about-body{{font-size:15px;color:{TEXT2};line-height:2.0;max-width:680px;}}
.tech-row{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-top:24px;}}
.tech-cin{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:24px 16px;text-align:center;position:relative;overflow:hidden;transition:all 0.25s;}}
.tech-cin:hover{{border-color:rgba(129,140,248,0.4);transform:translateY(-4px);}}
.tech-cin-ico{{font-size:32px;margin-bottom:12px;}}
.tech-cin-name{{font-family:'Bebas Neue',sans-serif;font-size:20px;letter-spacing:1.5px;color:{TEXT};margin-bottom:4px;}}
.tech-cin-desc{{font-size:10px;letter-spacing:2px;text-transform:uppercase;color:{TEXT3};}}
.team-wrap{{background:{BG2};padding:56px 72px;border-top:1px solid {CARD_BDR};}}
.team-grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:22px;margin-top:28px;}}
.team-cin{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:32px 24px;text-align:center;transition:all 0.25s;position:relative;overflow:hidden;}}
.team-cin:hover{{transform:translateY(-5px);box-shadow:0 16px 48px rgba(0,0,0,0.2);}}
.team-cin::before{{content:'';position:absolute;top:0;left:0;right:0;height:2px;}}
.team-cin:nth-child(1)::before{{background:linear-gradient(90deg,{ACC1},{ACC2});}}
.team-cin:nth-child(2)::before{{background:linear-gradient(90deg,{ACC5},{ACC4});}}
.team-cin:nth-child(3)::before{{background:linear-gradient(90deg,{ACC2},{ACC3});}}
.team-cin:nth-child(4)::before{{background:linear-gradient(90deg,{ACC4},{ACC5});}}
.team-cin-avatar{{width:72px;height:72px;border-radius:50%;margin:0 auto 16px;display:flex;align-items:center;justify-content:center;font-family:'Bebas Neue',sans-serif;font-size:28px;color:#fff;letter-spacing:1px;}}
.team-cin-name{{font-family:'Bebas Neue',sans-serif;font-size:22px;letter-spacing:2px;color:{TEXT};margin-bottom:4px;}}
.team-cin-role{{font-size:10px;letter-spacing:2px;text-transform:uppercase;color:{TEXT3};margin-bottom:10px;}}
.team-cin-desc{{font-family:'Crimson Text',serif;font-size:13px;font-style:italic;color:{TEXT2};line-height:1.6;}}

/* === FEEDBACK PAGE === */
.feedback-hero{{position:relative;padding:64px 72px 48px;background:{BG};overflow:hidden;}}
.feedback-hero-glow{{position:absolute;top:-40%;right:-5%;width:500px;height:500px;background:radial-gradient(ellipse,{GLOW2} 0%,transparent 65%);}}
.fb-form-wrap{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:36px;position:relative;overflow:hidden;}}
.fb-form-wrap::before{{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,{ACC1},{ACC2},{ACC3});}}
.fb-rating-row{{display:flex;gap:8px;margin-bottom:8px;}}
.fb-reviews-col{{padding-left:8px;}}
.fb-review-item{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:22px;margin-bottom:20px;position:relative;overflow:hidden;transition:all 0.2s;}}
.fb-review-item:hover{{border-color:rgba(232,41,76,0.25);transform:translateX(3px);}}
.fb-review-item::before{{content:'';position:absolute;left:0;top:0;bottom:0;width:2px;background:linear-gradient(180deg,{ACC1},{ACC2});}}
.fb-name{{font-family:'Bebas Neue',sans-serif;font-size:18px;letter-spacing:1px;color:{TEXT};}}
.fb-cat{{font-size:9px;letter-spacing:3px;text-transform:uppercase;font-weight:700;color:{ACC1};margin:4px 0;}}
.fb-text{{font-family:'Crimson Text',serif;font-size:15px;font-style:italic;color:{TEXT2};line-height:1.7;}}
.fb-stars{{color:{ACC3};font-size:14px;letter-spacing:3px;}}
.fb-time{{font-size:9px;letter-spacing:2px;text-transform:uppercase;color:{TEXT4};margin-top:10px;}}
.fb-stats-row{{display:flex;gap:18px;margin-bottom:32px;}}
.fb-stat-box{{flex:1;background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:22px;text-align:center;}}
.fb-stat-num{{font-family:'Bebas Neue',sans-serif;font-size:32px;color:{ACC3};letter-spacing:1px;}}
.fb-stat-label{{font-size:9px;letter-spacing:2px;text-transform:uppercase;color:{TEXT3};margin-top:2px;}}

/* === CONTACT PAGE === */
.contact-hero{{position:relative;padding:64px 72px 48px;background:{BG};overflow:hidden;}}
.contact-hero-bg{{position:absolute;inset:0;background:linear-gradient(135deg,{GLOW1},transparent 50%);}}
.contact-form-card{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:36px;position:relative;overflow:hidden;}}
.contact-form-card::before{{content:'';position:absolute;top:0;left:0;right:0;height:3px;background:linear-gradient(90deg,{ACC1},{ACC2},{ACC3},{ACC4},{ACC5});}}
.contact-info-card{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:28px;margin-bottom:16px;position:relative;overflow:hidden;}}
.contact-info-card::before{{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:{ACC5};}}
.contact-info-row{{display:flex;align-items:center;gap:16px;padding:18px 0;border-bottom:1px solid {CARD_BDR};}}
.contact-info-row:last-child{{border-bottom:none;}}
.contact-info-icon{{width:36px;height:36px;border-radius:6px;background:rgba(232,41,76,0.1);display:flex;align-items:center;justify-content:center;font-size:16px;flex-shrink:0;}}
.contact-info-label{{font-size:9px;letter-spacing:3px;text-transform:uppercase;color:{TEXT3};margin-bottom:2px;}}
.contact-info-val{{font-size:14px;color:{TEXT};font-weight:600;}}
.social-card{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:24px;}}
.social-grid{{display:grid;grid-template-columns:repeat(2,1fr);gap:14px;margin-top:16px;}}
.social-btn{{display:flex;align-items:center;gap:10px;padding:12px 14px;border-radius:4px;border:1px solid {CARD_BDR};background:{BG2};text-decoration:none!important;color:{TEXT2};font-size:12px;font-weight:700;letter-spacing:1px;text-transform:uppercase;transition:all 0.2s;}}
.social-btn:hover{{border-color:{ACC1};color:{TEXT};background:rgba(232,41,76,0.05);text-decoration:none!important;}}
.map-card{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;overflow:hidden;margin-top:16px;}}
.map-placeholder{{background:{BG2};height:120px;display:flex;align-items:center;justify-content:center;border-bottom:1px solid {CARD_BDR};font-size:32px;}}
.map-label{{padding:14px 16px;font-size:11px;color:{TEXT2};letter-spacing:1px;}}

/* === AUTH PAGES === */
.auth-cinema-wrap{{min-height:calc(100vh - 100px);background:{BG};display:flex;align-items:center;justify-content:center;padding:8px 20px 24px;position:relative;overflow:hidden;}}
.auth-bg-reel{{position:absolute;top:0;left:0;right:0;height:3px;background:linear-gradient(90deg,{ACC1},{ACC2},{ACC3},{ACC4},{ACC5});}}
.auth-bg-glow1{{position:absolute;top:-20%;left:-10%;width:500px;height:500px;background:radial-gradient(ellipse,{GLOW1} 0%,transparent 65%);pointer-events:none;}}
.auth-bg-glow2{{position:absolute;bottom:-20%;right:-10%;width:400px;height:400px;background:radial-gradient(ellipse,{GLOW2} 0%,transparent 65%);pointer-events:none;}}
.auth-card{{background:{BG3};border:1px solid {CARD_BDR};border-radius:8px;padding:36px 44px 40px;position:relative;overflow:hidden;max-width:480px;width:100%;box-shadow:0 32px 80px rgba(0,0,0,0.3);}}
.auth-card::before{{content:'';position:absolute;top:0;left:0;right:0;height:3px;background:linear-gradient(90deg,{ACC1},{ACC2},{ACC3});}}
.auth-logo{{font-family:'Bebas Neue',sans-serif;font-size:22px;letter-spacing:4px;background:linear-gradient(90deg,{ACC1},{ACC2});-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;text-align:center;margin-bottom:6px;}}
.auth-title{{font-family:'Bebas Neue',sans-serif;font-size:44px;letter-spacing:3px;color:{TEXT};text-align:center;line-height:1;margin-bottom:6px;}}
.auth-sub{{font-family:'Crimson Text',serif;font-size:16px;font-style:italic;color:{TEXT3};text-align:center;margin-bottom:32px;}}
.auth-divider{{display:flex;align-items:center;gap:14px;margin:20px 0;}}
.auth-divider-line{{flex:1;height:1px;background:{CARD_BDR};}}
.auth-divider-text{{font-size:10px;letter-spacing:2px;text-transform:uppercase;color:{TEXT4};}}
.auth-switch{{text-align:center;margin-top:20px;font-size:12px;color:{TEXT3};letter-spacing:1px;text-transform:uppercase;}}
.auth-feature-row{{display:flex;gap:16px;margin-bottom:28px;flex-wrap:wrap;}}
.auth-feature{{flex:1;min-width:100px;background:{BG2};border:1px solid {CARD_BDR};border-radius:4px;padding:12px;text-align:center;}}
.auth-feature-ico{{font-size:20px;margin-bottom:6px;}}
.auth-feature-label{{font-size:9px;letter-spacing:2px;text-transform:uppercase;color:{TEXT3};}}

/* === FOOTER === */
.footer{{background:{BG2};border-top:1px solid {CARD_BDR};padding:36px 72px;}}
.footer-top{{display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:24px;margin-bottom:24px;}}
.footer-logo{{font-family:'Bebas Neue',sans-serif;font-size:24px;letter-spacing:4px;background:linear-gradient(90deg,{ACC1},{ACC2});-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;}}
.footer-sub{{color:{TEXT3};font-size:10px;letter-spacing:1.5px;text-transform:uppercase;margin-top:4px;}}
.footer-genres{{display:flex;flex-wrap:wrap;gap:6px;align-items:center;}}
.footer-credit{{color:{TEXT3};font-size:10px;letter-spacing:1.5px;text-transform:uppercase;border-top:1px solid {CARD_BDR};padding-top:18px;text-align:center;}}

/* === PAGE DECORATIONS === */
.page-deco-wrap{{position:absolute;inset:0;overflow:hidden;pointer-events:none;z-index:1;}}
.deco-emoji{{position:absolute;font-size:clamp(18px,2.5vw,38px);opacity:0.10;user-select:none;animation:decoFloat var(--dur,8s) ease-in-out infinite;animation-delay:var(--delay,0s);}}
@keyframes decoFloat{{0%,100%{{transform:translateY(0) rotate(var(--rot,0deg))}}50%{{transform:translateY(-18px) rotate(calc(var(--rot,0deg) + 5deg))}}}}
.deco-ring{{position:absolute;border-radius:50%;border:1px solid {ACC1};opacity:0.06;}}
.deco-line{{position:absolute;background:linear-gradient(90deg,transparent,{ACC1},transparent);opacity:0.08;height:1px;}}
.deco-dot{{position:absolute;border-radius:50%;opacity:0.12;}}
.deco-frame{{position:absolute;border:1px solid {ACC1};opacity:0.05;border-radius:4px;}}
.auth-deco-wrap{{position:absolute;inset:0;overflow:hidden;pointer-events:none;z-index:0;}}
.auth-deco-emoji{{position:absolute;font-size:clamp(24px,3vw,52px);opacity:0.07;user-select:none;animation:decoFloat var(--dur,9s) ease-in-out infinite;animation-delay:var(--delay,0s);}}
.auth-deco-ring{{position:absolute;border-radius:50%;border:1px solid {ACC1};opacity:0.05;}}

/* === RECOMMENDATIONS === */
.reco-section{{margin-top:28px;}}
.reco-label{{font-size:10px;letter-spacing:5px;text-transform:uppercase;color:{ACC1};margin-bottom:16px;font-weight:700;display:flex;align-items:center;gap:10px;}}
.reco-label::after{{content:'';flex:1;height:1px;background:linear-gradient(90deg,rgba(232,41,76,0.4),transparent);}}
.reco-grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;}}
.reco-card{{background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;overflow:hidden;transition:all 0.25s;cursor:pointer;}}
.reco-card:hover{{border-color:rgba(232,41,76,0.35);transform:translateY(-4px);box-shadow:0 16px 40px rgba(0,0,0,0.22);}}
.reco-poster{{position:relative;width:100%;height:210px;overflow:hidden;}}
.reco-poster-img{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:center top;display:block;z-index:2;transition:transform 0.35s ease;}}
.reco-card:hover .reco-poster-img{{transform:scale(1.05);}}
.reco-poster-fallback{{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;z-index:1;}}
.reco-poster-emoji{{font-size:56px;position:relative;z-index:2;filter:drop-shadow(0 4px 12px rgba(0,0,0,0.4));}}
.reco-poster-overlay{{position:absolute;bottom:0;left:0;right:0;height:55%;background:linear-gradient(0deg,rgba(0,0,0,0.7) 0%,transparent 100%);z-index:3;pointer-events:none;}}
.reco-poster-score{{position:absolute;top:10px;right:10px;background:rgba(0,0,0,0.72);backdrop-filter:blur(6px);color:#fff;font-size:11px;font-weight:800;padding:4px 9px;border-radius:3px;letter-spacing:0.5px;z-index:4;border:1px solid rgba(255,255,255,0.15);}}
.reco-badge{{position:absolute;top:8px;right:8px;background:{ACC1};color:#fff;font-size:10px;font-weight:800;padding:3px 7px;border-radius:2px;}}
.reco-body{{padding:14px 16px;}}
.reco-title{{font-family:'Bebas Neue',sans-serif;font-size:16px;letter-spacing:1px;color:{TEXT};margin-bottom:2px;}}
.reco-year{{font-size:10px;color:{TEXT3};letter-spacing:1px;text-transform:uppercase;margin-bottom:6px;}}
.reco-why{{font-family:'Crimson Text',serif;font-size:13px;font-style:italic;color:{TEXT2};line-height:1.5;}}
.reco-genre-tag{{display:inline-block;border:1px solid rgba(232,41,76,0.35);border-radius:2px;color:{ACC1};font-size:9px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;padding:2px 7px;margin-top:8px;}}

/* === RESPONSIVE === */
@media (max-width: 1100px){{
  .nb{{padding:14px 24px;height:auto;align-items:flex-start;gap:12px;flex-wrap:wrap;}}
  .nb-links{{order:3;flex-basis:100%;flex-wrap:wrap;gap:4px;}}
  .nb-auth{{margin-left:0;}}
  .hero-video-frame{{flex-direction:column;align-items:flex-start;min-height:auto;}}
  .hero-content,.trailers-section,.analyzer-section,.showcase-section,.about-banner,.about-quote,.about-content,.team-wrap,.feedback-hero,.contact-hero,.footer{{padding-left:24px;padding-right:24px;}}
  .hero-content{{padding-top:48px;padding-bottom:16px;}}
  .posters-panel{{width:100%;min-height:420px;padding:10px 0 34px;}}
  .showcase-shell,.trailers-grid,.reco-grid,.team-grid,.tech-row{{grid-template-columns:1fr;}}
  .showcase-grid{{grid-template-columns:repeat(2,1fr);}}
  .analyze-main{{padding-left:24px;padding-right:24px;}}
}}
@media (max-width: 768px){{
  .filmstrip{{height:30px;}}
  .hero-title{{font-size:64px;}}
  .cine-page-title,.about-banner-title{{font-size:58px!important;}}
  .hero-sub,.cine-page-sub,.pulse-copy{{font-size:18px;}}
  .hero-stats{{gap:18px;flex-wrap:wrap;}}
  .section-title,.sec-title{{font-size:38px;}}
  .showcase-grid,.genre-grid,.reco-grid,.social-grid,.team-grid,.tech-row{{grid-template-columns:1fr;}}
  .posters-panel{{display:none;}}
  .trailers-grid{{grid-template-columns:1fr;}}
  .footer-top,.about-stats-row,.fb-stats-row{{flex-direction:column;}}
  .about-stat{{border-right:none;border-bottom:1px solid {CARD_BDR};}}
  .about-stat:last-child{{border-bottom:none;}}
  .auth-card{{padding:28px 22px 32px;}}
}}
</style>
""", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────────────────
# MODEL + RULE-BASED FALLBACK
# ──────────────────────────────────────────────────────────────────────────────
MODEL_DIR = "sentiment_model"

@st.cache_resource(show_spinner=False)
def load_model():
    if not TORCH_AVAILABLE or not os.path.exists(MODEL_DIR):
        return None, None
    try:
        tok = DistilBertTokenizer.from_pretrained(MODEL_DIR)
        mdl = DistilBertForSequenceClassification.from_pretrained(MODEL_DIR)
        mdl.eval()
        return tok, mdl
    except Exception:
        return None, None

POSITIVE_WORDS = [
    "amazing","brilliant","excellent","outstanding","superb","fantastic","wonderful",
    "great","good","beautiful","masterpiece","breathtaking","stunning","incredible",
    "love","loved","enjoy","enjoyed","perfect","best","top","recommend","awesome",
    "exceptional","remarkable","moving","touching","emotional","powerful","riveting",
    "captivating","compelling","engaging","entertaining","thrilling","exciting",
    "hilarious","funny","heartwarming","uplifting","inspiring","genius","innovative",
    "fresh","original","unique","memorable","classic","timeless","epic","spectacular",
    "impressive","flawless","terrific","magnificent","delightful","charming",
    "enchanting","mesmerizing","gripping","must watch","5 star","five star","10/10",
    "worth it","solid","decent","nice","well done","beautifully","extraordinary",
    "fascinating","thought provoking","thought-provoking","visually","stunning",
]
NEGATIVE_WORDS = [
    "terrible","awful","horrible","dreadful","boring","waste","bad","worst",
    "disappointing","disappoints","disappointed","mediocre","poor","weak","slow",
    "predictable","cliche","generic","forgettable","unwatchable","nonsense",
    "ridiculous","laughable","pathetic","atrocious","abysmal","trash","garbage",
    "rubbish","flop","fail","failed","failure","hollow","shallow","incoherent",
    "confusing","mess","disaster","disastrous","overlong","tedious","dull","flat",
    "bland","lifeless","unconvincing","unrealistic","forced","contrived","sloppy",
    "amateurish","cringe","skip","avoid","overhyped","overrated","1 star","one star",
    "0/10","not worth","waste of time","bored","terrible acting","bad script",
    "poor writing","no plot","makes no sense","doesn't make sense","fell asleep",
]

def rule_based_sentiment(text: str):
    lower = text.lower()
    pos = sum(1 for w in POSITIVE_WORDS if w in lower)
    neg = sum(1 for w in NEGATIVE_WORDS if w in lower)
    total = pos + neg
    if total == 0:
        return "POSITIVE", 57.0
    pos_ratio = pos / total
    if pos_ratio >= 0.5:
        conf = 55 + min(pos_ratio * 42, 42)
        return "POSITIVE", round(conf, 1)
    else:
        neg_ratio = 1 - pos_ratio
        conf = 55 + min(neg_ratio * 42, 42)
        return "NEGATIVE", round(conf, 1)

def extract_keywords(text: str, label: str):
    lower = text.lower()
    if label == "POSITIVE":
        return [w for w in POSITIVE_WORDS if w in lower][:6], []
    else:
        return [], [w for w in NEGATIVE_WORDS if w in lower][:6]

def analyze(text: str):
    tok, mdl = load_model()
    if tok and mdl:
        try:
            inputs = tok(text, return_tensors="pt", truncation=True, max_length=512, padding=True)
            with torch.no_grad():
                logits = mdl(**inputs).logits
            probs = F.softmax(logits, dim=1)[0]
            label = "POSITIVE" if probs[1] > probs[0] else "NEGATIVE"
            conf = float(probs[1]) if label == "POSITIVE" else float(probs[0])
            return label, round(conf * 100, 1)
        except Exception:
            pass
    return rule_based_sentiment(text)

# ──────────────────────────────────────────────────────────────────────────────
# RECOMMENDATIONS DATABASE
# ──────────────────────────────────────────────────────────────────────────────
GENRE_KEYWORDS_MAP = {
    "Thriller":  ["thriller","suspense","tension","tense","twist","psychological","dark","sinister","paranoia","dread","chase","spy","hitman","crime","kidnap","serial","murder","conspiracy"],
    "Romance":   ["love","romantic","romance","heart","relationship","couple","kiss","wedding","passion","affection","longing","soulmate","sweetheart","attachment","feelings","chemistry","date"],
    "Comedy":    ["funny","hilarious","laugh","comedy","humor","witty","amusing","joke","ridiculous","absurd","slapstick","quirky","lighthearted","entertaining","charming","fun","silly"],
    "Horror":    ["scary","horror","fear","terrifying","creepy","haunting","dread","ghost","monster","nightmare","chilling","disturbing","gore","demon","paranormal","frightening","eerie"],
    "Action":    ["action","intense","explosion","fight","chase","adrenaline","spectacular","fast","stunt","combat","battle","hero","warrior","guns","war","adventure","exciting"],
    "Sci-Fi":    ["sci-fi","scifi","futuristic","space","technology","alien","dystopian","future","robot","ai","time travel","galaxy","planet","quantum","virtual","cyberpunk","android"],
    "Drama":     ["drama","emotional","moving","powerful","deep","touching","human","raw","tears","heartbreaking","devastating","profound","realistic","character","story","bittersweet"],
    "Mystery":   ["mystery","cryptic","puzzle","clues","detective","investigation","whodunit","secrets","hidden","unsolved","plot","reveal","noir","clue","suspicion","deduction"],
}

RECO_DB = {
    "Thriller": [
        {"title":"Gone Girl","year":"2014","score":"8.1","genre":"Thriller","why":"Calculated psychological tension","emoji":"🔪","img":"https://upload.wikimedia.org/wikipedia/en/7/7d/Gone_Girl_Poster.jpg"},
        {"title":"Prisoners","year":"2013","score":"8.1","genre":"Thriller","why":"Relentlessly gripping & dark","emoji":"🔪","img":"https://upload.wikimedia.org/wikipedia/en/9/90/Prisoners_%28film%29.jpg"},
        {"title":"Se7en","year":"1995","score":"8.6","genre":"Thriller","why":"A dark masterclass in dread","emoji":"🔪","img":"https://upload.wikimedia.org/wikipedia/en/6/68/Seven_%28movie%29_poster.jpg"},
    ],
    "Romance": [
        {"title":"La La Land","year":"2016","score":"8.0","genre":"Romance","why":"Bittersweet & visually magical","emoji":"❤️","img":"https://upload.wikimedia.org/wikipedia/en/a/ab/La_La_Land_%28film%29.png"},
        {"title":"Before Sunrise","year":"1995","score":"8.1","genre":"Romance","why":"Intimate, timeless & real","emoji":"❤️","img":"https://upload.wikimedia.org/wikipedia/en/c/cc/Before_Sunrise_poster.jpg"},
        {"title":"Eternal Sunshine","year":"2004","score":"8.3","genre":"Romance","why":"Painfully original & heartfelt","emoji":"❤️","img":"https://upload.wikimedia.org/wikipedia/en/8/81/Eternal_Sunshine_of_the_Spotless_Mind.png"},
    ],
    "Comedy": [
        {"title":"The Grand Budapest Hotel","year":"2014","score":"8.1","genre":"Comedy","why":"Wes Anderson at his quirkiest","emoji":"😂","img":"https://upload.wikimedia.org/wikipedia/en/1/1c/The_Grand_Budapest_Hotel.png"},
        {"title":"Knives Out","year":"2019","score":"7.9","genre":"Comedy","why":"Sharp, witty & wildly fun","emoji":"😂","img":"https://upload.wikimedia.org/wikipedia/en/e/e9/Knives_Out_poster.jpeg"},
        {"title":"Superbad","year":"2007","score":"7.6","genre":"Comedy","why":"Hilariously real teen comedy","emoji":"😂","img":"https://upload.wikimedia.org/wikipedia/en/3/3a/Superbad_Poster.png"},
    ],
    "Horror": [
        {"title":"Hereditary","year":"2018","score":"7.3","genre":"Horror","why":"Deeply unsettling family horror","emoji":"👻","img":"https://upload.wikimedia.org/wikipedia/en/5/5c/Hereditary_%28film%29.png"},
        {"title":"Get Out","year":"2017","score":"7.7","genre":"Horror","why":"Socially sharp & terrifying","emoji":"👻","img":"https://upload.wikimedia.org/wikipedia/en/a/aa/Get_Out_poster.png"},
        {"title":"A Quiet Place","year":"2018","score":"7.5","genre":"Horror","why":"Inventive & edge-of-seat tense","emoji":"👻","img":"https://upload.wikimedia.org/wikipedia/en/5/53/A_Quiet_Place_film_poster.png"},
    ],
    "Action": [
        {"title":"Mad Max: Fury Road","year":"2015","score":"8.1","genre":"Action","why":"Non-stop visceral spectacle","emoji":"🦸","img":"https://upload.wikimedia.org/wikipedia/en/6/6e/Mad_Max_Fury_Road.jpg"},
        {"title":"John Wick","year":"2014","score":"7.4","genre":"Action","why":"Slick, stylish & relentless","emoji":"🦸","img":"https://upload.wikimedia.org/wikipedia/en/9/98/John_Wick_TeaserPoster.jpg"},
        {"title":"Top Gun: Maverick","year":"2022","score":"8.3","genre":"Action","why":"Breathtaking & emotionally rich","emoji":"🦸","img":"https://upload.wikimedia.org/wikipedia/en/1/13/Top_Gun_Maverick_Poster.jpg"},
    ],
    "Sci-Fi": [
        {"title":"Arrival","year":"2016","score":"7.9","genre":"Sci-Fi","why":"Cerebral & profoundly moving","emoji":"🚀","img":"https://upload.wikimedia.org/wikipedia/en/4/45/Arrival_%28film%29_poster.jpg"},
        {"title":"Blade Runner 2049","year":"2017","score":"8.0","genre":"Sci-Fi","why":"Stunning & philosophically deep","emoji":"🚀","img":"https://upload.wikimedia.org/wikipedia/en/9/9b/Blade_Runner_2049_poster.png"},
        {"title":"Ex Machina","year":"2014","score":"7.7","genre":"Sci-Fi","why":"Intimate AI thriller & chilling","emoji":"🚀","img":"https://upload.wikimedia.org/wikipedia/en/b/b0/Ex_Machina_%28film%29_poster.jpg"},
    ],
    "Drama": [
        {"title":"Parasite","year":"2019","score":"8.5","genre":"Drama","why":"Biting class satire & genius","emoji":"🎭","img":"https://upload.wikimedia.org/wikipedia/en/5/53/Parasite_%282019_film%29.png"},
        {"title":"Moonlight","year":"2016","score":"7.4","genre":"Drama","why":"Raw, tender & unforgettable","emoji":"🎭","img":"https://upload.wikimedia.org/wikipedia/en/9/9b/Moonlight_2016_film_poster.jpg"},
        {"title":"Whiplash","year":"2014","score":"8.5","genre":"Drama","why":"Ferociously intense & gripping","emoji":"🎭","img":"https://upload.wikimedia.org/wikipedia/en/4/42/Whiplash_%282013_film%29_poster.jpg"},
    ],
    "Mystery": [
        {"title":"Knives Out","year":"2019","score":"7.9","genre":"Mystery","why":"Witty & brilliantly plotted","emoji":"🧩","img":"https://upload.wikimedia.org/wikipedia/en/e/e9/Knives_Out_poster.jpeg"},
        {"title":"Memento","year":"2000","score":"8.4","genre":"Mystery","why":"Mind-bending narrative genius","emoji":"🧩","img":"https://upload.wikimedia.org/wikipedia/en/3/3b/Memento_film_poster.jpg"},
        {"title":"Zodiac","year":"2007","score":"7.7","genre":"Mystery","why":"Obsessive true-crime masterpiece","emoji":"🧩","img":"https://upload.wikimedia.org/wikipedia/en/b/b8/Zodiac_%28film%29.jpg"},
    ],
}

POSITIVE_FALLBACK = [
    {"title":"Inception","year":"2010","score":"8.8","genre":"Sci-Fi","why":"Layered, visionary & thrilling","emoji":"🎬","img":"https://upload.wikimedia.org/wikipedia/en/2/2e/Inception_%282010%29_theatrical_poster.jpg"},
    {"title":"The Shawshank Redemption","year":"1994","score":"9.3","genre":"Drama","why":"Timeless story of hope","emoji":"🎬","img":"https://upload.wikimedia.org/wikipedia/en/8/81/ShawshankRedemptionMoviePoster.jpg"},
    {"title":"Interstellar","year":"2014","score":"8.6","genre":"Sci-Fi","why":"Visually spectacular & emotional","emoji":"🎬","img":"https://upload.wikimedia.org/wikipedia/en/b/bc/Interstellar_film_poster.jpg"},
]
NEGATIVE_FALLBACK = [
    {"title":"The Godfather","year":"1972","score":"9.2","genre":"Drama","why":"The gold standard — try it","emoji":"🎬","img":"https://upload.wikimedia.org/wikipedia/en/1/1c/Godfather_ver1.jpg"},
    {"title":"Pulp Fiction","year":"1994","score":"8.9","genre":"Drama","why":"Maybe this will restore faith","emoji":"🎬","img":"https://upload.wikimedia.org/wikipedia/en/3/3b/Pulp_Fiction_%281994%29_poster.jpg"},
    {"title":"Spirited Away","year":"2001","score":"8.6","genre":"Sci-Fi","why":"Pure cinematic magic","emoji":"🎬","img":"https://upload.wikimedia.org/wikipedia/en/d/db/Spirited_Away_Japanese_poster.png"},
]

def detect_genre(text: str) -> str | None:
    lower = text.lower()
    scores = {}
    for genre, kws in GENRE_KEYWORDS_MAP.items():
        scores[genre] = sum(1 for kw in kws if kw in lower)
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else None

GENRE_GRADIENTS = {
    "Thriller":  ("135deg, #1a0508 0%, #3d0010 50%, #1a0a0a 100%", "#e8294c"),
    "Romance":   ("135deg, #0f0515 0%, #2d0a30 50%, #150520 100%", "#ec4899"),
    "Comedy":    ("135deg, #0f0d00 0%, #302500 50%, #1a1500 100%", "#facc15"),
    "Horror":    ("135deg, #04000f 0%, #0d0025 50%, #080010 100%", "#818cf8"),
    "Action":    ("135deg, #100500 0%, #2d1200 50%, #180a00 100%", "#f97316"),
    "Sci-Fi":    ("135deg, #00080f 0%, #001828 50%, #001015 100%", "#22d3a5"),
    "Drama":     ("135deg, #020800 0%, #0a1f00 50%, #061000 100%", "#4ade80"),
    "Mystery":   ("135deg, #020208 0%, #0a0820 50%, #040210 100%", "#a78bfa"),
}
DEFAULT_GRADIENT = ("135deg, #08080f 0%, #12101e 50%, #08080f 100%", "#818cf8")

def show_recommendations(label: str, text: str, genre_hint: str = None):
    import streamlit.components.v1 as components
    genre = genre_hint or detect_genre(text)
    movies = RECO_DB.get(genre, POSITIVE_FALLBACK if label == "POSITIVE" else NEGATIVE_FALLBACK)
    heading = (
        f"SINCE YOU LIKED THAT · MORE {genre.upper() if genre else 'GREAT'} PICKS"
        if label == "POSITIVE"
        else f"DISAPPOINTED? · TRY THESE {genre.upper() if genre else 'CLASSICS'} INSTEAD"
    )

    cards_html = ""
    for m in movies[:3]:
        grad, accent = GENRE_GRADIENTS.get(m["genre"], DEFAULT_GRADIENT)
        img_src = fetch_poster_b64(m["img"])
        img_tag = (
            f'<img class="rp-img" src="{img_src}" alt="{m["title"]}"/>'
            if img_src else ""
        )
        cards_html += f"""
        <div class="rc">
          <div class="rp" style="background:linear-gradient({grad})">
            {img_tag}
            <div class="rp-fb">{m['emoji']}</div>
            <div class="rp-ov"></div>
            <div class="rp-sc">⭐ {m['score']}</div>
          </div>
          <div class="rb">
            <div class="rt">{m['title']}</div>
            <div class="ry">{m['year']}</div>
            <div class="rw">{m['why']}</div>
            <span class="rg" style="border-color:{accent};color:{accent};">{m['genre']}</span>
          </div>
        </div>"""

    is_dark = "1" if dark else "0"
    bg3   = BG3;   text_c = TEXT;   text2 = TEXT2;   text3 = TEXT3
    bdr   = CARD_BDR;  acc1 = ACC1

    html = f"""<!DOCTYPE html><html><head>
<link href="https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Montserrat:wght@400;600;700&family=Crimson+Text:ital@0;1&display=swap" rel="stylesheet">
<style>
*{{box-sizing:border-box;margin:0;padding:0;}}
body{{background:transparent;font-family:'Montserrat',sans-serif;padding:4px 0 8px;}}
.rl{{font-size:10px;letter-spacing:5px;text-transform:uppercase;color:{acc1};margin-bottom:12px;font-weight:700;display:flex;align-items:center;gap:10px;}}
.rl::after{{content:'';flex:1;height:1px;background:linear-gradient(90deg,rgba(232,41,76,0.4),transparent);}}
.rh{{font-family:'Crimson Text',serif;font-size:14px;font-style:italic;color:{text2};margin-bottom:16px;}}
.rg-wrap{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;}}
.rc{{background:{bg3};border:1px solid {bdr};border-radius:6px;overflow:hidden;transition:transform 0.25s,border-color 0.25s;}}
.rc:hover{{transform:translateY(-4px);border-color:rgba(232,41,76,0.4);box-shadow:0 12px 32px rgba(0,0,0,0.2);}}
.rp{{position:relative;width:100%;height:200px;overflow:hidden;display:flex;align-items:center;justify-content:center;}}
.rp-img{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:center top;z-index:2;display:block;}}
.rp-fb{{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-size:52px;z-index:1;}}
.rp-ov{{position:absolute;bottom:0;left:0;right:0;height:50%;background:linear-gradient(0deg,rgba(0,0,0,0.65) 0%,transparent 100%);z-index:3;pointer-events:none;}}
.rp-sc{{position:absolute;top:9px;right:9px;background:rgba(0,0,0,0.7);color:#fff;font-size:11px;font-weight:800;padding:3px 8px;border-radius:3px;z-index:4;letter-spacing:0.5px;border:1px solid rgba(255,255,255,0.12);}}
.rb{{padding:14px 16px;}}
.rt{{font-family:'Bebas Neue',sans-serif;font-size:17px;letter-spacing:1px;color:{text_c};margin-bottom:2px;}}
.ry{{font-size:10px;color:{text3};letter-spacing:1px;text-transform:uppercase;margin-bottom:6px;}}
.rw{{font-family:'Crimson Text',serif;font-size:13px;font-style:italic;color:{text2};line-height:1.55;margin-bottom:8px;}}
.rg{{display:inline-block;border:1px solid;border-radius:2px;font-size:9px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;padding:2px 7px;}}
</style></head><body>
<div class="rl">🎬 RECOMMENDED FOR YOU</div>
<div class="rh">{heading}</div>
<div class="rg-wrap">{cards_html}</div>
</body></html>"""

    components.html(html, height=420, scrolling=False)

def show_result(label, conf, text=""):
    is_pos = label == "POSITIVE"
    emoji = "🎉" if is_pos else "💔"
    color = ACC4 if is_pos else ACC1
    cls = "result-pos" if is_pos else "result-neg"
    pos_kws, neg_kws = extract_keywords(text, label)
    kw_html = "".join(f'<span class="kw-pos">{kw}</span>' for kw in pos_kws)
    kw_html += "".join(f'<span class="kw-neg">{kw}</span>' for kw in neg_kws)
    words = len(text.split()); chars = len(text)
    detail_extra = f'<div class="result-keywords">{kw_html}</div>' if kw_html else ""
    st.markdown(f"""
    <div class="result-wrap {cls}">
      <div class="result-emoji">{emoji}</div>
      <div class="result-label" style="color:{color};">{label}</div>
      <div class="result-bar-wrap">
        <div class="result-bar" style="width:{conf}%;background:{color};"></div>
      </div>
      <div class="conf-label">Confidence: {conf}%</div>
      <div class="result-detail">
        📝 {words} words &nbsp;·&nbsp; {chars} characters
        {detail_extra}
      </div>
    </div>""", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────────────────
# NAVBAR
# ──────────────────────────────────────────────────────────────────────────────
def nav_link(label, page):
    is_act = " act" if cur_page == page else ""
    return f'<a class="nb-link{is_act}" href="?page={page.replace(" ", "+")}">{label}</a>'

genres = [
    ("🔪","Thriller","Dark"),("❤️","Romance","Warm"),("😂","Comedy","Funny"),("👻","Horror","Scary"),
    ("🦸","Action","Intense"),("🚀","Sci-Fi","Futuristic"),("🎭","Drama","Deep"),("🧩","Mystery","Cryptic"),
]
genre_dd = "".join(
    f'<a class="dd-item" href="?page=Genre&genre={g[0]}{g[1]}"><span class="dd-ico">{g[0]}</span>{g[1]}</a>'
    for g in genres
)
toggle_icon = "🌙" if not st.session_state.dark_mode else "☀️"
auth_html = (
    f'<span class="nb-badge">🎬 {st.session_state.username}</span><a class="nb-login" href="?page=__logout__">Sign Out</a>'
    if st.session_state.logged_in else
    f'<a class="nb-login" href="?page=Login">Sign In</a><a class="nb-signup" href="?page=Signup">Join Now</a>'
)
films = ["THE GODFATHER","INCEPTION","PARASITE","INTERSTELLAR","PULP FICTION",
         "DARK KNIGHT","SCHINDLER'S LIST","CITY OF GOD","SPIRITED AWAY","GOODFELLAS",
         "WHIPLASH","BLADE RUNNER 2049","ARRIVAL","THE REVENANT","MAD MAX: FURY ROAD"]
ticker = "".join(f'<span class="filmstrip-item">{f}</span><span class="filmstrip-dot">◆</span>' for f in films*4)

st.markdown(f"""
<nav class="nb">
  <a class="nb-logo" href="?page=Home">🎬 FLICKFEEL</a>
  <div class="nb-links">
    {nav_link("HOME","Home")}
    {nav_link("ANALYZE","Analyze")}
    {nav_link("HISTORY","History")}
    <div class="dd">
      <div class="dd-btn {'act' if cur_page=='Genre' else ''}">GENRES <span class="dd-arrow">▾</span></div>
      <div class="dd-panel"><div class="dd-panel-inner">{genre_dd}</div></div>
    </div>
    {nav_link("ABOUT","About")}
    {nav_link("FEEDBACK","Feedback")}
    {nav_link("CONTACT","Contact Us")}
  </div>
  <div class="nb-auth">
    <a class="nb-toggle" href="?page=__toggle__&from={cur_page.replace(' ', '+')}" title="Toggle theme">{toggle_icon}</a>
    {auth_html}
  </div>
</nav>
<div class="filmstrip"><div class="filmstrip-track">{ticker}</div></div>
<script>
(function(){{
  function killGaps(){{
    var all = document.querySelectorAll(
      '[data-testid="stVerticalBlock"], [data-testid="stVerticalBlockSeparator"], ' +
      '.stMainBlockContainer, .block-container, ' +
      '[data-testid="stAppViewBlockContainer"], section[data-testid="stMain"] > div'
    );
    all.forEach(function(el){{
      el.style.setProperty('padding','0','important');
      el.style.setProperty('margin','0','important');
      el.style.setProperty('gap','0','important');
    }});
    document.querySelectorAll('.element-container, [data-testid="element-container"]').forEach(function(el){{
      el.style.setProperty('margin','0','important');
      el.style.setProperty('padding','0','important');
    }});
  }}
  killGaps();
  new MutationObserver(killGaps).observe(document.body,{{childList:true,subtree:true}});
}})();
</script>
""", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────────────────
# HOME
# ──────────────────────────────────────────────────────────────────────────────
if cur_page == "Home":
    poster_data = [
        ("https://upload.wikimedia.org/wikipedia/en/1/1c/Godfather_ver1.jpg","The Godfather","1972","9.2","p1"),
        ("https://image.tmdb.org/t/p/w342/ljsZTbVsrQSqZgWeep2B1QiDKuh.jpg","Inception","2010","8.8","p2"),
        ("https://image.tmdb.org/t/p/w342/7IiTTgloJzvGI1TAYymCfbfl3vT.jpg","Parasite","2019","8.5","p3"),
        ("https://image.tmdb.org/t/p/w342/gEU2QniE6E77NI6lCU6MxlNBvIx.jpg","Interstellar","2014","8.6","p4"),
        ("https://image.tmdb.org/t/p/w342/d5iIlFn5s0ImszYzBPb8JPIfbXD.jpg","Pulp Fiction","1994","8.9","p5"),
        ("https://image.tmdb.org/t/p/w342/qJ2tW6WMUDux911r6m7haRef0WH.jpg","The Dark Knight","2008","9.0","p6"),
    ]
    posters_html = "".join(f"""<div class="poster {cls}"><img src="{img}" alt="{title}" onerror="this.style.background='#333'"/>
        <div class="poster-score">{score}</div><div class="poster-overlay"><div class="poster-title">{title}</div><div class="poster-year">{year}</div></div></div>"""
        for img,title,year,score,cls in poster_data)

    st.markdown(f"""
    <div class="hero-wrap"><div class="hero-video-frame">
      <div class="hero-spotlight"></div><div class="hero-spotlight2"></div>
      <div class="hero-content">
        <div class="hero-eyebrow">AI-POWERED SENTIMENT ENGINE</div>
        <div class="hero-chip-row">
          <span class="hero-chip">🎞️ DistilBERT-Powered</span>
          <span class="hero-chip">⚡ Instant Reads</span>
          <span class="hero-chip">🍿 Recommendation Layer</span>
        </div>
        <div class="hero-title">FEEL THE<br><span class="red">FILM.</span></div>
        <div class="hero-sub">Turn plain review text into a full cinema moodboard: sentiment, confidence, keyword signals, and what to watch next.</div>
        <div class="hero-cta">
          <a class="btn-primary" href="?page=Analyze">▶ ANALYZE A REVIEW</a>
          <a class="btn-secondary" href="?page=About">HOW IT WORKS →</a>
        </div>
        <div class="hero-stats">
          <div><div class="hero-stat-val">50K</div><div class="hero-stat-lbl">IMDb Reviews</div></div>
          <div><div class="hero-stat-val">93%</div><div class="hero-stat-lbl">Accuracy</div></div>
          <div><div class="hero-stat-val">8</div><div class="hero-stat-lbl">Genres</div></div>
        </div>
        <div class="hero-note">Built like a streaming-platform landing page instead of a plain demo, so the analysis feels cinematic from the first click.</div>
      </div>
      <div class="posters-panel"><div class="poster-grid">{posters_html}</div></div>
    </div></div>""", unsafe_allow_html=True)

    # Trailers
    trailers = [
        ("https://www.youtube.com/embed/UaVTIH8mujA","Oppenheimer","2023","Biography · Drama"),
        ("https://www.youtube.com/embed/d9MyW72ELq0","Dune: Part Two","2024","Sci-Fi · Epic"),
        ("https://www.youtube.com/embed/JfVOs4VSpmA","Gladiator II","2024","Action · Drama"),
    ]
    trailer_cards = "".join(f"""<div class="trailer-card">
      <div class="trailer-thumb"><iframe src="{url}?rel=0&modestbranding=1" allowfullscreen loading="lazy"></iframe></div>
      <div class="trailer-info"><div class="trailer-title">{title}</div><div class="trailer-meta">{year}</div><span class="trailer-genre">{genre}</span></div>
    </div>""" for url,title,year,genre in trailers)
    st.markdown(f'<div class="trailers-section"><div class="section-label">NOW PLAYING</div><div class="section-title">HOT TRAILERS</div><div class="trailers-grid">{trailer_cards}</div></div>', unsafe_allow_html=True)

    # Quick analyzer
    st.markdown(f'<div class="analyzer-section"><div class="section-label">TRY IT NOW</div><div class="section-title">ANALYZE A REVIEW</div></div>', unsafe_allow_html=True)
    st.markdown(f'<div style="padding:0 72px 72px;background:{BG2};">', unsafe_allow_html=True)
    st.markdown('<div class="analyzer-card">', unsafe_allow_html=True)
    review_text = st.text_area("", placeholder="Paste any movie review here — the AI will instantly detect its sentiment...", height=130, key="home_ta", label_visibility="collapsed")
    if review_text:
        st.markdown(f'<div class="char-counter">{len(review_text)} chars · {len(review_text.split())} words</div>', unsafe_allow_html=True)
    col_b, _ = st.columns([1, 5])
    with col_b:
        analyze_clicked = st.button("⚡ ANALYZE", use_container_width=True, key="home_btn")
    st.markdown('</div>', unsafe_allow_html=True)
    if analyze_clicked:
        if review_text.strip():
            with st.spinner("🎬 Analyzing sentiment..."):
                label, conf = analyze(review_text)
            show_result(label, conf, review_text)
            show_recommendations(label, review_text)
            st.session_state.review_history.append({"text": review_text[:120]+("..." if len(review_text)>120 else ""),"label":label,"conf":conf,"time":datetime.now().strftime("%b %d, %Y %I:%M %p")})
        else:
            st.warning("⚠️ Please enter a review to analyze.")
    st.markdown('</div>', unsafe_allow_html=True)

    st.markdown(f"""
    <div class="showcase-section">
      <div class="section-label">WHY IT POPS</div>
      <div class="section-title">A BETTER FIRST IMPRESSION</div>
      <div class="showcase-shell">
        <div class="showcase-grid">
          <div class="showcase-card">
            <div class="showcase-kicker">Sentiment Read</div>
            <div class="showcase-value">Live Confidence</div>
            <div class="showcase-copy">Every review gets a verdict with a confidence bar and keyword trace, so the result feels alive instead of binary.</div>
          </div>
          <div class="showcase-card">
            <div class="showcase-kicker">Genre Lens</div>
            <div class="showcase-value">Mood By Category</div>
            <div class="showcase-copy">Jump from drama to horror to sci-fi and keep the same cinematic visual language across each mood.</div>
          </div>
          <div class="showcase-card">
            <div class="showcase-kicker">Next Watch</div>
            <div class="showcase-value">Smart Picks</div>
            <div class="showcase-copy">Positive reviews surface similar gems, while negative ones nudge users toward stronger alternatives.</div>
          </div>
        </div>
        <div class="pulse-panel">
          <div class="pulse-title">MORE THAN A MODEL OUTPUT</div>
          <div class="pulse-copy">FlickFeel now feels closer to a modern entertainment product: layered hero, stronger story beats, richer cards, and cleaner mobile behavior.</div>
          <div class="pulse-list">
            <div class="pulse-item">
              <div class="pulse-icon">🎨</div>
              <div><div class="pulse-item-title">Sharper Visual Rhythm</div><div class="pulse-item-copy">Bigger hierarchy, rounded glass panels, and softer gradients make the landing page feel less blocky.</div></div>
            </div>
            <div class="pulse-item">
              <div class="pulse-icon">📱</div>
              <div><div class="pulse-item-title">Mobile-Friendly Layout</div><div class="pulse-item-copy">The navbar, hero, grids, and footer now collapse more gracefully instead of crowding small screens.</div></div>
            </div>
            <div class="pulse-item">
              <div class="pulse-icon">✨</div>
              <div><div class="pulse-item-title">Smoother Interactions</div><div class="pulse-item-copy">Example review presets can now flow directly into the analyzer, which makes the app easier to try instantly.</div></div>
            </div>
          </div>
        </div>
      </div>
    </div>""", unsafe_allow_html=True)

    # Genre grid
    genre_cards_html = "".join(
        f'<a class="genre-card" href="?page=Genre&genre={g[0]}{g[1]}">'
        f'<div class="genre-ico">{g[0]}</div>'
        f'<div class="genre-name">{g[1]}</div>'
        f'<div class="genre-count">{g[2]} VIBES</div></a>'
        for g in genres
    )
    st.markdown(f"""
    <div class="genre-section">
      <div class="section-label">EXPLORE</div>
      <div class="section-title">BROWSE BY GENRE</div>
      <div class="genre-grid">{genre_cards_html}</div>
    </div>""", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────────────────
# ANALYZE PAGE — cinematic redesign
# ──────────────────────────────────────────────────────────────────────────────
elif cur_page == "Analyze":
    st.markdown(f"""
    <div class="cine-hero">
      <div class="cine-hero-bg"></div>
      <div class="cine-hero-reel"></div>
      <div class="cine-hero-reel2"></div>
      <div class="cine-hero-glow"></div>
      <div class="page-deco-wrap">
        <span class="deco-emoji" style="top:8%;left:2%;--dur:7s;--delay:0s;--rot:-12deg;">⚡</span>
        <span class="deco-emoji" style="top:60%;left:1%;--dur:9s;--delay:1s;--rot:8deg;">🎬</span>
        <span class="deco-emoji" style="top:20%;right:3%;--dur:8s;--delay:0.5s;--rot:15deg;">🎞️</span>
        <span class="deco-emoji" style="top:70%;right:4%;--dur:6s;--delay:2s;--rot:-8deg;">🍿</span>
        <span class="deco-emoji" style="top:40%;right:8%;--dur:10s;--delay:1.5s;--rot:20deg;">🎭</span>
        <span class="deco-emoji" style="top:80%;left:8%;--dur:8s;--delay:3s;--rot:-15deg;">📝</span>
        <span class="deco-emoji" style="top:15%;left:18%;--dur:11s;--delay:2s;--rot:5deg;">🎥</span>
        <span class="deco-emoji" style="top:55%;right:18%;--dur:7.5s;--delay:0.8s;--rot:-20deg;">🔍</span>
        <div class="deco-ring" style="width:200px;height:200px;top:-60px;right:15%;"></div>
        <div class="deco-ring" style="width:120px;height:120px;bottom:20px;left:12%;"></div>
        <div class="deco-line" style="top:35%;left:0;width:100%;"></div>
        <div class="deco-dot" style="width:8px;height:8px;background:{ACC1};top:25%;left:30%;"></div>
        <div class="deco-dot" style="width:5px;height:5px;background:{ACC3};top:65%;right:25%;"></div>
        <div class="deco-frame" style="width:80px;height:60px;top:20%;right:25%;"></div>
        <div class="deco-frame" style="width:50px;height:40px;bottom:15%;left:20%;"></div>
      </div>
      <div class="cine-hero-inner">
        <div class="cine-eyebrow">⚡ Sentiment Engine · DistilBERT · IMDb 50K</div>
        <div class="cine-page-title">DECODE<br>THE <span class="accent">REVIEW</span></div>
        <div class="cine-page-sub">Drop any movie review into the engine. Our AI reads between the lines — love, hate, or everything in between.</div>
      </div>
    </div>""", unsafe_allow_html=True)

    st.markdown(f'<div class="analyze-main">', unsafe_allow_html=True)
    st.markdown(f'<div style="height:32px;"></div>', unsafe_allow_html=True)
    col1, col2 = st.columns([3, 2], gap="large")
    with col1:
        st.markdown('<div class="analyzer-card">', unsafe_allow_html=True)
        if "analyze_ta_preset" in st.session_state:
            st.session_state["analyze_ta"] = st.session_state.pop("analyze_ta_preset")
        rev = st.text_area("YOUR REVIEW", placeholder="Paste a movie review to decode its sentiment — be as detailed as you like...", height=220, key="analyze_ta")
        if rev:
            st.markdown(f'<div class="char-counter">{len(rev)} chars · {len(rev.split())} words</div>', unsafe_allow_html=True)
        ab = st.button("⚡ ANALYZE SENTIMENT", use_container_width=True, key="ab")
        st.markdown('</div>', unsafe_allow_html=True)
        if ab:
            if rev.strip():
                with st.spinner("🎬 Reading the room..."):
                    label, conf = analyze(rev)
                show_result(label, conf, rev)
                show_recommendations(label, rev)
                st.session_state.review_history.append({"text":rev[:120]+("..." if len(rev)>120 else ""),"label":label,"conf":conf,"time":datetime.now().strftime("%b %d, %Y %I:%M %p")})
                st.info("✅ Saved to your History reel!")
            else:
                st.warning("⚠️ The stage is empty — drop a review in!")

    with col2:
        examples = [
            ("The cinematography was breathtaking — every frame felt like a painting. A masterpiece.","POSITIVE","Inception"),
            ("Boring, predictable plot with terrible acting. Complete waste of time.","NEGATIVE","Generic Flick"),
            ("An emotional rollercoaster that left me in tears. Brilliant storytelling!","POSITIVE","Schindler's List"),
            ("The CGI was laughable and the dialogue felt forced. Disappointing sequel.","NEGATIVE","Blockbuster"),
        ]
        st.markdown(f'<div class="analyze-sidebar-title">🎬 Example Reviews</div>', unsafe_allow_html=True)
        for i, (text, expected, movie) in enumerate(examples):
            badge_cls = "ex-pos" if expected == "POSITIVE" else "ex-neg"
            badge_ico = "🎉" if expected == "POSITIVE" else "💔"
            st.markdown(f"""<div class="review-card">
              <span class="ex-badge {badge_cls}">{badge_ico} {expected}</span>
              <div style="color:{TEXT2};font-size:13px;line-height:1.65;font-style:italic;margin:10px 0;">"{text[:80]}..."</div>
              <div style="color:{TEXT4};font-size:10px;letter-spacing:1px;text-transform:uppercase;">🎬 {movie}</div>
            </div>""", unsafe_allow_html=True)
            if st.button("Try this →", key=f"ex_{i}"):
                st.session_state["analyze_ta_preset"] = text
                st.rerun()

        st.markdown(f"""<div class="tip-box">
          <div class="tip-title">🎭 PRO TIPS</div>
          <div class="tip-item">🔍 <span>Longer reviews = higher confidence scores</span></div>
          <div class="tip-item">🎯 <span>Use adjectives — they carry the sentiment</span></div>
          <div class="tip-item">📚 <span>Real IMDb-style prose works best</span></div>
          <div class="tip-item">⚡ <span>No model? Rule engine auto-kicks in</span></div>
        </div>""", unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────────────────
# HISTORY PAGE — cinematic redesign
# ──────────────────────────────────────────────────────────────────────────────
elif cur_page == "History":
    st.markdown(f"""
    <div class="cine-hero">
      <div class="cine-hero-bg"></div>
      <div class="cine-hero-reel"></div>
      <div class="cine-hero-reel2"></div>
      <div class="cine-hero-glow"></div>
      <div class="page-deco-wrap">
        <span class="deco-emoji" style="top:10%;left:2%;--dur:8s;--delay:0s;--rot:-10deg;">📋</span>
        <span class="deco-emoji" style="top:65%;left:1%;--dur:10s;--delay:1.2s;--rot:12deg;">🕐</span>
        <span class="deco-emoji" style="top:25%;right:3%;--dur:7s;--delay:0.3s;--rot:18deg;">🎞️</span>
        <span class="deco-emoji" style="top:72%;right:4%;--dur:9s;--delay:2.5s;--rot:-6deg;">⭐</span>
        <span class="deco-emoji" style="top:45%;right:9%;--dur:11s;--delay:1.8s;--rot:22deg;">📊</span>
        <span class="deco-emoji" style="top:82%;left:10%;--dur:8s;--delay:3.5s;--rot:-18deg;">🎬</span>
        <span class="deco-emoji" style="top:12%;left:22%;--dur:9.5s;--delay:2.2s;--rot:7deg;">🔄</span>
        <span class="deco-emoji" style="top:50%;right:20%;--dur:7.5s;--delay:0.6s;--rot:-25deg;">🏆</span>
        <div class="deco-ring" style="width:180px;height:180px;top:-50px;right:20%;"></div>
        <div class="deco-ring" style="width:100px;height:100px;bottom:15px;left:15%;"></div>
        <div class="deco-line" style="top:40%;left:0;width:100%;"></div>
        <div class="deco-line" style="top:70%;left:0;width:60%;"></div>
        <div class="deco-dot" style="width:6px;height:6px;background:{ACC4};top:30%;left:35%;"></div>
        <div class="deco-dot" style="width:4px;height:4px;background:{ACC5};top:60%;right:30%;"></div>
        <div class="deco-frame" style="width:70px;height:50px;top:18%;right:28%;"></div>
      </div>
      <div class="cine-hero-inner">
        <div class="cine-eyebrow">📋 Session Archive · Your Screening Log</div>
        <div class="cine-page-title">YOUR<br><span class="accent">REEL.</span></div>
        <div class="cine-page-sub">Every review you've analyzed, chronicled like a director's cut — sorted from most recent to first take.</div>
      </div>
    </div>""", unsafe_allow_html=True)

    history = st.session_state.review_history
    st.markdown(f'<div style="padding:32px 72px 56px;background:{BG};">', unsafe_allow_html=True)

    if not history:
        st.markdown(f"""<div class="history-empty">
          <div class="history-empty-icon">🎞️</div>
          <div class="history-empty-text">YOUR REEL IS EMPTY</div>
          <div class="history-empty-sub">Head to the Analyze page and start reading some reviews</div>
          <br><a class="btn-primary" href="?page=Analyze">▶ ANALYZE FIRST REVIEW</a>
        </div>""", unsafe_allow_html=True)
    else:
        total = len(history)
        pos_count = sum(1 for h in history if h["label"]=="POSITIVE")
        neg_count = total - pos_count
        avg_conf = round(sum(h["conf"] for h in history)/total, 1)

        # Stats row
        st.markdown(f"""<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:32px;">
          <div class="stat-card-cin stat-total"><div class="stat-cin-val" style="color:{ACC5};">{total}</div><div class="stat-cin-lbl">Total Analyses</div></div>
          <div class="stat-card-cin stat-pos"><div class="stat-cin-val" style="color:{ACC4};">{pos_count}</div><div class="stat-cin-lbl">Positive Reviews</div></div>
          <div class="stat-card-cin stat-neg"><div class="stat-cin-val" style="color:{ACC1};">{neg_count}</div><div class="stat-cin-lbl">Negative Reviews</div></div>
          <div class="stat-card-cin stat-conf"><div class="stat-cin-val" style="color:{ACC3};">{avg_conf}%</div><div class="stat-cin-lbl">Avg Confidence</div></div>
        </div>""", unsafe_allow_html=True)

        col_h, col_clr = st.columns([5, 1])
        with col_clr:
            if st.button("🗑️ CLEAR", key="clear_hist"):
                st.session_state.review_history = []
                st.rerun()

        st.markdown(f'<div style="color:{TEXT3};font-size:9px;letter-spacing:3px;text-transform:uppercase;margin-bottom:16px;">TIMELINE — {total} ENTRIES</div>', unsafe_allow_html=True)

        for item in reversed(history):
            is_pos = item["label"]=="POSITIVE"
            color = ACC4 if is_pos else ACC1
            cls = "timeline-pos" if is_pos else "timeline-neg"
            emoji = "🎉" if is_pos else "💔"
            bar_bg = f"linear-gradient(90deg,{ACC4},#6ee7b7)" if is_pos else f"linear-gradient(90deg,{ACC1},{ACC2})"
            st.markdown(f"""<div class="timeline-item {cls}">
              <div class="timeline-header">
                <span class="timeline-badge" style="color:{color};">{emoji} {item['label']}</span>
                <span class="timeline-time">{item['time']}</span>
              </div>
              <div class="timeline-text">"{item['text']}"</div>
              <div class="timeline-conf">
                <span style="font-size:9px;letter-spacing:2px;text-transform:uppercase;color:{TEXT4};">{item['conf']}%</span>
                <div class="timeline-bar-bg"><div class="timeline-bar-fill" style="width:{item['conf']}%;background:{bar_bg};"></div></div>
              </div>
            </div>""", unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────────────────
# GENRE PAGE — cinematic redesign
# ──────────────────────────────────────────────────────────────────────────────
elif cur_page == "Genre":
    gen = st.session_state.get("selected_genre") or "🎬 All Genres"
    # Find emoji/name split
    gen_ico = gen[:2] if len(gen) > 2 else "🎬"
    gen_name = gen[2:] if len(gen) > 2 else gen

    st.markdown(f"""
    <div class="cine-hero">
      <div class="cine-hero-bg"></div>
      <div class="cine-hero-reel"></div>
      <div class="cine-hero-reel2"></div>
      <div class="cine-hero-glow"></div>
      <div class="page-deco-wrap">
        <span class="deco-emoji" style="top:8%;left:2%;--dur:7s;--delay:0s;--rot:-14deg;">{gen_ico}</span>
        <span class="deco-emoji" style="top:60%;left:1%;--dur:9s;--delay:1s;--rot:10deg;">🎭</span>
        <span class="deco-emoji" style="top:20%;right:3%;--dur:8s;--delay:0.4s;--rot:16deg;">🎬</span>
        <span class="deco-emoji" style="top:70%;right:5%;--dur:6.5s;--delay:2s;--rot:-9deg;">🍿</span>
        <span class="deco-emoji" style="top:42%;right:10%;--dur:10s;--delay:1.6s;--rot:24deg;">⭐</span>
        <span class="deco-emoji" style="top:80%;left:9%;--dur:8.5s;--delay:3s;--rot:-20deg;">🎞️</span>
        <span class="deco-emoji" style="top:14%;left:20%;--dur:11s;--delay:2.3s;--rot:4deg;">{gen_ico}</span>
        <span class="deco-emoji" style="top:52%;right:22%;--dur:7.5s;--delay:0.9s;--rot:-22deg;">🎥</span>
        <div class="deco-ring" style="width:220px;height:220px;top:-70px;right:12%;"></div>
        <div class="deco-ring" style="width:110px;height:110px;bottom:10px;left:10%;"></div>
        <div class="deco-line" style="top:38%;left:0;width:100%;"></div>
        <div class="deco-dot" style="width:7px;height:7px;background:{ACC2};top:28%;left:32%;"></div>
        <div class="deco-dot" style="width:5px;height:5px;background:{ACC4};top:62%;right:28%;"></div>
        <div class="deco-frame" style="width:90px;height:65px;top:22%;right:22%;"></div>
        <div class="deco-frame" style="width:55px;height:42px;bottom:18%;left:18%;"></div>
      </div>
      <div class="cine-hero-inner">
        <div class="cine-eyebrow">🎭 Genre Analysis · Audience Emotion</div>
        <div class="genre-hero-badge">{gen_ico}</div>
        <div class="cine-page-title" style="font-size:72px;">{gen_name.upper()}<br><span class="accent">VIBES.</span></div>
        <div class="cine-page-sub">Analyze how the crowd feels about {gen_name} films. Paste a review below.</div>
      </div>
    </div>""", unsafe_allow_html=True)

    st.markdown(f'<div style="padding:32px 72px 56px;background:{BG};">', unsafe_allow_html=True)
    g1, g2 = st.columns([3, 2], gap="large")
    with g1:
        st.markdown('<div class="analyzer-card">', unsafe_allow_html=True)
        rev2 = st.text_area(f"PASTE A {gen_name.upper()} REVIEW", placeholder=f"Drop a {gen_name} movie review here — let the AI decode the emotion...", height=200, key="genre_ta")
        if rev2:
            st.markdown(f'<div class="char-counter">{len(rev2)} chars · {len(rev2.split())} words</div>', unsafe_allow_html=True)
        gb = st.button("⚡ ANALYZE GENRE REVIEW", use_container_width=True, key="genre_btn")
        st.markdown('</div>', unsafe_allow_html=True)
        if gb:
            if rev2.strip():
                with st.spinner("🎬 Reading the genre vibes..."):
                    label2, conf2 = analyze(rev2)
                show_result(label2, conf2, rev2)
                show_recommendations(label2, rev2, genre_hint=gen_name if gen_name in RECO_DB else None)
                st.session_state.review_history.append({"text":rev2[:120]+("..." if len(rev2)>120 else ""),"label":label2,"conf":conf2,"time":datetime.now().strftime("%b %d, %Y %I:%M %p")})
            else:
                st.warning("⚠️ Please enter a review to analyze.")
    with g2:
        st.markdown(f'<div style="color:{TEXT3};font-size:9px;letter-spacing:3px;text-transform:uppercase;margin-bottom:16px;">EXPLORE OTHER GENRES</div>', unsafe_allow_html=True)
        genre_links = "".join(
            f'<a class="genre-pill-link {"active" if f"{g[0]}{g[1]}" == gen else ""}" href="?page=Genre&genre={g[0]}{g[1]}">{g[0]} {g[1]}</a>'
            for g in genres
        )
        st.markdown(f'<div class="genre-carousel">{genre_links}</div>', unsafe_allow_html=True)

        st.markdown(f"""<div style="margin-top:24px;background:{BG3};border:1px solid {CARD_BDR};border-radius:6px;padding:20px;border-top:2px solid {ACC1};">
          <div style="font-family:'Bebas Neue',sans-serif;font-size:16px;letter-spacing:2px;color:{TEXT};margin-bottom:12px;">GENRE FACTS</div>
          <div style="font-size:13px;color:{TEXT2};line-height:2.0;">
            📊 Sentiment varies wildly across genres<br>
            🎭 Drama reviews tend to be most emotional<br>
            😂 Comedy scores highest in positivity<br>
            👻 Horror fans write the most passionate reviews
          </div>
        </div>""", unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────────────────
# ABOUT PAGE — cinematic redesign
# ──────────────────────────────────────────────────────────────────────────────
elif cur_page == "About":
    # Banner
    st.markdown(f"""<div class="about-banner">
      <div class="about-banner-bg"></div>
      <div class="cine-hero-reel"></div>
      <div class="page-deco-wrap">
        <span class="deco-emoji" style="top:8%;left:2%;--dur:8s;--delay:0s;--rot:-12deg;">🎬</span>
        <span class="deco-emoji" style="top:62%;left:1%;--dur:10s;--delay:1.3s;--rot:9deg;">🏆</span>
        <span class="deco-emoji" style="top:18%;right:3%;--dur:7s;--delay:0.6s;--rot:20deg;">🤗</span>
        <span class="deco-emoji" style="top:74%;right:4%;--dur:9s;--delay:2.2s;--rot:-7deg;">🔥</span>
        <span class="deco-emoji" style="top:38%;right:8%;--dur:11s;--delay:1.7s;--rot:18deg;">🌊</span>
        <span class="deco-emoji" style="top:84%;left:8%;--dur:8s;--delay:3.2s;--rot:-16deg;">📚</span>
        <span class="deco-emoji" style="top:12%;left:20%;--dur:9.5s;--delay:2s;--rot:6deg;">⭐</span>
        <span class="deco-emoji" style="top:50%;right:20%;--dur:7.5s;--delay:0.7s;--rot:-24deg;">🎞️</span>
        <span class="deco-emoji" style="top:30%;left:12%;--dur:10s;--delay:4s;--rot:14deg;">🎥</span>
        <div class="deco-ring" style="width:250px;height:250px;top:-80px;right:8%;"></div>
        <div class="deco-ring" style="width:140px;height:140px;bottom:5px;left:8%;"></div>
        <div class="deco-ring" style="width:80px;height:80px;top:30%;right:35%;"></div>
        <div class="deco-line" style="top:45%;left:0;width:100%;"></div>
        <div class="deco-dot" style="width:8px;height:8px;background:{ACC5};top:22%;left:38%;"></div>
        <div class="deco-dot" style="width:5px;height:5px;background:{ACC2};top:68%;right:32%;"></div>
        <div class="deco-frame" style="width:100px;height:70px;top:15%;right:18%;"></div>
        <div class="deco-frame" style="width:60px;height:44px;bottom:20%;left:22%;"></div>
      </div>
      <div class="cine-eyebrow" style="position:relative;z-index:2;">🎬 The Story · Built with Passion</div>
      <div class="about-banner-title">BEHIND<br><span style="background:linear-gradient(90deg,{ACC1},{ACC2});-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;">FLICK</span>FEEL</div>
      <div class="about-banner-sub">An AI-powered sentiment engine trained on the world's largest collection of movie opinions — 50,000 real IMDb reviews.</div>
    </div>""", unsafe_allow_html=True)

    # Stats row
    st.markdown(f"""<div style="background:{BG2};border-top:1px solid {CARD_BDR};border-bottom:1px solid {CARD_BDR};">
      <div class="about-stats-row">
        <div class="about-stat"><div class="about-stat-num" style="color:{ACC1};">93%</div><div class="about-stat-label">Model Accuracy</div></div>
        <div class="about-stat"><div class="about-stat-num" style="color:{ACC3};">50K</div><div class="about-stat-label">Training Reviews</div></div>
        <div class="about-stat"><div class="about-stat-num" style="color:{ACC4};">&lt;1s</div><div class="about-stat-label">Inference Speed</div></div>
        <div class="about-stat"><div class="about-stat-num" style="color:{ACC5};">8</div><div class="about-stat-label">Genres Covered</div></div>
      </div>
    </div>""", unsafe_allow_html=True)

    # Quote
    st.markdown(f"""<div class="about-quote">
      <div class="blockquote">
        "Cinema is a matter of what's in the frame and what's out." — Martin Scorsese
      </div>
    </div>""", unsafe_allow_html=True)

    # Content
    st.markdown(f'<div class="about-content">', unsafe_allow_html=True)
    ab1, ab2 = st.columns([3, 2], gap="large")
    with ab1:
        st.markdown(f"""
        <div class="section-label">THE PROJECT</div>
        <div class="sec-title" style="font-size:36px;margin-bottom:20px;">HOW IT WORKS</div>
        <div class="about-body">
          FlickFeel uses a <strong style="color:{ACC3};">fine-tuned DistilBERT</strong> model — a distilled version of BERT that's 60% faster while retaining 97% of its language understanding. We trained it on <strong style="color:{ACC3};">50,000 authentic IMDb reviews</strong>, teaching it to recognize the emotional fingerprint of movie criticism.<br><br>
          When the neural model isn't available, our <strong style="color:{ACC3};">smart rule-based fallback engine</strong> kicks in automatically — scanning for 60+ positive and negative cinematic keywords with weighted confidence scoring. You always get an answer.<br><br>
          Every sentiment prediction includes a <strong style="color:{ACC3};">confidence percentage</strong>, keyword highlights, and word-count metadata — giving you a full picture of the emotional landscape.
        </div>""", unsafe_allow_html=True)
    with ab2:
        st.markdown(f'<div class="section-label">THE STACK</div><div class="sec-title" style="font-size:36px;margin-bottom:20px;">TECH USED</div>', unsafe_allow_html=True)
        for ico,name,sub,clr in [("🤗","HuggingFace","DistilBERT Model",ACC5),("🔥","PyTorch","Deep Learning",ACC2),("🌊","Streamlit","Web Interface",ACC4),("📚","IMDb Dataset","50K Reviews",ACC3)]:
            st.markdown(f"""<div class="tech-card" style="margin-bottom:12px;display:flex;align-items:center;gap:16px;text-align:left;padding:16px 20px;">
              <div style="font-size:28px;flex-shrink:0;">{ico}</div>
              <div><div style="font-family:'Bebas Neue',sans-serif;font-size:18px;letter-spacing:1px;color:{TEXT};">{name}</div>
              <div style="font-size:10px;letter-spacing:1.5px;text-transform:uppercase;color:{TEXT3};margin-top:2px;">{sub}</div></div>
              <div style="margin-left:auto;width:3px;height:36px;background:{clr};border-radius:2px;flex-shrink:0;"></div>
            </div>""", unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    # Team
    st.markdown(f"""<div class="team-wrap">
      <div class="section-label">THE CREW</div>
      <div class="sec-title">MEET THE DIRECTORS</div>
    </div>""", unsafe_allow_html=True)
    team_data = [
        ("A","Ananya","ML Engineer","#e8294c","Architected the DistilBERT pipeline and training loop on 50K IMDb reviews."),
        ("S","Saptshrungi","Backend Dev","#818cf8","Built the Streamlit app architecture and session state management."),
        ("Ak","Akanksha","UI Designer","#f97316","Crafted the cinematic design system — every pixel with purpose."),
        ("P","Priyanka","Data Scientist","#22d3a5","Cleaned, balanced and analyzed the IMDb dataset for training."),
    ]
    team_cols = st.columns(4)
    for i,(init,name,role,clr,bio) in enumerate(team_data):
        with team_cols[i]:
            st.markdown(f"""<div class="team-cin">
              <div class="team-cin-avatar" style="background:{clr};">{init}</div>
              <div class="team-cin-name">{name}</div>
              <div class="team-cin-role">{role}</div>
              <div class="team-cin-desc">{bio}</div>
            </div>""", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────────────────
# FEEDBACK PAGE — cinematic redesign
# ──────────────────────────────────────────────────────────────────────────────
elif cur_page == "Feedback":
    st.markdown(f"""
    <div class="feedback-hero">
      <div class="cine-hero-reel"></div>
      <div class="feedback-hero-glow"></div>
      <div class="page-deco-wrap">
        <span class="deco-emoji" style="top:8%;left:2%;--dur:8s;--delay:0s;--rot:-10deg;">⭐</span>
        <span class="deco-emoji" style="top:65%;left:1%;--dur:9.5s;--delay:1.1s;--rot:11deg;">💬</span>
        <span class="deco-emoji" style="top:22%;right:3%;--dur:7.5s;--delay:0.5s;--rot:17deg;">🎬</span>
        <span class="deco-emoji" style="top:72%;right:4%;--dur:8.5s;--delay:2.3s;--rot:-8deg;">📝</span>
        <span class="deco-emoji" style="top:44%;right:9%;--dur:10.5s;--delay:1.8s;--rot:21deg;">👍</span>
        <span class="deco-emoji" style="top:83%;left:9%;--dur:7.5s;--delay:3.4s;--rot:-17deg;">🌟</span>
        <span class="deco-emoji" style="top:15%;left:22%;--dur:10s;--delay:2.4s;--rot:5deg;">🎭</span>
        <span class="deco-emoji" style="top:54%;right:22%;--dur:8s;--delay:0.8s;--rot:-23deg;">🏅</span>
        <div class="deco-ring" style="width:190px;height:190px;top:-55px;right:16%;"></div>
        <div class="deco-ring" style="width:105px;height:105px;bottom:12px;left:12%;"></div>
        <div class="deco-line" style="top:42%;left:0;width:100%;"></div>
        <div class="deco-dot" style="width:7px;height:7px;background:{ACC3};top:26%;left:34%;"></div>
        <div class="deco-dot" style="width:4px;height:4px;background:{ACC1};top:64%;right:26%;"></div>
        <div class="deco-frame" style="width:75px;height:55px;top:20%;right:26%;"></div>
      </div>
      <div style="position:relative;z-index:2;">
        <div class="cine-eyebrow">🎬 Your Voice · Audience Speaks</div>
        <div class="cine-page-title">AUDIENCE<br><span class="accent">REVIEWS.</span></div>
        <div class="cine-page-sub">Every great film needs an audience. Tell us what you think of FlickFeel — the good, the bad, the cinematic.</div>
      </div>
    </div>""", unsafe_allow_html=True)

    st.markdown(f'<div style="padding:0 72px 56px;background:{BG};">', unsafe_allow_html=True)

    # Mini stats
    all_feedbacks = [
        {"name":"Rahul M.","rating":"5★","category":"Model Accuracy","text":"Incredibly accurate! Really impressed by the analysis.","time":"Mar 10, 2025"},
        {"name":"Sneha P.","rating":"4★","category":"UI/UX","text":"Beautiful cinematic interface. Very professional.","time":"Mar 08, 2025"},
        {"name":"Arjun K.","rating":"5★","category":"General","text":"Best movie review analyzer I've tried!","time":"Mar 05, 2025"},
    ] + st.session_state.feedbacks
    total_fb = len(all_feedbacks)
    avg_stars = round(sum(int(f["rating"][0]) for f in all_feedbacks)/total_fb, 1)

    st.markdown(f"""<div class="fb-stats-row">
      <div class="fb-stat-box"><div class="fb-stat-num">{total_fb}</div><div class="fb-stat-label">Total Reviews</div></div>
      <div class="fb-stat-box"><div class="fb-stat-num" style="color:{ACC3};">{avg_stars}★</div><div class="fb-stat-label">Average Rating</div></div>
      <div class="fb-stat-box"><div class="fb-stat-num" style="color:{ACC4};">Live</div><div class="fb-stat-label">Submissions Open</div></div>
    </div>""", unsafe_allow_html=True)

    ff, fr = st.columns([2, 3], gap="large")
    with ff:
        st.markdown('<div class="fb-form-wrap">', unsafe_allow_html=True)
        st.markdown(f'<div style="font-family:\'Bebas Neue\',sans-serif;font-size:22px;letter-spacing:2px;color:{TEXT};margin-bottom:20px;">WRITE YOUR REVIEW</div>', unsafe_allow_html=True)
        fn = st.text_input("YOUR NAME", value=st.session_state.username if st.session_state.logged_in else "", placeholder="e.g. Arjun K.", key="fbn")
        fr2 = st.select_slider("RATING", options=["1★","2★","3★","4★","5★"], value="5★", key="fbr")
        fc = st.selectbox("CATEGORY", ["General","Model Accuracy","UI/UX","Performance","Feature Request"], key="fbc")
        ft = st.text_area("YOUR REVIEW", placeholder="Tell us what you think of FlickFeel...", height=120, key="fbt")
        if st.button("🎬 SUBMIT REVIEW", use_container_width=True, key="submit_review"):
            if fn.strip() and ft.strip():
                st.session_state.feedbacks.append({"name":fn,"rating":fr2,"category":fc,"text":ft,"time":datetime.now().strftime("%b %d, %Y %I:%M %p")})
                st.success("🎉 Your review is now on screen!")
                st.rerun()
            else:
                st.warning("Please fill in your name and review.")
        st.markdown('</div>', unsafe_allow_html=True)

    with fr:
        st.markdown(f'<div style="color:{TEXT3};font-size:9px;letter-spacing:3px;text-transform:uppercase;margin-bottom:18px;">SCREENING ROOM — {total_fb} REVIEWS</div>', unsafe_allow_html=True)
        for fb in reversed(all_feedbacks):
            stars_num = int(fb['rating'][0])
            stars_display = "★" * stars_num + "☆" * (5-stars_num)
            st.markdown(f"""<div class="fb-review-item">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                <div class="fb-name">👤 {fb['name']}</div>
                <div class="fb-stars">{stars_display}</div>
              </div>
              <div class="fb-cat">{fb.get('category','')}</div>
              <div class="fb-text">"{fb['text']}"</div>
              <div class="fb-time">🕐 {fb['time']}</div>
            </div>""", unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────────────────
# CONTACT PAGE — cinematic redesign
# ──────────────────────────────────────────────────────────────────────────────
elif cur_page == "Contact Us":
    st.markdown(f"""
    <div class="contact-hero">
      <div class="contact-hero-bg"></div>
      <div class="cine-hero-reel"></div>
      <div class="page-deco-wrap">
        <span class="deco-emoji" style="top:9%;left:2%;--dur:8.5s;--delay:0s;--rot:-11deg;">📧</span>
        <span class="deco-emoji" style="top:63%;left:1%;--dur:10s;--delay:1.2s;--rot:13deg;">💌</span>
        <span class="deco-emoji" style="top:20%;right:3%;--dur:7.5s;--delay:0.4s;--rot:19deg;">🎬</span>
        <span class="deco-emoji" style="top:73%;right:4%;--dur:9s;--delay:2.4s;--rot:-7deg;">📱</span>
        <span class="deco-emoji" style="top:43%;right:9%;--dur:11s;--delay:1.9s;--rot:23deg;">🌐</span>
        <span class="deco-emoji" style="top:82%;left:9%;--dur:8s;--delay:3.6s;--rot:-19deg;">📍</span>
        <span class="deco-emoji" style="top:13%;left:21%;--dur:9.5s;--delay:2.1s;--rot:8deg;">💬</span>
        <span class="deco-emoji" style="top:53%;right:21%;--dur:7.5s;--delay:0.9s;--rot:-22deg;">🤝</span>
        <div class="deco-ring" style="width:210px;height:210px;top:-65px;right:14%;"></div>
        <div class="deco-ring" style="width:115px;height:115px;bottom:8px;left:13%;"></div>
        <div class="deco-line" style="top:43%;left:0;width:100%;"></div>
        <div class="deco-dot" style="width:7px;height:7px;background:{ACC4};top:24%;left:36%;"></div>
        <div class="deco-dot" style="width:5px;height:5px;background:{ACC2};top:66%;right:29%;"></div>
        <div class="deco-frame" style="width:85px;height:60px;top:18%;right:24%;"></div>
        <div class="deco-frame" style="width:52px;height:40px;bottom:16%;left:20%;"></div>
      </div>
      <div style="position:relative;z-index:2;">
        <div class="cine-eyebrow">📧 Get in Touch · Open Door Policy</div>
        <div class="cine-page-title">LET'S<br><span class="accent">TALK.</span></div>
        <div class="cine-page-sub">Behind every great film is a conversation. Drop us a message — we reply within 24 hours, no exceptions.</div>
      </div>
    </div>""", unsafe_allow_html=True)

    st.markdown(f'<div style="padding:0 72px 56px;background:{BG};">', unsafe_allow_html=True)
    cf, ci = st.columns([3, 2], gap="large")
    with cf:
        st.markdown('<div class="contact-form-card">', unsafe_allow_html=True)
        st.markdown(f'<div style="font-family:\'Bebas Neue\',sans-serif;font-size:22px;letter-spacing:2px;color:{TEXT};margin-bottom:20px;">SEND US A MESSAGE</div>', unsafe_allow_html=True)
        n = st.text_input("YOUR NAME", placeholder="John Doe", key="cn")
        e = st.text_input("EMAIL ADDRESS", placeholder="you@example.com", key="ce")
        s = st.selectbox("SUBJECT", ["General Inquiry","Bug Report","Feature Request","Partnership","Press Inquiry","Other"], key="cs")
        m = st.text_area("YOUR MESSAGE", placeholder="Tell us what's on your mind — a question, an idea, a collaboration...", height=150, key="cm")
        if st.button("📨 SEND MESSAGE", use_container_width=True, key="send_msg"):
            if n.strip() and e.strip() and m.strip():
                st.success(f"🎬 Thanks {n}! Your message is in the can. We'll reply to {e} within 24 hours.")
            else:
                st.warning("Please fill in all fields before sending.")
        st.markdown('</div>', unsafe_allow_html=True)

    with ci:
        st.markdown(f"""<div class="contact-info-card">
          <div style="font-family:'Bebas Neue',sans-serif;font-size:18px;letter-spacing:2px;color:{TEXT};margin-bottom:4px;">CONTACT DETAILS</div>
          <div class="contact-info-row">
            <div class="contact-info-icon">📧</div>
            <div><div class="contact-info-label">Email</div><div class="contact-info-val">flickfeel@team.com</div></div>
          </div>
          <div class="contact-info-row">
            <div class="contact-info-icon">📱</div>
            <div><div class="contact-info-label">Phone</div><div class="contact-info-val">+91 98765 43210</div></div>
          </div>
          <div class="contact-info-row">
            <div class="contact-info-icon">🌐</div>
            <div><div class="contact-info-label">Website</div><div class="contact-info-val">www.flickfeel.ai</div></div>
          </div>
          <div class="contact-info-row">
            <div class="contact-info-icon">📍</div>
            <div><div class="contact-info-label">Location</div><div class="contact-info-val">Pune, India</div></div>
          </div>
          <div class="contact-info-row">
            <div class="contact-info-icon">🕐</div>
            <div><div class="contact-info-label">Hours</div><div class="contact-info-val">Mon–Fri · 9AM–6PM IST</div></div>
          </div>
        </div>""", unsafe_allow_html=True)

        st.markdown(f"""<div class="social-card">
          <div style="font-family:'Bebas Neue',sans-serif;font-size:16px;letter-spacing:2px;color:{TEXT};">FOLLOW THE REEL</div>
          <div class="social-grid">
            <a class="social-btn" href="#">🐦 Twitter</a>
            <a class="social-btn" href="#">💼 LinkedIn</a>
            <a class="social-btn" href="#">🐙 GitHub</a>
            <a class="social-btn" href="#">📸 Instagram</a>
          </div>
        </div>""", unsafe_allow_html=True)

        st.markdown(f"""<div class="map-card">
          <div class="map-placeholder">🗺️</div>
          <div class="map-label">📍 Pune, Maharashtra, India &nbsp;·&nbsp; <span style="color:{ACC1};">Find us on Google Maps →</span></div>
        </div>""", unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────────────────
# LOGIN PAGE — cinematic redesign
# ──────────────────────────────────────────────────────────────────────────────
elif cur_page == "Login":
    st.markdown(f"""<div class="auth-cinema-wrap">
      <div class="auth-bg-reel"></div>
      <div class="auth-bg-glow1"></div>
      <div class="auth-bg-glow2"></div>
      <div class="auth-deco-wrap">
        <span class="auth-deco-emoji" style="top:5%;left:3%;--dur:9s;--delay:0s;--rot:-14deg;">🎬</span>
        <span class="auth-deco-emoji" style="top:70%;left:2%;--dur:11s;--delay:1.5s;--rot:12deg;">🍿</span>
        <span class="auth-deco-emoji" style="top:12%;right:3%;--dur:8s;--delay:0.6s;--rot:18deg;">🎞️</span>
        <span class="auth-deco-emoji" style="top:75%;right:3%;--dur:10s;--delay:2.2s;--rot:-9deg;">⭐</span>
        <span class="auth-deco-emoji" style="top:40%;left:1%;--dur:12s;--delay:1.8s;--rot:24deg;">🎭</span>
        <span class="auth-deco-emoji" style="top:45%;right:2%;--dur:9.5s;--delay:0.9s;--rot:-21deg;">🎥</span>
        <span class="auth-deco-emoji" style="top:88%;left:20%;--dur:10s;--delay:3s;--rot:6deg;">🌟</span>
        <span class="auth-deco-emoji" style="top:85%;right:18%;--dur:8.5s;--delay:4s;--rot:-16deg;">🏆</span>
        <div class="auth-deco-ring" style="width:300px;height:300px;top:-100px;left:-80px;"></div>
        <div class="auth-deco-ring" style="width:200px;height:200px;bottom:-60px;right:-50px;"></div>
        <div class="auth-deco-ring" style="width:120px;height:120px;top:50%;right:10%;"></div>
      </div>
      <div style="position:relative;z-index:2;width:100%;max-width:460px;margin:0 auto;">""", unsafe_allow_html=True)

    st.markdown('<div class="auth-card">', unsafe_allow_html=True)
    st.markdown(f"""<div class="auth-logo">🎬 FLICKFEEL</div>
      <div class="auth-title">WELCOME<br>BACK</div>
      <div class="auth-sub">Sign in and continue your cinematic journey</div>""", unsafe_allow_html=True)

    st.markdown(f"""<div class="auth-feature-row">
      <div class="auth-feature"><div class="auth-feature-ico">⚡</div><div class="auth-feature-label">Analyze</div></div>
      <div class="auth-feature"><div class="auth-feature-ico">📋</div><div class="auth-feature-label">History</div></div>
      <div class="auth-feature"><div class="auth-feature-ico">🎭</div><div class="auth-feature-label">Genres</div></div>
    </div>""", unsafe_allow_html=True)

    u = st.text_input("USERNAME", placeholder="Enter your username", key="lu")
    p = st.text_input("PASSWORD", type="password", placeholder="Enter your password", key="lp")
    if st.button("🎬 SIGN IN", use_container_width=True, key="signin_btn"):
        if st.session_state.users_db.get(u) == p:
            st.session_state.logged_in = True; st.session_state.username = u
            st.session_state.page = "Home"; st.rerun()
        else:
            st.error("🚫 Wrong credentials — try again.")

    st.markdown(f"""<div class="auth-divider">
      <div class="auth-divider-line"></div>
      <div class="auth-divider-text">new here?</div>
      <div class="auth-divider-line"></div>
    </div>""", unsafe_allow_html=True)

    if st.button("CREATE AN ACCOUNT →", use_container_width=True, key="to_signup"):
        st.session_state.page = "Signup"; st.rerun()

    st.markdown(f'<div class="auth-switch">Forgot password? <span style="color:{ACC1};">Contact us</span></div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('</div></div>', unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────────────────
# SIGNUP PAGE — cinematic redesign
# ──────────────────────────────────────────────────────────────────────────────
elif cur_page == "Signup":
    st.markdown(f"""<div class="auth-cinema-wrap">
      <div class="auth-bg-reel"></div>
      <div class="auth-bg-glow1"></div>
      <div class="auth-bg-glow2"></div>
      <div class="auth-deco-wrap">
        <span class="auth-deco-emoji" style="top:5%;left:3%;--dur:10s;--delay:0s;--rot:-12deg;">🎬</span>
        <span class="auth-deco-emoji" style="top:72%;left:2%;--dur:9s;--delay:1.4s;--rot:14deg;">🎞️</span>
        <span class="auth-deco-emoji" style="top:10%;right:3%;--dur:8.5s;--delay:0.7s;--rot:20deg;">🍿</span>
        <span class="auth-deco-emoji" style="top:78%;right:3%;--dur:11s;--delay:2.5s;--rot:-8deg;">🌟</span>
        <span class="auth-deco-emoji" style="top:38%;left:1%;--dur:12s;--delay:2s;--rot:26deg;">⭐</span>
        <span class="auth-deco-emoji" style="top:42%;right:2%;--dur:9s;--delay:0.8s;--rot:-19deg;">🎭</span>
        <span class="auth-deco-emoji" style="top:87%;left:18%;--dur:10.5s;--delay:3.2s;--rot:8deg;">🎥</span>
        <span class="auth-deco-emoji" style="top:83%;right:16%;--dur:8s;--delay:4.2s;--rot:-14deg;">🏆</span>
        <div class="auth-deco-ring" style="width:320px;height:320px;top:-110px;right:-90px;"></div>
        <div class="auth-deco-ring" style="width:180px;height:180px;bottom:-50px;left:-40px;"></div>
        <div class="auth-deco-ring" style="width:100px;height:100px;top:45%;left:8%;"></div>
      </div>
      <div style="position:relative;z-index:2;width:100%;max-width:480px;margin:0 auto;">""", unsafe_allow_html=True)

    st.markdown('<div class="auth-card">', unsafe_allow_html=True)
    st.markdown(f"""<div class="auth-logo">🎬 FLICKFEEL</div>
      <div class="auth-title">JOIN THE<br><span style="background:linear-gradient(90deg,{ACC1},{ACC2});-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;">SCREENING.</span></div>
      <div class="auth-sub">Create your account and start decoding cinema</div>""", unsafe_allow_html=True)

    st.markdown(f"""<div class="auth-feature-row">
      <div class="auth-feature"><div class="auth-feature-ico">🎬</div><div class="auth-feature-label">Free Forever</div></div>
      <div class="auth-feature"><div class="auth-feature-ico">⚡</div><div class="auth-feature-label">Instant Access</div></div>
      <div class="auth-feature"><div class="auth-feature-ico">📊</div><div class="auth-feature-label">Full History</div></div>
    </div>""", unsafe_allow_html=True)

    su = st.text_input("USERNAME", placeholder="e.g. moviefan123", key="su")
    se = st.text_input("EMAIL", placeholder="you@example.com", key="se")
    sp = st.text_input("PASSWORD", type="password", placeholder="Min 6 characters", key="sp")
    sc = st.text_input("CONFIRM PASSWORD", type="password", placeholder="Re-enter your password", key="sc")

    if st.button("🎬 CREATE ACCOUNT", use_container_width=True, key="create_acct"):
        if not (su.strip() and se.strip() and sp.strip()):
            st.warning("⚠️ Please fill in all fields.")
        elif len(sp) < 6:
            st.error("🚫 Password must be at least 6 characters.")
        elif sp != sc:
            st.error("🚫 Passwords do not match.")
        elif su in st.session_state.users_db:
            st.error("🚫 Username already taken — try another.")
        else:
            st.session_state.users_db[su] = sp
            st.session_state.logged_in = True
            st.session_state.username = su
            st.session_state.page = "Home"
            st.rerun()

    st.markdown(f"""<div class="auth-divider">
      <div class="auth-divider-line"></div>
      <div class="auth-divider-text">have an account?</div>
      <div class="auth-divider-line"></div>
    </div>""", unsafe_allow_html=True)

    if st.button("BACK TO SIGN IN", use_container_width=True, key="to_login"):
        st.session_state.page = "Login"; st.rerun()

    st.markdown(f'<div class="auth-sub" style="margin-top:16px;font-size:12px;">By joining, you agree to enjoy great cinema 🎬</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('</div></div>', unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────────────────
# FOOTER
# ──────────────────────────────────────────────────────────────────────────────
genre_footer_pills = "".join(
    f'<a href="?page=Genre&genre={g[0]}{g[1]}" class="pill" style="text-decoration:none;">{g[0]} {g[1]}</a>'
    for g in genres
)
st.markdown(f"""
<div class="footer">
  <div class="footer-top">
    <div>
      <div class="footer-logo">🎬 FLICKFEEL</div>
      <div class="footer-sub">DistilBERT Sentiment Engine · IMDb Dataset · 50K Reviews</div>
    </div>
    <div>
      <div style="color:{TEXT3};font-size:10px;letter-spacing:2px;text-transform:uppercase;font-weight:700;margin-bottom:10px;">BROWSE GENRES</div>
      <div class="footer-genres">{genre_footer_pills}</div>
    </div>
    <div>
      <div style="color:{TEXT3};font-size:10px;letter-spacing:2px;text-transform:uppercase;font-weight:700;margin-bottom:10px;">QUICK LINKS</div>
      <div style="display:flex;flex-direction:column;gap:8px;">
        <a href="?page=Analyze" style="color:{TEXT3};font-size:11px;letter-spacing:1.5px;text-transform:uppercase;text-decoration:none;">⚡ Analyze</a>
        <a href="?page=History" style="color:{TEXT3};font-size:11px;letter-spacing:1.5px;text-transform:uppercase;text-decoration:none;">📋 History</a>
        <a href="?page=About" style="color:{TEXT3};font-size:11px;letter-spacing:1.5px;text-transform:uppercase;text-decoration:none;">🎬 About</a>
        <a href="?page=Contact+Us" style="color:{TEXT3};font-size:11px;letter-spacing:1.5px;text-transform:uppercase;text-decoration:none;">📧 Contact</a>
        <a href="?page=Feedback" style="color:{TEXT3};font-size:11px;letter-spacing:1.5px;text-transform:uppercase;text-decoration:none;">⭐ Feedback</a>
      </div>
    </div>
  </div>
  <div class="footer-credit">Built with ❤️ by Ananya · Saptshrungi · Akanksha · Priyanka &nbsp;|&nbsp; © 2025 FlickFeel</div>
</div>
""", unsafe_allow_html=True)
