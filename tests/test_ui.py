"""Tes antarmuka baru tanpa layar: tkinter dan customtkinter diganti tiruan yang ketat (tests/fake_gui.py).
Jalankan:  python tests/test_ui.py"""
import importlib.util, os, sys, tempfile, threading, types
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fake_gui

SRC = str(HERE.parent / "badge_idler_extra.py")
tmp = tempfile.mkdtemp(); os.environ["BADGE_IDLER_DATA"] = tmp; os.environ["BADGE_IDLER_LANG"] = "en"
fake_gui.install(with_ctk=True)
spec = importlib.util.spec_from_file_location("m", SRC); m = importlib.util.module_from_spec(spec); sys.modules["m"] = m
spec.loader.exec_module(m)
assert m.ctk is not None and hasattr(m, "AppV2") and hasattr(m, "V2Onboarding")

class NoThread:
    def __init__(self, target=None, args=(), kwargs=None, daemon=None, **kw): self.target = target
    def start(self): pass
real_thread = threading.Thread
threading.Thread = NoThread
box = fake_gui.CALLS["messagebox"]
G = m.Game
games = [G(str(100000000 + i), name, f"{name.lower().replace(' ', '')}.exe") for i, name in enumerate(
    ["Alpha Game", "Beta Game", "Gamma", "Counter-Strike", "Minecraft", "Stardew Valley"], 1)]
lib = m.GameLibrary(games, 6)

# ================= 建立新介面 =================
root = fake_gui.CTk()
app = m.AppV2(root)
assert set(app.notebook.pages) == {"hours", "variety", "stream", "history", "settings", "help", "credits"}
assert app.notebook.current == "hours" and app.notebook.pages["hours"]._hidden is False and app.notebook.pages["help"]._hidden is True
assert app.notebook.select() == str(app.tab_hours) and app.tab_history is app.notebook.pages["history"]
need = ["lbl_status", "lbl_total", "btn_stop_all", "lbl_discord", "btn_discord", "lbl_runner", "lbl_library", "btn_reload",
        "txt_log", "txt_help", "lbl_hours_info", "btn_hours", "btn_back", "btn_swap", "lbl_hours_calc", "picker_hours",
        "lbl_variety_plan", "btn_variety", "progress", "lbl_variety_info", "lbl_played", "lbl_stream_info",
        "btn_stream_open", "btn_stream_close", "lbl_stream_calc", "picker_stream", "tree_history", "var_history_search",
        "cmb_history_sort", "lbl_history_info", "btn_check", "cmb_language", "cmb_ui", "lbl_update_chip",
        "lbl_credits_title", "lbl_credits_about", "lbl_update_status", "btn_update_download", "btn_check_update",
        "btn_project_page", "notebook", "tab_hours", "tab_history", "tab_credits", "wrap", "ui_scale", "_log_box"]
assert not [n for n in need if not hasattr(app, n)], [n for n in need if not hasattr(app, n)]
assert app.btn_hours._cfg["text"] == "Start hours mode" and app.btn_stop_all._cfg["text"] == "Stop all"
assert "Game hours" in app._nav_buttons["hours"]._cfg["text"] and "Credits" in app._nav_buttons["credits"]._cfg["text"]
assert app.lbl_status._cfg["text"] == "Status: idle"
print("build ok")

# ================= 頁面切換 =================
for key in ("variety", "stream", "history", "settings", "help", "credits", "hours"):
    app.notebook.show(key)
    assert app.notebook.current == key and app.notebook.pages[key]._hidden is False
    assert all(p._hidden for k, p in app.notebook.pages.items() if k != key)
app.notebook.select(app.tab_history); assert app.notebook.current == "history"
app.notebook.show("hours")
assert app._nav_buttons["hours"]._cfg["text_color"] == m.COLORS["bright"] and app._nav_buttons["help"]._cfg["fg_color"] == "transparent"
print("navigation ok")

