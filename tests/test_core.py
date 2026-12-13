"""Tes logika inti (terjemahan, pencarian, riwayat, kembali/ganti game, cek pembaruan, migrasi data).
Jalankan:  python tests/test_core.py   (tidak butuh tkinter maupun customtkinter)"""
import importlib.util, io, json, os, string, sys, tempfile, time, types, urllib.error
from pathlib import Path
tmp0 = tempfile.mkdtemp(); os.environ["BADGE_IDLER_DATA"] = tmp0
SRC = str(Path(__file__).resolve().parents[1] / "badge_idler_extra.py")
spec = importlib.util.spec_from_file_location("core", SRC); m = importlib.util.module_from_spec(spec); sys.modules["core"] = m
spec.loader.exec_module(m)                       # 沒有 tkinter / customtkinter 的環境也要能載入
assert m.ctk is None and not hasattr(m, "AppV2")
assert m.VERSION == "1.9"

# ---------- 翻譯 ----------
def fields(s): return sorted((f, sp) for _, f, sp, _ in string.Formatter().parse(s) if f is not None)
assert set(m.STRINGS_ID) == set(m.STRINGS)
for k, (zh, en) in m.STRINGS.items():
    assert fields(m.STRINGS_ID[k]) == fields(en) == fields(zh), k
    assert m.STRINGS_ID[k].strip(), k
for lang in m.LANGUAGES:
    m.set_language(lang)
    for k, (zh, en) in m.STRINGS.items():
        vals = {f: (12345 if ("," in sp or "d" in sp) else 1.5 if "f" in sp else "x") for f, sp in fields(en)}
        assert m.t(k, **vals)
m.set_language("en")
assert m.DEFAULT_SETTINGS["onboarding_done"] is False and m.DEFAULT_SETTINGS["ui"] == "new"
print("i18n ok")

# ---------- 搜尋 ----------
G = m.Game
games = [G("100000001", "Counter-Strike: Global Offensive", "csgo.exe"), G("100000002", "Counter Side", "counterside.exe"),
         G("100000003", "Café Owner Simulator", "cafe.exe"), G("100000004", "The Witcher 3: Wild Hunt", "witcher3.exe"),
         G("100000005", "Minecraft", "javaw.exe"), G("100000006", "Minecraft Dungeons", "dungeons.exe"),
         G("100000007", "Stardew Valley", "stardew valley.exe"), G("100000008", "ゲーム 日本語", "game.exe")]
lib = m.GameLibrary(games, len(games))
names = lambda q, **kw: [g.name for g in lib.search(q, **kw)]
assert names("counter strike")[0].startswith("Counter-Strike") and names("cafe") == ["Café Owner Simulator"]
assert names("mine")[0] == "Minecraft" and names("javaw") == ["Minecraft"] and names("stardw") == ["Stardew Valley"]
assert names("valley stardew") == ["Stardew Valley"] and names("日本") == ["ゲーム 日本語"] and len(names("")) == 8
print("search ok")

# ---------- State / 歷史 / 設定 / 遷移 ----------
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    st = m.State(tmp / "s.json"); st.load()
    st.note_used(games[0], "hours", now=1000); st.note_used(games[0], "hours", now=2000); st.add_history_seconds("100000001", 90.5)
    st.settings.update(check_updates=False, last_update_check=1700000000.5, language="id", onboarding_done=True, ui="classic"); st.save()
    st2 = m.State(tmp / "s.json"); st2.load()
    e = st2.history["100000001"]; assert e["count"] == 2 and e["first"] == 1000 and e["last"] == 2000
    assert st2.settings["onboarding_done"] is True and st2.settings["ui"] == "classic" and st2.settings["language"] == "id"
    (tmp / "bad.json").write_text(json.dumps({"settings": {"onboarding_done": "yes", "ui": 5, "language": "xx"}}))
    st3 = m.State(tmp / "bad.json"); st3.load()
    assert st3.settings["onboarding_done"] is False and st3.settings["ui"] == "new" and st3.settings["language"] == "auto"
    base = tmp / "Local"; old = base / "DiscordBadgeIdler"; new = base / "BadgeIdler-Extra"; old.mkdir(parents=True)
    (old / "state.json").write_text('{"played_ids": ["100000001"]}'); (old / "detectable.json").write_text("[]")
    assert m.migrate_old_data(new, old) is True and (new / "state.json").exists() and (old / "state.json").exists()
    assert m.migrate_old_data(new, old) is False
print("state ok")

# ---------- Idler：回上一款 / 換成指定遊戲 ----------
class Dummy:
    def __init__(self, game, runner, slot=0, **kw): self.game, self.slot, self.play_seconds, self.crash_times, self.running = game, slot, 0.0, [], False
    def start(self): self.running = True
    def stop(self): self.running = False
    def exit_code(self): return None if self.running else 0
m.FakeGame = Dummy
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp); runner = tmp / "runner.exe"; runner.write_bytes(b"x")
    st = m.State(tmp / "s.json"); idler = m.Idler(st, lambda *_: None); idler.runner = runner; idler.library = lib
    assert idler.start_hours(games[0], 1, False, "all")
    second = idler.replace_main().game
    assert games[0].id in st.bad_ids and idler.can_restore()
    assert idler.restore_previous().game is games[0] and games[0].id not in st.bad_ids
    assert idler.switch_main(games[4]).game is games[4] and idler.restore_previous().game is games[0]
    idler.discord_running = True; idler.tick(now=100.0); idler.tick(now=102.0)
    assert abs(st.history[games[0].id]["seconds"] - 2.0) < 1e-6
print("idler ok")

# ---------- 版本比較 / 更新檢查 ----------
assert m.is_newer("v1.10", "1.9") and not m.is_newer("1.9.0", "1.9") and not m.is_newer("junk", "1.9")
assert m.GITHUB_REPO == "Nekoomaruu/badgeidler-extra" and m.update_source_configured() and m.FORK_AUTHOR == "Nekoomaruu"
class Resp:
    def __init__(self, payload): self.raw = json.dumps(payload).encode()
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self, n=-1): return self.raw
tag, url = m.fetch_latest_release("Nekoomaruu/badgeidler-extra", opener=lambda r, timeout=None: Resp({"tag_name": "v1.9", "html_url": "https://github.com/Nekoomaruu/badgeidler-extra/releases/tag/v1.9"}))
assert tag == "v1.9" and url.endswith("/tag/v1.9")
def http404(r, timeout=None): raise urllib.error.HTTPError(r.full_url, 404, "x", {}, io.BytesIO())
try: m.fetch_latest_release("a/b", opener=http404); raise SystemExit("no 404")
except m.UpdateNotFound: pass
print("updates ok")
print("CORE TESTS PASSED")
