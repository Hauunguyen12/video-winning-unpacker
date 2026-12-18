"""Configuration, extraction profiles, pacing bands, and Hook Vault heuristics."""

from dataclasses import dataclass
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class UnpackProfile:
    name: str
    label: str
    hook_duration_sec: float
    hook_fps: float
    hook_tile_width: int
    body_tile_width: int
    body_max_tiles_per_sheet: int
    body_mode: str  # "balanced" | "ultra" | "fast"
    sharpness_window_sec: float
    sharpness_samples: int
    scene_threshold: float
    extract_optical_flow: bool


PROFILES: Dict[str, UnpackProfile] = {
    "balanced": UnpackProfile(
        name="balanced",
        label="Balanced (Mặc định)",
        hook_duration_sec=5.0,
        hook_fps=2.0,
        hook_tile_width=360,
        body_tile_width=270,
        body_max_tiles_per_sheet=30,
        body_mode="balanced",
        sharpness_window_sec=0.15,
        sharpness_samples=5,
        scene_threshold=27.0,
        extract_optical_flow=True,
    ),
    "ultra": UnpackProfile(
        name="ultra",
        label="Ultra-Detail",
        hook_duration_sec=5.0,
        hook_fps=3.0,
        hook_tile_width=360,
        body_tile_width=360,
        body_max_tiles_per_sheet=24,
        body_mode="ultra",
        sharpness_window_sec=0.15,
        sharpness_samples=5,
        scene_threshold=22.0,
        extract_optical_flow=True,
    ),
    "fast": UnpackProfile(
        name="fast",
        label="Fast-Scan (Batch)",
        hook_duration_sec=5.0,
        hook_fps=1.0,
        hook_tile_width=320,
        body_tile_width=240,
        body_max_tiles_per_sheet=30,
        body_mode="fast",
        sharpness_window_sec=0.10,
        sharpness_samples=3,
        scene_threshold=27.0,
        extract_optical_flow=False,
    ),
}

# Silence / Audio thresholds (Layer 1)
FIRST_WORD_DEAD_AIR_SEC = 0.5
ASMR_SILENCE_MIN_SEC = 0.6
SILENCE_NOISE_DB = -35.0

# Shot engagement thresholds (Layer 3 & 5)
STATIC_RISK_DURATION_SEC = 6.0
MUTE_SCRUB_WARN_SEC = 5.0

# Hook Vault 6-branch classification keywords (Layer 2)
HOOK_VAULT_RULES: List[Tuple[str, List[str]]] = [
    (
        "[N1: Kitchen Mix]",
        [
            "mix", "put ", "add ", "pour", "blend", "boil", "cinnamon", "pineapple",
            "lemon", "garlic", "ginger", "honey", "vinegar", "salt", "baking soda",
            "recipe", "drink this", "cup of", "spoon", "teaspoon", "tablespoon",
            "kitchen", "fridge", "trộn", "pha", "nấu", "bỏ vào", "uống", "công thức",
        ],
    ),
    (
        "[N2: THIS vs THIS]",
        [
            " vs ", "versus", "instead of", "stop buying", "difference between",
            "left or right", "this or that", "compare", "better than", "don't use this",
            "use this", "so với", "thay vì", "khác nhau", "cái này hay cái kia",
        ],
    ),
    (
        "[N3: Blame-Shift]",
        [
            "not your fault", "they lied", "doctors won't tell", "nobody tells you",
            "real reason", "secret", "scam", "big pharma", "why you're still",
            "why your", "they don't want", "không phải lỗi", "sự thật là", "lý do thật",
        ],
    ),
    (
        "[N4: Never Ever]",
        [
            "never ", "don't ever", "stop doing", "stop eating", "stop drinking",
            "never put", "never eat", "worst mistake", "đừng bao giờ", "tuyệt đối không",
            "ngừng ngay",
        ],
    ),
    (
        "[N5: Skit]",
        [
            "wait what", "excuse me", "hold on", "bro ", "babe", "honey,", "doctor,",
            "pov:", "me when", "when you", "dialog", "ủa", "khoan đã", "trời ơi",
        ],
    ),
    (
        "[N6: 3 Signs]",
        [
            "3 signs", "three signs", "5 signs", "five signs", "signs your",
            "signs of", "3 things", "three things", "3 reasons", "top 3",
            "3 dấu hiệu", "dấu hiệu", "3 cách", "3 lý do",
        ],
    ),
]


def classify_wps(wps: float) -> str:
    if wps <= 0:
        return "No Speech / ASMR"
    if wps < 2.1:
        return "Slow / Safe"
    if wps <= 2.65:
        return "Omni Sweet Spot"
    return "Seedance Viral Fast"


def classify_video_type(duration_sec: float) -> str:
    return "GROW (<60s)" if duration_sec < 60.0 else "SALES (>=60s)"


def suggest_hook_tag(hook_text: str) -> str:
    cleaned = f" {hook_text.lower().strip()} "
    if not cleaned.strip():
        return "[ASMR / Visual-Only Hook]"
    best_tag = "[Unclassified Hook]"
    best_score = 0
    for tag, keywords in HOOK_VAULT_RULES:
        score = sum(1 for kw in keywords if kw in cleaned)
        if score > best_score:
            best_score = score
            best_tag = tag
    return best_tag
