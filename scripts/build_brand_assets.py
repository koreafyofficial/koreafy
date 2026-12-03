"""Generate 4x-supersampled Illustrator-crisp Koreafy brand avatar (800x800) and YouTube banner (2560x1440)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"C:\Projects\koreafy_global")
ASSETS = ROOT / "docs" / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)

INDIGO = (15, 23, 46)
DEEP = (10, 16, 34)
CORAL = (232, 74, 95)     # Modern Taegeuk crimson-coral
SKY = (56, 189, 248)      # Modern Taegeuk sky-blue
CREAM = (248, 246, 240)
GOLD = (245, 194, 78)
MUTED = (160, 174, 198)


def load_font(size: int, bold: bool = True):
    cands = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for p in cands:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def build_avatar():
    # Render at 4x (3200x3200) and downsample to 800x800 for razor-sharp antialiased vector look
    S = 3200
    img = Image.new("RGB", (S, S), INDIGO)
    d = ImageDraw.Draw(img)

    # Subtle outer double-tone Taegeuk-inspired ring (top-left coral arc, bottom-right sky arc)
    pad = 150
    d.arc([pad, pad, S - pad, S - pad], start=195, end=345, fill=CORAL, width=96)
    d.arc([pad, pad, S - pad, S - pad], start=15, end=165, fill=SKY, width=96)

    # Inner clean subtle hairline ring
    pad2 = 290
    d.ellipse([pad2, pad2, S - pad2, S - pad2], outline=(38, 54, 92), width=18)

    # Geometric stylized K monogram centered cleanly
    # Vertical stem
    sx0, sx1 = 960, 1260
    sy0, sy1 = 760, 2120
    d.rounded_rectangle([sx0, sy0, sx1, sy1], radius=48, fill=CREAM)

    # Upper diagonal arm (Coral accent)
    d.polygon([(1260, 1420), (1920, 760), (2250, 760), (1530, 1480)], fill=CORAL)
    # Lower diagonal leg (Sky-blue accent)
    d.polygon([(1360, 1340), (2270, 2120), (1910, 2120), (1200, 1510)], fill=SKY)

    # Subtle crisp wordmark below K
    f_sub = load_font(230, bold=True)
    word = "KOREAFY"
    wb = d.textbbox((0, 0), word, font=f_sub)
    d.text(((S - (wb[2] - wb[0])) // 2, 2260), word, font=f_sub, fill=CREAM)

    out = ASSETS / "koreafy_avatar.png"
    img.resize((800, 800), Image.Resampling.LANCZOS).save(out, "PNG", optimize=True)
    print("Saved", out, out.stat().st_size // 1024, "KB")


def build_banner():
    W, H = 2560, 1440
    img = Image.new("RGB", (W, H), DEEP)
    d = ImageDraw.Draw(img)

    # Subtle geometric diagonal lattice texture
    for x in range(-H, W + H, 96):
        d.line([(x, 0), (x + 280, H)], fill=(18, 28, 54), width=2)

    # Desktop/TV centered band (y=508..932 = exact YouTube 423px safe band height)
    d.rectangle([0, 508, W, 932], fill=INDIGO)
    # Split Taegeuk-inspired top & bottom accent bars
    d.rectangle([0, 508, W // 2, 516], fill=CORAL)
    d.rectangle([W // 2, 508, W, 516], fill=SKY)
    d.rectangle([0, 924, W // 2, 932], fill=SKY)
    d.rectangle([W // 2, 924, W, 932], fill=CORAL)

    # Mobile safe zone center (1546x423 -> x=507..2053)
    f_pill = load_font(32, bold=True)
    f_title = load_font(124, bold=True)
    f_sub = load_font(40, bold=False)
    f_url = load_font(30, bold=True)

    # Top pill
    tag = "REAL KOREAN & K-CULTURE BY A SEOUL NATIVE"
    tb = d.textbbox((0, 0), tag, font=f_pill)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    px0 = (W - (tw + 64)) // 2
    d.rounded_rectangle([px0, 542, px0 + tw + 64, 542 + th + 28], radius=26, fill=CORAL)
    d.text((px0 + 32, 542 + (th + 28 - th) // 2 - tb[1]), tag, font=f_pill, fill=CREAM)

    # Main brand name
    title = "KOREAFY"
    mb = d.textbbox((0, 0), title, font=f_title)
    d.text(((W - (mb[2] - mb[0])) // 2, 610), title, font=f_title, fill=CREAM)

    # Subtitle
    sub = "K-Drama Nuances  |  Everyday Korean  |  Seoul Travel  |  Free Tools"
    sb = d.textbbox((0, 0), sub, font=f_sub)
    d.text(((W - (sb[2] - sb[0])) // 2, 766), sub, font=f_sub, fill=MUTED)

    # Bottom URL
    url = "quant-value-desk.github.io/koreafy"
    ub = d.textbbox((0, 0), url, font=f_url)
    d.text(((W - (ub[2] - ub[0])) // 2, 844), url, font=f_url, fill=SKY)

    out = ASSETS / "koreafy_youtube_banner.png"
    img.save(out, "PNG", optimize=True)
    print("Saved", out, out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    build_avatar()
    build_banner()
