"""Мүүди – MoodMate-ийн дүр (SVG-ээр код дотор зурагдана, гадаад зураг шаардахгүй).

mascot_svg(expr, color, size)   -> SVG текст
mascot_img(expr, color, size)   -> Streamlit-д <img> болгон харуулах HTML (base64)
FEELING_EXPR / FAMILY_EXPR      -> мэдрэмж бүрт тохирох төрх
"""
import base64
import itertools
import math
from functools import lru_cache
from pathlib import Path

INK = "#2B2D42"
FAMILY_COLOR = {          # Мэдрэмжийн хүрдтэй ойролцоо өнгө
    "Баяртай": "#FFB74D",
    "Хүчтэй": "#8FA3C7",
    "Тайван": "#7FD1A0",
    "Гунигтай": "#8EC5F0",
    "Айсан": "#F3D35B",
    "Ууртай": "#F2899B",
}
_ids = itertools.count(1)


@lru_cache(maxsize=16)
def _expression_sprite_data(name: str) -> str:
    path = Path(__file__).parent / "assets" / "mudi" / "expressions" / f"{name}.png"
    return base64.b64encode(path.read_bytes()).decode("ascii")


def _shade(hexcol, f):
    h = hexcol.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c * f))) for c in (r, g, b))


# ---------------------------------------------------------------- нүд
def _eye(kind, cx, cy, look, body, mirror):
    lx, ly = look
    if kind == "open":
        return (f'<circle cx="{cx}" cy="{cy}" r="13" fill="#fff" stroke="{INK}" stroke-width="3"/>'
                f'<circle cx="{cx+lx}" cy="{cy+ly}" r="6.5" fill="{INK}"/>'
                f'<circle cx="{cx+lx-2}" cy="{cy+ly-2}" r="2.2" fill="#fff"/>')
    if kind == "wide":
        return (f'<circle cx="{cx}" cy="{cy}" r="16" fill="#fff" stroke="{INK}" stroke-width="3"/>'
                f'<circle cx="{cx+lx}" cy="{cy+ly}" r="4" fill="{INK}"/>')
    if kind == "happy":      # ^ хэлбэр
        return f'<path d="M{cx-13} {cy+6} Q{cx} {cy-14} {cx+13} {cy+6}" fill="none" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>'
    if kind == "calm":       # ‿ хэлбэр (аниргүй нүд)
        return f'<path d="M{cx-13} {cy-2} Q{cx} {cy+12} {cx+13} {cy-2}" fill="none" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>'
    if kind == "line":
        return f'<path d="M{cx-12} {cy} L{cx+12} {cy}" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>'
    if kind == "half":
        return (f'<circle cx="{cx}" cy="{cy}" r="13" fill="#fff" stroke="{INK}" stroke-width="3"/>'
                f'<circle cx="{cx+lx}" cy="{cy+ly+3}" r="6.5" fill="{INK}"/>'
                f'<path d="M{cx-14} {cy+1} A14 14 0 0 1 {cx+14} {cy+1} Z" fill="{body}" stroke="{INK}" stroke-width="3" stroke-linejoin="round"/>')
    if kind == "sparkle":
        return (f'<circle cx="{cx}" cy="{cy}" r="15" fill="{INK}"/>'
                f'<circle cx="{cx-5}" cy="{cy-5}" r="5.5" fill="#fff"/><circle cx="{cx+5}" cy="{cy+5}" r="2.6" fill="#fff"/>')
    if kind == "watery":
        return (f'<circle cx="{cx}" cy="{cy}" r="15" fill="{INK}"/>'
                f'<circle cx="{cx-4}" cy="{cy-5}" r="6.5" fill="#fff"/><circle cx="{cx+5}" cy="{cy+5}" r="3" fill="#9BD6FF"/>')
    if kind == "heart":
        return (f'<path d="M{cx} {cy+11} C{cx-24} {cy-6} {cx-9} {cy-20} {cx} {cy-8} '
                f'C{cx+9} {cy-20} {cx+24} {cy-6} {cx} {cy+11}Z" fill="#FF5C8A" stroke="{INK}" stroke-width="2.5" stroke-linejoin="round"/>')
    if kind == "dot":
        return f'<circle cx="{cx}" cy="{cy}" r="5" fill="{INK}"/>'
    if kind == "wink":
        return _eye("happy", cx, cy, look, body, mirror)
    return ""


# ---------------------------------------------------------------- ам
def _mouth(kind, uid):
    s = f'fill="none" stroke="{INK}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"'
    if kind == "smile":
        return f'<path d="M82 130 Q100 150 118 130" {s}/>'
    if kind == "tiny":
        return f'<path d="M90 136 Q100 144 110 136" {s}/>'
    if kind == "smirk":
        return f'<path d="M86 138 Q104 148 118 128" {s}/>'
    if kind == "grin":
        return (f'<clipPath id="m{uid}"><path d="M80 128 Q100 164 120 128Z"/></clipPath>'
                f'<path d="M80 128 Q100 164 120 128Z" fill="{INK}" stroke="{INK}" stroke-width="4" stroke-linejoin="round"/>'
                f'<ellipse cx="100" cy="150" rx="11" ry="8" fill="#FF7A8A" clip-path="url(#m{uid})"/>')
    if kind == "flat":
        return f'<path d="M88 138 L112 138" {s}/>'
    if kind == "frown":
        return f'<path d="M84 146 Q100 128 116 146" {s}/>'
    if kind == "small_frown":
        return f'<path d="M91 144 Q100 135 109 144" {s}/>'
    if kind == "o":
        return f'<ellipse cx="100" cy="140" rx="7" ry="9" fill="{INK}"/>'
    if kind == "wobble":
        return f'<path d="M80 140 q5 -8 10 0 t10 0 t10 0 t10 0" {s}/>'
    if kind == "grit":
        return (f'<rect x="83" y="130" width="34" height="17" rx="5" fill="#fff" stroke="{INK}" stroke-width="4"/>'
                f'<path d="M92 130 V147 M100 130 V147 M108 130 V147 M83 138.5 H117" stroke="{INK}" stroke-width="2.5"/>')
    if kind == "open_sad":
        return f'<path d="M85 148 Q100 124 115 148Z" fill="{INK}" stroke="{INK}" stroke-width="4" stroke-linejoin="round"/>'
    return ""


# ---------------------------------------------------------------- хөмсөг
def _brows(kind):
    s = f'fill="none" stroke="{INK}" stroke-width="4.5" stroke-linecap="round"'
    d = {
        "up": f'<path d="M58 80 Q72 70 86 80" {s}/><path d="M114 80 Q128 70 142 80" {s}/>',
        "angry": f'<path d="M58 72 L86 86" {s}/><path d="M142 72 L114 86" {s}/>',
        "worried": f'<path d="M58 86 L86 74" {s}/><path d="M142 86 L114 74" {s}/>',
        "one_up": f'<path d="M58 84 L86 84" {s}/><path d="M114 76 Q128 66 142 76" {s}/>',
        "flat": f'<path d="M58 80 L86 80" {s}/><path d="M114 80 L142 80" {s}/>',
        "low": f'<path d="M58 80 L86 86" {s}/><path d="M142 80 L114 86" {s}/>',
    }
    return d.get(kind, "")


