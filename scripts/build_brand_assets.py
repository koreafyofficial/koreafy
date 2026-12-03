import os
import math
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT_DIR = r"C:\Projects\koreafy_global\docs\assets"
os.makedirs(OUT_DIR, exist_ok=True)

FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"
FONT_KR = r"C:\Windows\Fonts\malgunbd.ttf"


def make_gradient(w, h, c1, c2, diag=True):
    img = Image.new("RGB", (w, h), c1)
    px = img.load()
    for y in range(h):
        ty = y / max(1, h - 1)
        for x in range(w):
            tx = x / max(1, w - 1)
            t = (0.55 * tx + 0.45 * ty) if diag else ty
            r = int(c1[0] + (c2[0] - c1[0]) * t)
            g = int(c1[1] + (c2[1] - c1[1]) * t)
            b = int(c1[2] + (c2[2] - c1[2]) * t)
            px[x, y] = (r, g, b)
    return img


def draw_soft_blob(base, cx, cy, rx, ry, color, alpha=95, blur=90):
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(*color, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    base.alpha_composite(layer)


def build_avatar():
    # 4x supersampled 800x800 -> 3200x3200 then Lanczos downscale
    S = 1600  # 2x supersampling is super crisp and fast
    bg = make_gradient(S, S, (255, 250, 244), (238, 246, 255), diag=True).convert("RGBA")

    # Warm pastel Seoul sunrise & sky aura
    draw_soft_blob(bg, int(S * 0.22), int(S * 0.22), int(S * 0.42), int(S * 0.42), (255, 138, 128), alpha=80, blur=140)
    draw_soft_blob(bg, int(S * 0.80), int(S * 0.78), int(S * 0.45), int(S * 0.45), (96, 185, 255), alpha=85, blur=150)

    d = ImageDraw.Draw(bg)

    # Clean white inner medallion with gentle coral/sky Taegeuk ring
    pad = 150
    ring_w = 46
    # Outer coral & sky half-arcs (modern Taegeuk vibe, bright & airy)
    d.arc([pad, pad, S - pad, S - pad], start=200, end=20, fill=(255, 90, 95, 255), width=ring_w)
    d.arc([pad, pad, S - pad, S - pad], start=20, end=200, fill=(56, 165, 255, 255), width=ring_w)

    # Soft white center badge
    in_pad = pad + ring_w + 26
    d.ellipse([in_pad, in_pad, S - in_pad, S - in_pad], fill=(255, 255, 255, 245))

    # Stylized modern rounded "K" (warm charcoal-navy + coral kick + sky dot)
    # Drawn geometrically for razor-sharp friendly proportions
    cx, cy = S // 2, int(S * 0.455)
    stem_x = cx - 182
    stem_w = 104
    top_y = cy - 240
    bot_y = cy + 230

    # Vertical stem (deep warm slate #1E293B)
    d.rounded_rectangle([stem_x, top_y, stem_x + stem_w, bot_y], radius=44, fill=(30, 41, 59, 255))

    # Upper diagonal arm (bright coral #FF5A5F)
    p1 = (stem_x + stem_w - 8, cy + 5)
    p2 = (cx + 185, top_y + 18)
    d.line([p1, p2], fill=(255, 90, 95, 255), width=102)
    r_cap = 51
    for px_, py_ in [p1, p2]:
        d.ellipse([px_ - r_cap, py_ - r_cap, px_ + r_cap, py_ + r_cap], fill=(255, 90, 95, 255))

    # Lower diagonal leg (bright sky blue #2589F5)
    p3 = (stem_x + stem_w + 28, cy - 18)
    p4 = (cx + 195, bot_y - 18)
    d.line([p3, p4], fill=(37, 137, 245, 255), width=102)
    for px_, py_ in [p3, p4]:
        d.ellipse([px_ - r_cap, py_ - r_cap, px_ + r_cap, py_ + r_cap], fill=(37, 137, 245, 255))

    # Re-draw vertical stem on top so join is clean
    d.rounded_rectangle([stem_x, top_y, stem_x + stem_w, bot_y], radius=44, fill=(30, 41, 59, 255))

    # Small cheerful Hangul pill "한국" or "KOREAFY" wordmark cleanly below
    f_brand = ImageFont.truetype(FONT_BOLD, 122)
    txt = "KOREAFY"
    tb = d.textbbox((0, 0), txt, font=f_brand)
    tw = tb[2] - tb[0]
    d.text(((S - tw) // 2, cy + 315), txt, font=f_brand, fill=(30, 41, 59, 255))

    out = bg.convert("RGB").resize((800, 800), Image.Resampling.LANCZOS)
    path = os.path.join(OUT_DIR, "koreafy_avatar.png")
    out.save(path, "PNG", optimize=True)
    return path


def draw_pill(d, x, y, text, font, bg_rgba, fg_rgba, border_rgba=None, pad_x=28, pad_y=14):
    tb = d.textbbox((0, 0), text, font=font)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    d.rounded_rectangle([x, y, x + bw, y + bh], radius=bh // 2, fill=bg_rgba, outline=border_rgba, width=3 if border_rgba else 0)
    d.text((x + pad_x - tb[0], y + pad_y - tb[1]), text, font=font, fill=fg_rgba)
    return bw, bh


def build_banners():
    # YouTube Banner 2560x1440 (safe zone: center 1546x423 -> x: 507..2053, y: 508..931)
    W, H = 2560, 1440
    bg = make_gradient(W, H, (255, 249, 242), (235, 245, 255), diag=True).convert("RGBA")

    # Bright cheerful pastel blobs (Seoul spring peach + Han River sky + soft lavender)
    draw_soft_blob(bg, 480, 420, 620, 480, (255, 162, 152), alpha=75, blur=170)
    draw_soft_blob(bg, 2120, 960, 680, 520, (112, 196, 255), alpha=85, blur=180)
    draw_soft_blob(bg, 1280, 1180, 540, 340, (255, 224, 150), alpha=70, blur=160)

    d = ImageDraw.Draw(bg)

    # Subtle decorative Korean speech-bubble pills around the safe zone edges (bright editorial feel!)
    f_kr_sm = ImageFont.truetype(FONT_KR, 38)
    f_kr_md = ImageFont.truetype(FONT_KR, 44)

    stickers = [
        (525, 535, "진짜?", (255, 236, 238, 240), (225, 55, 72, 255), (255, 195, 200, 255), f_kr_sm),
        (1845, 535, "여기요!", (230, 244, 255, 240), (25, 112, 215, 255), (180, 218, 255, 255), f_kr_sm),
        (515, 925, "밥 한번 먹자", (255, 255, 255, 235), (51, 65, 85, 255), (226, 232, 240, 255), f_kr_sm),
        (1780, 925, "눈치 · K-Culture", (255, 247, 230, 240), (180, 98, 12, 255), (252, 220, 155, 255), f_kr_sm),
        # Outer floating badges for full-bleed polish
        (170, 355, "안녕하세요", (255, 255, 255, 205), (71, 85, 105, 220), (226, 232, 240, 220), f_kr_md),
        (2135, 355, "대박!", (255, 238, 240, 210), (225, 65, 82, 230), (255, 205, 210, 220), f_kr_md),
        (180, 1030, "아아 주세요", (232, 245, 255, 210), (37, 115, 215, 230), (190, 224, 255, 220), f_kr_md),
        (2075, 1030, "괜찮아요", (255, 255, 255, 205), (71, 85, 105, 220), (226, 232, 240, 220), f_kr_md),
    ]
    for sx, sy, stxt, sbg, sfg, sbd, sf in stickers:
        draw_pill(d, sx, sy, stxt, sf, sbg, sfg, sbd, pad_x=28, pad_y=12)

    cx, cy = W // 2, H // 2 - 15

    # Top coral tag
    f_tag = ImageFont.truetype(FONT_BOLD, 30)
    tag_txt = "BY A SEOUL NATIVE  •  REAL KOREAN & K-CULTURE"
    tb = d.textbbox((0, 0), tag_txt, font=f_tag)
    tw = tb[2] - tb[0]
    draw_pill(d, cx - tw // 2 - 28, cy - 175, tag_txt, f_tag, (255, 90, 95, 255), (255, 255, 255, 255), pad_x=28, pad_y=11)

    # Main Title "Koreafy"
    f_title = ImageFont.truetype(FONT_BOLD, 152)
    title = "Koreafy"
    tb = d.textbbox((0, 0), title, font=f_title)
    tw = tb[2] - tb[0]
    d.text((cx - tw // 2, cy - 105), title, font=f_title, fill=(24, 34, 56, 255))

    # Colorful Seoul accent underline bar (coral + sky blue)
    bar_w = 240
    d.rounded_rectangle([cx - bar_w // 2, cy + 78, cx - 6, cy + 92], radius=7, fill=(255, 90, 95, 255))
    d.rounded_rectangle([cx + 6, cy + 78, cx + bar_w // 2, cy + 92], radius=7, fill=(37, 137, 245, 255))

    # Subtitle
    f_sub = ImageFont.truetype(FONT_REG, 40)
    sub = "K-Drama Nuances  ·  Everyday Seoul Korean  ·  Free Korean Tools"
    tb = d.textbbox((0, 0), sub, font=f_sub)
    tw = tb[2] - tb[0]
    d.text((cx - tw // 2, cy + 114), sub, font=f_sub, fill=(71, 85, 105, 255))

    yt_path = os.path.join(OUT_DIR, "koreafy_youtube_banner.png")
    bg.convert("RGB").save(yt_path, "PNG", optimize=True)

    # Also build bright 1500x500 X Header Banner cleanly framed!
    x_crop_h = int(W / 3)  # 853px tall centered strip
    top = (H - x_crop_h) // 2
    x_banner = bg.convert("RGB").crop((0, top, W, top + x_crop_h)).resize((1500, 500), Image.Resampling.LANCZOS)
    x_path = os.path.join(OUT_DIR, "koreafy_x_banner.png")
    x_banner.save(x_path, "PNG", optimize=True)
    return yt_path, x_path


if __name__ == "__main__":
    p1 = build_avatar()
    p2, p3 = build_banners()
    print("BUILT:", p1, p2, p3)
