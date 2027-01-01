import base64, json, os, threading, urllib.request, urllib.error, webbrowser
from datetime import datetime, timezone
from tkinter import messagebox
import customtkinter as ctk
import keyring
from nacl import encoding, public

REPO, WORKFLOW, SERVICE = "PiewkW/tiktok-streak", "streak.yml", "StreakManager"
DATA = os.path.join(os.getenv("APPDATA") or os.path.expanduser("~"), "StreakManager.json")
SETTINGS = ["MESSAGE", "SHARE_TIMES", "DAILY_CAP", "DISABLE_VIDEO", "DISABLE_PHOTO",
            "STREAK_VIDEO_URL", "DISCORD_WEBHOOK_URL", "TIKTOK_SESSION_ID"]
HIDDEN = {"DISCORD_WEBHOOK_URL", "TIKTOK_SESSION_ID"}


def api(method, path, body=None):
    token = keyring.get_password(SERVICE, "token")
    if not token:
        raise RuntimeError("Isi token GitHub dulu di tab Koneksi.")
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}{path}", method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "User-Agent": SERVICE})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        hint = {401: "Token salah atau kedaluwarsa.", 403: "Izin token kurang.",
                404: "Repo/workflow tidak ditemukan atau izin token kurang."}
        raise RuntimeError(f"GitHub {e.code}: {hint.get(e.code, e.reason)}")


def set_secret(name, value):
    key = api("GET", "/actions/secrets/public-key")
    box = public.SealedBox(public.PublicKey(key["key"].encode(), encoding.Base64Encoder()))
    api("PUT", f"/actions/secrets/{name}", {
        "encrypted_value": base64.b64encode(box.encrypt(value.encode())).decode(),
        "key_id": key["key_id"]})


def bg(work, done=None):
    """Run a network call off the UI thread."""
    def run():
        try:
            result = work()
        except Exception as e:
            msg = str(e)
            root.after(0, lambda: messagebox.showerror("Gagal", msg))
            return
        if done:
            root.after(0, lambda: done(result))
    threading.Thread(target=run, daemon=True).start()


def info(text):
    return lambda _: messagebox.showinfo("Berhasil", text)


