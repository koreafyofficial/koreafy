import asyncio
import json
import math
import os
import re
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import edge_tts

FFMPEG = r"C:\Users\sanghyun\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"
FFPROBE = r"C:\Users\sanghyun\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffprobe.exe"

OUT_DIR = r"C:\Projects\koreafy_global\shorts"
AVATAR_PATH = r"C:\Projects\koreafy_global\docs\assets\koreafy_avatar.png"
os.makedirs(OUT_DIR, exist_ok=True)

FONT_EN_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_EN_IMPACT = r"C:\Windows\Fonts\impact.ttf"
FONT_EN_REG = r"C:\Windows\Fonts\segoeui.ttf"
FONT_KR_BOLD = r"C:\Windows\Fonts\malgunbd.ttf"

W, H = 1080, 1920
FPS = 30


def get_audio_duration(path):
    cmd = [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", path]
    out = subprocess.check_output(cmd, text=True).strip()
    return float(out)


async def synth_segment(text, voice, rate, out_mp3):
    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    words = []
    with open(out_mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append({
                    "text": chunk["text"],
                    "start": chunk["offset"] / 1e7,
                    "end": (chunk["offset"] + chunk["duration"]) / 1e7,
                })
    dur = get_audio_duration(out_mp3)
    # If Korean segment has sparse/no word boundaries, emit whole display token
    if not words:
        words = [{"text": text.strip(), "start": 0.0, "end": max(0.3, dur)}]
    return dur, words


async def build_dual_voice_track(segments, tmp_prefix, final_wav):
    """
    segments: list of dict(text, voice, rate, caption_override=None, pause_after=0.12)
    Returns total_duration, timeline_words (list of {text, start, end, is_kr}), scene_times
    """
    concat_inputs = []
    timeline_words = []
    seg_times = []
    cursor = 0.0

    for idx, seg in enumerate(segments):
        seg_mp3 = f"{tmp_prefix}_seg_{idx}.mp3"
        seg_wav = f"{tmp_prefix}_seg_{idx}.wav"
        dur, words = await synth_segment(seg["text"], seg["voice"], seg.get("rate", "+5%"), seg_mp3)
        pause = seg.get("pause_after", 0.14)
        # Convert to 48kHz stereo wav with trailing silence padding
        subprocess.run([
            FFMPEG, "-y", "-i", seg_mp3,
            "-af", f"apad=pad_dur={pause},loudnorm=I=-14:TP=-1.5:LRA=11",
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", seg_wav
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        actual_dur = get_audio_duration(seg_wav)

        is_kr = seg["voice"].startswith("ko-")
        if seg.get("caption_override"):
            timeline_words.append({
                "text": seg["caption_override"],
                "start": cursor,
                "end": cursor + dur,
                "is_kr": is_kr,
            })
        else:
            for w in words:
                timeline_words.append({
                    "text": w["text"],
                    "start": cursor + w["start"],
                    "end": cursor + w["end"],
                    "is_kr": is_kr,
                })

        seg_times.append((cursor, cursor + actual_dur, seg.get("scene", idx)))
        concat_inputs.append(seg_wav)
        cursor += actual_dur

    # Concatenate all wavs
    list_file = f"{tmp_prefix}_concat.txt"
    with open(list_file, "w", encoding="utf-8") as f:
        for p in concat_inputs:
            f.write(f"file '{p.replace(chr(92), '/')}'\n")

    subprocess.run([
        FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", list_file,
        "-c:a", "pcm_s16le", final_wav
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    total_dur = get_audio_duration(final_wav)
    return total_dur, timeline_words, seg_times


def make_gradient_bg(w, h, c1, c2):
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    y = np.linspace(0.0, 1.0, h)[:, None]
    x = np.linspace(0.0, 1.0, w)[None, :]
    t = 0.65 * y + 0.35 * x
    for c in range(3):
        arr[:, :, c] = np.clip(c1[c] + (c2[c] - c1[c]) * t, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB").convert("RGBA")


def add_glow(img, cx, cy, rx, ry, color, alpha=90, blur=120):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(*color, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    img.alpha_composite(layer)


def draw_centered_text(d, text, font, y, fill, w=W, stroke_w=0, stroke_fill=(0, 0, 0, 255)):
    tb = d.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    tw = tb[2] - tb[0]
    x = (w - tw) // 2 - tb[0]
    d.text((x, y), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill)
    return tb[3] - tb[1]


def draw_pill_centered(d, text, font, y, bg, fg, pad_x=36, pad_y=16, border=None):
    tb = d.textbbox((0, 0), text, font=font)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    x = (W - bw) // 2
    d.rounded_rectangle([x, y, x + bw, y + bh], radius=bh // 2, fill=bg, outline=border, width=4 if border else 0)
    d.text((x + pad_x - tb[0], y + pad_y - tb[1]), text, font=font, fill=fg)
    return bh


def build_scene_slide(spec):
    """
    Creates a vibrant, high-craft 1188x2112 (1.1x oversized for smooth Ken Burns pan/zoom!)
    bright/editorial full-bleed scene frame. Zero dark muddy boxes!
    """
    SW, SH = int(W * 1.1), int(H * 1.1)
    bg = make_gradient_bg(SW, SH, spec["bg1"], spec["bg2"])
    add_glow(bg, int(SW * 0.2), int(SH * 0.22), 420, 420, spec["glow1"], alpha=110, blur=140)
    add_glow(bg, int(SW * 0.82), int(SH * 0.72), 450, 450, spec["glow2"], alpha=105, blur=150)

    # Subtle diagonal editorial grid lines for visual richness
    grid = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    line_col = (255, 255, 255, 24) if spec.get("dark_bg") else (30, 41, 59, 14)
    for gx in range(0, SW, 96):
        gd.line([(gx, 0), (gx, SH)], fill=line_col, width=2)
    for gy in range(0, SH, 96):
        gd.line([(0, gy), (SW, gy)], fill=line_col, width=2)
    bg.alpha_composite(grid)

    # Create central visual artwork on a 1080x1920 layer centered inside 1188x2112
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    ink = (255, 255, 255, 255) if spec.get("dark_bg") else (22, 32, 54, 255)
    sub_ink = (210, 224, 245, 255) if spec.get("dark_bg") else (71, 85, 105, 255)

    kind = spec["kind"]
    if kind == "big_hangul":
        # Huge centered editorial Hangul focal visual
        f_kr = ImageFont.truetype(FONT_KR_BOLD, 128)
        f_rom = ImageFont.truetype(FONT_EN_BOLD, 48)
        f_sub = ImageFont.truetype(FONT_EN_BOLD, 42)
        # Clean floating card in upper-middle (y: 340..980) leaving lower half wide open for huge kinetic captions!
        card_bg = (255, 255, 255, 240) if not spec.get("dark_bg") else (255, 255, 255, 26)
        card_bd = spec["accent"]
        d.rounded_rectangle([72, 360, W - 72, 955], radius=48, fill=card_bg, outline=(*card_bd, 255), width=7)
        draw_pill_centered(d, spec["kicker"], ImageFont.truetype(FONT_EN_BOLD, 34), 405, (*card_bd, 255), (255, 255, 255, 255), pad_x=34, pad_y=12)
        draw_centered_text(d, spec["hangul"], f_kr, 510, ink)
        draw_centered_text(d, spec["roman"], f_rom, 690, (*card_bd, 255))
        draw_centered_text(d, spec["sub"], f_sub, 790, sub_ink)

    elif kind == "vs_split":
        # High-contrast Textbook vs Real Seoul split visual (y: 340..1010)
        f_lbl = ImageFont.truetype(FONT_EN_BOLD, 32)
        f_big = ImageFont.truetype(FONT_EN_BOLD, 56)
        f_kr = ImageFont.truetype(FONT_KR_BOLD, 50)
        # Top box (WRONG / SUBTITLE)
        d.rounded_rectangle([72, 345, W - 72, 625], radius=40, fill=(255, 236, 239, 245), outline=(239, 68, 68, 255), width=6)
        draw_pill_centered(d, spec["top_tag"], f_lbl, 378, (239, 68, 68, 255), (255, 255, 255, 255), pad_x=28, pad_y=10)
        draw_centered_text(d, spec["top_main"], f_big, 465, (153, 27, 27, 255))
        draw_centered_text(d, spec["top_sub"], ImageFont.truetype(FONT_EN_REG, 36), 548, (185, 28, 28, 235))
        # VS badge
        d.ellipse([W // 2 - 54, 610, W // 2 + 54, 718], fill=(22, 32, 54, 255), outline=(255, 255, 255, 255), width=6)
        draw_centered_text(d, "VS", ImageFont.truetype(FONT_EN_BOLD, 42), 638, (255, 255, 255, 255))
        # Bottom box (REAL SEOUL MEANING)
        d.rounded_rectangle([72, 700, W - 72, 995], radius=40, fill=(232, 247, 255, 245), outline=(14, 165, 233, 255), width=6)
        draw_pill_centered(d, spec["bot_tag"], f_lbl, 738, (2, 132, 199, 255), (255, 255, 255, 255), pad_x=28, pad_y=10)
        draw_centered_text(d, spec["bot_main"], f_big, 825, (12, 74, 110, 255))
        draw_centered_text(d, spec["bot_sub"], f_kr, 908, (3, 105, 161, 255))

    elif kind == "rule_card":
        # Big vibrant number + iconographic vector card (y: 345..985)
        card_bg = (255, 255, 255, 244)
        acc = spec["accent"]
        d.rounded_rectangle([72, 355, W - 72, 975], radius=48, fill=card_bg, outline=(*acc, 255), width=7)
        # Giant Rule Number circle
        d.ellipse([W // 2 - 92, 405, W // 2 + 92, 589], fill=(*acc, 255))
        draw_centered_text(d, spec["num"], ImageFont.truetype(FONT_EN_BOLD, 88), 438, (255, 255, 255, 255))
        draw_centered_text(d, spec["headline"], ImageFont.truetype(FONT_EN_BOLD, 68), 630, (22, 32, 54, 255))
        if spec.get("kr_line"):
            draw_centered_text(d, spec["kr_line"], ImageFont.truetype(FONT_KR_BOLD, 56), 735, (*acc, 255))
            draw_centered_text(d, spec["detail"], ImageFont.truetype(FONT_EN_BOLD, 40), 835, (71, 85, 105, 255))
        else:
            draw_centered_text(d, spec["detail"], ImageFont.truetype(FONT_EN_BOLD, 44), 750, (71, 85, 105, 255))
            if spec.get("detail2"):
                draw_centered_text(d, spec["detail2"], ImageFont.truetype(FONT_EN_BOLD, 42), 825, (*acc, 255))

    elif kind == "calendar_rule":
        # 2 crisp side-by-side verdict cards
        f_h = ImageFont.truetype(FONT_EN_BOLD, 44)
        f_b = ImageFont.truetype(FONT_EN_BOLD, 38)
        f_kr = ImageFont.truetype(FONT_KR_BOLD, 42)
        # Left card (NO DATE)
        d.rounded_rectangle([62, 370, 522, 960], radius=40, fill=(255, 240, 242, 245), outline=(239, 68, 68, 255), width=6)
        d.rounded_rectangle([120, 415, 464, 488], radius=36, fill=(239, 68, 68, 255))
        tb = d.textbbox((0, 0), "NO DATE", font=f_h)
        d.text((292 - (tb[2] - tb[0]) // 2, 425), "NO DATE", font=f_h, fill=(255, 255, 255, 255))
        for txt, yy, col, ff in [
            ("언제 한번!", 545, (153, 27, 27, 255), f_kr),
            ("Sometime soon", 625, (100, 116, 139, 255), f_b),
            ("= POLITE", 735, (220, 38, 38, 255), f_h),
            ("GOODBYE", 795, (220, 38, 38, 255), f_h),
        ]:
            tb = d.textbbox((0, 0), txt, font=ff)
            d.text((292 - (tb[2] - tb[0]) // 2, yy), txt, font=ff, fill=col)

        # Right card (EXACT DAY)
        d.rounded_rectangle([558, 370, 1018, 960], radius=40, fill=(232, 250, 240, 245), outline=(16, 185, 129, 255), width=6)
        d.rounded_rectangle([604, 415, 972, 488], radius=36, fill=(16, 185, 129, 255))
        tb = d.textbbox((0, 0), "FRIDAY 7PM", font=f_h)
        d.text((788 - (tb[2] - tb[0]) // 2, 425), "FRIDAY 7PM", font=f_h, fill=(255, 255, 255, 255))
        for txt, yy, col, ff in [
            ("금요일 7시!", 545, (6, 95, 70, 255), f_kr),
            ("Day + Time", 625, (100, 116, 139, 255), f_b),
            ("= REAL", 735, (5, 150, 105, 255), f_h),
            ("DINNER!", 795, (5, 150, 105, 255), f_h),
        ]:
            tb = d.textbbox((0, 0), txt, font=ff)
            d.text((788 - (tb[2] - tb[0]) // 2, yy), txt, font=ff, fill=col)

    elif kind == "cta_brand":
        # Bright Koreafy closing brand card with real avatar!
        d.rounded_rectangle([84, 370, W - 84, 975], radius=48, fill=(255, 255, 255, 245), outline=(255, 90, 95, 255), width=7)
        av = Image.open(AVATAR_PATH).convert("RGBA").resize((240, 240), Image.Resampling.LANCZOS)
        # Circular mask
        mask = Image.new("L", (240, 240), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, 240, 240], fill=255)
        layer.paste(av, (W // 2 - 120, 415), mask)
        draw_centered_text(d, "Koreafy", ImageFont.truetype(FONT_EN_BOLD, 84), 680, (22, 32, 54, 255))
        draw_centered_text(d, spec["cta_sub"], ImageFont.truetype(FONT_EN_BOLD, 42), 795, (255, 90, 95, 255))
        draw_centered_text(d, "LINK IN BIO  ·  100% FREE", ImageFont.truetype(FONT_EN_BOLD, 34), 875, (71, 85, 105, 255))

    bg.alpha_composite(layer, ((SW - W) // 2, (SH - H) // 2))
    return bg.convert("RGB")


def group_caption_chunks(words, max_words=3):
    chunks = []
    i = 0
    while i < len(words):
        if words[i]["is_kr"]:
            chunks.append([words[i]])
            i += 1
            continue
        grp = []
        while i < len(words) and len(grp) < max_words and not words[i]["is_kr"]:
            grp.append(words[i])
            i += 1
            if sum(len(x["text"]) for x in grp) >= 16:
                break
        chunks.append(grp)
    return chunks


def render_short(short_cfg):
    name = short_cfg["name"]
    tmp_prefix = os.path.join(OUT_DIR, f"_tmp_{name}")
    final_wav = f"{tmp_prefix}_voice.wav"
    out_mp4 = os.path.join(OUT_DIR, f"{name}.mp4")

    total_dur, words, seg_times = asyncio.run(build_dual_voice_track(short_cfg["segments"], tmp_prefix, final_wav))
    chunks = group_caption_chunks(words, max_words=3)

    # Pre-render scene canvases (1.1x oversized for silky Ken Burns motion)
    scene_imgs = {sc["id"]: build_scene_slide(sc) for sc in short_cfg["scenes"]}

    # Build time -> scene_id map
    def get_scene_for_t(t):
        for s0, s1, sid in seg_times:
            if s0 <= t < s1:
                return sid, (t - s0) / max(0.001, (s1 - s0))
        return seg_times[-1][2], 1.0

    # Fonts for HUD & huge kinetic Hormozi captions
    f_badge = ImageFont.truetype(FONT_EN_BOLD, 34)
    f_cap_en = ImageFont.truetype(FONT_EN_BOLD, 84)
    f_cap_kr = ImageFont.truetype(FONT_KR_BOLD, 92)
    f_handle = ImageFont.truetype(FONT_EN_BOLD, 30)

    n_frames = int(math.ceil(total_dur * FPS))

    # Pipe raw RGB frames straight to ffmpeg (super fast, crisp H.264 yuv420p!)
    cmd = [
        FFMPEG, "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-i", final_wav,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", "-shortest",
        out_mp4
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    preview_times = [1.0, total_dur * 0.35, total_dur * 0.68, max(0.5, total_dur - 1.5)]
    preview_frames = set(int(pt * FPS) for pt in preview_times)
    saved_previews = []

    for fi in range(n_frames):
        t = fi / FPS
        sid, prog = get_scene_for_t(t)
        base_big = scene_imgs[sid]
        SW, SH = base_big.size

        # Smooth Ken Burns zoom-in (1.0 -> 1.055) + gentle pan
        zoom = 1.0 + 0.055 * prog
        cw = int(W / zoom * 1.08)
        ch = int(H / zoom * 1.08)
        cx = SW // 2 + int(math.sin(prog * math.pi) * 18)
        cy = SH // 2 - int(prog * 14)
        x0 = max(0, min(SW - cw, cx - cw // 2))
        y0 = max(0, min(SH - ch, cy - ch // 2))
        frame = base_big.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.Resampling.BILINEAR).convert("RGBA")

        d = ImageDraw.Draw(frame)

        # Top clean callout badge (y=145 safe below top bar)
        draw_pill_centered(d, short_cfg["top_badge"], f_badge, 148, (22, 32, 54, 238), (255, 255, 255, 255), pad_x=38, pad_y=15, border=(255, 90, 95, 255))

        # Top slim progress bar
        pb_w = int((W - 140) * min(1.0, t / max(0.1, total_dur)))
        d.rounded_rectangle([70, 98, W - 70, 112], radius=7, fill=(22, 32, 54, 55))
        if pb_w > 8:
            d.rounded_rectangle([70, 98, 70 + pb_w, 112], radius=7, fill=(255, 90, 95, 255))

        # Find active caption chunk
        active_chunk = None
        for ch_words in chunks:
            if ch_words[0]["start"] - 0.06 <= t <= ch_words[-1]["end"] + 0.14:
                active_chunk = ch_words
                break

        if active_chunk:
            # Draw kinetic Hormozi-style centered chunk at y=1180 (clean safe zone above Shorts bottom UI!)
            cy_cap = 1170
            is_kr_chunk = active_chunk[0]["is_kr"]
            if is_kr_chunk:
                txt = active_chunk[0]["text"]
                # Vibrant coral-bordered white pill pop for native Korean audio moment!
                tb = d.textbbox((0, 0), txt, font=f_cap_kr, stroke_width=6)
                tw, th = tb[2] - tb[0], tb[3] - tb[1]
                px, py = 46, 26
                bx = (W - tw) // 2 - px
                d.rounded_rectangle([bx, cy_cap - py, bx + tw + px * 2, cy_cap + th + py], radius=34, fill=(255, 90, 95, 248), outline=(255, 255, 255, 255), width=6)
                d.text((bx + px - tb[0], cy_cap - tb[1]), txt, font=f_cap_kr, fill=(255, 255, 255, 255), stroke_width=3, stroke_fill=(120, 20, 30, 255))
            else:
                # Measure total width of the 1-3 words in uppercase
                display_words = []
                for w_obj in active_chunk:
                    wtxt = w_obj["text"].upper()
                    active = (w_obj["start"] - 0.04 <= t <= w_obj["end"] + 0.06)
                    is_num = bool(re.search(r"\d|%", wtxt))
                    display_words.append((wtxt, active, is_num))

                # Build single or two-line centered caption with huge thick outline + active pop box!
                space_w = 24
                widths = [d.textbbox((0, 0), wtxt, font=f_cap_en, stroke_width=8)[2] for wtxt, _, _ in display_words]
                total_w = sum(widths) + space_w * (len(widths) - 1)
                # If too wide (>940px), wrap cleanly onto 2 lines
                lines = []
                if total_w <= 930:
                    lines.append(list(zip(display_words, widths)))
                else:
                    mid = max(1, len(display_words) // 2)
                    lines.append(list(zip(display_words[:mid], widths[:mid])))
                    lines.append(list(zip(display_words[mid:], widths[mid:])))

                line_y = cy_cap
                for line in lines:
                    lw = sum(w for _, w in line) + space_w * (len(line) - 1)
                    cur_x = (W - lw) // 2
                    for (wtxt, active, is_num), ww in line:
                        tb = d.textbbox((0, 0), wtxt, font=f_cap_en, stroke_width=8)
                        th = tb[3] - tb[1]
                        if active:
                            # Pop highlight pill behind active spoken word!
                            d.rounded_rectangle([cur_x - 16, line_y - 10, cur_x + ww + 16, line_y + th + 22], radius=22, fill=(255, 214, 10, 255))
                            fill_col = (20, 24, 38, 255)
                            stroke_c = (255, 214, 10, 255)
                            sw = 0
                        else:
                            fill_col = (56, 189, 248, 255) if is_num else (255, 255, 255, 255)
                            stroke_c = (15, 23, 42, 255)
                            sw = 9
                        d.text((cur_x - tb[0], line_y - tb[1]), wtxt, font=f_cap_en, fill=fill_col, stroke_width=sw, stroke_fill=stroke_c)
                        cur_x += ww + space_w
                    line_y += 116

        # Subtle watermark footer above YouTube bottom UI (y=1515)
        draw_centered_text(d, "@KoreafyOfficial  ·  Seoul Native Guide", f_handle, 1515, (22, 32, 54, 175))

        rgb = frame.convert("RGB")
        if fi in preview_frames:
            prev_path = os.path.join(OUT_DIR, f"prev_{name}_{len(saved_previews)+1}.png")
            rgb.save(prev_path, "PNG")
            saved_previews.append(prev_path)

        proc.stdin.write(rgb.tobytes())

    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg failed for {name} with code {proc.returncode}")

    # Clean up temp audio files
    for fn in os.listdir(OUT_DIR):
        if fn.startswith(f"_tmp_{name}"):
            try:
                os.remove(os.path.join(OUT_DIR, fn))
            except OSError:
                pass

    return out_mp4, total_dur, saved_previews


SHORT_1 = {
    "name": "short01_bap_hanbeon_meokja",
    "top_badge": "SEOUL NATIVE DECODER  ·  REAL KOREAN",
    "scenes": [
        {
            "id": "hook",
            "kind": "big_hangul",
            "bg1": (255, 247, 238), "bg2": (232, 244, 255),
            "glow1": (255, 130, 125), "glow2": (96, 185, 255),
            "accent": (255, 90, 95),
            "kicker": "#1 K-DRAMA SUBTITLE TRAP",
            "hangul": "밥 한번 먹자",
            "roman": "[ bap han-beon meok-ja ]",
            "sub": "Literally: \"Let's grab a meal sometime\""
        },
        {
            "id": "vs",
            "kind": "vs_split",
            "bg1": (255, 249, 244), "bg2": (236, 245, 255),
            "glow1": (255, 150, 145), "glow2": (105, 190, 255),
            "top_tag": "WHAT SUBTITLES SAY",
            "top_main": "\"Let's have dinner!\"",
            "top_sub": "So you wait by your phone...",
            "bot_tag": "REAL SEOUL MEANING",
            "bot_main": "\"See you around!\"",
            "bot_sub": "따뜻한 작별 인사 (Polite Goodbye)"
        },
        {
            "id": "cal",
            "kind": "calendar_rule",
            "bg1": (248, 251, 255), "bg2": (255, 247, 238),
            "glow1": (110, 210, 170), "glow2": (255, 165, 140),
        },
        {
            "id": "cta",
            "kind": "cta_brand",
            "bg1": (255, 248, 240), "bg2": (230, 243, 255),
            "glow1": (255, 135, 130), "glow2": (90, 180, 255),
            "cta_sub": "Free Real Korean Audio Soundboard"
        }
    ],
    "segments": [
        {"text": "Never trust this 1 Korean dinner phrase unless you check this.", "voice": "en-US-BrianNeural", "rate": "+7%", "scene": "hook", "pause_after": 0.14},
        {"text": "In Seoul, people constantly say", "voice": "en-US-BrianNeural", "rate": "+7%", "scene": "hook", "pause_after": 0.06},
        {"text": "밥 한번 먹자!", "voice": "ko-KR-InJoonNeural", "rate": "+2%", "scene": "hook", "caption_override": "밥 한번 먹자!", "pause_after": 0.16},
        {"text": "Huge trap.", "voice": "en-US-BrianNeural", "rate": "+6%", "scene": "vs", "pause_after": 0.14},
        {"text": "English subtitles say lets grab a meal sometime, so you keep checking your phone waiting for a dinner text that never arrives.", "voice": "en-US-BrianNeural", "rate": "+8%", "scene": "vs", "pause_after": 0.14},
        {"text": "I grew up in Seoul, and I'll be honest with you.", "voice": "en-US-BrianNeural", "rate": "+7%", "scene": "vs", "pause_after": 0.10},
        {"text": "Most of the time, it's just a warm way to say goodbye.", "voice": "en-US-BrianNeural", "rate": "+7%", "scene": "vs", "pause_after": 0.14},
        {"text": "Want the 3 second rule locals use?", "voice": "en-US-BrianNeural", "rate": "+8%", "scene": "cal", "pause_after": 0.12},
        {"text": "No date mentioned means polite goodbye.", "voice": "en-US-BrianNeural", "rate": "+7%", "scene": "cal", "pause_after": 0.12},
        {"text": "금요일 7시에 보자!", "voice": "ko-KR-InJoonNeural", "rate": "+3%", "scene": "cal", "caption_override": "금요일 7시! (Fri 7PM)", "pause_after": 0.10},
        {"text": "An exact day and time means real dinner plans.", "voice": "en-US-BrianNeural", "rate": "+7%", "scene": "cal", "pause_after": 0.16},
        {"text": "Save this before Korea, and try our free Korean soundboard in the bio.", "voice": "en-US-BrianNeural", "rate": "+7%", "scene": "cta", "pause_after": 0.25},
    ]
}

SHORT_2 = {
    "name": "short02_seoul_restaurant_rules",
    "top_badge": "SEOUL TRAVEL SURVIVAL  ·  3 UNSPOKEN RULES",
    "scenes": [
        {
            "id": "hook",
            "kind": "rule_card",
            "bg1": (255, 246, 238), "bg2": (235, 244, 255),
            "glow1": (255, 115, 115), "glow2": (100, 185, 255),
            "accent": (239, 68, 68),
            "num": "0%",
            "headline": "NEVER TIP IN SEOUL",
            "kr_line": "팁 문화 없음!",
            "detail": "Staff will literally chase you outside"
        },
        {
            "id": "r1",
            "kind": "rule_card",
            "bg1": (255, 248, 242), "bg2": (238, 247, 255),
            "glow1": (255, 145, 120), "glow2": (96, 185, 255),
            "accent": (255, 90, 95),
            "num": "#1",
            "headline": "ZERO TIPPING",
            "kr_line": "계산대 결제 (Pay at Counter)",
            "detail": "Cash left on table = \"You forgot this!\""
        },
        {
            "id": "r2",
            "kind": "rule_card",
            "bg1": (242, 249, 255), "bg2": (255, 248, 238),
            "glow1": (70, 175, 255), "glow2": (255, 200, 120),
            "accent": (37, 137, 245),
            "num": "#2",
            "headline": "CHECK THE DRAWER",
            "kr_line": "테이블 옆 서랍 확인!",
            "detail": "Metal chopsticks, spoons & napkins hide here"
        },
        {
            "id": "r3",
            "kind": "big_hangul",
            "bg1": (255, 249, 236), "bg2": (235, 246, 255),
            "glow1": (255, 180, 95), "glow2": (96, 185, 255),
            "accent": (16, 185, 129),
            "kicker": "RULE #3  ·  DON'T WAVE SILENTLY",
            "hangul": "여기요!",
            "roman": "[ yeo-gi-yo! ]",
            "sub": "\"Excuse me, over here!\" — 100% Polite"
        },
        {
            "id": "cta",
            "kind": "cta_brand",
            "bg1": (255, 248, 240), "bg2": (230, 243, 255),
            "glow1": (255, 135, 130), "glow2": (90, 180, 255),
            "cta_sub": "Free Seoul Korean Audio Soundboard"
        }
    ],
    "segments": [
        {"text": "Never tip in Seoul unless you want staff chasing you.", "voice": "en-US-BrianNeural", "rate": "+7%", "scene": "hook", "pause_after": 0.14},
        {"text": "First time in Korea? You'll look lost on day 1 if you miss these 3 unspoken Korean restaurant rules.", "voice": "en-US-BrianNeural", "rate": "+8%", "scene": "hook", "pause_after": 0.14},
        {"text": "First: 0% tipping. Leave 10 dollars on a table in Seoul and the server won't thank you, they'll sprint down the street thinking you forgot your cash.", "voice": "en-US-BrianNeural", "rate": "+8%", "scene": "r1", "pause_after": 0.16},
        {"text": "Second: check under the table. No utensils anywhere? Pull open the hidden drawer on the side of your table to find metal chopsticks and spoons.", "voice": "en-US-BrianNeural", "rate": "+8%", "scene": "r2", "pause_after": 0.16},
        {"text": "Third: don't wave silently. Just look up and call", "voice": "en-US-BrianNeural", "rate": "+8%", "scene": "r3", "pause_after": 0.06},
        {"text": "여기요!", "voice": "ko-KR-SunHiNeural", "rate": "+0%", "scene": "r3", "caption_override": "여기요! (Yeo-gi-yo!)", "pause_after": 0.14},
        {"text": "Clearly across the room. Totally polite in Korea.", "voice": "en-US-BrianNeural", "rate": "+7%", "scene": "r3", "pause_after": 0.16},
        {"text": "Save this before Seoul, and try our free Korean soundboard in the bio.", "voice": "en-US-BrianNeural", "rate": "+7%", "scene": "cta", "pause_after": 0.25},
    ]
}


if __name__ == "__main__":
    for cfg in [SHORT_1, SHORT_2]:
        mp4, dur, prevs = render_short(cfg)
        sz_mb = os.path.getsize(mp4) / (1024 * 1024)
        print(f"RENDERED: {mp4} | {dur:.2f}s | {sz_mb:.2f} MB | previews={prevs}")
