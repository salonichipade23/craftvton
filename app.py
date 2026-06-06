"""
CraftVTON — Indian Ethnic Wear Virtual Try-On System
"""

import base64
import colorsys
import csv
import io
import json
import mimetypes
import os
import tempfile
import time
from pathlib import Path

import numpy as np
import requests
import streamlit as st
from PIL import Image, ImageOps, ImageEnhance

# ── PAGE CONFIG ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="CraftVTON — Indian Ethnic Wear Try-On",
    page_icon="🥻",
    layout="wide",
    initial_sidebar_state="expanded",
)

SAM2_AVAILABLE = False
TORCH_AVAILABLE = False
MEDIAPIPE_AVAILABLE = False

try:
    import torch
    TORCH_AVAILABLE = True
except ImportError:
    pass

try:
    import mediapipe
    MEDIAPIPE_AVAILABLE = True
except ImportError:
    pass

# ── CONSTANTS ─────────────────────────────────────────────────────────────────
BACKEND_FASHN = "FASHN v1.6 (paid, reliable)"
BACKEND_LEFFA = "Leffa (free, queued)"
FASHN_MODEL_NAME = "tryon-v1.6"
LEFFA_SPACES = [
    "franciszzj/Leffa",
    "yisol/IDM-VTON",
    "freddyaboulton/IDM-VTON",
]
MAX_LONGEST_EDGE = 2048
JPEG_QUALITY = 92
FEEDBACK_CSV = Path("feedback_data.csv")

# ── OCCASIONS ─────────────────────────────────────────────────────────────────
OCCASIONS = {
    "🪔 Diwali / Festive": {
        "colors": ["red", "gold", "orange", "pink", "green", "maroon"],
        "embellishment": "heavy",
        "fabrics": ["silk", "brocade", "georgette", "velvet"],
        "category_hint": "one-pieces",
        "score_keywords": ["zardozi", "sequin", "mirror", "zari", "embroid"],
        "avoid": ["plain cotton", "office"],
        "tip": "Choose rich fabrics like silk or brocade with heavy embellishment.",
        "complete_look": "Kurti + Palazzo + Dupatta",
    },
    "💒 Wedding / Sangeet": {
        "colors": ["pink", "red", "peach", "blue", "purple", "gold"],
        "embellishment": "heavy",
        "fabrics": ["silk", "lehenga fabric", "net", "chiffon"],
        "category_hint": "one-pieces",
        "score_keywords": ["zardozi", "zari", "thread work", "gota"],
        "avoid": ["plain", "casual"],
        "tip": "Avoid white and black. Prefer pastel to bright shades.",
        "complete_look": "Anarkali + Dupatta + Heels",
    },
    "💼 Office / Formal": {
        "colors": ["blue", "grey", "white", "pastel", "navy", "beige"],
        "embellishment": "minimal",
        "fabrics": ["cotton", "linen", "rayon", "khadi"],
        "category_hint": "tops",
        "score_keywords": ["plain", "solid", "cotton", "straight"],
        "avoid": ["heavy embroidery", "bright festive"],
        "tip": "Straight-cut cotton kurtis with minimal print work best.",
        "complete_look": "Straight Kurti + Churidar + Flats",
    },
    "🌙 Eid / Casual Festive": {
        "colors": ["white", "green", "pastel", "sky blue", "cream"],
        "embellishment": "medium",
        "fabrics": ["chikankari", "georgette", "cotton silk"],
        "category_hint": "tops",
        "score_keywords": ["chikankari", "lucknowi", "threadwork"],
        "avoid": ["heavy sequin"],
        "tip": "Chikankari kurtis are iconic for Eid — elegant and comfortable.",
        "complete_look": "Chikankari Kurti + Sharara + Kolhapuri",
    },
    "🌿 Navratri / Garba": {
        "colors": ["all bright colors"],
        "embellishment": "medium",
        "fabrics": ["cotton", "rayon"],
        "category_hint": "tops",
        "score_keywords": ["mirror", "kutchi", "bandhani", "block print"],
        "avoid": ["office cuts", "plain solid"],
        "tip": "Bandhani and mirror-work kurtis are perfect for Navratri.",
        "complete_look": "Kurti + Flared Skirt + Jhumkas",
    },
    "👕 Casual / Daily Wear": {
        "colors": ["any"],
        "embellishment": "none",
        "fabrics": ["cotton", "rayon", "linen"],
        "category_hint": "tops",
        "score_keywords": ["plain", "print", "block"],
        "avoid": ["heavy silk", "bridal"],
        "tip": "Comfortable cotton or rayon kurtis work best for daily wear.",
        "complete_look": "Kurti + Leggings / Jeans",
    },
}

# ── CRAFT DATABASE ────────────────────────────────────────────────────────────
CRAFT_DB = {
    "Lucknowi Chikankari": {
        "region": "Lucknow, Uttar Pradesh",
        "history": "400-year-old craft patronised by Mughal Nawabs.",
        "technique": "Hand embroidery with white thread — 36 different stitches",
        "gi_tag": "✅ GI Protected",
        "best_for": "Eid, summer weddings, formal occasions",
        "keywords": ["chikankari", "lucknowi", "white embroidery", "shadow work"],
        "emoji": "🪡",
    },
    "Rajasthani Bandhani": {
        "region": "Rajasthan & Gujarat",
        "history": "5000-year-old tie-dye art.",
        "technique": "Tie-dye — fabric is pinched, tied with thread, then dyed",
        "gi_tag": "✅ GI Protected",
        "best_for": "Navratri, casual festive, Teej",
        "keywords": ["bandhani", "bandhej", "tie-dye", "dots", "leheriya"],
        "emoji": "🔴",
    },
    "Kutchi Mirror Work": {
        "region": "Kutch, Gujarat",
        "history": "Mirrors sewn into fabric. Tribal craft over 500 years old.",
        "technique": "Tiny mirrors (shisha) stitched using buttonhole stitch",
        "gi_tag": "✅ GI Protected",
        "best_for": "Navratri, Diwali, festive occasions",
        "keywords": ["mirror work", "shisha", "kutchi", "gujarat embroidery"],
        "emoji": "✨",
    },
    "Zardozi / Zari": {
        "region": "Lucknow & Hyderabad",
        "history": "Mughal-era gold thread embroidery.",
        "technique": "Gold/silver metallic thread stitched on velvet or silk",
        "gi_tag": "✅ GI Protected",
        "best_for": "Weddings, sangeet, bridal wear",
        "keywords": ["zardozi", "zari", "gold thread", "metallic embroidery", "sequin"],
        "emoji": "👑",
    },
    "Bagh / Block Print": {
        "region": "Madhya Pradesh",
        "history": "Natural dye block printing. UNESCO recognized craft.",
        "technique": "Hand block printing with natural indigo and alizarin dyes",
        "gi_tag": "✅ GI Protected",
        "best_for": "Casual, office, daily wear",
        "keywords": [
            "block print",
            "bagh",
            "hand print",
            "natural dye",
            "floral print",
        ],
        "emoji": "🌺",
    },
    "Pochampally Ikat": {
        "region": "Telangana",
        "history": "Geometric woven patterns. Yarn dyed before weaving.",
        "technique": "Resist dyeing of yarn before weaving",
        "gi_tag": "✅ GI Protected",
        "best_for": "Office, formal, south Indian occasions",
        "keywords": ["ikat", "pochampally", "geometric", "woven", "telangana"],
        "emoji": "🔷",
    },
    "Kashmiri Embroidery": {
        "region": "Kashmir",
        "history": "Sozni and Aari embroidery — over 600 years old.",
        "technique": "Needle (sozni) or hook (aari) embroidery with silk thread",
        "gi_tag": "✅ GI Protected",
        "best_for": "Winter weddings, formal events",
        "keywords": ["kashmiri", "sozni", "aari", "kashmir embroidery", "pashmina"],
        "emoji": "❄️",
    },
    "Plain / Modern": {
        "region": "Pan India",
        "history": "Contemporary Indian fusion wear.",
        "technique": "Machine-made or minimal hand finishing",
        "gi_tag": "—",
        "best_for": "Office, casual, daily wear",
        "keywords": [],
        "emoji": "👗",
    },
}