# ---------------------------------------------------------------- нэмэлт
def _star(x, y, r, col="#FFD93D"):
    return (f'<path d="M{x} {y-r} Q{x+r*.25} {y-r*.25} {x+r} {y} Q{x+r*.25} {y+r*.25} {x} {y+r} '
            f'Q{x-r*.25} {y+r*.25} {x-r} {y} Q{x-r*.25} {y-r*.25} {x} {y-r}Z" fill="{col}"/>')


def _heart(x, y, r, col="#FF5C8A"):
    return (f'<path d="M{x} {y+r} C{x-r*2} {y-r*.5} {x-r*.8} {y-r*1.6} {x} {y-r*.6} '
            f'C{x+r*.8} {y-r*1.6} {x+r*2} {y-r*.5} {x} {y+r}Z" fill="{col}"/>')


def _extra(name):
    return {
        "blush": '<ellipse cx="50" cy="124" rx="11" ry="6.5" fill="#FF7F9A" opacity=".55"/><ellipse cx="150" cy="124" rx="11" ry="6.5" fill="#FF7F9A" opacity=".55"/>',
        "tear": '<path d="M63 116 q-7 13 0 18 q7 -5 0 -18z" fill="#7CC8F8" stroke="#4BA3DC" stroke-width="1.5"/>',
        "tears": ('<path d="M62 114 Q54 140 62 160 Q72 140 66 114Z" fill="#7CC8F8" opacity=".85"/>'
                  '<path d="M138 114 Q146 140 138 160 Q128 140 134 114Z" fill="#7CC8F8" opacity=".85"/>'),
        "sweat": '<path d="M156 66 q-8 14 0 19 q8 -5 0 -19z" fill="#9BD6FF" stroke="#4BA3DC" stroke-width="1.5"/>',
        "sparkles": _star(28, 66, 9) + _star(176, 56, 11) + _star(172, 152, 7),
        "hearts": _heart(160, 52, 7) + _heart(38, 70, 5) + _heart(174, 84, 4),
        "zzz": f'<text x="146" y="62" font-size="22" font-weight="700" fill="{INK}" font-family="Arial">Z</text><text x="162" y="42" font-size="16" font-weight="700" fill="{INK}" font-family="Arial">z</text>',
        "steam": ('<path d="M42 62 Q32 50 42 38" stroke="#E5384B" stroke-width="4" fill="none" stroke-linecap="round"/>'
                  '<path d="M158 62 Q168 50 158 38" stroke="#E5384B" stroke-width="4" fill="none" stroke-linecap="round"/>'),
        "vein": '<path d="M150 50 q6 0 6 6 M162 50 q-6 0 -6 6 M150 66 q6 0 6 -6 M162 66 q-6 0 -6 -6" stroke="#E5384B" stroke-width="3.5" fill="none" stroke-linecap="round"/>',
        "shake": f'<path d="M12 96 l-9 5 M12 112 l-9 -5 M188 96 l9 5 M188 112 l9 -5" stroke="{INK}" stroke-width="3" stroke-linecap="round" opacity=".55"/>',
        "cloud": ('<g opacity=".95"><ellipse cx="160" cy="34" rx="20" ry="11" fill="#9AA7BD"/><circle cx="148" cy="30" r="10" fill="#9AA7BD"/><circle cx="166" cy="27" r="12" fill="#9AA7BD"/>'
                  '<path d="M150 50 l-3 8 M160 50 l-3 8 M170 50 l-3 8" stroke="#6CB4F0" stroke-width="2.5" stroke-linecap="round"/></g>'),
        "thought": '<circle cx="150" cy="58" r="3.5" fill="#fff" stroke="#2B2D42" stroke-width="2"/><circle cx="160" cy="44" r="5" fill="#fff" stroke="#2B2D42" stroke-width="2"/><circle cx="174" cy="26" r="9" fill="#fff" stroke="#2B2D42" stroke-width="2"/>',
        "question": f'<text x="156" y="52" font-size="30" font-weight="800" fill="{INK}" font-family="Arial">?</text>',
        "exclaim": f'<text x="158" y="52" font-size="30" font-weight="800" fill="{INK}" font-family="Arial">!</text>',
    }.get(name, "")


# ---------------------------------------------------------------- төрхүүд
E = lambda eyes, mouth, brows="none", extras=(), look=(0, 0), arms=None, tilt=0, droop=False: dict(
    eyes=eyes, mouth=mouth, brows=brows, extras=list(extras), look=look, arms=arms, tilt=tilt, droop=droop)

EXPR = {
    "joy_big": E("happy", "grin", extras=["blush", "sparkles"], arms="up"),
    "happy": E("happy", "smile", extras=["blush"]),
    "happy_up": E("happy", "smile", "up", ["blush", "sparkles"]),
    "cool": E("open", "smirk", "one_up", ["sparkles"], look=(2, 0)),
    "starry": E("sparkle", "grin", "up", ["sparkles"]),
    "energy": E("sparkle", "grin", extras=["blush"], arms="up"),
    "wink_grin": E(("wink", "open"), "grin", extras=["blush"], look=(2, 0)),
    "determined": E("open", "tiny", "low", look=(1, 0)),
    "warm": E("calm", "smile", extras=["blush"]),
    "proud": E("calm", "grin", extras=["blush", "sparkles"], arms="up"),
    "alert": E("wide", "tiny", "up", look=(0, 0)),
    "thinking_smart": E("open", "smirk", "one_up", ["thought"], look=(4, -4)),
    "surprised": E("wide", "o", "up", ["sparkles"]),
    "calm": E("calm", "tiny", extras=["blush"]),
    "thinking": E("open", "flat", "one_up", ["thought"], look=(4, -4)),
    "love": E("heart", "smile", extras=["blush", "hearts"]),
    "grateful": E("calm", "smile", extras=["blush", "hearts"]),
    "sad": E("watery", "frown", "worried", ["tear"], tilt=-3, droop=True),
    "sad_small": E("open", "small_frown", "worried", look=(0, 4), droop=True),
    "lonely": E("open", "small_frown", "worried", ["cloud"], look=(-3, 5), droop=True),
    "bored": E("half", "flat", "flat", look=(0, 0)),
    "sleepy": E("line", "o", extras=["zzz"], droop=True, tilt=4),
    "cry": E("watery", "open_sad", "worried", ["tears"], droop=True),
    "shy": E("open", "wobble", "worried", ["blush", "sweat"], look=(-5, 4), tilt=5),
    "ashamed": E("open", "small_frown", "worried", ["sweat", "blush"], look=(-3, 6), droop=True, tilt=4),
    "numb": E("dot", "flat", "flat", droop=True),
    "worried": E("open", "wobble", "worried", ["sweat"], look=(3, 2)),
    "scared": E("wide", "o", "worried", ["shake", "sweat"]),
    "thinking_worried": E("open", "wobble", "worried", ["question"], look=(4, -3)),
    "gritted": E("half", "grit", "worried", ["sweat"]),
    "hurt": E("watery", "small_frown", "worried", ["tear"], droop=True),
    "angry": E("open", "grit", "angry", ["steam", "vein"]),
    "angry_side": E("open", "smirk", "angry", ["steam"], look=(6, 0)),
    "annoyed": E("half", "flat", "low", ["vein"], look=(4, 0)),
    "pouty": E("open", "small_frown", "low", look=(-5, 0)),
    "suspicious": E("half", "flat", "one_up", look=(6, 0)),
}

