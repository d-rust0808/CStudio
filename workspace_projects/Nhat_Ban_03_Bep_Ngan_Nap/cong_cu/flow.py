"""Pictures through Google Flow, only with the two profiles the owner named. flow.py probe | flow.py draw <profile 0/1> <ids...>"""
import asyncio, json, sys, time
from pathlib import Path
from backend.gpm_cluster.profile_pool import GPMProfilePool
from backend.gpm_cluster import flow_automator as fa
S = Path(r"C:\Users\lehon\AppData\Local\Temp\claude\s\281059576891\scratchpad")
MINE = ["357e1adc-644a-47f6-a9d9-81cb362b0112", "07c08e12-a9fd-43c2-9da7-93055146d4e7"]
sys.stdout.reconfigure(encoding="utf-8")

class Pool(GPMProfilePool):
    def __init__(self):
        super().__init__(); self._exhausted_profiles = set()
    async def pick_available_profile(self, search_tag=""): return None          # never another account
    async def rotate_from_exhausted_profile(self, p=None): raise RuntimeError("het luot, khong doi tai khoan")
    async def stop_profile(self, p): raise RuntimeError("profile dang mo o cua so khac, khong tu tat")
    async def start_profile(self, p, *a, **k):
        if p not in MINE: raise RuntimeError("profile la")
        return await super().start_profile(p, *a, **k)

class Flow(fa.FlowVeoAutomator):
    async def _ensure_cdp_browser_ready(self, port=0):
        import urllib.request
        await asyncio.to_thread(lambda: urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=3).read())
        return port
    async def _dismiss_flow_onboarding_if_present(self, page):                  # terms are for the owner to accept
        t = await page.evaluate("() => (document.querySelector('mat-dialog-container,[role=dialog]')||{}).innerText || ''")
        if t.strip(): raise RuntimeError("co hop thoai can chu kenh tu bam: " + t.strip()[:200])

    async def _direct_image(self, page):                                       # the new Flow: "/image" skips the agent
        if await page.locator("button.settings-trigger-button").first.is_visible(): return
        box = page.locator("div.ProseMirror").last
        await box.click(); await page.keyboard.press("Control+A"); await page.keyboard.press("Backspace"); await page.keyboard.type("/"); await page.wait_for_timeout(900)
        await page.locator("button:has-text('/image')").first.click(timeout=5000); await page.wait_for_timeout(900)
    async def _ensure_dashboard_view(self, page, port=None):
        await super()._ensure_dashboard_view(page, port=port); await self._direct_image(page)
    async def _clear_prompt_chips(self, page):
        await super()._clear_prompt_chips(page); await self._direct_image(page)