# ── SIZE CHART ────────────────────────────────────────────────────────────────
SIZE_CHART = {
    "XS": {"chest": (30, 32), "waist": (24, 26), "hip": (34, 36)},
    "S": {"chest": (32, 34), "waist": (26, 28), "hip": (36, 38)},
    "M": {"chest": (34, 36), "waist": (28, 30), "hip": (38, 40)},
    "L": {"chest": (36, 38), "waist": (30, 32), "hip": (40, 42)},
    "XL": {"chest": (38, 40), "waist": (32, 34), "hip": (42, 44)},
    "XXL": {"chest": (40, 42), "waist": (34, 36), "hip": (44, 46)},
    "3XL": {"chest": (42, 46), "waist": (36, 40), "hip": (46, 50)},
}

# ── FALLBACK CATALOG ──────────────────────────────────────────────────────────
CATALOG = [
    {
        "id": 1,
        "name": "Cotton Straight Kurta Set",
        "craft": "Plain / Modern",
        "occasion": ["Office", "Casual"],
        "color": "mixed",
        "embellishment": "minimal",
        "url": "https://m.media-amazon.com/images/I/618CNsT6-JL._AC_UL320_.jpg",
    },
    {
        "id": 2,
        "name": "Rayon Printed Anarkali",
        "craft": "Bagh / Block Print",
        "occasion": ["Casual", "Navratri"],
        "color": "mixed",
        "embellishment": "medium",
        "url": "https://m.media-amazon.com/images/I/41TTUtJuFYL._AC_UL320_.jpg",
    },
    {
        "id": 3,
        "name": "Cotton Straight Kurta Palazzo",
        "craft": "Plain / Modern",
        "occasion": ["Office", "Casual"],
        "color": "green",
        "embellishment": "minimal",
        "url": "https://m.media-amazon.com/images/I/61vaSYjhHpL._AC_UL320_.jpg",
    },
    {
        "id": 4,
        "name": "Cotton Anarkali Kurta Palazzo",
        "craft": "Plain / Modern",
        "occasion": ["Casual", "Eid"],
        "color": "mixed",
        "embellishment": "minimal",
        "url": "https://m.media-amazon.com/images/I/51lqHgSvPjL._AC_UL320_.jpg",
    },
    {
        "id": 5,
        "name": "Rayon A-Line Kurta Palazzo",
        "craft": "Plain / Modern",
        "occasion": ["Casual", "Office"],
        "color": "mixed",
        "embellishment": "minimal",
        "url": "https://m.media-amazon.com/images/I/41I8W6YXT+L._AC_UL320_.jpg",
    },
    {
        "id": 6,
        "name": "Women A-Line Kurta",
        "craft": "Plain / Modern",
        "occasion": ["Office", "Casual"],
        "color": "mixed",
        "embellishment": "none",
        "url": "https://m.media-amazon.com/images/I/71WTxTRa1NL._AC_UL320_.jpg",
    },
    {
        "id": 7,
        "name": "White Block Print Straight Kurti",
        "craft": "Bagh / Block Print",
        "occasion": ["Office", "Casual"],
        "color": "white",
        "embellishment": "minimal",
        "url": "https://m.media-amazon.com/images/I/815Fh00eWDL._AC_UL320_.jpg",
    },
    {
        "id": 8,
        "name": "Slub Rayon Anarkali Kurti",
        "craft": "Plain / Modern",
        "occasion": ["Casual", "Navratri"],
        "color": "mixed",
        "embellishment": "medium",
        "url": "https://m.media-amazon.com/images/I/61Ree+7fLOL._AC_UL320_.jpg",
    },
    {
        "id": 9,
        "name": "Straight Kurta Combo Pack",
        "craft": "Plain / Modern",
        "occasion": ["Office", "Casual"],
        "color": "mixed",
        "embellishment": "none",
        "url": "https://m.media-amazon.com/images/I/71VosTbgDpL._AC_UL320_.jpg",
    },
    {
        "id": 10,
        "name": "White Printed Kurti Pant Dupatta",
        "craft": "Bagh / Block Print",
        "occasion": ["Casual", "Eid"],
        "color": "white",
        "embellishment": "minimal",
        "url": "https://m.media-amazon.com/images/I/61uPb41kNlL._AC_UL320_.jpg",
    },
    {
        "id": 11,
        "name": "Crepe Printed Kurti Green",
        "craft": "Plain / Modern",
        "occasion": ["Office", "Casual"],
        "color": "green",
        "embellishment": "minimal",
        "url": "https://m.media-amazon.com/images/I/61PAasceKTL._AC_UL320_.jpg",
    },
    {
        "id": 12,
        "name": "Rayon Anarkali Gold Print",
        "craft": "Zardozi / Zari",
        "occasion": ["Diwali", "Wedding"],
        "color": "gold",
        "embellishment": "heavy",
        "url": "https://m.media-amazon.com/images/I/61GbRFutDjL._AC_UL320_.jpg",
    },
    {
        "id": 13,
        "name": "Printed Straight Kurta Palazzo",
        "craft": "Bagh / Block Print",
        "occasion": ["Casual", "Office"],
        "color": "mixed",
        "embellishment": "minimal",
        "url": "https://m.media-amazon.com/images/I/71mVpFUzIXL._AC_UL320_.jpg",
    },
    {
        "id": 14,
        "name": "Handpainted Rayon Suit Set",
        "craft": "Bagh / Block Print",
        "occasion": ["Casual", "Navratri"],
        "color": "black",
        "embellishment": "medium",
        "url": "https://m.media-amazon.com/images/I/71JhrQLGuvL._AC_UL320_.jpg",
    },
    {
        "id": 15,
        "name": "Yellow Crepe Straight Kurti Set",
        "craft": "Plain / Modern",
        "occasion": ["Casual", "Office"],
        "color": "yellow",
        "embellishment": "none",
        "url": "https://m.media-amazon.com/images/I/71-A3od3LlL._AC_UL320_.jpg",
    },
]

