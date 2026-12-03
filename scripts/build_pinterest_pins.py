import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT_DIR = r"C:\Projects\koreafy_global\docs\assets\pins"
AVATAR_PATH = r"C:\Projects\koreafy_global\docs\assets\koreafy_avatar.png"
os.makedirs(OUT_DIR, exist_ok=True)

W, H = 1000, 1500

F_EN_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
F_EN_REG = r"C:\Windows\Fonts\segoeui.ttf"
F_KR_BOLD = r"C:\Windows\Fonts\malgunbd.ttf"
F_KR_REG = r"C:\Windows\Fonts\malgun.ttf"


def make_bg(c1, c2, glow1, glow2):
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    y = np.linspace(0, 1, H)[:, None]
    x = np.linspace(0, 1, W)[None, :]
    t = 0.65 * y + 0.35 * x
    for c in range(3):
        arr[:, :, c] = np.clip(c1[c] + (c2[c] - c1[c]) * t, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGB").convert("RGBA")
    for cx, cy, rx, ry, col, alp in [
        (190, 240, 340, 340, glow1, 80),
        (840, 1180, 380, 380, glow2, 85),
    ]:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(layer).ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(*col, alp))
        layer = layer.filter(ImageFilter.GaussianBlur(110))
        img.alpha_composite(layer)
    return img


