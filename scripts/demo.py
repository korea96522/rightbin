"""Record the 2–3 minute demo: scripted Chromium session + title cards.

    LD_LIBRARY_PATH=/workspace/.local/lib/pwlibs python3 scripts/demo.py

Produces docs/demo.mp4 (1440x900, 30fps). Captions are rendered inside the app
(?demo=1) so the video explains itself without narration.
"""

from __future__ import annotations

import pathlib
import shutil
import subprocess
import sys
import threading
import time
from wsgiref.simple_server import make_server

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from rightbin.app import create_app  # noqa: E402

HOST, PORT = "127.0.0.1", 5078
W, H = 1440, 900
FONT_DIR = pathlib.Path("/usr/share/fonts/pickle-hwp")
FONT_REGULAR = FONT_DIR / "NotoSansCJKkr-Regular.otf"
FONT_BOLD = FONT_DIR / "NotoSansCJKkr-Bold.otf"
if not FONT_BOLD.exists():
    FONT_BOLD = FONT_REGULAR

BG = (19, 37, 30)
PAPER = (246, 244, 236)
GREEN = (15, 107, 79)
LIME = (196, 238, 125)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_BOLD if bold else FONT_REGULAR), size)


def title_card(path: pathlib.Path) -> None:
    image = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, 18, H], fill=GREEN)
    draw.text((96, 210), "ARBITER HACKS V1  ·  THEME: RETHINKING WASTE", font=font(26, True), fill=LIME)
    draw.text((96, 286), "이거,", font=font(96, True), fill=PAPER)
    draw.text((96, 396), "어디에 버려요?", font=font(96, True), fill=PAPER)
    draw.text((96, 540), "RightBin — 헷갈리는 분리배출을 15초 안에 판정하는 도구", font=font(34), fill=(200, 216, 207))
    draw.line([96, 620, 560, 620], fill=(70, 95, 84), width=3)
    draw.text((96, 656), "101개 품목 · 33개 재질 프로파일 · 규칙 기반 판정 · 설명 가능한 결과", font=font(26), fill=(150, 176, 163))
    image.save(path)


def end_card(path: pathlib.Path) -> None:
    image = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(image)
    draw.text((96, 250), "RightBin", font=font(88, True), fill=PAPER)
    draw.text((96, 372), "Put it in the right bin, the first time.", font=font(34), fill=LIME)
    draw.text((96, 470), "github.com/korea96522/rightbin", font=font(30), fill=(190, 208, 198))
    draw.text((96, 530), "Python · Flask · SQLite · vanilla JS — 외부 API 호출 0회", font=font(26), fill=(150, 176, 163))
    draw.line([96, 640, 640, 640], fill=(70, 95, 84), width=3)
    draw.text((96, 680), "직접 실행: pip install -r requirements.txt && python run.py", font=font(26), fill=(150, 176, 163))
    image.save(path)


def png_to_clip(png: pathlib.Path, seconds: float, out: pathlib.Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-loop", "1", "-i", str(png), "-t", str(seconds),
            "-vf", f"scale={W}:{H},format=yuv420p", "-r", "30",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", str(out),
        ],
        check=True,
        capture_output=True,
    )