# ================= 狀態更新（舊邏輯碰到新元件）=================
app.discord_running = True; app.discord_checked = True
app.runner = "x"; app.library = lib; app.runner_error = None
app._render_top_labels()
assert "running" in app.lbl_discord._cfg["text"] and app.lbl_discord._cfg["foreground"] == m.GREEN
app.discord_running = False; app._render_top_labels(); assert app.lbl_discord._cfg["foreground"] == m.RED
app.discord_running = None; app.discord_checked = False; app._render_top_labels()
assert app.lbl_discord._cfg["foreground"] == app.lbl_discord._default_fg          # "" 不會變成空顏色
app.library, app.library_error = None, "boom"; app._render_top_labels(); assert app.lbl_library._cfg["foreground"] == m.RED
app.library, app.library_error = lib, None; app._render_top_labels()

idler = app.idler
Slot = lambda g: types.SimpleNamespace(game=g, play_seconds=30.0, slot=0)
idler.mode, idler.discord_running, idler.stop_after = "hours", True, None
idler.slots = [Slot(games[0]), Slot(games[1])]
app._refresh_status()
assert app.btn_hours._cfg["text"] == "Stop hours mode" and app.btn_hours._v2_kind == "danger" and app.btn_hours._cfg["fg_color"] == m.COLORS["danger"]
assert app.btn_stop_all._v2_kind == "danger" and app.btn_swap._v2_enabled and not app.btn_back._v2_enabled
assert "Alpha Game" in app.lbl_hours_info._cfg["text"]
idler.main_history = [(games[2], True)]; app._refresh_status(); assert app.btn_back._v2_enabled
idler.mode, idler.slots = "variety", [Slot(games[0])]
idler.variety_total, idler.variety_done, idler.variety_skipped, idler.queue, idler.variety_seconds = 10, 3, 1, [1, 2], 900
app._refresh_status()
assert app.progress._v2_shown == 0.4 and app.btn_variety._v2_kind == "danger" and app.btn_hours._v2_kind == "accent"
idler.mode, idler.slots = None, []
app._refresh_status(); assert app.btn_stop_all._v2_kind == "normal" and not app.btn_stop_all._v2_enabled and app.btn_hours._v2_kind == "accent"
before = dict(app.btn_hours._v2_applied); app._refresh_status(); assert app.btn_hours._v2_applied == before          # 沒變就不重畫
print("status ok")

# ================= V2Button / V2Label / V2Combo / V2Stepper =================
b = m.V2Button(app.pages_host, text="Hi", kind="accent")
assert b._cfg["fg_color"] == m.COLORS["accent"] and b._cfg["width"] >= 112
b.configure(state="disabled"); assert b._cfg["fg_color"] == m.COLORS["disabled"]
b.configure(state="normal"); assert b._cfg["fg_color"] == m.COLORS["accent"]
b.configure(text="A much longer label for this button here"); assert b._cfg["width"] > 200
assert b.configure() is None
l = m.V2Label(app.pages_host, text="x", muted=True)
l.configure(text="y", foreground=""); assert l._cfg["text"] == "y" and l._cfg["foreground"] == m.COLORS["muted"]
l.configure(style="Muted.TLabel")                                     # 舊的 style 參數被忽略
seen = []
c = m.V2Combo(app.pages_host, ["A", "B", "C"], command=lambda v: seen.append(v))
assert c.current() == 0 and (c.current(2), c.current())[1] == 2 and c.get() == "C"
c.configure(values=["X", "Y"]); assert c._v2_values == ["X", "Y"]; c._picked("Y"); assert seen == ["Y"]
var = m.tk.IntVar(value=5); st = m.V2Stepper(app.pages_host, var, 1, 10)
st._bump(1); assert var.get() == 6; var.set(10); st._bump(1); assert var.get() == 10; var.set(1); st._bump(-1); assert var.get() == 1
var.set("abc"); st._bump(1); assert var.get() == 2
dvar = m.tk.DoubleVar(value=8.0); m.V2Stepper(app.pages_host, dvar, 0.5, 100, step=0.5, is_float=True)._bump(1)
assert dvar.get() == 8.5
pr = m.V2Progress(app.pages_host); pr.configure(maximum=10, value=5); assert pr.value == 0.5; pr.configure(value=20); assert pr.value == 1.0
print("widgets ok")