# Map the supplied poses to the closest existing expressions.
EXPRESSION_SPRITES = {
    "joy_big": "excited", "happy": "fun", "happy_up": "excited", "cool": "proud",
    "starry": "creative", "energy": "excited", "wink_grin": "fun",
    "determined": "proud", "warm": "love", "proud": "proud", "alert": "curious",
    "thinking_smart": "curious", "surprised": "surprised", "calm": "relax",
    "thinking": "thinking", "love": "love", "grateful": "love", "sad": "sad",
    "sad_small": "sad", "lonely": "lonely", "bored": "lonely", "sleepy": "tired",
    "cry": "sad", "shy": "anxious", "ashamed": "anxious", "numb": "sad",
    "worried": "anxious", "scared": "tense", "thinking_worried": "thinking",
    "gritted": "tense", "hurt": "hurt", "angry": "angry", "angry_side": "angry",
    "pouty": "hurt", "suspicious": "curious",
}

FAMILY_EXPR = {"Баяртай": "joy_big", "Хүчтэй": "proud", "Тайван": "calm",
               "Гунигтай": "sad", "Айсан": "worried", "Ууртай": "angry"}

FEELING_EXPR = {
 # Баяртай
 "Догдлох": "joy_big", "Эрч хүчтэй": "energy", "Баясгалантай": "happy", "Бүтээлч": "starry",
 "Хөөрөх": "joy_big", "Итгэл дүүрэн": "cool", "Зоримог": "cool", "Урамших": "starry",
 "Хөгжилдөх": "wink_grin", "Ханамжтай": "happy", "Өөдрөг": "happy_up",
 # Хүчтэй
 "Найдвартай": "determined", "Хэрэгцээтэй": "warm", "Хүлээн зөвшөөрөгдөх": "warm",
 "Хүндлэгдэх": "grateful", "Бахархах": "proud", "Соргог": "alert", "Итгэлтэй": "cool",
 "Гярхай": "thinking_smart", "Үнэ цэнтэй": "warm", "Үр бүтээлтэй": "proud",
 "Амжилттай": "joy_big", "Гайхширах": "surprised",
 # Тайван
 "Хангалуун": "calm", "Бодолтой": "thinking", "Дотно": "love", "Хайрлах": "love", "Итгэх": "warm",
 "Халамжлах": "love", "Амрах": "calm", "Хариуцлагатай": "determined", "Амирлангуй": "calm",
 "Энх мэнд": "calm", "Талархсан": "grateful",
 # Гунигтай
 "Гэмших": "ashamed", "Ичих": "shy", "Гутрах": "sad", "Ганцаардах": "lonely", "Уйдах": "bored",
 "Ядрах": "sleepy", "Шаналах": "cry", "Өөрийгөө голох": "ashamed", "Өөрийгөө дутуу үнэлэх": "sad_small",
 "Тусгаарлагдах": "lonely", "Үл хайхрах": "lonely", "Нурмайх": "cry",
 # Айсан
 "Эргэлзэх": "thinking_worried", "Үл тоогдох": "lonely", "Өөрийн үнэ цэнэд эргэлзэх": "numb", "Хүлцэх": "gritted",
 "Найдваргүй": "numb", "Түгших": "worried", "Цөхрөх": "cry", "Утгагүй": "numb",
 "Хангалтгүй": "ashamed", "Тэвдэх": "scared", "Цочирдох": "scared",
 # Ууртай
 "Шархлах": "hurt", "Өс санах": "angry_side", "Цухалдах": "annoyed", "Амиа бодох": "pouty",
 "Үзэн ядах": "angry", "Шүүмжлэх": "annoyed", "Алслагдах": "lonely", "Ёжлон гутаах": "hurt",
 "Хавчигдах": "scared", "Хардах": "suspicious", "Үл итгэх": "suspicious",
}

# 6×6 мэдрэмжийн хүрд (feelings.py). Хуучин нэрс түүхэн бүртгэлд зориулж дээр үлдсэн.
FEELING_EXPR.update({
 "Талархсан": "grateful", "Бахархсан": "proud", "Догдолсон": "joy_big", "Хөгжилтэй": "wink_grin",
 "Найдвар тээсэн": "happy_up", "Дотно": "love",
 "Итгэлтэй": "cool", "Зоригтой": "determined", "Эрч хүчтэй": "energy", "Шийдэмгий": "determined",
 "Тэсвэртэй": "proud", "Урам зоригтой": "starry",
 "Тайвширсан": "calm", "Сэтгэл хангалуун": "happy", "Аюулгүй": "warm", "Төвлөрсөн": "thinking",
 "Ая тухтай": "calm", "Хүлээн зөвшөөрсөн": "calm",
 "Уйтгартай": "sad", "Ганцаардсан": "lonely", "Урам хугарсан": "sad_small", "Гомдсон": "hurt",
 "Гэмшсэн": "ashamed", "Сэтгэл ядарсан": "sleepy",
 "Түгшсэн": "worried", "Санаа зовсон": "thinking_worried", "Сандарсан": "scared", "Эмээсэн": "scared",
 "Ичсэн": "shy", "Дарамттай": "gritted",
 "Бухимдсан": "gritted", "Уцаарласан": "angry_side", "Дургүйцсэн": "pouty", "Хилэгнэсэн": "angry",
 "Атаархсан": "angry_side", "Шударга бусыг мэдэрсэн": "angry",
})


FACE_EXTRAS = {"blush", "tear", "tears", "sweat"}

# хөдөлгөөний бүлэг (CSS анимацийн класс)
ANIM = {"bounce": {"joy_big", "energy", "proud", "wink_grin", "starry", "happy_up", "surprised"},
        "shake": {"angry", "angry_side", "scared", "gritted", "annoyed"},
        "sway": {"sad", "sad_small", "lonely", "cry", "hurt", "ashamed", "numb", "sleepy", "bored", "shy"}}


def anim_for(expr: str) -> str:
    for k, v in ANIM.items():
        if expr in v:
            return "mm-" + k
    return "mm-float"