def draw_centered(d, text, font, y, fill):
    tb = d.textbbox((0, 0), text, font=font)
    tw = tb[2] - tb[0]
    d.text(((W - tw) // 2 - tb[0], y - tb[1]), text, font=font, fill=fill)
    return tb[3] - tb[1]


def draw_pill(d, text, font, y, bg, fg, pad_x=28, pad_y=11):
    tb = d.textbbox((0, 0), text, font=font)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    x = (W - bw) // 2
    d.rounded_rectangle([x, y, x + bw, y + bh], radius=bh // 2, fill=bg)
    d.text((x + pad_x - tb[0], y + pad_y - tb[1]), text, font=font, fill=fg)
    return bh


def add_footer(img, d, cta_text):
    # Clean bottom brand bar
    d.rounded_rectangle([54, 1348, W - 54, 1446], radius=28, fill=(22, 32, 54, 245))
    av = Image.open(AVATAR_PATH).convert("RGBA").resize((66, 66), Image.Resampling.LANCZOS)
    mask = Image.new("L", (66, 66), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, 66, 66], fill=255)
    img.paste(av, (76, 1364), mask)
    f_cta = ImageFont.truetype(F_EN_BOLD, 28)
    f_sub = ImageFont.truetype(F_EN_REG, 22)
    d.text((160, 1365), cta_text, font=f_cta, fill=(255, 255, 255, 255))
    d.text((160, 1402), "koreafy  ·  Real Korean & K-Culture by a Seoul Native", font=f_sub, fill=(148, 197, 255, 255))


def build_pin(cfg):
    img = make_bg(cfg["bg1"], cfg["bg2"], cfg["glow1"], cfg["glow2"])
    d = ImageDraw.Draw(img)

    acc = cfg["accent"]
    # Top badge
    draw_pill(d, cfg["badge"], ImageFont.truetype(F_EN_BOLD, 26), 56, (*acc, 255), (255, 255, 255, 255))

    # Big 2-line title
    f_t1 = ImageFont.truetype(F_EN_BOLD, 62)
    f_t2 = ImageFont.truetype(F_EN_BOLD, 62)
    draw_centered(d, cfg["title1"], f_t1, 136, (22, 32, 54, 255))
    draw_centered(d, cfg["title2"], f_t2, 212, (*acc, 255))

    # Subtitle
    draw_centered(d, cfg["subtitle"], ImageFont.truetype(F_EN_REG, 28), 296, (71, 85, 105, 255))

    # Cards list (4 or 5 ultra-clean cards with Hangul + Romanization + meaning)
    rows = cfg["rows"]
    start_y = 368
    avail_h = 945
    gap = 20
    card_h = (avail_h - gap * (len(rows) - 1)) // len(rows)

    f_kr = ImageFont.truetype(F_KR_BOLD, 42 if len(rows) <= 4 else 36)
    f_rom = ImageFont.truetype(F_EN_BOLD, 24)
    f_rom_kr = ImageFont.truetype(F_KR_BOLD, 24)
    f_main = ImageFont.truetype(F_EN_BOLD, 30 if len(rows) <= 4 else 27)
    f_main_kr = ImageFont.truetype(F_KR_BOLD, 28 if len(rows) <= 4 else 25)
    f_desc = ImageFont.truetype(F_EN_REG, 24 if len(rows) <= 4 else 22)
    f_desc_kr = ImageFont.truetype(F_KR_REG, 23 if len(rows) <= 4 else 21)
    f_num = ImageFont.truetype(F_EN_BOLD, 28)

    def has_kr(s):
        return any("\uac00" <= ch <= "\ud7a3" for ch in s)

    for idx, row in enumerate(rows):
        y0 = start_y + idx * (card_h + gap)
        y1 = y0 + card_h
        d.rounded_rectangle([54, y0, W - 54, y1], radius=30, fill=(255, 255, 255, 244), outline=(226, 232, 240, 255), width=3)
        # Left colored accent strip
        strip_col = acc if idx % 2 == 0 else cfg["accent2"]
        d.rounded_rectangle([54, y0, 72, y1], radius=12, fill=(*strip_col, 255))

        # Badge number (crisp white number inside vibrant circle!)
        d.ellipse([96, y0 + 24, 148, y0 + 76], fill=(*strip_col, 255))
        ntb = d.textbbox((0, 0), f"0{idx+1}", font=f_num)
        d.text((122 - (ntb[2] - ntb[0]) // 2, y0 + 30), f"0{idx+1}", font=f_num, fill=(255, 255, 255, 255))

        # Hangul / Top headline + Romanization pill
        d.text((168, y0 + 20), row["kr"], font=f_kr, fill=(22, 32, 54, 255))
        ktb = d.textbbox((0, 0), row["kr"], font=f_kr)
        kw = ktb[2] - ktb[0]
        if row.get("rom"):
            rx = min(168 + kw + 18, 690)
            rf = f_rom_kr if has_kr(row["rom"]) else f_rom
            d.text((rx, y0 + 34), row["rom"], font=rf, fill=(*strip_col, 255))

        # Real meaning line
        mf = f_main_kr if has_kr(row["line1"]) else f_main
        df = f_desc_kr if has_kr(row["line2"]) else f_desc
        d.text((168, y0 + 82 if len(rows) <= 4 else y0 + 72), row["line1"], font=mf, fill=(30, 41, 59, 255))
        d.text((168, y0 + 126 if len(rows) <= 4 else y0 + 110), row["line2"], font=df, fill=(100, 116, 139, 255))

    add_footer(img, d, cfg["cta"])
    out_path = os.path.join(OUT_DIR, cfg["file"])
    img.convert("RGB").save(out_path, "PNG", optimize=True)
    return out_path


PINS = [
    {
        "file": "pin01_korean_name_generator.png",
        "badge": "FREE INTERACTIVE TOOL  ·  WITH AUDIO",
        "title1": "Find Your Real",
        "title2": "Korean Name",
        "subtitle": "Authentic Seoul names with Hangul, meaning & pronunciation",
        "bg1": (255, 248, 240), "bg2": (235, 246, 255),
        "glow1": (255, 145, 140), "glow2": (100, 190, 255),
        "accent": (255, 90, 95), "accent2": (37, 137, 245),
        "rows": [
            {"kr": "서연", "rom": "[ Seo-yeon ]", "line1": "Matched for Emma · Emily · Sophia", "line2": "Meaning: Auspicious, graceful & radiant"},
            {"kr": "도윤", "rom": "[ Do-yun ]", "line1": "Matched for Daniel · David · Dylan", "line2": "Meaning: Path of wisdom & warm leadership"},
            {"kr": "지우", "rom": "[ Ji-woo ]", "line1": "Matched for Chloe · Claire · Chris", "line2": "Meaning: Bright intellect & gentle shelter"},
            {"kr": "하준", "rom": "[ Ha-jun ]", "line1": "Matched for Lucas · Liam · Noah", "line2": "Meaning: Vast summer sky & noble talent"},
        ],
        "cta": "Tap Link to Generate Your Name + Hear Audio →"
    },
    {
        "file": "pin02_bap_hanbeon_meokja.png",
        "badge": "K-DRAMA SUBTITLE DECODER",
        "title1": "Korean Phrases That",
        "title2": "Subtitles Mistranslate",
        "subtitle": "What English subtitles say vs. what Seoul locals really mean",
        "bg1": (255, 247, 244), "bg2": (238, 245, 255),
        "glow1": (255, 130, 145), "glow2": (115, 185, 255),
        "accent": (239, 68, 68), "accent2": (14, 165, 233),
        "rows": [
            {"kr": "밥 한번 먹자", "rom": "[ Bap han-beon meok-ja ]", "line1": "Subtitle: \"Let's grab a meal soon!\"", "line2": "Real Meaning: Warm goodbye (unless a date is set!)"},
            {"kr": "밥 먹었어요?", "rom": "[ Bap meo-geo-sseo-yo? ]", "line1": "Subtitle: \"Did you eat rice?\"", "line2": "Real Meaning: \"How are you?\" / \"Thinking of you\""},
            {"kr": "괜찮아요", "rom": "[ Gwaen-cha-na-yo ]", "line1": "Subtitle: \"It's okay\"", "line2": "Real Meaning: Often a polite \"No thank you!\""},
            {"kr": "수고하셨습니다", "rom": "[ Su-go-ha-syeot-seum-ni-da ]", "line1": "Subtitle: \"Good job\"", "line2": "Real Meaning: \"Thank you for your hard work today\""},
        ],
        "cta": "Read All 7 Hidden Korean Nuances (Free Guide) →"
    },
    {
        "file": "pin03_seoul_restaurant_rules.png",
        "badge": "SEOUL TRAVEL CHEAT SHEET",
        "title1": "Unspoken Rules in",
        "title2": "Korean Restaurants",
        "subtitle": "Save this before dining in Seoul so you never feel lost",
        "bg1": (244, 250, 255), "bg2": (255, 248, 238),
        "glow1": (90, 185, 255), "glow2": (255, 175, 120),
        "accent": (37, 137, 245), "accent2": (255, 90, 95),
        "rows": [
            {"kr": "0% Tipping", "rom": "팁 문화 없음", "line1": "Never leave tip cash on the table", "line2": "Staff will chase you thinking you forgot your money"},
            {"kr": "Hidden Drawer", "rom": "테이블 옆 서랍", "line1": "Check the side drawer under your table", "line2": "Metal chopsticks, spoons & napkins hide right inside"},
            {"kr": "여기요!", "rom": "[ Yeo-gi-yo! ]", "line1": "Call the server clearly across the room", "line2": "Or press the call bell on your table — 100% polite"},
            {"kr": "물 셀프", "rom": "[ Mul self ]", "line1": "Water & side-dish refills are often self-serve", "line2": "Look for the metal cups + chilled water dispenser"},
        ],
        "cta": "Read All 7 Seoul Restaurant Etiquette Rules →"
    },
    {
        "file": "pin04_textbook_vs_real_korean.png",
        "badge": "FREE AUDIO SOUNDBOARD",
        "title1": "Textbook Korean vs.",
        "title2": "Real Seoul Korean",
        "subtitle": "Stop sounding robotic — speak the way Koreans actually talk",
        "bg1": (255, 249, 240), "bg2": (235, 248, 245),
        "glow1": (255, 165, 125), "glow2": (80, 205, 175),
        "accent": (16, 185, 129), "accent2": (255, 90, 95),
        "rows": [
            {"kr": "진짜요?", "rom": "[ Jin-jja-yo? ]", "line1": "Skip: 정말입니까? (Too stiff!)", "line2": "Locals say \"진짜요?\" for \"Wait, really?!\""},
            {"kr": "잠시만요", "rom": "[ Jam-si-man-yo ]", "line1": "Skip: 실례합니다 in crowded subways", "line2": "Works for \"Excuse me\", \"One sec\" & \"Passing by\""},
            {"kr": "잘 먹겠습니다", "rom": "[ Jal meok-get-seum-ni-da ]", "line1": "Say before eating any meal in Korea", "line2": "Means \"Thank you for this delicious food!\""},
            {"kr": "고생하셨어요", "rom": "[ Go-saeng-ha-syeo-sseo-yo ]", "line1": "Warm local upgrade to \"Good job\"", "line2": "Shows real empathy after a long day or effort"},
        ],
        "cta": "Tap to Hear Native Seoul Audio on Soundboard →"
    },
    {
        "file": "pin05_order_coffee_seoul.png",
        "badge": "SEOUL CAFE SURVIVAL GUIDE",
        "title1": "Order Coffee in Seoul",
        "title2": "Like a Native Local",
        "subtitle": "4 magic cafe phrases you'll use every single day in Korea",
        "bg1": (255, 249, 238), "bg2": (240, 246, 255),
        "glow1": (255, 195, 120), "glow2": (110, 185, 255),
        "accent": (217, 119, 6), "accent2": (37, 137, 245),
        "rows": [
            {"kr": "아아 하나 주세요", "rom": "[ A-a ha-na ju-se-yo ]", "line1": "\"One Iced Americano, please!\"", "line2": "아아 (A-a) = Korea's unofficial national drink"},
            {"kr": "여기서 먹을게요", "rom": "[ Yeo-gi-seo meo-geul-ge-yo ]", "line1": "\"For here, please\" (Drinking in cafe)", "line2": "Korea requires reusable mugs for dine-in drinks"},
            {"kr": "테이크아웃이요", "rom": "[ Te-i-keu-a-ut-i-yo ]", "line1": "\"To go, please\" (Takeout cup)", "line2": "Baristas will always ask: 매장이세요? (For here?)"},
            {"kr": "덜 달게 해주세요", "rom": "[ Deol dal-ge hae-ju-se-yo ]", "line1": "\"Less sweet, please!\"", "line2": "Lifesaver for Korean lattes & ade drinks"},
        ],
        "cta": "Practice These Cafe Phrases with Native Audio →"
    },
    {
        "file": "pin06_kdrama_words_untranslatable.png",
        "badge": "DEEP K-CULTURE VOCABULARY",
        "title1": "5 K-Drama Words",
        "title2": "With No English Word",
        "subtitle": "Master these 5 feelings to understand Korean culture deeply",
        "bg1": (250, 246, 255), "bg2": (255, 247, 242),
        "glow1": (180, 145, 255), "glow2": (255, 145, 150),
        "accent": (124, 58, 237), "accent2": (255, 90, 95),
        "rows": [
            {"kr": "눈치", "rom": "[ Nun-chi ]", "line1": "Reading the room before anyone speaks", "line2": "The #1 unwritten social skill in South Korea"},
            {"kr": "정", "rom": "[ Jeong ]", "line1": "Quiet, deep affection built over time", "line2": "Why Korean grandmas pack extra food for you"},
            {"kr": "아이고", "rom": "[ Ai-go ]", "line1": "All-purpose sigh of relief, shock or empathy", "line2": "Said when sitting down, laughing, or feeling tired"},
            {"kr": "설레다", "rom": "[ Seol-le-da ]", "line1": "Heart-fluttering butterflies before excitement", "line2": "Used for K-Drama crushes & boarding your Seoul flight"},
            {"kr": "답답해", "rom": "[ Dap-dap-hae ]", "line1": "Stuffy, frustrated feeling in your chest", "line2": "When a K-Drama character won't confess already!"},
        ],
        "cta": "Explore More Real Korean & K-Drama Nuances →"
    }
]


if __name__ == "__main__":
    for p in PINS:
        out = build_pin(p)
        print("PIN BUILT:", out, f"{os.path.getsize(out)//1024} KB")