# ================= 遊戲挑選器 =================
app.idler.library = lib
p = app.picker_hours
assert isinstance(p, m.GamePickerV2) and p.mode() == "all"
p.refresh(); assert [g.name for g in p.shown][:2] == ["Alpha Game", "Beta Game"] and len(p.shown) == 6
p.search_var.set("gam"); p._on_enter(); assert p.shown[0].name == "Gamma" and p.listbox.sel == (0,)
assert p.selected().name == "Gamma" and "Gamma" in p.hint._cfg["text"]
p.select_game(games[4]); assert p.selected().name == "Minecraft"
p.set_mode("opened"); assert app.state.settings["hours_pick"] == "opened" and p.cmb_filter.current() == 1
p.set_mode("all"); p._clear_search(); p.update_texts()
p.pick_random()
p._row.winfo_width = lambda: 200; p._relayout_row(); assert p._narrow and p._filter_box._opts["row"] == 1
p._row.winfo_width = lambda: 5000; p._relayout_row(); assert not p._narrow
p.search_var.set("zzz"); p._schedule_refresh(); p._focus_list()
assert app.picker_stream.mode_key == "stream_pick"
print("picker ok")

# ================= 語言切換 =================
for index, (lang, sample) in enumerate((("zh", "遊戲時數"), ("en", "Game hours"), ("id", "Jam bermain")), start=1):
    app.cmb_language.current(index); app._on_language_selected()
    assert m.current_language() == lang and sample in app._nav_buttons["hours"]._cfg["text"], (lang, app._nav_buttons["hours"]._cfg["text"])
    assert app.cmb_ui._v2_values == [m.t("ui_new"), m.t("ui_classic")]
app.cmb_language.current(2); app._on_language_selected()
assert app.btn_hours._cfg["text"] == "Start hours mode" and app.state.settings["language"] == "en"
app.cmb_language.current(3); app._on_language_selected()
assert app.btn_hours._cfg["text"] == "Mulai mode jam" and "Pengaturan" in app._nav_buttons["settings"]._cfg["text"]
app.cmb_language.current(2); app._on_language_selected()
print("language ok")

# ================= 紀錄收合 / 高度 =================
for height, open_, lines in ((900, True, 5), (780, True, 3), (700, False, 3), (850, True, 5)):
    root._height = height * app.ui_scale; app._apply_height_layout()
    assert app._log_open == open_ and app._log_lines == lines, (height, app._log_open, app._log_lines)
app._toggle_log(); assert app._log_manual is False and not app._log_open and app._log_toggle._cfg["text"] == "\u25b8"
root._height = 900; app._apply_height_layout(); assert not app._log_open                      # 手動收起來就不要自己打開
app._toggle_log(); assert app._log_open and app._log_box.winfo_manager() == "pack"
app.log("hello"); assert "hello" in app.txt_log.content
print("log panel ok")

# ================= 歷史頁 =================
app.state.note_used(games[0], "hours"); app.state.add_history_seconds(games[0].id, 3700)
app.notebook.show("settings"); app.notebook.show("history")
assert games[0].id in app.tree_history.rows and "Alpha" in app.tree_history.rows[games[0].id][0]
app.var_history_search.set("zzz"); assert app.tree_history.rows == {}; app.var_history_search.set("")
app.cmb_history_sort.current(2); app._refresh_history()
app.tree_history.sel = (games[1].id,)
app.use_history_game()               # 沒在掛 → 在挑選器選好、切到時數頁
assert app.notebook.current == "hours" and app.picker_hours.selected().name == "Beta Game"
box.clear(); app.clear_history(); assert not app.state.history
print("history ok")

# ================= 設定頁 =================
app.cmb_ui.current(1); app._on_ui_selected()
assert app.state.settings["ui"] == "classic" and box[-1][0] == "showinfo"
app.cmb_ui.current(0); app._on_ui_selected(); assert app.state.settings["ui"] == "new"
app.var_boot.set(False); app.var_check_updates.set(False); app._save_settings(); assert app.state.settings["check_updates"] is False
app.var_check_updates.set(True); app._save_settings()
print("settings ok")