ACCESSORY_CATALOG = (
    {"id": "glasses", "name": "Candy pop шил", "slot": "face", "layer": 50, "unlock_days": 0},
    {"id": "cap", "name": "Cherry pop малгай", "slot": "head", "layer": 40, "unlock_days": 0},
    {"id": "star_charm", "name": "Kawaii star choker", "slot": "chest", "layer": 30, "unlock_days": 0},
    {"id": "headphones", "name": "Cloudcore чихэвч", "slot": "head", "layer": 40, "unlock_days": 0},
    {"id": "crossbody_bag", "name": "Charm sling цүнх", "slot": "bag", "layer": 20, "unlock_days": 0},
    {"id": "pixel_glasses", "name": "Pixel pop шил", "slot": "face", "layer": 50, "unlock_days": 0},
    {"id": "phone", "name": "Mini phone", "slot": "handheld", "layer": 70, "unlock_days": 0},
    {"id": "hair_clip", "name": "Star clip", "slot": "hair", "layer": 40, "unlock_days": 0},
    {"id": "backpack", "name": "Plush buddy цүнх", "slot": "bag", "layer": 5, "unlock_days": 0},
    {"id": "beanie", "name": "Pastel beanie", "slot": "head", "layer": 40, "unlock_days": 0},
    {"id": "gamepad", "name": "Gamer pad", "slot": "handheld", "layer": 70, "unlock_days": 0},
    {"id": "acne_patch", "name": "Star patch наалт", "slot": "decal", "layer": 60, "unlock_days": 0},
    {"id": "star_charm_alt", "name": "Heart pop choker", "slot": "chest", "layer": 30, "unlock_days": 0},
    {"id": "heart_patch", "name": "Heart patch наалт", "slot": "decal", "layer": 60, "unlock_days": 0},
    {"id": "rimless_glasses", "name": "Y2K star glasses", "slot": "face", "layer": 50, "unlock_days": 0},
    {"id": "bubble_blush", "name": "Bubble blush", "slot": "decal", "layer": 60, "unlock_days": 0},
    {"id": "cyber_visor", "name": "Cyber visor", "slot": "face", "layer": 50, "unlock_days": 0},
    {"id": "cat_beanie", "name": "Cat-ear beanie", "slot": "head", "layer": 40, "unlock_days": 0},
    {"id": "frog_hat", "name": "Frog crochet малгай", "slot": "head", "layer": 40, "unlock_days": 0},
    {"id": "sprout_clip", "name": "Sprout clip", "slot": "hair", "layer": 40, "unlock_days": 0},
    {"id": "trucker_hat", "name": "Y2K trucker малгай", "slot": "head", "layer": 40, "unlock_days": 0},
    {"id": "phone_charms", "name": "Y2K phone charms", "slot": "handheld", "layer": 70, "unlock_days": 0},
    {"id": "boba_tumbler", "name": "Boba tumbler", "slot": "handheld", "layer": 70, "unlock_days": 0},
    {"id": "sticker_skateboard", "name": "Sticker skateboard", "slot": "handheld", "layer": 70, "unlock_days": 0},
    {"id": "fidget_spinner", "name": "Fidget spinner", "slot": "handheld", "layer": 70, "unlock_days": 0},
    {"id": "aura_sparkles", "name": "Viral aura sparkles", "slot": "aura", "layer": 80, "unlock_days": 0},
    {"id": "backward_cap", "name": "Sprout snapback", "slot": "head", "layer": 40, "unlock_days": 0},
    {"id": "face_bandages", "name": "Bandage patch", "slot": "decal", "layer": 60, "unlock_days": 0},
    {"id": "star_heart_patches", "name": "Star + heart patches", "slot": "decal", "layer": 60, "unlock_days": 0},
    {"id": "plush_keychain", "name": "Pocket plush keychain", "slot": "handheld", "layer": 70, "unlock_days": 0},
    {"id": "basketball", "name": "Basketball", "slot": "handheld", "layer": 70, "unlock_days": 0},
    {"id": "handheld_console", "name": "Handheld console", "slot": "handheld", "layer": 70, "unlock_days": 0},
    {"id": "insulated_tumbler", "name": "Insulated tumbler", "slot": "handheld", "layer": 70, "unlock_days": 0},
)

ACCESSORY_DEFAULT_POSITIONS = {
    "glasses": (100, 85),
    "cap": (100, 52),
    "hair_clip": (148, 44),
    "backpack": (36, 136),
    "acne_patch": (146, 103),
    "heart_patch": (146, 103),
    "star_charm": (100, 127),
    "star_charm_alt": (100, 127),
    "headphones": (100, 76),
    "crossbody_bag": (100, 138),
    "pixel_glasses": (100, 85),
    "phone": (158, 144),
    "beanie": (100, 52),
    "gamepad": (158, 144),
    "rimless_glasses": (100, 85),
    "bubble_blush": (100, 103),
    "cyber_visor": (100, 82),
    "cat_beanie": (100, 52),
    "frog_hat": (100, 50),
    "sprout_clip": (148, 44),
    "trucker_hat": (100, 52),
    "phone_charms": (158, 144),
    "boba_tumbler": (152, 144),
    "sticker_skateboard": (160, 138),
    "fidget_spinner": (158, 144),
    "aura_sparkles": (100, 100),
    "backward_cap": (100, 50),
    "face_bandages": (146, 103),
    "star_heart_patches": (100, 103),
    "plush_keychain": (158, 144),
    "basketball": (158, 144),
    "handheld_console": (158, 144),
    "insulated_tumbler": (158, 144),
}

ACCESSORY_LEGACY_POSITIONS = {
    "glasses": (100, 102),
    "cap": (100, 40),
    "hair_clip": (148, 54),
    "backpack": (31, 130),
    "acne_patch": (147, 126),
    "heart_patch": (147, 126),
    "star_charm": (100, 145),
    "star_charm_alt": (100, 145),
    "headphones": (100, 76),
    "crossbody_bag": (100, 137),
    "pixel_glasses": (100, 102),
    "phone": (154, 161),
    "beanie": (100, 40),
    "gamepad": (154, 161),
}

ACCESSORY_DEFAULT_SCALES = {
    "cap": (2.1, 1.5),
    "beanie": (2.1, 1.3),
    "headphones": (1.1, 1.1),
    "backpack": (0.9, 0.9),
    "phone": (0.9, 0.9),
    "cat_beanie": (1.6, 1.0),
    "frog_hat": (1.0, 1.0),
    "trucker_hat": (1.8, 1.5),
    "backward_cap": (1.55, 1.0),
    "sticker_skateboard": (1.0, 0.9),
    "face_bandages": (0.75, 0.75),
    "star_heart_patches": (0.9, 0.9),
    "plush_keychain": (0.82, 0.82),
    "basketball": (0.8, 0.8),
    "handheld_console": (0.85, 0.85),
    "insulated_tumbler": (0.85, 0.85),
}

ACCESSORY_LAYERS = {item["id"]: item["layer"] for item in ACCESSORY_CATALOG}

_LEGACY_ACCESSORIES = {
    "Батганы наалт": "acne_patch",
    "Одон зүүлт": "star_charm",
    "Солонгон одон зүүлт": "star_charm_alt",
    "Од хэлбэрийн наалт": "acne_patch",
}


