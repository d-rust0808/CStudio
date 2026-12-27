"""ve5.py [1|2] mau | canh [ids] | bia: episode 5 pictures through Google Flow, one process per profile.

Only the two profiles the owner named (2 is used again since they said so on 27/12/2026); any warning, dialog or lack of credit
stops that process. Two processes share the work: each picture is claimed before it is drawn.
Existing files are never drawn again.
"""
import asyncio
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, r"E:\CStudio")
from PIL import Image  # noqa: E402

from backend.core.tip_film import takes  # noqa: E402
from backend.gpm_cluster import flow_automator as fa  # noqa: E402
from backend.gpm_cluster.profile_pool import GPMProfilePool  # noqa: E402

LANE = sys.argv.pop(1) if sys.argv[1] in ("1", "2") else "1"
PROFILE = {"1": "357e1adc-644a-47f6-a9d9-81cb362b0112", "2": "07c08e12-a9fd-43c2-9da7-93055146d4e7"}[LANE]
HERE = Path(__file__).parent
FILM = Path(r"E:\CStudio\workspace_projects\Nhat_Ban_05_Du_Bao_Trong_Nha")
PEOPLE_DIR, FRAMES = FILM / "mau_nguoi", FILM / "frames"
GLOBE = {"g": FILM.parent / "_mascot" / "A_globe.png", "gt": FILM.parent / "_mascot" / "A_globe_tat.png"}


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


