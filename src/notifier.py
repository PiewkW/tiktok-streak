from datetime import datetime, timezone, timedelta
import logging, os, urllib.error, urllib.parse, urllib.request
import json

logger = logging.getLogger("tiktok-streak")


def _post_telegram(text: str) -> bool:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        logger.debug("Telegram credentials not set; skipping notification.")
        return False

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    # Markdown first for nice formatting; if Telegram rejects it (400 = bad
    # entities, e.g. an unbalanced _ in a username), resend as plain text so the
    # alert is never lost to formatting.
    for parse_mode in ("Markdown", None):
        fields = {"chat_id": chat_id, "text": text, "disable_web_page_preview": "true"}
        if parse_mode:
            fields["parse_mode"] = parse_mode
        payload = urllib.parse.urlencode(fields).encode("utf-8")
        try:
            req = urllib.request.Request(
                url,
                data=payload,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status == 200
        except urllib.error.HTTPError as e:
            if parse_mode and e.code == 400:
                continue  # retry without formatting
            logger.warning("Failed sending Telegram alert: %s", e)
            return False
        except Exception as e:
            logger.warning("Failed sending Telegram alert: %s", e)
            return False
    return False


def _post_discord(text: str) -> bool:
    webhook_url = os.getenv("DISCORD_WEBHOOK_URL")

    if not webhook_url:
        logger.debug("Discord webhook not set; skipping notification.")
        return False

    # Discord membatasi panjang pesan hingga 2000 karakter.
    # Pecah pesan panjang menjadi beberapa bagian.
    chunks = []
    while text:
        if len(text) <= 1900:
            chunks.append(text)
            break

        split_at = text.rfind("\n", 0, 1900)
        if split_at <= 0:
            split_at = 1900

        chunks.append(text[:split_at])
        text = text[split_at:].lstrip("\n")

    success = True

    for chunk in chunks:
        payload = {
            "content": chunk,
            "allowed_mentions": {"parse": []}
        }

        try:
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                webhook_url,
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )

            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status not in (200, 204):
                    success = False

        except Exception as e:
            logger.warning("Failed sending Discord alert: %s", e)
            success = False

    return success


def _post_all(text: str) -> bool:
    """Send notification to Telegram and Discord independently."""
    telegram_ok = _post_telegram(text)
    discord_ok = _post_discord(text)

    return telegram_ok or discord_ok


def get_wib_timestamp() -> str:
    wib = timezone(timedelta(hours=7))
    return datetime.now(wib).strftime("%Y-%m-%d %H:%M:%S WIB")


def notify_telegram(title: str, details: str, action_tip: str = None, is_error: bool = False) -> bool:
    status_icon = "❌" if is_error else "✅"
    wib_time = get_wib_timestamp()

    msg_lines = [
        f"{status_icon} *{title}*",
        f"🕒 `{wib_time}`",
        f"📝 {details}",
    ]
    if action_tip:
        msg_lines.append(f"💡 *Action:* `{action_tip}`")

    return _post_all("\n".join(msg_lines))


def notify_streak_summary(results: list, total_duration: int) -> bool:
    has_failures = any(r.get("failures") for r in results)
    status_icon = "⚠️" if has_failures else "✅"
    wib_time = get_wib_timestamp()

    lines = [
        f"{status_icon} *TikTok Streak Report*",
        f"🕒 `{wib_time}`",
        "",
    ]

    for acc in results:
        name = acc.get("name", "Account")
        friends_total = acc.get("friends_total", 0)
        sent = acc.get("sent", 0)
        shares = acc.get("shares_sent", 0)
        photos = acc.get("photos_sent", 0)
        failures = acc.get("failures", [])

        status_flag = "✓" if not failures else "⚠️"
        lines.append(f"👤 *{name}* {status_flag}")
        lines.append(f"   💬 text: {sent}/{friends_total}")
        lines.append(f"   🎬 video share: {shares}")
        lines.append(f"   🖼️ photo: {photos}")

        # Every failure, in full - not a truncated sample. Failures are the whole
        # point of the alert, so nothing is dropped.
        if failures:
            lines.append(f"   ❌ {len(failures)} failure(s):")
            for fail in failures:
                lines.append(f"      • {fail}")
        lines.append("")

    lines.append(f"⏱️ Total Duration: `{total_duration}s`")
    return _post_all("\n".join(lines))
