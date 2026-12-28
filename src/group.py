"""Kirim pesan teks ke DM grup. Grup tidak punya @username, jadi dicocokkan lewat nama."""
import logging, random, re, time

from selenium.webdriver.common.keys import Keys

from .actions import (
    MESSAGE_INPUT_CANDIDATES, _click_row, _inspect_rows, check_rate_limits,
    dismiss_modals, find_element_by_candidates, safe_click, type_human_like,
)
from .browser import MESSAGES_URL, dump_debug_diagnostics
from .exceptions import RateLimitError

logger = logging.getLogger("tiktok-streak")

GROUP_PREFIX = "grup:"

HEADER_LINES_JS = r"""
var out = [];
document.querySelectorAll('[data-e2e*="chat-header"], div[class*="ChatHeader"]').forEach(function (el) {
  if (el.getBoundingClientRect().width > 0) out = out.concat((el.innerText || '').split('\n'));
});
return out;
"""

SCROLL_LIST_JS = r"""
var p = document.querySelector('[data-e2e="dm-new-conversation-item"], [data-e2e="chat-item"]');
while (p && p !== document.body && p.scrollHeight <= p.clientHeight + 10) p = p.parentElement;
if (!p || p === document.body) return false;
var prev = p.scrollTop; p.scrollTop = prev + p.clientHeight;
return p.scrollTop > prev;
"""


def is_group(friend: str) -> bool:
    return friend.lower().startswith(GROUP_PREFIX)


def _norm(text) -> str:
    return " ".join(str(text or "").split()).lower()


def _header_matches(browser, name: str) -> bool:
    lines = browser.execute_script(HEADER_LINES_JS) or []
    # Header grup bisa diakhiri jumlah anggota, mis. "Nama Grup (5)".
    return any(name in (_norm(l), _norm(re.sub(r"\s*\(\d+\)\s*$", "", l))) for l in lines)


def _open_group(browser, name: str) -> None:
    if "/messages" not in str(browser.current_url or ""):
        browser.get(MESSAGES_URL)
        time.sleep(random.uniform(3.0, 4.5))
    dismiss_modals(browser)

    deadline = time.time() + 15
    while time.time() < deadline and not _inspect_rows(browser):
        time.sleep(0.5)

    for _ in range(6):
        matches = [r for r in _inspect_rows(browser) if _norm(r.get("nickname")) == name]
        if len(matches) > 1:
            raise RuntimeError(f"Ada lebih dari satu chat bernama '{name}'.")
        if matches and _click_row(browser, matches[0]["idx"]):
            time.sleep(random.uniform(1.5, 2.5))
            return
        if not browser.execute_script(SCROLL_LIST_JS):
            break
        time.sleep(0.8)
    raise RuntimeError(f"Grup '{name}' tidak ditemukan di daftar chat.")


def _require_group(browser, name: str) -> None:
    if not _header_matches(browser, name):
        seen = browser.execute_script(HEADER_LINES_JS)
        raise RuntimeError(f"Header chat tidak cocok dengan grup '{name}' (terbaca: {seen}).")


def send_group_message(browser, friend: str, message_text: str, stop_event=None) -> dict:
    status = {"friend": friend, "sent": False, "error": None}
    name = _norm(friend[len(GROUP_PREFIX):])
    try:
        if not name:
            raise RuntimeError("Nama grup kosong.")
        _open_group(browser, name)
        _require_group(browser, name)
        box = find_element_by_candidates(browser, MESSAGE_INPUT_CANDIDATES, "chat input field", timeout=10.0)
        safe_click(browser, box)
        type_human_like(box, message_text, stop_event=stop_event)
        if stop_event is not None and stop_event.is_set():
            status["error"] = "Cancelled"
            return status
        _require_group(browser, name)  # cek terakhir sebelum Enter
        box.send_keys(Keys.RETURN)
        time.sleep(random.uniform(1.5, 2.5))
        check_rate_limits(browser)
        status["sent"] = True
    except RateLimitError:
        raise
    except Exception as e:
        status["error"] = str(e)
        dump_debug_diagnostics(browser, "group_send_failed")
        logger.error("Gagal kirim ke %s: %s", friend, e)
    return status
