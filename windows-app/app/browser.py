import random
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import TimeoutError as PWTimeout

from .humanize import ms_jitter
from .logger import get_logger
from .store import SHOT_DIR, get_selectors

CLOSE_POPUPS_JS = """
(sels) => {
  for (const s of sels) {
    document.querySelectorAll(s).forEach(el => { try { el.click(); } catch (e) {} });
  }
}
"""

LOGIN_COOKIE_NAMES = ["sessionid", "sid_tt", "sid_guard"]


class DouyinWebBot:
    def __init__(self, cfg, profile_dir=None):
        self.cfg = cfg
        self.headless = bool(cfg.get("browser", {}).get("headless", False))
        self.sels = get_selectors()
        self.log = get_logger()
        self._pw = None
        self.ctx = None
        self.page = None
        if profile_dir is None:
            profile_dir = PROFILE_DIR_SAFE()
        self.profile_dir = Path(profile_dir)
        self.profile_dir.mkdir(parents=True, exist_ok=True)

    def start(self):
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        self.ctx = self._pw.chromium.launch_persistent_context(
            user_data_dir=str(self.profile_dir),
            headless=self.headless,
            viewport={"width": 1366, "height": 850},
            locale="zh-CN",
            timezone_id="Asia/Shanghai",
            ignore_default_args=["--enable-automation"],
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-first-run",
                "--no-default-browser-check",
                "--start-maximized",
            ],
        )
        self.ctx.add_init_script(
            "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});"
        )
        self.page = self.ctx.pages[0] if self.ctx.pages else self.ctx.new_page()
        self.page.set_default_timeout(15000)

    def stop(self):
        try:
            if self.ctx:
                self.ctx.close()
        except Exception:
            pass
        try:
            if self._pw:
                self._pw.stop()
        except Exception:
            pass
        self.ctx = self.page = self._pw = None

    def shot(self, tag):
        try:
            SHOT_DIR.mkdir(parents=True, exist_ok=True)
            name = "%s_%s.png" % (datetime.now().strftime("%Y%m%d_%H%M%S"), tag)
            self.page.screenshot(path=str(SHOT_DIR / name))
            self.log.info("已保存异常截图：%s", name)
        except Exception:
            pass

    def close_popups(self):
        try:
            self.page.evaluate(CLOSE_POPUPS_JS, list(self.sels.get("close_popups", [])))
        except Exception:
            pass

    def is_logged_in(self):
        try:
            cookies = self.ctx.cookies()
        except Exception:
            return False
        for c in cookies:
            if c.get("name") in LOGIN_COOKIE_NAMES and c.get("value"):
                return True
        return False

    def login_interactive(self, timeout=300):
        page = self.page
        page.goto(self.sels["home_url"], wait_until="domcontentloaded")
        time.sleep(random.uniform(3, 5))
        if self.is_logged_in():
            return True
        self.close_popups()
        for sel in ["button:has-text('登录')", "text=扫码登录"]:
            try:
                loc = page.locator(sel)
                if loc.count() > 0 and loc.first.is_visible():
                    loc.first.click()
                    break
            except Exception:
                continue
        get_logger().info("请在弹出的浏览器窗口中使用抖音 APP 扫码登录…")
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.is_logged_in():
                time.sleep(2)
                page.reload(wait_until="domcontentloaded")
                time.sleep(random.uniform(2, 4))
                return True
            time.sleep(4)
        return self.is_logged_in()

    def _looks_like_404(self):
        try:
            if "页面不见啦" in self.page.content():
                return True
            title = self.page.title() or ""
            return "404" in title
        except Exception:
            return False

    def _wait_page(self, url):
        self.page.goto(url, wait_until="domcontentloaded")
        time.sleep(random.uniform(3.0, 5.0))
        self.close_popups()

    def _has_editor(self):
        for sel in self.sels["editor"]:
            try:
                loc = self.page.locator(sel)
                if loc.count() > 0 and loc.first.is_visible():
                    return True
            except Exception:
                continue
        return False

    def goto_message_page(self):
        if not self._looks_like_404() and self._im_context_present():
            return True
        self._wait_page(self.sels["message_url"])
        if not self._looks_like_404():
            return True
        self.log.warning("直达消息页出现 404，尝试点击首页右上角「消息」入口")
        if not self.is_logged_in():
            if not self.login_interactive():
                return False
        self._wait_page(self.sels["home_url"])
        candidates = list(self.sels.get("navbar_message_link", []))
        candidates.append("__text__消息")
        for sel in candidates:
            try:
                if sel.startswith("__text__"):
                    loc = self.page.get_by_text(sel.replace("__text__", ""), exact=True)
                else:
                    loc = self.page.locator(sel)
                for i in range(min(loc.count(), 8)):
                    el = loc.nth(i)
                    try:
                        if not el.is_visible():
                            continue
                        el.click()
                        time.sleep(random.uniform(2.5, 4.0))
                        self.close_popups()
                        if not self._looks_like_404() and self._im_context_present():
                            return True
                    except Exception:
                        continue
            except Exception:
                continue
        return False

    def _im_context_present(self):
        try:
            if self.page.locator(self.sels["conv_item"][0]).count() > 0:
                return True
        except Exception:
            pass
        try:
            im_marks = ["[class*='im-panel']", "[class*='imPanel']", "[class*='conversation']"]
            for mark in im_marks:
                if self.page.locator(mark).count() > 0:
                    return True
        except Exception:
            pass
        return False

    def _find_conv_by_name(self, name):
        for sel in self.sels["conv_item"]:
            try:
                els = self.page.query_selector_all(sel)
            except Exception:
                continue
            for el in els:
                try:
                    if name in (el.inner_text() or ""):
                        return el
                except Exception:
                    continue
        return None

    def _open_via_search(self, name):
        clicked = False
        for sel in self.sels["search_entry"]:
            try:
                loc = self.page.locator(sel)
                if loc.count() > 0 and loc.first.is_visible():
                    loc.first.click()
                    clicked = True
                    break
            except Exception:
                continue
        if clicked:
            time.sleep(random.uniform(0.8, 1.5))
        found_input = False
        for sel in self.sels["search_input"]:
            try:
                loc = self.page.locator(sel)
                loc.first.wait_for(state="visible", timeout=4000)
                loc.first.click()
                found_input = True
                break
            except (PWTimeout, Exception):
                continue
        if not found_input:
            return None
        b = self.cfg["behavior"]
        for ch in name:
            self.page.keyboard.type(ch, delay=ms_jitter(b["type_min_ms"], b["type_max_ms"]))
        time.sleep(random.uniform(1.5, 2.8))
        item = self._find_conv_by_name(name)
        if item is None:
            self.page.keyboard.press("Enter")
            time.sleep(random.uniform(1.5, 2.5))
            item = self._find_conv_by_name(name)
        if item is None:
            try:
                loc = self.page.get_by_text(name)
                for i in range(min(loc.count(), 6)):
                    el = loc.nth(i)
                    if el.is_visible():
                        item = el
                        break
            except Exception:
                pass
        return item

    def _open_chat_via_profile(self, name):
        try:
            self.log.info("切换备用路径：搜索 %s 的主页并点击私信", name)
            self._wait_page(self.sels["home_url"])
            box = None
            for sel in self.sels.get("home_search_input", []):
                try:
                    loc = self.page.locator(sel)
                    loc.first.wait_for(state="visible", timeout=5000)
                    box = loc.first
                    break
                except (PWTimeout, Exception):
                    continue
            if box is None:
                self.shot(name + "_无搜索框")
                return False, "找不到首页搜索框"
            box.click()
            b = self.cfg["behavior"]
            for ch in name:
                self.page.keyboard.type(ch, delay=ms_jitter(b["type_min_ms"], b["type_max_ms"]))
            time.sleep(random.uniform(0.6, 1.2))
            self.page.keyboard.press("Enter")
            time.sleep(random.uniform(3.0, 4.5))
            self.close_popups()
            try:
                tab = self.page.get_by_text("用户", exact=True)
                if tab.count() > 0 and tab.first.is_visible():
                    tab.first.click()
                    time.sleep(random.uniform(1.5, 2.5))
            except Exception:
                pass
            target = None
            try:
                links = self.page.query_selector_all("a[href*='/user/']")
            except Exception:
                links = []
            for link in links:
                try:
                    txt = (link.inner_text() or "") + (link.get_attribute("title") or "")
                    if name in txt:
                        target = link
                        break
                except Exception:
                    continue
            if target is None and links:
                target = links[0]
            if target is None:
                self.shot(name + "_搜索无结果")
                return False, "搜索不到该用户，请核对昵称"
            target.click()
            time.sleep(random.uniform(3.0, 4.5))
            self.close_popups()
            clicked = False
            for sel in self.sels.get("profile_message_btn", []):
                try:
                    loc = self.page.locator(sel)
                    if loc.count() > 0 and loc.first.is_visible():
                        loc.first.click()
                        clicked = True
                        break
                except Exception:
                    continue
            if not clicked:
                for key in ("私信", "发消息"):
                    try:
                        loc = self.page.get_by_text(key)
                        for i in range(min(loc.count(), 5)):
                            el = loc.nth(i)
                            if el.is_visible():
                                el.click()
                                clicked = True
                                break
                        if clicked:
                            break
                    except Exception:
                        continue
            if not clicked:
                self.shot(name + "_无私信按钮")
                return False, "对方主页未找到私信按钮（可能互未关注）"
            time.sleep(random.uniform(2.0, 3.5))
            if self._has_editor():
                return True, "经主页进入"
            self.shot(name + "_聊天未打开")
            return False, "私信窗口未能打开"
        except Exception as e:
            self.shot(name + "_主页路径异常")
            return False, str(e)[:120]

    def open_conversation(self, name):
        if self.goto_message_page():
            item = self._find_conv_by_name(name)
            if item is None:
                item = self._open_via_search(name)
            if item is not None:
                item.click()
                time.sleep(random.uniform(1.2, 2.4))
                if self._has_editor():
                    return True, ""
                self.log.warning("会话已打开但未找到输入框，转用主页路径")
            else:
                self.log.warning("消息页内未找到该好友，转用主页路径")
        else:
            self.log.warning("消息页无法打开，转用主页路径")
        return self._open_chat_via_profile(name)

    def _press_send(self, text):
        btn = None
        for sel in self.sels["send_button"]:
            try:
                loc = self.page.locator(sel)
                if loc.count() > 0 and loc.first.is_visible() and loc.first.is_enabled():
                    btn = loc.first
                    break
            except Exception:
                continue
        if btn is not None:
            btn.click()
            method = "按钮"
        else:
            self.page.keyboard.press("Enter")
            method = "回车"
        time.sleep(random.uniform(1.2, 2.2))
        return method

    def send_text(self, text):
        editor = None
        for sel in self.sels["editor"]:
            try:
                loc = self.page.locator(sel)
                loc.first.wait_for(state="visible", timeout=6000)
                editor = loc.first
                break
            except (PWTimeout, Exception):
                continue
        if editor is None:
            return False, "找不到聊天输入框"
        editor.click()
        time.sleep(random.uniform(0.4, 0.9))
        b = self.cfg["behavior"]
        for ch in text:
            self.page.keyboard.type(ch, delay=ms_jitter(b["type_min_ms"], b["type_max_ms"]))
            if random.random() < 0.12:
                time.sleep(random.uniform(0.15, 0.6))
        time.sleep(random.uniform(0.3, 0.7))
        method = self._press_send(text)
        return True, "已发送(%s)" % method

    def send_to(self, name, text):
        try:
            ok_open, detail = self.open_conversation(name)
            if not ok_open:
                self.shot(name + "_打开失败")
                return False, detail
            ok_send, detail = self.send_text(text)
            if not ok_send:
                self.shot(name + "_发送失败")
            return ok_send, detail
        except Exception as e:
            self.shot(name + "_异常")
            return False, str(e)[:120]


def PROFILE_DIR_SAFE():
    from .store import PROFILE_DIR

    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    return PROFILE_DIR