def _accessory(name: str, x: float, y: float) -> str:
    if name not in ACCESSORY_DEFAULT_POSITIONS:
        raise ValueError(f"Unknown mascot accessory: {name}")
    if (isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x)
            or isinstance(y, bool) or not isinstance(y, (int, float)) or not math.isfinite(y)):
        raise ValueError("Mascot accessory position must contain finite numbers.")

    drawings = {
        "glasses": ('<circle cx="-28" cy="0" r="13" fill="#BDEAFF" fill-opacity=".35" stroke="#2B2D42" stroke-width="3"/>'
                    '<circle cx="28" cy="0" r="13" fill="#BDEAFF" fill-opacity=".35" stroke="#2B2D42" stroke-width="3"/>'
                    '<path d="M-15 0 Q0 -5 15 0 M-41 -2 L-51 -6 M41 -2 L51 -6" fill="none" stroke="#2B2D42" stroke-width="3" stroke-linecap="round"/>'),
        "pixel_glasses": ('<path d="M-47 -12 H-35 V-19 H-11 V-12 H11 V-19 H35 V-12 H47 V8 H40 V16 H12 V10 H-12 V16 H-40 V8 H-47Z" fill="#25233F" stroke="#2B2D42" stroke-width="3" stroke-linejoin="round"/>'
                          '<path d="M-34 -10 H-13 V7 H-34Z M13 -10 H34 V7 H13Z" fill="#75E6E0" fill-opacity=".75"/>'
                          '<path d="M-29 -6 H-23 M18 -6 H24" stroke="#fff" stroke-width="3" stroke-linecap="round"/>'),
        "cap": ('<path d="M-17 4 Q-14 -14 0 -14 Q14 -14 17 4Z" fill="#FF6B6B" stroke="#2B2D42" stroke-width="3"/>'
                '<path d="M-21 4 Q0 -1 23 5 Q15 12 0 10 Q-14 9 -21 4Z" fill="#FFD45C" stroke="#2B2D42" stroke-width="3" stroke-linejoin="round"/>'
                + _star(0, -4, 5, "#fff")),
        "beanie": ('<path d="M-22 8 Q-20 -19 0 -21 Q20 -19 22 8Z" fill="#9B8AFB" stroke="#2B2D42" stroke-width="3"/>'
                   '<path d="M-22 3 Q0 -2 22 3 L22 11 Q0 16 -22 11Z" fill="#FF82B2" stroke="#2B2D42" stroke-width="3"/>'
                   '<circle cx="0" cy="-23" r="6" fill="#FFD45C" stroke="#2B2D42" stroke-width="3"/>'),
        "headphones": ('<path d="M-43 10 V-2 A43 43 0 0 1 43 -2 V10" fill="none" stroke="#7257E8" stroke-width="8" stroke-linecap="round"/>'
                       '<rect x="-52" y="5" width="19" height="32" rx="8" fill="#58D8D0" stroke="#2B2D42" stroke-width="3"/>'
                       '<rect x="33" y="5" width="19" height="32" rx="8" fill="#FF78B3" stroke="#2B2D42" stroke-width="3"/>'
                       '<path d="M-48 13 V29 M48 13 V29" stroke="#fff" stroke-width="3" stroke-linecap="round"/>'),
        "hair_clip": (_star(0, 0, 12, "#FF82B2")
                      + '<path d="M-17 15 L17 15" stroke="#2B2D42" stroke-width="3" stroke-linecap="round"/>'),
        "backpack": ('<path d="M-24 -20 Q-18 -26 -12 -20 L-7 -16 Q0 -19 7 -16 L12 -20 Q18 -26 24 -20 L27 4 Q28 26 0 28 Q-28 26 -27 4Z" fill="#BDA8FF" stroke="#2B2D42" stroke-width="3" stroke-linejoin="round"/>'
                     '<path d="M-18 -18 Q-24 -6 -20 9 M18 -18 Q24 -6 20 9" fill="none" stroke="#FF82B2" stroke-width="4" stroke-linecap="round"/>'
                     '<circle cx="-9" cy="-1" r="2.5" fill="#2B2D42"/><circle cx="9" cy="-1" r="2.5" fill="#2B2D42"/>'
                     '<path d="M-5 8 Q0 12 5 8" fill="none" stroke="#2B2D42" stroke-width="2.5" stroke-linecap="round"/>'
                     + _heart(0, 18, 3.5, "#FF5C8A")),
        "crossbody_bag": ('<path d="M20 -28 Q23 0 36 25" fill="none" stroke="#FF78B3" stroke-width="7" stroke-linecap="round"/>'
                          '<path d="M20 3 Q20 -3 26 -3 H47 Q53 -3 53 3 L51 25 Q50 30 45 30 H27 Q21 30 21 25Z" fill="#58D8D0" stroke="#2B2D42" stroke-width="3"/>'
                          '<path d="M21 8 H52 M30 3 V8" fill="none" stroke="#2B2D42" stroke-width="3" stroke-linecap="round"/>'
                          + _heart(37, 17, 4, "#FF5C8A")),
        "phone": ('<rect x="-12" y="-25" width="24" height="48" rx="6" fill="#25233F" stroke="#2B2D42" stroke-width="3"/>'
                  '<rect x="-8" y="-19" width="16" height="33" rx="3" fill="#75E6E0"/>'
                  + _heart(0, -2, 4, "#FF5C8A")
                  + '<circle cx="0" cy="19" r="2" fill="#FFD45C"/>'),
        "gamepad": ('<path d="M-29 -10 Q-26 -21 -16 -20 H16 Q26 -21 29 -10 L36 11 Q38 21 29 22 Q23 22 15 10 H-15 Q-23 22 -29 22 Q-38 21 -36 11Z" fill="#FF78B3" stroke="#2B2D42" stroke-width="3"/>'
                    '<path d="M-22 -7 V5 M-28 -1 H-16" stroke="#2B2D42" stroke-width="4" stroke-linecap="round"/>'
                    '<circle cx="17" cy="-5" r="3" fill="#75E6E0"/><circle cx="25" cy="3" r="3" fill="#FFD45C"/>'),
        "acne_patch": _star(0, 0, 12, "#FF82B2") + '<circle cx="0" cy="0" r="3" fill="#fff"/>',
        "heart_patch": _heart(0, 0, 9, "#FF5C8A") + _star(0, -1, 3, "#fff"),
        "star_charm": ('<path d="M-17 -5 Q-10 5 0 7 Q10 5 17 -5" fill="none" stroke="#FFD45C" stroke-width="3"/>'
                       + _star(0, 7, 5, "#FFD45C")
                       + '<circle cx="0" cy="7" r="1.5" fill="#fff"/>'),
        "star_charm_alt": ('<path d="M-17 -5 Q-10 5 0 7 Q10 5 17 -5" fill="none" stroke="#B99BFF" stroke-width="3"/>'
                           + _heart(0, 7, 4, "#FF5C8A")),
        "rimless_glasses": ('<path d="M-48 -9 L-39 -18 L-18 -14 L-14 3 L-29 12 L-44 4Z" fill="#BDEAFF" fill-opacity=".38" stroke="#B99BFF" stroke-width="2.5" stroke-linejoin="round"/>'
                            '<path d="M48 -9 L39 -18 L18 -14 L14 3 L29 12 L44 4Z" fill="#BDEAFF" fill-opacity=".38" stroke="#B99BFF" stroke-width="2.5" stroke-linejoin="round"/>'
                            '<path d="M-15 -4 Q0 -9 15 -4 M-44 -9 L-52 -13 M44 -9 L52 -13" fill="none" stroke="#FFD45C" stroke-width="2.5" stroke-linecap="round"/>'
                            + _star(-30, -2, 4, "#FF82B2") + _star(30, -2, 4, "#FF82B2")),
        "bubble_blush": ('<g fill="#FF82B2"><circle cx="-42" cy="-2" r="5"/><circle cx="-30" cy="3" r="4"/>'
                         '<circle cx="-19" cy="-1" r="3"/><circle cx="42" cy="-2" r="5"/>'
                         '<circle cx="30" cy="3" r="4"/><circle cx="19" cy="-1" r="3"/></g>'
                         + _star(-31, -8, 3, "#FFD45C") + _star(31, -8, 3, "#FFD45C")),
        "cyber_visor": ('<path d="M-49 -12 Q0 -25 49 -12 L42 10 Q0 27 -42 10Z" fill="#74E5E3" fill-opacity=".88" stroke="#2B2D42" stroke-width="3" stroke-linejoin="round"/>'
                        '<path d="M-37 -9 Q0 -18 37 -9 M-30 6 Q0 15 30 6" fill="none" stroke="#FF82B2" stroke-width="3" stroke-linecap="round"/>'
                        + _star(0, -2, 5, "#fff")),
        "cat_beanie": ('<path d="M-29 -6 L-33 -31 L-10 -19 Q0 -23 10 -19 L33 -31 L29 -6 Q27 15 0 15 Q-27 15 -29 -6Z" fill="#B99BFF" stroke="#2B2D42" stroke-width="3" stroke-linejoin="round"/>'
                       '<path d="M-29 3 Q0 -3 29 3 L29 12 Q0 21 -29 12Z" fill="#FF82B2" stroke="#2B2D42" stroke-width="3"/>'
                       '<path d="M-21 -10 L-27 -25 L-13 -17 M21 -10 L27 -25 L13 -17" fill="none" stroke="#fff" stroke-width="2.5" stroke-linejoin="round"/>'),
        "frog_hat": ('<path d="M-47 10 Q-51 0 -44 -13 Q-37 -27 -24 -22 Q-12 -29 0 -24 Q12 -29 24 -22 Q37 -27 44 -13 Q51 0 47 10 L55 16 Q0 27 -55 16Z" fill="#71C982" stroke="#47785E" stroke-width="3.5" stroke-linejoin="round"/>'
                     '<path d="M-51 11 Q-27 3 0 9 Q27 3 51 11 L55 18 Q0 30 -55 18Z" fill="#8EDB91" stroke="#47785E" stroke-width="3.5" stroke-linejoin="round"/>'
                     '<path d="M-43 14 Q-30 8 -18 13 M-11 14 Q0 9 11 14 M18 13 Q30 8 43 14" fill="none" stroke="#5CA86E" stroke-width="2.5" stroke-linecap="round"/>'
                     '<circle cx="-31" cy="-17" r="12" fill="#A2E6A2" stroke="#47785E" stroke-width="3.5"/>'
                     '<circle cx="31" cy="-17" r="12" fill="#A2E6A2" stroke="#47785E" stroke-width="3.5"/>'
                     '<circle cx="-31" cy="-17" r="5.5" fill="#fff"/><circle cx="31" cy="-17" r="5.5" fill="#fff"/>'
                     '<circle cx="-31" cy="-17" r="2.8" fill="#34304F"/><circle cx="31" cy="-17" r="2.8" fill="#34304F"/>'
                     '<circle cx="-33" cy="-19" r="1.5" fill="#fff"/><circle cx="29" cy="-19" r="1.5" fill="#fff"/>'
                     '<path d="M-8 -2 Q0 4 8 -2" fill="none" stroke="#47785E" stroke-width="2.5" stroke-linecap="round"/>'
                     '<path d="M-2 -25 Q-13 -37 -21 -32 Q-16 -23 -3 -23Z M2 -25 Q13 -38 21 -32 Q16 -23 3 -23Z" fill="#87D981" stroke="#47785E" stroke-width="2.5" stroke-linejoin="round"/>'
                     '<path d="M0 -26 V-20" stroke="#47785E" stroke-width="2.5" stroke-linecap="round"/>'
                     '<path d="M-42 19 V23 M-31 21 V26 M-20 23 V28 M-9 24 V29 M2 24 V29 M13 23 V28 M24 22 V27 M35 20 V25 M46 18 V23" stroke="#5CA86E" stroke-width="2" stroke-linecap="round"/>'),
        "sprout_clip": ('<path d="M-22 8 Q-9 -15 0 -4 Q9 -15 22 8 Q4 5 0 13 Q-4 5 -22 8Z" fill="#74D68A" stroke="#2B2D42" stroke-width="2.5"/>'
                        '<path d="M0 -3 L0 10 M-19 16 H19" fill="none" stroke="#FFD45C" stroke-width="3" stroke-linecap="round"/>'
                        + _star(18, -9, 5, "#FF82B2")),
        "trucker_hat": ('<path d="M-27 7 Q-22 -21 0 -21 Q22 -21 27 7Z" fill="#58D8D0" stroke="#2B2D42" stroke-width="3"/>'
                        '<path d="M-27 0 Q0 -7 27 0 L27 8 H-27Z" fill="#FF82B2" stroke="#2B2D42" stroke-width="3"/>'
                        '<path d="M-15 -12 V-2 M-8 -16 V-3 M0 -17 V-4 M8 -16 V-3 M15 -12 V-2" stroke="#fff" stroke-width="2"/>'
                        '<text x="0" y="-3" text-anchor="middle" font-size="7" font-weight="900" fill="#2B2D42" font-family="Arial">MOOD</text>'),
        "phone_charms": ('<rect x="-14" y="-25" width="28" height="50" rx="7" fill="#B99BFF" stroke="#2B2D42" stroke-width="3"/>'
                         '<rect x="-10" y="-19" width="20" height="38" rx="4" fill="#BDEAFF"/>'
                         + _heart(0, -4, 4, "#FF5C8A")
                         + '<path d="M13 -18 Q28 -23 24 -5 Q21 6 31 12" fill="none" stroke="#FFD45C" stroke-width="2.5"/>'
                         + '<circle cx="26" cy="-12" r="3" fill="#FF82B2"/><circle cx="23" cy="-2" r="3" fill="#74D68A"/>'
                         + _star(31, 14, 4, "#FFD45C")),
        "boba_tumbler": ('<path d="M-14 -15 H14 L11 24 Q0 30 -11 24Z" fill="#FF9FC8" stroke="#2B2D42" stroke-width="3"/>'
                         '<path d="M-16 -15 H16 V-9 H-16Z" fill="#B99BFF" stroke="#2B2D42" stroke-width="3"/>'
                         '<path d="M2 -15 L8 -34" stroke="#58D8D0" stroke-width="4" stroke-linecap="round"/>'
                         '<circle cx="-5" cy="13" r="2.5" fill="#2B2D42"/><circle cx="3" cy="18" r="2.5" fill="#2B2D42"/>'
                         + _heart(0, -2, 4, "#fff")),
        "sticker_skateboard": ('<g transform="rotate(16)">'
                               '<rect x="-14" y="-41" width="28" height="82" rx="13" fill="#58D8D0" stroke="#2B2D42" stroke-width="3"/>'
                               '<path d="M-9 -32 Q0 -38 9 -32 M-10 33 Q0 39 10 33" fill="none" stroke="#BDEAFF" stroke-width="2.5" stroke-linecap="round"/>'
                               + _star(0, -16, 8, "#FFD45C")
                               + _heart(0, 5, 6, "#FF82B2")
                               + '<path d="M-10 -25 H10 M-10 24 H10" stroke="#E1D9FF" stroke-width="3" stroke-linecap="round"/>'
                               '<path d="M-18 -22 H18 M-18 22 H18" stroke="#9AA2B7" stroke-width="4" stroke-linecap="round"/>'
                               '<circle cx="-17" cy="-26" r="5" fill="#FF82B2" stroke="#2B2D42" stroke-width="2"/>'
                               '<circle cx="17" cy="-18" r="5" fill="#FFD45C" stroke="#2B2D42" stroke-width="2"/>'
                               '<circle cx="-17" cy="18" r="5" fill="#FFD45C" stroke="#2B2D42" stroke-width="2"/>'
                               '<circle cx="17" cy="26" r="5" fill="#FF82B2" stroke="#2B2D42" stroke-width="2"/>'
                               '</g>'),
        "fidget_spinner": ('<path d="M0 0 C-9 -5 -14 -15 -10 -23 C-5 -32 7 -28 9 -17 C14 -10 23 -10 29 -4 C37 5 28 16 17 13 C8 14 4 22 0 29 C-6 39 -19 32 -17 21 C-18 12 -27 8 -33 4 C-42 -3 -34 -17 -22 -14 C-12 -14 -7 -7 0 0Z" fill="#FF82B2" stroke="#2B2D42" stroke-width="3"/>'
                            '<circle cx="0" cy="0" r="8" fill="#FFD45C" stroke="#2B2D42" stroke-width="3"/>'),
        "aura_sparkles": (_star(-48, -30, 10, "#FFD45C") + _star(48, -36, 11, "#FFD45C")
                          + _star(0, -49, 4, "#74E5E3")),
        "backward_cap": ('<path d="M-31 7 Q-30 -18 -9 -24 Q15 -29 28 -8 L31 8 Q15 3 0 8 Q-16 13 -31 7Z" fill="#34304F" stroke="#2B2D42" stroke-width="3" stroke-linejoin="round"/>'
                         '<path d="M-31 6 Q-14 -1 4 2 Q17 4 27 12 Q8 17 -10 13 Q-24 11 -31 6Z" fill="#514B73" stroke="#2B2D42" stroke-width="3" stroke-linejoin="round"/>'
                         '<path d="M-2 -24 Q-13 -38 -21 -32 Q-15 -23 -3 -22Z M2 -24 Q12 -39 21 -32 Q15 -23 3 -22Z" fill="#74D68A" stroke="#2B2D42" stroke-width="2.5" stroke-linejoin="round"/>'
                         '<path d="M0 -25 V-19" stroke="#2B2D42" stroke-width="2.5" stroke-linecap="round"/>'),
        "face_bandages": ('<g transform="rotate(-24)">'
                          '<rect x="-24" y="-8" width="48" height="16" rx="8" fill="#F2C2A0" stroke="#2B2D42" stroke-width="2.5"/>'
                          '<rect x="-7" y="-6" width="14" height="12" rx="4" fill="#D9957D"/>'
                          '<circle cx="-3" cy="-2" r="1" fill="#B56F65"/><circle cx="3" cy="2" r="1" fill="#B56F65"/>'
                          '</g>'),
        "star_heart_patches": (_star(-21, 0, 9, "#FFD45C")
                               + _heart(21, 0, 8, "#FF5C8A")
                               + '<circle cx="-21" cy="0" r="2" fill="#fff"/>'
                               + _star(0, -12, 3, "#74E5E3")),
        "plush_keychain": ('<circle cx="0" cy="-34" r="8" fill="none" stroke="#B99BFF" stroke-width="4"/>'
                           '<path d="M0 -26 V-20" stroke="#B99BFF" stroke-width="4" stroke-linecap="round"/>'
                           '<path d="M-17 -13 Q-17 -23 0 -23 Q17 -23 17 -13 L15 12 Q13 25 0 26 Q-13 25 -15 12Z" fill="#B99BFF" stroke="#2B2D42" stroke-width="3" stroke-linejoin="round"/>'
                           '<path d="M-17 -5 L-25 3 L-16 9 M17 -5 L25 3 L16 9 M-8 22 L-11 29 M8 22 L11 29" fill="none" stroke="#2B2D42" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
                           '<circle cx="-6" cy="-5" r="2.5" fill="#2B2D42"/><circle cx="6" cy="-5" r="2.5" fill="#2B2D42"/>'
                           '<path d="M-4 3 Q0 6 4 3" fill="none" stroke="#2B2D42" stroke-width="2" stroke-linecap="round"/>'
                           + _star(0, -15, 4, "#74D68A")),
        "basketball": ('<circle cx="0" cy="0" r="27" fill="#F28C45" stroke="#2B2D42" stroke-width="3"/>'
                       '<path d="M-25 -8 Q0 0 25 8 M-8 -25 Q0 0 8 25 M-19 19 Q0 0 19 -19" fill="none" stroke="#2B2D42" stroke-width="2.5" stroke-linecap="round"/>'
                       '<path d="M-8 -22 Q-2 -24 4 -23" fill="none" stroke="#FFD09B" stroke-width="3" stroke-linecap="round"/>'),
        "handheld_console": ('<rect x="-43" y="-26" width="86" height="52" rx="13" fill="#60D2CE" stroke="#2B2D42" stroke-width="3"/>'
                             '<path d="M-24 -23 H24 V23 H-24Z" fill="#FF88B5" stroke="#2B2D42" stroke-width="2.5"/>'
                             '<rect x="-18" y="-17" width="36" height="34" rx="3" fill="#BDEAFF" stroke="#2B2D42" stroke-width="2"/>'
                             '<path d="M-36 -8 V4 M-42 -2 H-30" stroke="#2B2D42" stroke-width="3" stroke-linecap="round"/>'
                             '<circle cx="31" cy="-7" r="3" fill="#FFD45C" stroke="#2B2D42" stroke-width="1.5"/>'
                             '<circle cx="37" cy="2" r="3" fill="#B99BFF" stroke="#2B2D42" stroke-width="1.5"/>'
                             '<circle cx="28" cy="10" r="2" fill="#2B2D42"/>'),
        "insulated_tumbler": ('<path d="M-17 -23 H17 L14 29 Q0 37 -14 29Z" fill="#FF9FC8" stroke="#2B2D42" stroke-width="3" stroke-linejoin="round"/>'
                              '<path d="M-20 -25 H20 V-17 H-20Z" fill="#B99BFF" stroke="#2B2D42" stroke-width="3" stroke-linejoin="round"/>'
                              '<path d="M2 -25 L6 -39" stroke="#2B2D42" stroke-width="3.5" stroke-linecap="round"/>'
                              '<path d="M17 -13 Q31 -13 29 1 Q28 11 16 10" fill="none" stroke="#2B2D42" stroke-width="4" stroke-linecap="round"/>'
                              '<path d="M-12 -8 H12 M-11 16 H11" stroke="#FFD7E8" stroke-width="3" stroke-linecap="round"/>'
                              + _star(0, 5, 6, "#fff")),
    }
    scale_x, scale_y = ACCESSORY_DEFAULT_SCALES.get(name, (1.0, 1.0))
    return (
        f'<g transform="translate({x:.2f} {y:.2f}) '
        f'scale({scale_x:.2f} {scale_y:.2f})">{drawings[name]}</g>'
    )