# ================= 更新提示 =================
app._update_checking = True
app._on_update_result(False, ("ok", "v9.0", "https://github.com/x/y/releases/tag/v9.0"))
assert app.lbl_update_chip.winfo_manager() == "pack" and "9.0" in app.lbl_update_chip._cfg["text"] and app.btn_update_download._v2_enabled
app._on_update_result(False, ("ok", "v1.0", "https://github.com/x/y/releases/tag/v1.0"))
assert app.lbl_update_chip.winfo_manager() == "" and not app.btn_update_download._v2_enabled
print("update chip ok")

# ================= 教學（onboarding）=================
app.state.settings["onboarding_done"] = False; app.autostart = False
app._maybe_show_onboarding()
dlg = app._onboarding; assert isinstance(dlg, m.V2Onboarding) and dlg.step == 0
assert dlg.btn_next._cfg["state"] == "disabled" and dlg.btn_next._cfg["text"] == "Next" and dlg.btn_skip.winfo_manager() == "pack" and dlg.btn_back.winfo_manager() == ""
dlg.agreed.set(True); assert dlg.btn_next._cfg["state"] == "normal"
dlg._next(); assert dlg.step == 1 and dlg.btn_back.winfo_manager() == "pack"
dlg._next(); assert dlg.step == 2
dlg._pick_language(1); assert m.current_language() == "zh" and dlg.step == 2
dlg._pick_language(2); assert m.current_language() == "en"
dlg._next(); assert dlg.step == 3 and dlg.btn_next._cfg["text"] == "Get started" and dlg.btn_skip.winfo_manager() == ""
dlg._back(); assert dlg.step == 2; dlg._next()
app._maybe_show_onboarding(force=True)        # 已經開著 → 不會再開一個
assert app._onboarding is dlg
dlg._next(); assert app.state.settings["onboarding_done"] is True and not dlg.winfo_exists()
app._maybe_show_onboarding(); assert app._onboarding is dlg                        # 看過了就不再跳出
app.autostart = True; app.state.settings["onboarding_done"] = False; app._maybe_show_onboarding(); assert app._onboarding is dlg   # 開機自動啟動時不跳
app._maybe_show_onboarding(force=True); assert app._onboarding is not dlg
dlg2 = app._onboarding; dlg2._finish(); assert app.state.settings["onboarding_done"] is True
for lang in ("zh", "id"):
    m.set_language(lang)
    d = m.V2Onboarding(app)
    for _ in range(4):
        d.agreed.set(True); d._render()
        if d.step < 3: d._next()
    d._finish()
m.set_language("en")
print("onboarding ok")

# ================= 回退到舊介面 =================
class Boom(m.AppV2):
    def __init__(self, root, autostart=False): raise RuntimeError("kaboom")
real = m.AppV2; m.AppV2 = Boom
r = m.create_root_and_app({"ui": "new"}, False)
assert isinstance(r, fake_gui.Tk) and "new interface failed" in open(m.LOG_FILE, encoding="utf-8").read()
m.AppV2 = real
assert isinstance(m.create_root_and_app({"ui": "new"}, False), fake_gui.CTk)
assert isinstance(m.create_root_and_app({"ui": "classic"}, False), fake_gui.Tk)
os.environ["BADGE_IDLER_UI"] = "classic"; assert isinstance(m.create_root_and_app({"ui": "new"}, False), fake_gui.Tk); os.environ.pop("BADGE_IDLER_UI")
print("fallback ok")

# ================= 舊介面照常 =================
classic_root = fake_gui.Tk(); classic = m.App(classic_root)
classic._refresh_status(); classic._render_top_labels(); classic._refresh_calcs()
assert classic.use_new_ui() is None and classic.state.settings["ui"] == "new"
print("classic ok")
threading.Thread = real_thread
print("ALL UI TESTS PASSED")
