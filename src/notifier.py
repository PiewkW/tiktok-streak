from datetime import datetime, timezone, timedelta
import logging, os, urllib.error, urllib.parse, urllib.request
import json
import re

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


REPO_URL = "https://github.com/PiewkW/tiktok-streak"
CREDIT = f"🛠️ Bot ini dikembangkan oleh **Flexxy**\n🔗 [GitHub]({REPO_URL})"
GREEN, YELLOW, RED = 0x57F287, 0xFEE75C, 0xED4245
STATUS_TEXT = {
    "sent": ("✅", "berhasil"),
    "partial": ("⚠️", "teks terkirim, video/foto gagal"),
    "failed": ("❌", "gagal"),
    "pending": ("⏳", "belum dikirim"),
}


def _field(name: str, value: str, inline: bool = False) -> dict:
    return {"name": name[:256], "value": value, "inline": inline}


def _split(text: str, limit: int) -> list:
    """Split on line breaks where possible, so nothing is cut off."""
    chunks = []
    while len(text) > limit:
        at = text.rfind("\n", 0, limit)
        if at <= 0:
            at = limit
        chunks.append(text[:at])
        text = text[at:].lstrip("\n")
    if text:
        chunks.append(text)
    return chunks


def _escape(text: str) -> str:
    return re.sub(r"([\\*_~`|>])", r"\\\1", text)


def _build_embeds(title: str, color: int, description: str, fields: list) -> list:
    """Pack fields into embeds that stay within Discord's 25-field and 6000-char limits."""
    embeds = [{"title": title[:256], "color": color, "fields": []}]
    if description:
        first, *rest = _split(description, 4000)
        embeds[0]["description"] = first
        for part in rest:
            embeds.append({"color": color, "description": part, "fields": []})

    def size(embed):
        total = len(embed.get("title", "")) + len(embed.get("description", ""))
        return total + sum(len(f["name"]) + len(f["value"]) for f in embed["fields"])

    for field in fields:
        current = embeds[-1]
        extra = len(field["name"]) + len(field["value"])
        if len(current["fields"]) >= 25 or size(current) + extra > 5800:
            current = {"color": color, "fields": []}
            embeds.append(current)
        current["fields"].append(field)
    return embeds


def _post_discord(text: str, embeds: list = None) -> bool:
    webhook_url = os.getenv("DISCORD_WEBHOOK_URL")

    if not webhook_url:
        logger.debug("Discord webhook not set; skipping notification.")
        return False

    if embeds is None:
        embeds = _build_embeds(
            "TikTok Streak", GREEN, _escape(text),
            [_field(f"🕒 {get_wib_timestamp()}", CREDIT)],
        )

    success = True

    # One embed per message keeps every request under the per-message limit.
    for embed in embeds:
        payload = {"embeds": [embed], "allowed_mentions": {"parse": []}}

        try:
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                webhook_url,
                data=data,
                headers={"Content-Type": "application/json", "User-Agent": "tiktok-streak/1.0"},
                method="POST",
            )

            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status not in (200, 204):
                    success = False

        except Exception as e:
            logger.warning("Failed sending Discord alert: %s", e)
            success = False

    return success


def _post_all(text: str, embeds: list) -> bool:
    """Send notification to Telegram and Discord independently."""
    telegram_ok = _post_telegram(text)
    discord_ok = _post_discord(text, embeds)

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

    fields = []
    if action_tip:
        fields.append(_field("💡 Tindakan", _escape(action_tip)[:1024]))
    fields.append(_field(f"🕒 {wib_time}", CREDIT))
    embeds = _build_embeds(
        f"{status_icon} {title}", RED if is_error else GREEN, _escape(details), fields
    )

    return _post_all("\n".join(msg_lines), embeds)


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

    fields = []
    total_sent = total_friends = total_failures = 0
    for acc in results:
        name = _escape(acc.get("name", "Account"))
        friends_total = acc.get("friends_total", 0)
        sent = acc.get("sent", 0)
        failures = acc.get("failures", [])
        total_sent += sent
        total_friends += friends_total
        total_failures += len(failures)

        flag = "⚠️" if failures else "✅"
        fields.append(_field(f"👤 {name} {flag}", f"Terkirim {sent} dari {friends_total} teman"))
        fields.append(_field("💬 Teks", f"{sent}/{friends_total}", True))
        fields.append(_field("🎬 Video", str(acc.get("shares_sent", 0)), True))
        fields.append(_field("🖼️ Foto", str(acc.get("photos_sent", 0)), True))

        rows = []
        for friend, status in acc.get("statuses", {}).items():
            icon, label = STATUS_TEXT[status]
            rows.append(f"{icon} **{_escape(friend)}**: {label}")
        for i, chunk in enumerate(_split("\n".join(rows), 1000)):
            heading = "📋 Penerima" if i == 0 else "📋 Penerima (lanjutan)"
            fields.append(_field(heading, chunk))

        if failures:
            listing = "\n".join(str(f) for f in failures).replace("```", "'''")
            for i, chunk in enumerate(_split(listing, 1000)):
                label = f"❌ Kegagalan ({len(failures)})" if i == 0 else "❌ Kegagalan (lanjutan)"
                fields.append(_field(label, f"```\n{chunk}\n```"))

    minutes, seconds = divmod(int(total_duration), 60)
    duration = f"{minutes}m {seconds}s" if minutes else f"{seconds}s"
    fields.append(_field(f"⏱️ Durasi {duration} • {wib_time}", CREDIT))

    if has_failures:
        title = f"⚠️ Streak selesai, ada {total_failures} gagal"
    else:
        title = "✅ Streak selesai"
    embeds = _build_embeds(
        title, YELLOW if has_failures else GREEN,
        f"Terkirim **{total_sent} dari {total_friends}** teman", fields,
    )

    return _post_all("\n".join(lines), embeds)