def accessory_svg(name: str, size=180) -> str:
    name = _LEGACY_ACCESSORIES.get(name, name)
    x, y = ACCESSORY_DEFAULT_POSITIONS[name]
    drawing = _accessory(name, x, y)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x - 60} {y - 60} 120 120" '
            f'width="{size}" height="{size}">{drawing}</svg>')


def _accessory_parts(accessories, positions):
    ordered_accessories = []
    for index, accessory in enumerate(accessories):
        if isinstance(accessory, str):
            name = _LEGACY_ACCESSORIES.get(accessory, accessory)
        else:
            name = accessory["id"]
        if name not in ACCESSORY_DEFAULT_POSITIONS:
            raise ValueError(f"Unknown mascot accessory: {name}")
        ordered_accessories.append((ACCESSORY_LAYERS.get(name, 50), index, name))
    parts = []
    for _, _, name in sorted(ordered_accessories):
        x, y = positions.get(name, ACCESSORY_DEFAULT_POSITIONS[name])
        parts.append(_accessory(name, x, y))
    return parts


# ---------------------------------------------------------------- зурах
def mascot_svg(expr="happy", color="#FFB74D", size=160, accessories=()) -> str:
    sprite_name = EXPRESSION_SPRITES.get(expr)
    if sprite_name:
        image = _expression_sprite_data(sprite_name)
        parts = [
            f'<image href="data:image/png;base64,{image}" x="0" y="0" '
            'width="200" height="200" preserveAspectRatio="xMidYMid meet"/>'
        ]
        parts.extend(_accessory_parts(accessories, ACCESSORY_DEFAULT_POSITIONS))
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" '
            f'width="{size}" height="{size}">' + "".join(parts) + "</svg>"
        )

    sp = EXPR[expr]
    uid = next(_ids)
    body, dark = color, _shade(color, 0.78)
    eyes = sp["eyes"] if isinstance(sp["eyes"], tuple) else (sp["eyes"], sp["eyes"])
    lk = sp["look"]
    parts = []
    # сүүдэр
    parts.append('<ellipse cx="100" cy="188" rx="52" ry="7" fill="#000" opacity=".12"/>')
    g_open = f'<g transform="rotate({sp["tilt"]} 100 170)">'
    parts.append(g_open)
    # гар
    if sp["arms"] == "up":
        for sx in (1, -1):
            x0 = 100 - sx * 80
            parts.append(f'<path d="M{x0} 128 Q{100-sx*104} 104 {100-sx*100} 78" fill="none" stroke="{dark}" stroke-width="13" stroke-linecap="round"/>')
    leaf = "#5BBF7A"
    def sprout():
        if sp["droop"]:
            return (f'<path d="M100 30 Q100 16 104 10" stroke="#3E9A5B" stroke-width="4" fill="none" stroke-linecap="round"/>'
                    f'<path d="M104 11 Q124 12 130 28 Q108 30 104 11Z" fill="{leaf}"/>'
                    f'<path d="M102 14 Q84 14 76 30 Q98 32 102 14Z" fill="{leaf}"/>')
        return (f'<path d="M100 38 Q100 22 100 12" stroke="#3E9A5B" stroke-width="4" fill="none" stroke-linecap="round"/>'
                f'<path d="M100 16 Q122 2 134 16 Q114 28 100 16Z" fill="{leaf}"/>'
                f'<path d="M100 20 Q78 6 66 20 Q86 32 100 20Z" fill="{leaf}"/>')
    if not sp["droop"]:
        parts.append(sprout())
    # бие
    parts.append(f'<path d="M100 28 C152 28 184 62 184 108 C184 156 152 184 100 184 C48 184 16 156 16 108 C16 62 48 28 100 28Z" fill="{body}" stroke="{dark}" stroke-width="4"/>')
    parts.append('<ellipse cx="62" cy="62" rx="22" ry="12" fill="#fff" opacity=".35" transform="rotate(-28 62 62)"/>')
    # нүүр
    parts.append(_brows(sp["brows"]))
    parts.append(_eye(eyes[0], 72, 102, lk, body, False))
    parts.append(_eye(eyes[1], 128, 102, lk, body, True))
    parts.append(_mouth(sp["mouth"], uid))
    face_ex = [x for x in sp["extras"] if x in FACE_EXTRAS]
    other_ex = [x for x in sp["extras"] if x not in FACE_EXTRAS]
    for x in face_ex:
        parts.append(_extra(x))
    parts.append("</g>")
    if sp["droop"]:
        parts.append(sprout())
    for x in other_ex:
        parts.append(_extra(x))
    parts.extend(_accessory_parts(accessories, ACCESSORY_LEGACY_POSITIONS))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" width="{size}" height="{size}">'
            + "".join(parts) + "</svg>")