SHEET = (
    "Character reference sheet for a live-action film, real photograph look, plain light-gray background: one person, {}. "
    "Full body front view on the left, side view in the middle, close-up of the face on the right, the same person in all three. "
)
MODELS = {
    "bo": SHEET.format("a Black American man about 45 with short hair and a trimmed beard, grey crew-neck sweater, dark jeans, thick grey wool socks, ordinary kind face"),
    "gai": SHEET.format("a Black American girl about 15 with shoulder-length natural curls, lavender sweatshirt, dark leggings, thick white socks, ordinary kind face"),
    "ong": SHEET.format("a stout Black American man about 78, completely bald, round face, short full white beard, round black-framed glasses, a long navy wool coat buttoned over a beige cardigan, brown trousers, slippers, gentle face"),
    "nu": SHEET.format("a Japanese woman about 48 with a short dark ponytail, moss-green cardigan, cream blouse, grey trousers, indoor socks, ordinary kind face"),
    "me": SHEET.format("a small Japanese woman about 80 with short curly silver hair, plum-coloured knitted vest over a cream blouse, grey soft trousers, indoor socks, gentle ordinary face"),
    "ba": "Character reference sheet for a live-action film, real photograph look, plain light-gray background: three Japanese high school students of today standing side by side, all seen only from behind, faces not visible: on the left a tall one with short hair, in the middle one with a long ponytail, on the right one with a chin-length bob; all in plain navy school blazers, grey trousers, white indoor shoes, plain dark backpacks. ",
    "nk": "Real photograph, plain light-gray background, front view: one small round white plastic household thermometer the size of a palm, its white dial divided by plain colour only into a red half on the right and a blue half on the left, one simple black needle pointing into the red half, no numbers, no letters, no marks. ",
}
WHO = {
    "bo": "the father of our film",
    "gai": "his daughter",
    "ong": "the grandfather",
    "g": "our host, a felt globe puppet",
    "gt": "our host, a felt globe puppet, in its cream indoor socks",
    "nu": "the Japanese woman of our film",
    "me": "her old mother",
    "ba": "three students of our film, always seen from behind",
    "nk": "the small round thermometer of our film",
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
        path = GLOBE[ref] if ref in GLOBE else PEOPLE_DIR / f"{ref}.png"
    m = Image.open(path).convert("RGB")
    if ref in GLOBE:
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
    if "g" in refs or "gt" in refs:
        text += "The globe is a round felt puppet about 45 cm tall, knee-high to an adult: copy its face, dark brown eyes, " + ("mouth open in the way described, " if take["id"].startswith("bia") else "small closed mouth, ") + "yellow scarf, brown backpack, white mittens and " + ("cream knitted socks, no boots," if "gt" in refs else "yellow boots") + " exactly; its body is a perfectly round ball; exactly one globe. "
    else:
        text += "No globe and no puppet in the picture. "
    text += "New picture: " + frame
    if take.get("before"):
        text += " Clearly visible in the picture: " + take["before"]
    return refs, text


FAILED = HERE / "flow_hong.txt"  # texts Google could not draw: never sent again as they were


def mark(text):
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def failed():
    return set(FAILED.read_text(encoding="utf-8").split()) if FAILED.exists() else set()


def claim(dest):
    return HERE / "tho5" / f"{dest.stem}.nhan"


def taken(dest):  # a claim left by a stopped process grows old
    return claim(dest).exists() and time.time() - claim(dest).stat().st_mtime < 420


async def main():
    kind, wanted = sys.argv[1], sys.argv[2:]

    def work():  # read anew before every picture: descriptions are still being mended meanwhile
        REFS.update(json.loads((FILM / "tham_chieu.json").read_text(encoding="utf-8")))
        episode = json.loads((FILM / "tips.json").read_text(encoding="utf-8"))
        if kind == "mau":
            jobs = [(PEOPLE_DIR / f"{name}.png", [], text) for name, text in MODELS.items()]
        elif kind == "bia":  # thumbnail pictures: bia.json, id -> [references, text]
            jobs = []
            for name, (refs, text) in json.loads((HERE / "bia.json").read_text(encoding="utf-8")).items():
                REFS[name] = refs
                jobs.append((FILM / "bia_nen" / f"{name}.png", *order({"id": name, "frame": text})))
        else:
            scenes = [t for tip in episode["tips"] if "takes" in tip for t in takes(tip)]
            jobs = [(FRAMES / f"{t['id']}.png", *order(t)) for t in scenes]
        jobs = [j for j in jobs if not j[0].exists() and (not wanted or j[0].stem in wanted) and mark(j[2]) not in failed()]
        return jobs[::-1] if LANE == "2" else jobs  # the second works from the end, so the two rarely want the same place

    jobs = work()
    print(len(jobs), "anh", flush=True)
    if not jobs:
        return
    flow = Flow(Pool())
    project = HERE / ("flow5.txt" if LANE == "1" else "flow5_2.txt")
    if not project.exists():
        project.write_text(await flow.create_new_flow_project(preferred_profile_id=PROFILE))
    url = project.read_text().strip()
    flow.register_profile_project_url(PROFILE, url)
    flow.active_project_url = url
    row = 0
    while jobs := work():
        ready = [j for j in jobs if all((FRAMES / f"{r[1:]}.png").exists() for r in j[1] if r.startswith("=")) and not taken(j[0])]
        if not ready:
            await asyncio.sleep(5)
            continue
        dest, refs, text = ready[0]
        claim(dest).parent.mkdir(exist_ok=True)
        claim(dest).write_text(LANE)
        began = time.monotonic()
        pin = None
        try:
            if refs:
                pin = HERE / "ghep5" / dest.name
                pin.parent.mkdir(exist_ok=True)
                sheet([panel(r) for r in refs]).save(pin)
            raw = HERE / "tho5" / dest.name
            raw.parent.mkdir(exist_ok=True)
            for again in (True, False):
                try:
                    await flow.generate_nano_banana_keyframe(text + END, raw, prev_frame_path=pin, preferred_profile_id=PROFILE)
                    break
                except Exception as e:  # the page reloading under us is no answer from Google; anything else is
                    if not again or "Execution context was destroyed" not in str(e):
                        raise
                    await asyncio.sleep(15)
            m = Image.open(raw).convert("RGB")
            dest.parent.mkdir(exist_ok=True)
            m.crop((16, 9, m.width - 16, m.height - 9)).resize((2560, 1440), Image.LANCZOS).save(dest)
            claim(dest).unlink(missing_ok=True)
            row = 0
            print(dest.stem, "xong", round(time.monotonic() - began), "s", flush=True)
        except Exception as e:  # any failure stops the run; a warning from Google is never retried
            claim(dest).unlink(missing_ok=True)
            said = str(e).lower()
            row += 1
            if row < 2 and "this image failed to generate" in said and "unusual" not in said and "policy" not in said:
                with FAILED.open("a", encoding="utf-8") as note:  # one picture that did not come out is not a warning about the account
                    note.write(mark(text) + "\n")
                print("HONG", dest.stem, "viet lai loi ta", flush=True)
                await asyncio.sleep(30)
                continue
            print("DUNG", dest.stem, type(e).__name__, str(e)[:300], flush=True)
            return
    print("HET", flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
