"""ve4.py mau | ve4.py canh [ids]: episode 4 pictures through Google Flow, one lane on the one healthy profile.

Only the profile the owner named that Google has not flagged; any warning, dialog or lack of credit stops the run.
Existing files are never drawn again.
"""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, r"E:\CStudio")
from PIL import Image  # noqa: E402

from backend.core.tip_film import takes  # noqa: E402
from backend.gpm_cluster import flow_automator as fa  # noqa: E402
from backend.gpm_cluster.profile_pool import GPMProfilePool  # noqa: E402

PROFILE = "357e1adc-644a-47f6-a9d9-81cb362b0112"
HERE = Path(__file__).parent
FILM = Path(r"E:\CStudio\workspace_projects\Nhat_Ban_04_So_Chi_Tieu")
PEOPLE_DIR, FRAMES = FILM / "mau_nguoi", FILM / "frames"
GLOBE = FILM.parent / "_mascot" / "A_globe.png"


class Pool(GPMProfilePool):
    def __init__(self):
        super().__init__()
        self._exhausted_profiles = set()

    async def pick_available_profile(self, search_tag=""):
        return None  # never another account

    async def rotate_from_exhausted_profile(self, p=None):
        raise RuntimeError("het luot, khong doi tai khoan")

    async def stop_profile(self, p):
        raise RuntimeError("profile dang mo o cua so khac, khong tu tat")

    async def start_profile(self, p, *a, **k):
        if p != PROFILE:
            raise RuntimeError("profile la")
        return await super().start_profile(p, *a, **k)


class Flow(fa.FlowVeoAutomator):
    async def _ensure_cdp_browser_ready(self, port=0):
        import urllib.request

        await asyncio.to_thread(lambda: urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=3).read())
        return port

    async def _dismiss_flow_onboarding_if_present(self, page):  # terms are for the owner to accept
        text = await page.evaluate("() => (document.querySelector('mat-dialog-container,[role=dialog]')||{}).innerText || ''")
        if text.strip():
            raise RuntimeError("co hop thoai can chu kenh tu bam: " + text.strip()[:200])

    async def _direct_image(self, page):  # the new Flow: "/image" skips the agent
        if await page.locator("button.settings-trigger-button").first.is_visible():
            return
        box = page.locator("div.ProseMirror").last
        await box.click()
        await page.keyboard.press("Control+A")
        await page.keyboard.press("Backspace")
        await page.keyboard.type("/")
        await page.wait_for_timeout(900)
        await page.locator("button:has-text('/image')").first.click(timeout=5000)
        await page.wait_for_timeout(900)

    async def _ensure_dashboard_view(self, page, port=None):
        await super()._ensure_dashboard_view(page, port=port)
        await self._direct_image(page)

    async def _clear_prompt_chips(self, page):
        await super()._clear_prompt_chips(page)
        await self._direct_image(page)


HER = "a Latina American woman about 37 with dark brown hair in one loose low braid, rust-orange knit sweater, blue jeans, ordinary kind face"
SHEET = (
    "Character reference sheet for a live-action film, real photograph look, plain light-gray background: one person, {}. "
    "Full body front view on the left, side view in the middle, close-up of the face on the right, the same person in all three. "
)
MODELS = {
    "me": SHEET.format(HER),
    "cau": SHEET.format("an American boy about 8, Latino, short dark hair, navy sweatshirt, grey joggers, white socks"),
    "ba": SHEET.format("a Japanese woman about 68 with short grey hair, sage-green cardigan, beige trousers, gentle face"),
    "yo": SHEET.format("a Japanese woman about 32 with a short black bob, cream blouse, olive skirt, ordinary kind face"),
    "bat": "Real photograph, plain light-gray background: five small ceramic bowls in one row, plain glaze with no pattern, "
    "from left to right white, blue, green, yellow, terracotta, all empty, same size and shape, soft daylight. ",
}
WHO = {
    "me": "the mother of our film",
    "cau": "her son",
    "g": "our host, a felt globe puppet",
    "ba": "the older Japanese woman of our film",
    "yo": "the young Japanese woman of our film",
    "bat": "the five coloured bowls of our film",
}
# take id: reference pictures, left to right; "=id" is an earlier frame of the same place
REFS = json.loads((FILM / "tham_chieu.json").read_text(encoding="utf-8"))
END = (
    " Crisp clean modern digital cinema photograph, bright true colours, soft natural light, year 2026. Real people with real skin, "
    "ordinary fictional people, nobody famous. No writing, signs, logos or numbers. Clean unobstructed 16:9 frame, zero text."
)