# Friends
def load_friends():
    try:
        with open(DATA, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


# Design: mengikuti tema gelap Windows (abu gelap netral + biru Windows).
ACC, ACC_H = "#0067C0", "#1975C5"
BG, SIDE, CARD = "#202020", "#1A1A1A", "#2B2B2B"
INK, MUTED, LINE = "#FFFFFF", "#BDBDBD", "#404040"
GOOD, WARN, BAD = "#6CCB5F", "#FCE100", "#FF99A4"
RESULT = {"success": ("Sukses", GOOD), "failure": ("Gagal", BAD), "cancelled": ("Dibatalkan", WARN),
          "in_progress": ("Berjalan", WARN), "queued": ("Antre", WARN), "timed_out": ("Waktu habis", BAD)}
friends = load_friends()


def font(size=13, weight="normal"):
    return ctk.CTkFont("Segoe UI", size, weight)


def label(parent, text, size=13, color=INK, weight="normal", **kw):
    return ctk.CTkLabel(parent, text=text, font=font(size, weight), text_color=color, anchor="w", justify="left", **kw)


def button(parent, text, command, primary=False, width=120, color=INK):
    return ctk.CTkButton(parent, text=text, command=command, width=width, height=36, corner_radius=5, font=font(),
                         fg_color=ACC if primary else "transparent", hover_color=ACC_H if primary else LINE,
                         text_color="#FFFFFF" if primary else color,
                         border_width=0 if primary else 1, border_color=LINE)


def field(parent, hint, **kw):
    return ctk.CTkEntry(parent, placeholder_text=hint, height=36, corner_radius=5, font=font(),
                        border_width=1, border_color=LINE, fg_color=CARD, **kw)


def show_status(result):
    flow, runs = result
    for w in runs_box.winfo_children():
        w.destroy()
    for r in runs:
        t = datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")).astimezone()
        text, color = RESULT.get(r["conclusion"] or r["status"], (r["conclusion"] or r["status"], MUTED))
        row = ctk.CTkFrame(runs_box, fg_color="transparent")
        row.pack(fill="x", pady=2)
        label(row, t.strftime("%d %b, %H:%M"), width=130).pack(side="left")
        label(row, "Terjadwal" if r["event"] == "schedule" else "Manual", color=MUTED, width=90).pack(side="left")
        label(row, text, color=color, weight="bold").pack(side="left")
        button(row, "Buka log", lambda u=r["html_url"]: webbrowser.open(u), width=80).pack(side="right")
    if not runs:
        label(runs_box, "Belum ada riwayat. Tekan Jalankan sekarang untuk run pertama.", color=MUTED).pack(anchor="w")
    done = next((r for r in runs if r["status"] == "completed"), None)
    title, note, color = "Berjalan normal", "Run terakhir sukses.", GOOD
    if flow["state"] != "active":
        title, note, color = "Jadwal nonaktif", "Tekan Aktifkan jadwal.", BAD
    elif not done:
        title, note, color = "Belum bisa dinilai", "Belum ada run yang selesai.", WARN
    elif done["conclusion"] != "success":
        title, note, color = "Perlu diperbaiki", "Run terakhir tidak sukses. Buka lognya.", BAD
    else:
        last = datetime.fromisoformat(done["created_at"].replace("Z", "+00:00"))
        if (datetime.now(timezone.utc) - last).total_seconds() > 36 * 3600:
            title, note, color = "Perlu dicek", "Tidak ada run lebih dari 36 jam.", WARN
    state_title.configure(text=title, text_color=color)
    state_note.configure(text=note)


def refresh():
    state_title.configure(text="Memeriksa GitHub...", text_color=MUTED)
    bg(lambda: (api("GET", f"/actions/workflows/{WORKFLOW}"),
                api("GET", f"/actions/workflows/{WORKFLOW}/runs?per_page=10")["workflow_runs"]), show_status)


def run_now():
    if messagebox.askyesno("Jalankan", "Bot akan benar-benar mengirim DM sekarang. Lanjut?"):
        bg(lambda: api("POST", f"/actions/workflows/{WORKFLOW}/dispatches",
                       {"ref": api("GET", "")["default_branch"]}), info("Run diminta. Tekan Perbarui sebentar lagi."))


def toggle(action):
    bg(lambda: api("PUT", f"/actions/workflows/{WORKFLOW}/{action}"), lambda _: refresh())


def draw_friends():
    for w in friend_box.winfo_children():
        w.destroy()
    count.configure(text=f"{len(friends)} teman di daftar")
    for name in friends:
        row = ctk.CTkFrame(friend_box, fg_color="transparent")
        row.pack(fill="x", pady=2)
        label(row, name).pack(side="left")
        button(row, "Hapus", lambda n=name: (friends.remove(n), draw_friends()), width=70, color=BAD).pack(side="right")
    if not friends:
        label(friend_box, "Daftar masih kosong. Ketik username di atas, lalu tekan Enter.", color=MUTED).pack(anchor="w")


def add_friend(_=None):
    name = entry.get().strip().lstrip("@")
    if "," in name:
        return messagebox.showwarning("Cek nama", "Satu nama saja, tanpa koma.")
    if name and name not in friends:
        friends.append(name)
        draw_friends()
    entry.delete(0, "end")


def save_friends():
    names = list(friends)
    if not names:
        return messagebox.showwarning("Kosong", "Daftar kosong, tidak dikirim.")
    if not messagebox.askyesno("Konfirmasi", f"Ganti SELURUH FRIENDS_LIST dengan {len(names)} nama ini?"):
        return
    def work():
        set_secret("FRIENDS_LIST", ",".join(names))
        with open(DATA, "w", encoding="utf-8") as f:
            json.dump(names, f)
    bg(work, info("Daftar teman tersimpan di GitHub."))


# Settings and connection
def save_setting():
    name, value = setting.get(), value_entry.get().strip()
    if not value:
        return messagebox.showwarning("Kosong", "Isi nilainya dulu.")
    bg(lambda: set_secret(name, value), info(f"{name} tersimpan."))
    value_entry.delete(0, "end")


def delete_setting():
    name = setting.get()
    if messagebox.askyesno("Hapus", f"Hapus secret {name}?"):
        bg(lambda: api("DELETE", f"/actions/secrets/{name}"), info(f"{name} dihapus."))


def save_token():
    if token_entry.get().strip():
        keyring.set_password(SERVICE, "token", token_entry.get().strip())
        token_entry.delete(0, "end")
        refresh()


ctk.set_appearance_mode("dark")
root = ctk.CTk(fg_color=BG)
root.title("Streak Manager")
root.geometry("760x520")
root.minsize(700, 480)
footer = ctk.CTkFrame(root, height=34, corner_radius=0, fg_color=SIDE)
footer.pack(side="bottom", fill="x")
ctk.CTkLabel(footer, text="Dibuat Oleh Flexxy", font=font(12), text_color=MUTED).pack(pady=3)
side = ctk.CTkFrame(root, width=180, corner_radius=0, fg_color=SIDE)
side.pack(side="left", fill="y")
side.pack_propagate(False)
label(side, "Streak Manager", 16, weight="bold").pack(anchor="w", padx=18, pady=(22, 18))
pages, nav = {}, {}


def show(name):
    for key, page in pages.items():
        page.pack_forget()
        nav[key].configure(fg_color=ACC if key == name else "transparent")
    pages[name].pack(side="left", fill="both", expand=True, padx=28, pady=24)


for name, sub in (("Status", "Kondisi bot"), ("Teman", "Penerima DM harian"),
                  ("Setting", "Disimpan sebagai secret GitHub"), ("Koneksi", f"Repo {REPO}"), ("Info", "Tentang aplikasi")):
    pages[name] = ctk.CTkFrame(root, fg_color="transparent")
    nav[name] = ctk.CTkButton(side, text=name, anchor="w", height=36, corner_radius=5, font=font(),
                              text_color=INK, hover_color=LINE, command=lambda n=name: show(n))
    nav[name].pack(fill="x", padx=10, pady=2)
    label(pages[name], name, 22, weight="bold").pack(anchor="w")
    label(pages[name], sub, color=MUTED).pack(anchor="w", pady=(0, 14))


def bar(parent):
    f = ctk.CTkFrame(parent, fg_color="transparent")
    f.pack(fill="x", pady=(12, 0), side="bottom")
    return f


def panel(parent):
    f = ctk.CTkScrollableFrame(parent, fg_color=CARD, corner_radius=8)
    f.pack(fill="both", expand=True)
    return f


p = pages["Status"]
state_title = label(p, "Belum diperiksa", 26, MUTED, "bold")
state_title.pack(anchor="w")
state_note = label(p, "Isi token di menu Koneksi, lalu perbarui.", color=MUTED)
state_note.pack(anchor="w", pady=(0, 12))
b = bar(p)
button(b, "Perbarui", refresh, True).pack(side="left")
button(b, "Jalankan sekarang", run_now).pack(side="left", padx=8)
button(b, "Matikan jadwal", lambda: toggle("disable"), color=BAD).pack(side="right")
button(b, "Aktifkan jadwal", lambda: toggle("enable")).pack(side="right", padx=8)
runs_box = panel(p)

p = pages["Teman"]
top = ctk.CTkFrame(p, fg_color="transparent")
top.pack(fill="x")
entry = field(top, "username TikTok")
entry.pack(side="left", fill="x", expand=True)
entry.bind("<Return>", add_friend)
button(top, "Tambah", add_friend, width=90).pack(side="left", padx=(8, 0))
count = label(p, "", color=MUTED)
count.pack(anchor="w", pady=6)
b = bar(p)
button(b, "Simpan ke GitHub", save_friends, True, 160).pack(side="left")
label(b, "Menimpa seluruh daftar lama.", color=MUTED).pack(side="left", padx=10)
friend_box = panel(p)
draw_friends()

p = pages["Setting"]
value_entry = field(p, "Nilai baru")
setting = ctk.CTkOptionMenu(p, values=SETTINGS, height=36, font=font(), fg_color=CARD, button_color=LINE,
                            button_hover_color=LINE, text_color=INK,
                            command=lambda v: value_entry.configure(show="•" if v in HIDDEN else ""))
setting.pack(fill="x")
value_entry.pack(fill="x", pady=10)
b = ctk.CTkFrame(p, fg_color="transparent")
b.pack(fill="x")
button(b, "Simpan", save_setting, True).pack(side="left")
button(b, "Hapus", delete_setting, color=BAD).pack(side="left", padx=8)
label(p, "Nilai lama tidak bisa ditampilkan oleh GitHub.", color=MUTED).pack(anchor="w", pady=10)

p = pages["Koneksi"]
token_entry = field(p, "Token GitHub (fine-grained)", show="•")
token_entry.pack(fill="x")
button(p, "Simpan token", save_token, True).pack(anchor="w", pady=10)
label(p, "Token disimpan di Windows Credential Manager.", color=MUTED).pack(anchor="w")

p = pages["Info"]
label(p, "Pembuat", color=MUTED).pack(anchor="w")
label(p, "Flexxy", 26, weight="bold").pack(anchor="w", pady=(0, 16))
button(p, "Buka repo GitHub", lambda: webbrowser.open(f"https://github.com/{REPO}"), True, 180).pack(anchor="w")
label(p, f"github.com/{REPO}", color=MUTED).pack(anchor="w", pady=8)

show("Status")
if keyring.get_password(SERVICE, "token"):
    refresh()
root.mainloop()