def main() -> None:
    out_dir = ROOT / "docs"
    out_dir.mkdir(exist_ok=True)
    work = ROOT / "var" / "demo-build"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    db = work / "demo.db"
    sys.path.insert(0, str(ROOT / "scripts"))
    from seed_demo import seed  # noqa: E402

    seed(db, days=7, per_day=4)

    app = create_app(db_path=db)
    httpd = make_server(HOST, PORT, app)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    time.sleep(0.6)
    base = f"http://{HOST}:{PORT}"

    video_dir = work / "video"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(
            viewport={"width": W, "height": H},
            record_video_dir=str(video_dir),
            record_video_size={"width": W, "height": H},
        )
        page = context.new_page()

        def say(text: str) -> None:
            page.evaluate("(t) => window.demoSay && window.demoSay(t)", text)

        def wait(ms: int = 1500) -> None:
            page.wait_for_timeout(ms)

        def go(hash_path: str) -> None:
            say("")
            page.evaluate("(h) => { location.hash = h; }", hash_path)
            wait(1900)

        def move(x: int, y: int) -> None:
            page.mouse.move(x, y, steps=18)
            wait(260)

        # --- 1. Home: the question everyone has at the bin -----------------
        page.goto(f"{base}/?demo=1", wait_until="networkidle")
        wait(1400)
        say("집 앞 분리배출, 이게 어디로 가는지 확신이 있으신가요?")
        wait(3800)
        say("RightBin은 15초 안에 배출처를 판정합니다.")
        wait(3200)

        # --- 2. Search with initial consonants -----------------------------
        move(700, 411)
        page.click("#q")
        page.keyboard.type("ㅍㅌㅂ", delay=160)
        wait(1000)
        say("초성으로도 찾습니다 — ㅍㅌㅂ, 페트병")
        wait(3000)

        # --- 3. A clean bottle --------------------------------------------
        move(700, 645)
        page.click('[data-item-id="pet-water"]')
        wait(1800)
        say("무색 페트병은 투명 전용함. 라벨을 떼고, 뚜껑은 닫아 압착합니다.")
        wait(4200)
        page.mouse.wheel(0, 220)
        wait(1300)
        say("재질만이 아니라 상태가 배출처를 바꿉니다.")
        wait(3200)

        # --- 4. The flip: contamination ------------------------------------
        move(1180, 330)
        page.click('[data-question="q_soiled"] [data-value="heavy"]')
        wait(1600)
        say("기름이 밴 병이라면? 판정이 종량제로 바뀝니다.")
        wait(3800)
        page.mouse.wheel(0, 430)
        wait(1300)
        say("왜 바뀌었는지, 씻으면 어떻게 되는지까지 함께 계산해 보여줍니다.")
        wait(4200)

        move(1035, 395)
        page.click('[data-question="q_soiled"] [data-value="clean"]')
        wait(1500)
        page.mouse.wheel(0, -330)
        wait(900)
        say("깨끗하다면 이 순서대로 준비하면 끝입니다.")
        wait(3000)
        move(420, 540)
        page.click("#steps .step:nth-child(1)")
        wait(600)
        move(420, 620)
        page.click("#steps .step:nth-child(2)")
        wait(600)
        move(420, 700)
        page.click("#steps .step:nth-child(3)")
        wait(1000)
        say("체크리스트로 하나씩 확인하고, 판정을 기록합니다.")
        wait(2600)
        move(300, 760)
        page.mouse.wheel(0, 220)
        wait(700)
        page.click("#log-btn")
        wait(1800)
        say("기록 한 건이 매립 회피량과 CO₂e 절감으로 쌓입니다.")
        wait(3400)

        # --- 5. Breakage changes the procedure ----------------------------
        go("#/item/glass-jar")
        wait(700)
        say("깨진 유리는 유리병 수거함이 아니라, 신문지에 싸서 종량제입니다.")
        wait(4000)
        move(1180, 330)
        page.click('[data-question="q_broken"] [data-value="yes"]')
        wait(1600)
        say("수거인의 안전이 규칙의 일부라서, 포장 순서까지 함께 안내합니다.")
        wait(3800)

        # --- 6. Food-stained styrofoam ------------------------------------
        go("#/item/cup-ramen")
        wait(700)
        say("컵라면 용기는 음식물이 밴 스티로폼 — 재활용이 아니라 종량제입니다.")
        wait(4000)

        # --- 7. Neighbourhood rules change the same object ------------------
        go("#/item/box-styro")
        wait(700)
        say("깨끗한 스티로폼 상자는 재활용. 하지만 동네마다 수거 여부가 다릅니다.")
        wait(3600)
        move(1250, 34)
        page.click("#settings-open")
        wait(1400)
        say("우리 동네 규칙에서 스티로폼 미수거로 바꾸면…")
        wait(2400)
        page.click('[data-field="styro_accepted"] + span')
        wait(1800)
        page.click("#settings-close")
        wait(1400)
        say("같은 상자가 종량제로 다시 판정됩니다.")
        wait(2600)
        page.mouse.wheel(0, 420)
        wait(1200)
        say("적용된 이유는 파란 상자로 남습니다 — 나중에 헷갈리지 않도록.")
        wait(4000)

        # --- 8. Cartons and the paper stream -------------------------------
        go("#/")
        wait(600)
        move(700, 411)
        page.click("#q")
        page.fill("#q", "")
        page.keyboard.type("우유", delay=140)
        wait(900)
        say("우유팩은 종이팩 전용함으로 — 없으면 종이류와 구분해 묶습니다.")
        wait(3200)
        move(700, 580)
        page.click('[data-item-id="paper-milk"]')
        wait(1700)
        say("전용함이 없는 동네는 설정 한 번으로 배출 방법이 바뀝니다.")
        wait(3600)

        # --- 9. Impact -----------------------------------------------------
        go("#/impact")
        wait(900)
        say("일주일 기록이 쌓이면 매립 회피량, 배출처 분포, 1년 환산이 보입니다.")
        wait(4000)
        page.mouse.wheel(0, 260)
        wait(2400)
        say("계수는 문헌과 추정을 구분해 표시합니다.")
        wait(3400)

        # --- 10. Basis and limits -----------------------------------------
        go("#/method")
        wait(900)
        say("규칙의 출처와 하지 않는 일을 먼저 적어 둡니다.")
        wait(3600)
        page.mouse.wheel(0, 340)
        wait(2400)
        say("사진으로 재질을 추측하지 않습니다 — 잘못된 분류가 더 큰 오염이 되니까요.")
        wait(4000)

        say("")
        wait(1400)
        context.close()
        browser.close()

    httpd.shutdown()

    webm = sorted(video_dir.glob("*.webm"))[-1]
    session = work / "session.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(webm),
            "-vf", f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,format=yuv420p",
            "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "20", str(session),
        ],
        check=True,
        capture_output=True,
    )

    intro_png = work / "intro.png"
    end_png = work / "end.png"
    title_card(intro_png)
    end_card(end_png)
    intro = work / "intro.mp4"
    outro = work / "end.mp4"
    png_to_clip(intro_png, 3.5, intro)
    png_to_clip(end_png, 5.0, outro)

    listing = work / "list.txt"
    listing.write_text(f"file '{intro}'\nfile '{session}'\nfile '{outro}'\n")
    final = out_dir / "demo.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(final)],
        check=True,
        capture_output=True,
    )
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration,size", "-of", "default=nw=1", str(final)],
        capture_output=True,
        text=True,
    )
    print(probe.stdout)
    print("wrote", final)


if __name__ == "__main__":
    main()