def sheet(images):
    """Side by side; a very long strip is wrapped into rows so that no reference is squeezed to nothing."""
    rows = [[]]
    for m in images:
        if rows[-1] and sum(x.width for x in rows[-1]) + m.width > 3600:
            rows.append([])
        rows[-1].append(m)
    canvas = Image.new("RGB", (max(sum(m.width for m in r) for r in rows), 1000 * len(rows)), (190, 190, 190))
    for y, row in enumerate(rows):
        x = 0
        for m in row:
            canvas.paste(m, (x, 1000 * y))
            x += m.width
    return canvas


def panel(ref):
    if ref.startswith("="):
        path = FRAMES / f"{ref[1:]}.png"
    else:
        path = GLOBE if ref == "g" else PEOPLE_DIR / f"{ref}.png"
    m = Image.open(path).convert("RGB")
    if ref == "g":
        m = m.crop((0, 150, m.width, 1300))
    return m.resize((m.width * 1000 // m.height, 1000))


def order(take):
    refs = REFS[take["id"]].split()
    frame = take["frame"].replace(" No globe in this picture.", "")
    text = ""
    if refs:
        names = [WHO.get(r, "an earlier picture of this same place in our film") for r in refs]
        text = f"The attached picture is only a reference, left to right: {'; '.join(names)}. "
        text += "Copy them exactly (people: same face, hair and clothes; place: same furniture and colours), but make a new picture from a new camera position as described, one single full scene, never side by side. "
    if "g" in refs:
        text += "The globe is a round felt puppet about 45 cm tall, knee-high to an adult: copy its face, dark brown eyes, small closed mouth, yellow scarf, brown backpack, white mittens and yellow boots exactly; its body is a perfectly round ball; exactly one globe. "
    else:
        text += "No globe and no puppet in the picture. "
    text += "New picture: " + frame
    if take.get("before"):
        text += " Clearly visible in the picture: " + take["before"]
    return refs, text


async def main():
    kind, wanted = sys.argv[1], sys.argv[2:]
    episode = json.loads((FILM / "tips.json").read_text(encoding="utf-8"))
    if kind == "mau":
        jobs = [(PEOPLE_DIR / f"{name}.png", [], text) for name, text in MODELS.items()]
    else:
        scenes = [t for tip in episode["tips"] if "takes" in tip for t in takes(tip)]
        jobs = [(FRAMES / f"{t['id']}.png", *order(t)) for t in scenes]
    jobs = [j for j in jobs if not j[0].exists() and (not wanted or j[0].stem in wanted)]
    print(len(jobs), "anh", flush=True)
    if not jobs:
        return
    flow = Flow(Pool())
    project = HERE / "flow4.txt"
    if not project.exists():
        project.write_text(await flow.create_new_flow_project(preferred_profile_id=PROFILE))
    url = project.read_text().strip()
    flow.register_profile_project_url(PROFILE, url)
    flow.active_project_url = url
    for dest, refs, text in jobs:
        began = time.monotonic()
        pin = None
        try:
            if refs:
                pin = HERE / "ghep4" / dest.name
                pin.parent.mkdir(exist_ok=True)
                sheet([panel(r) for r in refs]).save(pin)
            raw = HERE / "tho4" / dest.name
            raw.parent.mkdir(exist_ok=True)
            await flow.generate_nano_banana_keyframe(text + END, raw, prev_frame_path=pin, preferred_profile_id=PROFILE)
            m = Image.open(raw).convert("RGB")
            dest.parent.mkdir(exist_ok=True)
            m.crop((16, 9, m.width - 16, m.height - 9)).resize((2560, 1440), Image.LANCZOS).save(dest)
            print(dest.stem, "xong", round(time.monotonic() - began), "s", flush=True)
        except Exception as e:  # any failure stops the run; a warning from Google is never retried
            print("DUNG", dest.stem, type(e).__name__, str(e)[:300], flush=True)
            return
    print("HET", flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