def mascot_img(expr="happy", color="#FFB74D", size=160, css_class="", accessories=()) -> str:
    b64 = base64.b64encode(mascot_svg(expr, color, size, accessories).encode("utf-8")).decode()
    return f'<img class="mm-mascot {css_class}" width="{size}" height="{size}" src="data:image/svg+xml;base64,{b64}"/>'


def for_feeling(
    name: str,
    family: str,
    size=120,
    css_class="",
    accessories=(),
) -> str:
    return mascot_img(FEELING_EXPR[name], FAMILY_COLOR[family], size, css_class, accessories)


def mascot_inline(
    expr="happy",
    color="#FFB74D",
    size=160,
    css_class="",
    accessories=(),
    sprite_url=None,
) -> str:
    """HTML-д шууд суулгах <svg>. PNG зургийг base64 биш, URL-ээр ачаална.

    sprite_url(name) -> "/mudi/<name>.png" мэт хаяг буцаана. Ингэснээр нэг зураг
    хуудсанд олон удаа гарсан ч хөтөч нэг л удаа татаж, кэшлэнэ.
    """
    sprite_name = EXPRESSION_SPRITES.get(expr)
    if sprite_name and sprite_url is not None:
        parts = [
            f'<image href="{sprite_url(sprite_name)}" x="0" y="0" '
            'width="200" height="200" preserveAspectRatio="xMidYMid meet"/>'
        ]
        parts.extend(_accessory_parts(accessories, ACCESSORY_DEFAULT_POSITIONS))
        svg_body = "".join(parts)
    else:
        svg = mascot_svg(expr, color, size, accessories)
        svg_body = svg[svg.index(">") + 1:-len("</svg>")]
    return (
        f'<svg class="mm-mascot {css_class}" xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 200 200" width="{size}" height="{size}" role="img" '
        f'aria-label="Мүүди">{svg_body}</svg>'
    )


SLOT_LABELS = {
    "head": "Малгай", "hair": "Үсний чимэг", "face": "Нүдний шил", "chest": "Хүзүүний",
    "bag": "Цүнх", "handheld": "Гарт барих", "decal": "Наалт", "aura": "Гэрэл",
}


def wardrobe_items(unlocked_ids, checkin_days=0):
    """Хувцаслах хуудсанд: хэрэгсэл бүрийн зураг, байрлал, давхарга, түгжээ."""
    items = []
    for a in ACCESSORY_CATALOG:
        x, y = ACCESSORY_DEFAULT_POSITIONS[a["id"]]
        items.append({
            "id": a["id"], "name": a["name"], "slot": a["slot"], "layer": ACCESSORY_LAYERS.get(a["id"], 50),
            "svg": _accessory(a["id"], x, y), "vb": f"{x - 60} {y - 60} 120 120",
            "locked": a["id"] not in unlocked_ids, "unlock": a["unlock_days"],
            "remaining": max(0, a["unlock_days"] - checkin_days),
        })
    return items