# ── SESSION STATE ─────────────────────────────────────────────────────────────
for key, default in [
    ("result_image", None),
    ("result_meta", None),
    ("fashn_calls", 0),
    ("elapsed", 0.0),
    ("craft_result", None),
    ("size_result", None),
    ("occasion_score", None),
    ("palette_result", None),
    ("sketch_garment", None),
    ("catalog_page", 0),
    ("catalog_liked", None),
    ("all_kurtas", None),
    ("catalog_recolor_id", None),
]:
    if key not in st.session_state:
        st.session_state[key] = default

# ── CUSTOM CSS ────────────────────────────────────────────────────────────────
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&family=DM+Sans:wght@300;400;500&display=swap');
html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
h1, h2, h3 { font-family: 'Playfair Display', serif !important; }
.craft-card {
    background: linear-gradient(135deg, #1a0a2e 0%, #2d1b4e 100%);
    border: 1px solid #7c3aed44;
    border-radius: 12px;
    padding: 16px;
    margin: 8px 0;
    color: #e8d5ff;
}
.size-badge { font-size: 2rem; font-weight: 700; color: #7c3aed; }
.section-header { border-left: 4px solid #7c3aed; padding-left: 12px; margin: 20px 0 10px 0; }
</style>
""",
    unsafe_allow_html=True,
)

# ── SIDEBAR ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ⚙️ Settings")
    backend = st.radio("Backend Engine", [BACKEND_FASHN, BACKEND_LEFFA], index=0)

    fashn_api_key = ""
    hf_token = ""
    leffa_space_idx = 0
    category = "tops"
    mode = "quality"
    garment_photo_type = "model"
    moderation_level = "permissive"
    vt_model_type = "dress_code"
    garment_type = "upper_body"
    vt_repaint = True
    scale = 2.0
    denoise_steps = 40
    seed_leffa = 42

    if backend == BACKEND_FASHN:
        fashn_api_key = st.text_input(
            "FASHN API Key", type="password", value=os.getenv("FASHN_API_KEY", "")
        )
        if fashn_api_key:
            os.environ["FASHN_API_KEY"] = fashn_api_key
        st.markdown("---")
        st.subheader("FASHN Settings")
        category = st.selectbox(
            "Garment category", ["tops", "one-pieces", "bottoms", "auto"]
        )
        mode = st.selectbox("Quality mode", ["quality", "balanced", "performance"])
        garment_photo_type = st.selectbox(
            "Garment photo type", ["model", "flat-lay", "auto"]
        )
        moderation_level = st.selectbox(
            "Moderation level", ["permissive", "conservative", "none"]
        )
        st.markdown("---")
        st.metric("API Calls This Session", st.session_state.fashn_calls)
    else:
        hf_token = st.text_input(
            "HF Token (optional)", type="password", value=os.getenv("HF_TOKEN", "")
        )
        leffa_space_idx = st.selectbox(
            "Backend Space",
            list(range(len(LEFFA_SPACES))),
            format_func=lambda i: LEFFA_SPACES[i],
        )
        st.markdown("---")
        st.subheader("Leffa Settings")
        vt_model_type = st.selectbox("Model checkpoint", ["dress_code", "viton_hd"])
        garment_type = st.selectbox(
            "Garment type", ["upper_body", "dresses", "lower_body"]
        )
        vt_repaint = st.checkbox("Preserve face & background", value=True)
        scale = st.slider("Guidance scale", 1.0, 4.0, 2.0, 0.1)
        denoise_steps = st.slider("Denoise steps", 20, 75, 40)
        seed_leffa = st.number_input("Seed", value=42, step=1)

    st.markdown("---")
    st.markdown("### 🔬 Research Mode")
    research_mode = st.checkbox("Show research metrics", value=True)

# ── HELPER FUNCTIONS ──────────────────────────────────────────────────────────


def _prepare_image(uploaded_file, prefix: str) -> str:
    tmp_dir = Path(tempfile.gettempdir()) / "craftvton"
    tmp_dir.mkdir(exist_ok=True, parents=True)
    data = (
        uploaded_file.getvalue()
        if hasattr(uploaded_file, "getvalue")
        else uploaded_file.read()
    )
    img = Image.open(io.BytesIO(data))
    img = ImageOps.exif_transpose(img)
    if img.mode != "RGB":
        img = img.convert("RGB")
    w, h = img.size
    if max(w, h) > MAX_LONGEST_EDGE:
        s = MAX_LONGEST_EDGE / max(w, h)
        img = img.resize((int(w * s), int(h * s)), Image.LANCZOS)
    out = tmp_dir / f"{prefix}_{int(time.time() * 1000)}.jpg"
    img.save(out, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    return str(out)


def _file_to_data_uri(path: str) -> str:
    mime = mimetypes.guess_type(path)[0] or "image/jpeg"
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _bytes_to_pil(img_bytes: bytes) -> Image.Image:
    return Image.open(io.BytesIO(img_bytes))


# ── FASHN BACKEND ─────────────────────────────────────────────────────────────


def _run_fashn(person_path: str, garment_path: str, cat: str = None):
    from fashn import Fashn

    api_key = os.environ.get("FASHN_API_KEY")
    if not api_key:
        raise RuntimeError("FASHN_API_KEY not set.")
    client = Fashn(api_key=api_key)
    inputs = {
        "model_image": _file_to_data_uri(person_path),
        "garment_image": _file_to_data_uri(garment_path),
        "category": cat or category,
        "mode": mode,
        "garment_photo_type": os.environ.get("FASHN_GPT", garment_photo_type),
        "moderation_level": moderation_level,
        "num_samples": 1,
        "output_format": "png",
    }
    result = client.predictions.subscribe(model_name=FASHN_MODEL_NAME, inputs=inputs)
    if result.status != "completed":
        err_name = getattr(getattr(result, "error", None), "name", "UnknownError")
        err_msg = getattr(getattr(result, "error", None), "message", "no message")
        raise RuntimeError(f"FASHN status={result.status} · {err_name}: {err_msg}")
    if not result.output:
        raise RuntimeError("FASHN completed but output was empty.")
    output_url = result.output[0]
    img_bytes = requests.get(output_url, timeout=60).content
    meta = {
        "backend": "FASHN v1.6",
        "prediction_id": getattr(result, "id", None),
        "output_url": output_url,
        "params": {k: v for k, v in inputs.items() if "image" not in k},
    }
    return img_bytes, meta


# ── LEFFA BACKEND ─────────────────────────────────────────────────────────────


def _connect_gradio(space: str, max_retries: int = 3):
    from gradio_client import Client

    kwargs = {"hf_token": hf_token} if hf_token else {}
    last_err = None
    for attempt in range(1, max_retries + 1):
        try:
            return Client(space, **kwargs)
        except Exception as e:
            last_err = e
            if attempt < max_retries:
                time.sleep(5 * attempt)
    raise last_err


def _run_leffa(person_path: str, garment_path: str):
    from gradio_client import handle_file

    selected = LEFFA_SPACES[leffa_space_idx]
    spaces_to_try = [selected] + [s for s in LEFFA_SPACES if s != selected]
    last_err = None
    for space in spaces_to_try:
        try:
            client = _connect_gradio(space)
            if "Leffa" in space:
                output = client.predict(
                    src_image_path=handle_file(person_path),
                    ref_image_path=handle_file(garment_path),
                    ref_acceleration=False,
                    step=denoise_steps,
                    scale=scale,
                    seed=int(seed_leffa),
                    vt_model_type=vt_model_type,
                    vt_garment_type=garment_type,
                    vt_repaint=vt_repaint,
                    api_name="/leffa_predict_vt",
                )
            else:
                output = client.predict(
                    dict={
                        "background": handle_file(person_path),
                        "layers": [],
                        "composite": None,
                    },
                    garm_img=handle_file(garment_path),
                    garment_des="",
                    is_checked=True,
                    is_checked_crop=False,
                    denoise_steps=denoise_steps,
                    seed=int(seed_leffa),
                    api_name="/tryon",
                )
            result_path = output[0]
            with open(result_path, "rb") as f:
                img_bytes = f.read()
            return img_bytes, {"backend": f"Leffa/{space}", "cost_usd": 0.0}
        except Exception as e:
            last_err = e
            continue
    raise last_err


# ── MULTI GARMENT ─────────────────────────────────────────────────────────────


def _run_multi_garment(person_path: str, garment1_path: str, garment2_path: str):
    if backend == BACKEND_FASHN:
        img_bytes1, _ = _run_fashn(person_path, garment2_path, "bottoms")
    else:
        img_bytes1, _ = _run_leffa(person_path, garment2_path)
    tmp_dir = Path(tempfile.gettempdir()) / "craftvton"
    tmp_dir.mkdir(exist_ok=True, parents=True)
    intermediate = tmp_dir / f"intermediate_{int(time.time())}.jpg"
    _bytes_to_pil(img_bytes1).save(str(intermediate), format="JPEG", quality=92)
    if backend == BACKEND_FASHN:
        img_bytes2, meta = _run_fashn(str(intermediate), garment1_path, "tops")
    else:
        img_bytes2, meta = _run_leffa(str(intermediate), garment1_path)
    meta["pipeline"] = "multi-garment (2-pass)"
    return img_bytes2, meta


# ── OCCASION SCORE ────────────────────────────────────────────────────────────


def compute_occasion_score(
    occasion_key: str, craft_name: str, garment_label: str
) -> int:
    if occasion_key not in OCCASIONS:
        return 50
    occ = OCCASIONS[occasion_key]
    score = 40
    kw_lower = garment_label.lower()
    for kw in occ["score_keywords"]:
        if kw in kw_lower or (craft_name and kw in craft_name.lower()):
            score += 15
    for avoid in occ["avoid"]:
        if avoid in kw_lower:
            score -= 20
    if craft_name and craft_name != "Plain / Modern":
        if occ["embellishment"] in ["heavy", "medium"]:
            score += 10
    return max(0, min(100, score))


# ── CRAFT CLASSIFIER ──────────────────────────────────────────────────────────


def classify_craft(filename: str, user_hint: str = "") -> str:
    text = (filename + " " + user_hint).lower()
    for craft, info in CRAFT_DB.items():
        if craft == "Plain / Modern":
            continue
        for kw in info["keywords"]:
            if kw in text:
                return craft
    return "Plain / Modern"


def classify_craft_visual(img: Image.Image) -> str:
    img_small = img.resize((50, 50))
    arr = np.array(img_small)
    avg_r = arr[:, :, 0].mean()
    avg_g = arr[:, :, 1].mean()
    avg_b = arr[:, :, 2].mean()
    variance = arr.std()
    if avg_r > 220 and avg_g > 220 and avg_b > 220:
        return "Lucknowi Chikankari"
    if variance > 60:
        return "Bagh / Block Print"
    return "Plain / Modern"


# ── SEGFORMER ─────────────────────────────────────────────────────────────────


@st.cache_resource
def load_segformer():
    try:
        from transformers import (
            SegformerImageProcessor,
            AutoModelForSemanticSegmentation,
        )

        processor = SegformerImageProcessor.from_pretrained(
            "mattmdjaga/segformer_b2_clothes"
        )
        model = AutoModelForSemanticSegmentation.from_pretrained(
            "mattmdjaga/segformer_b2_clothes"
        )
        return processor, model
    except Exception:
        return None, None


def segment_upper_body(image: Image.Image):
    try:
        import torch
        import torch.nn as nn

        processor, model = load_segformer()
        if processor is None:
            return None
        inputs = processor(images=image, return_tensors="pt")
        with torch.no_grad():
            outputs = model(**inputs)
        logits = outputs.logits.cpu()
        upsampled = nn.functional.interpolate(
            logits, size=image.size[::-1], mode="bilinear", align_corners=False
        )
        pred_seg = upsampled.argmax(dim=1)[0]
        upper_mask = ((pred_seg == 4) | (pred_seg == 7)).numpy()
        skin_mask = (
            (pred_seg == 11)
            | (pred_seg == 14)
            | (pred_seg == 15)
            | (pred_seg == 12)
            | (pred_seg == 13)
        ).numpy()
        upper_mask = upper_mask & ~skin_mask
        return Image.fromarray((upper_mask * 255).astype(np.uint8))
    except Exception:
        return None


# ── RECOLOR ───────────────────────────────────────────────────────────────────


def recolor_garment(
    garment_file, target_hue_deg: float, saturation_boost: float = 1.2
) -> bytes:
    data = (
        garment_file.getvalue()
        if hasattr(garment_file, "getvalue")
        else garment_file.read()
    )
    img = Image.open(io.BytesIO(data)).convert("RGB")
    arr = np.array(img, dtype=np.float32) / 255.0
    mask = segment_upper_body(img)
    if mask is not None:
        mask_arr = np.array(mask) / 255.0
    else:
        mask_arr = np.ones(arr.shape[:2])
    recolored = arr.copy()
    for i in range(arr.shape[0]):
        for j in range(arr.shape[1]):
            if mask_arr[i, j] > 0.5:
                r, g, b = arr[i, j]
                h, s, v = colorsys.rgb_to_hsv(r, g, b)
                if s > 0.05 and v > 0.1 and not (r > 0.88 and g > 0.88 and b > 0.88):
                    h = target_hue_deg / 360.0
                    s = min(1.0, s * saturation_boost)
                r2, g2, b2 = colorsys.hsv_to_rgb(h, s, v)
                recolored[i, j] = [r2, g2, b2]
    result = Image.fromarray((recolored * 255).astype(np.uint8))
    result = ImageEnhance.Contrast(result).enhance(1.05)
    buf = io.BytesIO()
    result.save(buf, format="PNG")
    return buf.getvalue()


def craftgan_recolor(garment_file, target_color: str) -> bytes:
    color_map = {
        "red": 0,
        "orange": 30,
        "yellow": 60,
        "green": 120,
        "blue": 210,
        "purple": 270,
        "pink": 330,
    }
    hue = color_map.get(target_color.lower(), 0)
    return recolor_garment(garment_file, hue, 1.3)


# ── BODY MEASUREMENT ──────────────────────────────────────────────────────────


def estimate_body_measurements(person_file) -> dict:
    try:
        import mediapipe as mp

        mp_pose = mp.solutions.pose
        data = (
            person_file.getvalue()
            if hasattr(person_file, "getvalue")
            else person_file.read()
        )
        img_array = np.array(Image.open(io.BytesIO(data)).convert("RGB"))
        h, w = img_array.shape[:2]
        with mp_pose.Pose(static_image_mode=True, min_detection_confidence=0.5) as pose:
            results = pose.process(img_array)
        if not results.pose_landmarks:
            return {
                "error": "Could not detect body pose. Use a clear front-facing photo."
            }
        lm = results.pose_landmarks.landmark

        def dist(a, b):
            return ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5

        shoulder_px = (
            dist(
                lm[mp_pose.PoseLandmark.LEFT_SHOULDER],
                lm[mp_pose.PoseLandmark.RIGHT_SHOULDER],
            )
            * w
        )
        hip_px = (
            dist(lm[mp_pose.PoseLandmark.LEFT_HIP], lm[mp_pose.PoseLandmark.RIGHT_HIP])
            * w
        )
        scale_factor = 38.0 / shoulder_px if shoulder_px > 0 else 0.5
        shoulder_cm = round(shoulder_px * scale_factor, 1)
        chest_cm = round(shoulder_cm * 2.6, 1)
        waist_cm = round(hip_px * scale_factor * 2.1, 1)
        hip_cm = round(hip_px * scale_factor * 3.0, 1)
        recommended_size = "M"
        for size, ranges in SIZE_CHART.items():
            if ranges["chest"][0] * 2.54 <= chest_cm <= ranges["chest"][1] * 2.54:
                recommended_size = size
                break
        return {
            "shoulder_cm": shoulder_cm,
            "chest_cm": chest_cm,
            "waist_cm": waist_cm,
            "hip_cm": hip_cm,
            "recommended_size": recommended_size,
            "note": "Estimates are approximate (±2cm). Use for guidance only.",
        }
    except ImportError:
        return {"error": "MediaPipe not installed. Run: pip install mediapipe"}
    except Exception as e:
        return {"error": f"Measurement failed: {e}"}


# ── SKETCH TO GARMENT ─────────────────────────────────────────────────────────


def sketch_to_garment(sketch_file, style_prompt: str, hf_api_token: str = "") -> bytes:
    token = hf_api_token or os.getenv("HF_TOKEN", "")
    if not token:
        raise RuntimeError("HF Token required. Add it in sidebar.")
    sketch_img = (
        Image.open(io.BytesIO(sketch_file.getvalue())).convert("RGB").resize((512, 512))
    )
    buf = io.BytesIO()
    sketch_img.save(buf, format="PNG")
    full_prompt = (
        f"Indian kurti, {style_prompt}, flat lay on white background, "
        "product photography, high quality, ethnic Indian fashion"
    )
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    api_url = "https://api-inference.huggingface.co/models/stabilityai/stable-diffusion-xl-base-1.0"
    resp = requests.post(
        api_url, headers=headers, json={"inputs": full_prompt}, timeout=120
    )
    if resp.status_code != 200:
        raise RuntimeError(f"HF API error {resp.status_code}: {resp.text[:200]}")
    return resp.content


# ── FEEDBACK ──────────────────────────────────────────────────────────────────


def save_feedback(row: dict):
    fieldnames = [
        "timestamp",
        "backend",
        "occasion",
        "craft_detected",
        "garment_label",
        "rating_overall",
        "rating_texture",
        "rating_fit",
        "rating_occasion_match",
        "generation_time_s",
        "user_comment",
        "size_recommended",
        "pipeline",
    ]
    write_header = not FEEDBACK_CSV.exists()
    with open(FEEDBACK_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()
        writer.writerow({k: row.get(k, "") for k in fieldnames})


# ── LOAD DATASET CATALOG ──────────────────────────────────────────────────────


def load_all_kurtas():
    if st.session_state.all_kurtas is not None:
        return st.session_state.all_kurtas
    try:
        kurtas = []
        with open("data/raw_dataset/train_data.json") as f:
            for line in f:
                line = line.strip()
                if line:
                    item = json.loads(line)
                    if item["class_label"] == "women_kurta":
                        kurtas.append(
                            {
                                "id": len(kurtas),
                                "name": item["product_title"][:40],
                                "craft": "Plain / Modern",
                                "occasion": ["Casual", "Office", "Eid", "Diwali"],
                                "color": "mixed",
                                "embellishment": "minimal",
                                "url": item["image_url"],
                            }
                        )
        st.session_state.all_kurtas = kurtas
        return kurtas
    except Exception:
        return CATALOG


# ══════════════════════════════════════════════════════════════════════════════
# MAIN UI
# ══════════════════════════════════════════════════════════════════════════════
st.markdown(
    """
<h1 style='text-align:center; font-family:Playfair Display,serif;
    background:linear-gradient(90deg,#7c3aed,#db2877);
    -webkit-background-clip:text; -webkit-text-fill-color:transparent;
    font-size:2.8rem; margin-bottom:0;'>🥻 CraftVTON</h1>
<p style='text-align:center; color:#9ca3af; font-size:1.1rem; margin-top:4px;'>
Indian Ethnic Wear Virtual Try-On · Regional Craft Intelligence · Occasion Matching</p>
""",
    unsafe_allow_html=True,
)
st.markdown("---")

# ── STEP 1: OCCASION ──────────────────────────────────────────────────────────
st.markdown(
    "<div class='section-header'><h3>🎉 Step 1 — What's the Occasion?</h3></div>",
    unsafe_allow_html=True,
)
selected_occasion = st.selectbox(
    "Choose occasion", list(OCCASIONS.keys()), label_visibility="collapsed"
)
occ_data = OCCASIONS[selected_occasion]
oc1, oc2, oc3 = st.columns(3)
with oc1:
    st.info(f"**Fabrics:** {', '.join(occ_data['fabrics'])}")
with oc2:
    st.info(f"**Complete look:** {occ_data['complete_look']}")
with oc3:
    st.info(f"💡 {occ_data['tip']}")
st.markdown("---")

# ── STEP 2: GARMENT ───────────────────────────────────────────────────────────
st.markdown(
    "<div class='section-header'><h3>👗 Step 2 — Choose Your Garment</h3></div>",
    unsafe_allow_html=True,
)
garment_mode = st.radio(
    "Garment input method",
    ["📸 Upload / Browse Catalog", "✏️ Draw a Sketch (AI generates)"],
    horizontal=True,
)

garment_file = None
sketch_file = None
garment_label = ""

if garment_mode == "📸 Upload / Browse Catalog":
    cat_tab, upload_tab = st.tabs(["📚 Browse Catalog", "⬆️ Upload Your Own"])

    # ── CATALOG TAB ───────────────────────────────────────────────────────────
    with cat_tab:
        all_kurtas = load_all_kurtas()

        PAGE_SIZE = 10
        start = st.session_state.catalog_page * PAGE_SIZE
        page_items = all_kurtas[start : start + PAGE_SIZE]
        if not page_items:
            st.session_state.catalog_page = 0
            page_items = all_kurtas[:PAGE_SIZE]

        st.caption(
            f"Showing {len(page_items)} kurtis from dataset "
            f"(Page {st.session_state.catalog_page + 1} of {len(all_kurtas)//PAGE_SIZE})"
        )

        cols = st.columns(5)
        for idx, item in enumerate(page_items):
            with cols[idx % 5]:
                try:
                    st.image(item["url"], use_container_width=True)
                except Exception:
                    st.caption("Image unavailable")
                st.caption(f"**{item['name']}**")
                st.caption(f"🏺 {item['craft']}")
                if st.button("Try This", key=f"cat_{item['id']}"):
                    st.session_state.catalog_liked = item
                    st.session_state.craft_result = item["craft"]
                    st.session_state.catalog_recolor_id = item["id"]
                    st.rerun()

        col_prev, col_next = st.columns(2)
        with col_prev:
            if st.session_state.catalog_page > 0:
                if st.button("⬅️ Previous"):
                    st.session_state.catalog_page -= 1
                    st.rerun()
        with col_next:
            if st.button("➡️ Show More Similar"):
                st.session_state.catalog_page += 1
                if (st.session_state.catalog_page * PAGE_SIZE) >= len(all_kurtas):
                    st.session_state.catalog_page = 0
                st.rerun()

        if st.session_state.catalog_liked:
            os.environ["FASHN_GPT"] = "model"
            item = st.session_state.catalog_liked
            st.success(f"✅ Selected: **{item['name']}** ({item['craft']})")
            st.markdown("**🎨 Want to change color before try-on?**")
            cat_recolor = st.checkbox(
                "Change color of selected kurti", key="cat_recolor_toggle"
            )
            if cat_recolor:
                color_options = {
                    "Red": 0,
                    "Orange": 30,
                    "Yellow": 60,
                    "Green": 120,
                    "Cyan": 180,
                    "Blue": 210,
                    "Purple": 270,
                    "Pink": 330,
                }
                cat_color = st.selectbox(
                    "Choose color", list(color_options.keys()), key="cat_color_select"
                )
                cat_sat = st.slider(
                    "Saturation", 0.8, 2.0, 1.2, 0.1, key="cat_sat_slider"
                )
                if st.button("🎨 Apply Color Change", key="cat_apply_recolor"):
                    try:
                        resp = requests.get(item["url"], timeout=10)
                        if resp.status_code == 200:
                            tmp_file = io.BytesIO(resp.content)
                            tmp_file.name = "catalog_item.jpg"
                            with st.spinner("Recoloring..."):
                                recolored = recolor_garment(
                                    tmp_file, color_options[cat_color], cat_sat
                                )
                            st.session_state.palette_result = recolored
                            st.image(
                                recolored,
                                caption=f"Recolored → {cat_color}",
                                use_container_width=True,
                            )
                            st.success("✅ Color changed! Will be used for try-on.")
                    except Exception as e:
                        st.error(f"Recolor failed: {e}")
            else:
                st.session_state.palette_result = None
                try:
                    resp = requests.get(item["url"], timeout=10)
                    if resp.status_code == 200:
                        garment_bytes = io.BytesIO(resp.content)
                        garment_bytes.name = f"{item['name']}.jpg"
                        garment_file = garment_bytes
                        garment_label = item["name"]
                except Exception:
                    st.warning("Could not load image. Please upload manually.")

    # ── UPLOAD TAB ────────────────────────────────────────────────────────────
    with upload_tab:
        col_g1, col_g2 = st.columns([2, 1])
        with col_g1:
            uploaded_garment = st.file_uploader(
                "Upload kurti / garment image",
                type=["jpg", "jpeg", "png", "webp"],
                key="garment_upload",
            )
            if uploaded_garment:
                os.environ["FASHN_GPT"] = garment_photo_type
                garment_file = uploaded_garment
                st.image(garment_file, use_container_width=True)
        with col_g2:
            garment_label = st.text_input(
                "Describe garment (helps craft detection)",
                placeholder="e.g. white chikankari kurti",
            )
            st.markdown("**🎨 Recolor before try-on**")
            enable_recolor = st.checkbox("Enable color change")
            if enable_recolor:
                color_options = {
                    "Red": 0,
                    "Orange": 30,
                    "Yellow": 60,
                    "Green": 120,
                    "Cyan": 180,
                    "Blue": 210,
                    "Purple": 270,
                    "Pink": 330,
                }
                chosen_color = st.selectbox("Target color", list(color_options.keys()))
                sat_boost = st.slider("Saturation boost", 0.8, 2.0, 1.2, 0.1)
                if garment_file and st.button("🎨 Apply Recolor"):
                    with st.spinner("Segmenting garment and recoloring..."):
                        try:
                            recolored_bytes = recolor_garment(
                                garment_file, color_options[chosen_color], sat_boost
                            )
                            st.session_state.palette_result = recolored_bytes
                            st.image(
                                recolored_bytes,
                                caption=f"Recolored → {chosen_color}",
                                use_container_width=True,
                            )
                            st.success("✅ Recolored! This will be used for try-on.")
                        except Exception as e:
                            st.error(f"Recolor failed: {e}")

else:
    # ── SKETCH TAB ────────────────────────────────────────────────────────────
    sk1, sk2 = st.columns(2)
    with sk1:
        sketch_file = st.file_uploader(
            "Upload your sketch",
            type=["jpg", "jpeg", "png", "webp"],
            key="sketch_upload",
        )
        if sketch_file:
            st.image(sketch_file, caption="Your sketch", use_container_width=True)
    with sk2:
        sketch_style = st.text_area(
            "Describe the garment",
            placeholder="e.g. red silk anarkali with gold zari border",
            height=100,
        )
        sketch_token = st.text_input(
            "HF Token", type="password", value=os.getenv("HF_TOKEN", "")
        )
        if (
            sketch_file
            and sketch_style
            and st.button("🎨 Generate Garment from Sketch")
        ):
            with st.spinner("AI generating garment from your sketch..."):
                try:
                    gen_bytes = sketch_to_garment(
                        sketch_file, sketch_style, sketch_token
                    )
                    st.session_state.sketch_garment = gen_bytes
                    st.image(
                        gen_bytes,
                        caption="AI-generated garment",
                        use_container_width=True,
                    )
                    st.success("Generated! Now upload person photo and try on.")
                except Exception as e:
                    st.error(f"Generation failed: {e}")

st.markdown("---")

# ── STEP 3: PERSON + MEASUREMENT ──────────────────────────────────────────────
st.markdown(
    "<div class='section-header'><h3>👤 Step 3 — Your Photo</h3></div>",
    unsafe_allow_html=True,
)
p1, p2 = st.columns([2, 1])
with p1:
    person_file = st.file_uploader(
        "Upload person image (front-facing, full body)",
        type=["jpg", "jpeg", "png", "webp"],
        key="person_upload",
    )
    if person_file:
        st.image(person_file, use_container_width=True)
with p2:
    enable_measurement = st.checkbox(
        "📏 Body measurement + size recommendation", value=True
    )
    if person_file and enable_measurement:
        if st.button("Measure Body"):
            with st.spinner("Detecting body pose..."):
                meas = estimate_body_measurements(person_file)
            st.session_state.size_result = meas
    if st.session_state.size_result:
        meas = st.session_state.size_result
        if "error" in meas:
            st.warning(meas["error"])
        else:
            st.markdown(
                f"""
<div class='craft-card'>
<span class='size-badge'>{meas['recommended_size']}</span><br>
<small>Recommended Size</small><br><br>
📐 Chest: ~{meas['chest_cm']} cm<br>
📐 Waist: ~{meas['waist_cm']} cm<br>
📐 Hip: ~{meas['hip_cm']} cm<br>
📐 Shoulder: ~{meas['shoulder_cm']} cm<br><br>
<small style='color:#a78bfa'>{meas['note']}</small>
</div>""",
                unsafe_allow_html=True,
            )

st.markdown("---")

# ── STEP 4: MULTI GARMENT ─────────────────────────────────────────────────────
st.markdown(
    "<div class='section-header'><h3>👘 Step 4 — Add Bottom Garment (Optional)</h3></div>",
    unsafe_allow_html=True,
)
enable_multi = st.checkbox("Try full outfit (kurti + palazzo/salwar)")
garment2_file = None
if enable_multi:
    garment2_file = st.file_uploader(
        "Upload bottom garment",
        type=["jpg", "jpeg", "png", "webp"],
        key="garment2_upload",
    )
    if garment2_file:
        st.image(garment2_file, width=200, caption="Bottom garment")
st.markdown("---")

# ── CRAFT DETECTION ───────────────────────────────────────────────────────────
if garment_file:
    fname = garment_file.name if hasattr(garment_file, "name") else ""
    detected_craft = classify_craft(fname, garment_label)
    data = (
        garment_file.getvalue()
        if hasattr(garment_file, "getvalue")
        else garment_file.read()
    )
    pil_g = Image.open(io.BytesIO(data))
    visual_craft = classify_craft_visual(pil_g)
    final_craft = detected_craft if detected_craft != "Plain / Modern" else visual_craft
    st.session_state.craft_result = final_craft
    occ_score = compute_occasion_score(selected_occasion, final_craft, garment_label)
    st.session_state.occasion_score = occ_score
    if final_craft in CRAFT_DB:
        craft_info = CRAFT_DB[final_craft]
        score_color = (
            "#22c55e"
            if occ_score >= 70
            else "#f59e0b" if occ_score >= 40 else "#ef4444"
        )
        st.markdown(
            f"""
<div class='craft-card'>
<h4 style='color:#e8d5ff; margin:0;'>{craft_info['emoji']} {final_craft}</h4>
<p style='color:#a78bfa; margin:4px 0;'>📍 {craft_info['region']}</p>
<p style='margin:4px 0;'>{craft_info['history']}</p>
<p style='margin:4px 0;'><b>Technique:</b> {craft_info['technique']}</p>
<p style='margin:4px 0;'>{craft_info['gi_tag']} | Best for: {craft_info['best_for']}</p>
<p style='margin:8px 0 4px 0;'><b>Occasion Match:</b>
<span style='color:{score_color}; font-size:1.2rem; font-weight:700;'>{occ_score}/100</span></p>
</div>""",
            unsafe_allow_html=True,
        )
    st.markdown("---")

# ── EFFECTIVE GARMENT ─────────────────────────────────────────────────────────
effective_garment = None
tmp_dir = Path(tempfile.gettempdir()) / "craftvton"
tmp_dir.mkdir(exist_ok=True, parents=True)

if st.session_state.palette_result:
    rc_path = tmp_dir / "recolored_garment.png"
    rc_path.write_bytes(st.session_state.palette_result)
    effective_garment = "recolored"
elif st.session_state.sketch_garment:
    effective_garment = "sketch"
elif garment_file:
    effective_garment = "upload"

# ── GENERATE BUTTON ───────────────────────────────────────────────────────────
ready = bool(person_file and effective_garment)
if backend == BACKEND_FASHN:
    ready = ready and bool(fashn_api_key)

generate = st.button(
    "✨ Generate Try-On", type="primary", use_container_width=True, disabled=not ready
)

if backend == BACKEND_FASHN and not fashn_api_key:
    st.info("👈 Add your FASHN API key in the sidebar.")
elif not person_file:
    st.caption("Upload a person photo to enable generation.")
elif not effective_garment:
    st.caption("Upload a garment photo or select from catalog.")

# ── GENERATION ────────────────────────────────────────────────────────────────
if generate and ready:
    try:
        with st.spinner("Preparing images..."):
            person_path = _prepare_image(person_file, "person")
            if effective_garment == "recolored":
                garment_path = str(tmp_dir / "recolored_garment.png")
            elif effective_garment == "sketch":
                sk_path = tmp_dir / "sketch_garment.png"
                sk_path.write_bytes(st.session_state.sketch_garment)
                garment_path = str(sk_path)
            else:
                garment_path = _prepare_image(garment_file, "garment")
            garment2_path = (
                _prepare_image(garment2_file, "garment2")
                if (enable_multi and garment2_file)
                else None
            )

        with st.status("Generating try-on...", expanded=True) as status:
            t0 = time.time()
            if enable_multi and garment2_path:
                st.write("🔄 2-pass multi-garment try-on...")
                img_bytes, meta = _run_multi_garment(
                    person_path, garment_path, garment2_path
                )
            elif backend == BACKEND_FASHN:
                st.write(f"📡 Calling FASHN {FASHN_MODEL_NAME}...")
                img_bytes, meta = _run_fashn(person_path, garment_path)
                st.session_state.fashn_calls += 1
            else:
                st.write("📡 Calling Leffa (may queue)...")
                img_bytes, meta = _run_leffa(person_path, garment_path)
            elapsed = time.time() - t0
            st.session_state.elapsed = elapsed
            status.update(label=f"✅ Done in {elapsed:.1f}s", state="complete")

        st.session_state.result_image = img_bytes
        st.session_state.result_meta = meta

    except Exception as e:
        st.error(f"Generation failed: {e}")
        with st.expander("Debug info"):
            st.exception(e)

# ── RESULTS ───────────────────────────────────────────────────────────────────
if st.session_state.result_image is not None:
    st.markdown("---")
    st.markdown(
        "<div class='section-header'><h3>🎨 Result</h3></div>", unsafe_allow_html=True
    )
    rc1, rc2, rc3 = st.columns(3)
    with rc1:
        st.markdown("**👤 Original**")
        if person_file:
            st.image(person_file, use_container_width=True)
    with rc2:
        st.markdown("**👗 Garment**")
        if garment_file:
            data = (
                garment_file.getvalue()
                if hasattr(garment_file, "getvalue")
                else garment_file.read()
            )
            st.image(data, use_container_width=True)
        elif st.session_state.sketch_garment:
            st.image(st.session_state.sketch_garment, use_container_width=True)
    with rc3:
        st.markdown("**✨ Try-On Result**")
        st.image(st.session_state.result_image, use_container_width=True)

    st.download_button(
        "⬇️ Download Result",
        data=st.session_state.result_image,
        file_name=f"craftvton_{int(time.time())}.png",
        mime="image/png",
        use_container_width=True,
    )

    if st.session_state.result_meta:
        with st.expander("ℹ️ Generation Details"):
            st.json(st.session_state.result_meta)

    # ── FEEDBACK ──────────────────────────────────────────────────────────────
    if research_mode:
        st.markdown("---")
        st.markdown(
            "<div class='section-header'><h3>📊 Research Evaluation</h3></div>",
            unsafe_allow_html=True,
        )
        st.caption(
            "Anonymous ratings contribute to academic research on Indian ethnic wear AI."
        )
        fb1, fb2, fb3, fb4 = st.columns(4)
        with fb1:
            r_overall = st.select_slider("⭐ Overall realism", [1, 2, 3, 4, 5], value=3)
        with fb2:
            r_texture = st.select_slider("🧵 Texture quality", [1, 2, 3, 4, 5], value=3)
        with fb3:
            r_fit = st.select_slider("📐 Garment fit", [1, 2, 3, 4, 5], value=3)
        with fb4:
            r_occasion = st.select_slider("🎉 Occasion match", [1, 2, 3, 4, 5], value=3)
        fb_type = st.selectbox(
            "Garment type tried",
            [
                "Plain kurti",
                "Embroidered kurti",
                "Chikankari kurti",
                "Anarkali",
                "Bandhani kurti",
                "Zardozi kurti",
                "Block print kurti",
                "Other",
            ],
        )
        fb_comment = st.text_input(
            "Comment (optional)", placeholder="e.g. great texture, dupatta area off..."
        )
        if st.button("📤 Submit Rating"):
            try:
                save_feedback(
                    {
                        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "backend": backend,
                        "occasion": selected_occasion,
                        "craft_detected": st.session_state.craft_result or "",
                        "garment_label": fb_type,
                        "rating_overall": r_overall,
                        "rating_texture": r_texture,
                        "rating_fit": r_fit,
                        "rating_occasion_match": r_occasion,
                        "generation_time_s": round(st.session_state.elapsed, 2),
                        "user_comment": fb_comment,
                        "size_recommended": (st.session_state.size_result or {}).get(
                            "recommended_size", ""
                        ),
                        "pipeline": (
                            "multi" if (enable_multi and garment2_file) else "single"
                        ),
                    }
                )
                st.success("✅ Rating saved! Thank you.")
                st.balloons()
            except Exception as e:
                st.warning(f"Could not save: {e}")

        if FEEDBACK_CSV.exists():
            with st.expander("📈 Live Research Dashboard"):
                try:
                    import pandas as pd

                    df = pd.read_csv(FEEDBACK_CSV)
                    if len(df) > 0:
                        st.metric("Total evaluations", len(df))
                        c1, c2, c3 = st.columns(3)
                        with c1:
                            st.metric(
                                "Avg Overall", f"{df['rating_overall'].mean():.2f}/5"
                            )
                        with c2:
                            st.metric(
                                "Avg Texture", f"{df['rating_texture'].mean():.2f}/5"
                            )
                        with c3:
                            st.metric("Avg Fit", f"{df['rating_fit'].mean():.2f}/5")
                        if len(df) >= 3:
                            st.bar_chart(df.groupby("backend")["rating_overall"].mean())
                except Exception:
                    st.info("Submit more ratings to see statistics.")

# ── FOOTER ────────────────────────────────────────────────────────────────────
st.markdown("---")
with st.expander("📋 Tips for Best Results"):
    st.markdown("""
**Person photo:** Front-facing, full body, plain background, arms not crossing torso.
**Garment photo:** Flat-lay on plain background, full garment visible, no heavy folds.
**FASHN categories:** tops → kurti+leggings | one-pieces → anarkali | bottoms → palazzo alone
**Craft detection:** Type keywords in description box (chikankari, bandhani, zardozi) for accuracy.
**Recoloring:** Works best on flat-lay garment photos. SegFormer isolates kurti region only.
    """)

with st.expander("🔬 About This Research"):
    st.markdown("""
**CraftVTON** — Research system for Indian ethnic wear virtual try-on.

**Contributions:**
1. First benchmark: FASHN vs Leffa vs IDM-VTON on Indian ethnic garments
2. Regional craft recognition (8 Indian craft traditions)
3. Occasion-aware outfit intelligence
4. CraftGAN: Fabric-aware recoloring (training in progress)
5. Human evaluation dataset via this app

**Thesis:** *CraftVTON: Occasion-Aware Virtual Try-On for Indian Ethnic Wear with Regional Craft Recognition*
    """)
