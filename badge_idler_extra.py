# -*- coding: utf-8 -*-
"""
BadgeIdler-Extra
================
Fork of "Discord Badge Idler" by CW106 (MIT License): https://github.com/CW106/discord-badge-idler
Extended and maintained by Nekoomaruu - https://nekomarugg.xyz

EN: Keeps Discord's activity badges growing by running dummy "games" that Discord detects:
    game hours (UNSHAKEABLE -> Eternal), games played (MAVERICK -> Universalist),
    plus a window you can stream (streaming hours still need a real viewer).
    Windows 10/11 + Python 3.8+ (with tkinter). No extra packages.
    Run: double-click start.bat, or  python badge_idler_extra.py

中文：用「假遊戲」讓 Discord 以為你在玩遊戲，自動累積遊戲時數徽章、遊戲款數徽章，
     另外提供一個可以拿來直播的假遊戲視窗（直播時數一定要有真人在看才會算）。
     需求：Windows 10/11、Python 3.8 以上（要有內建的 tkinter），不用安裝任何套件。
     執行：雙擊 start.bat，或在命令列輸入  python badge_idler_extra.py

原理 / How it works:
  1. 下載 Discord 公開的「可偵測遊戲清單」（每款遊戲對應的 .exe 名稱）。
  2. 用 Windows 內建的 C# 編譯器 (csc.exe) 編譯一個很小的視窗程式。
  3. 把它複製成某款遊戲的 exe 名稱再執行，Discord 看到同名程式就會顯示「正在玩」。

注意 / Note: 這樣做可能違反 Discord 服務條款，請自行承擔風險。
            This may violate Discord's Terms of Service. Use at your own risk.
"""

from __future__ import annotations

import base64
import ctypes
import difflib
import filecmp
import hashlib
import json
import math
import os
import platform
import queue
import random
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
import traceback
import unicodedata
import urllib.error
import urllib.request
import webbrowser
import zlib
from pathlib import Path

try:
    import tkinter as tk
    import tkinter.font as tkfont
    from tkinter import messagebox, ttk
except ImportError:  # 少數 Python 安裝沒有 tkinter
    tk = None


# ============================================================================
# 基本設定
# ============================================================================

VERSION = "1.8"

# 關於這個分支專案（顯示在「鳴謝」分頁）
FORK_AUTHOR = "Nekoomaruu"
DISCORD_INVITE_URL = "https://discord.gg/X6Z37CZSnF"
WEBSITE_URL = "https://nekomarugg.xyz"
ORIGINAL_AUTHOR = "CW106"
ORIGINAL_REPO_URL = "https://github.com/CW106/discord-badge-idler"
# 檢查更新用的 GitHub 倉庫（帳號/倉庫名稱）。如果你要再分支出去，記得改成自己的。
GITHUB_REPO = "Nekoomaruu/badgeidler-extra"
UPDATE_CHECK_SECONDS = 24 * 3600      # 開著程式時，最多每隔多久自動檢查一次更新
OLD_DATA_DIR_NAME = "DiscordBadgeIdler"      # 改名前的資料夾名稱（第一次啟動時會把設定複製過來）

# 用 Nuitka 或 PyInstaller 打包成 exe 時為 True
IS_FROZEN = bool(getattr(sys, "frozen", False)) or "__compiled__" in globals()

# Discord 公開的「可偵測遊戲清單」。第二個是開源專案 arRPC 收錄的副本，只在第一個連不上時使用。
DETECTABLE_SOURCES = [
    "https://discord.com/api/v9/applications/detectable",
    "https://raw.githubusercontent.com/OpenAsar/arrpc/main/src/process/detectable.json",
]
LIST_MAX_AGE = 24 * 3600          # 遊戲清單超過一天就重新下載
USER_CLOSED_EXIT_CODE = 2         # 假遊戲視窗被使用者手動關掉時的結束代碼（C# 那邊定義的）
MAX_PARALLEL = 100                # 「同時執行」最多幾款
AUTO_STOP_LIMITS = (0.5, 10000.0)  # 「掛滿幾小時後自動停止」可以設定的範圍（小時）
PICK_MODES = ("all", "opened", "unopened", "new")   # 遊戲清單範圍：全部／開過的／沒開過的／新遊戲
OPENED_MARK = "✓ "                # 清單裡「開過」的遊戲前面加這個記號
NEW_MARK = "★ "                   # 清單裡「新遊戲」前面加這個記號
NEW_GAME_DAYS = 14                # Discord 新增的遊戲，幾天內算「新遊戲」
GAME_RULES_VERSION = 1            # 挑選可模擬遊戲的規則改了就加 1（規則放寬多出來的遊戲不會被當成新遊戲）
LIST_CHECK_MS = 3600 * 1000       # 程式開著時，每小時看一次遊戲清單是不是超過一天沒更新
LIST_RETRY_SECONDS = 3 * 3600     # 清單太舊但更新失敗（例如沒網路）時，隔多久再試一次
DISCORD_PROCESS_NAMES = {"discord.exe", "discordptb.exe", "discordcanary.exe", "discorddevelopment.exe"}
# Discord 電腦版的安裝位置（%LOCALAPPDATA%\<資料夾>\Update.exe）
DISCORD_INSTALLS = (("Discord", "Discord.exe"), ("DiscordPTB", "DiscordPTB.exe"), ("DiscordCanary", "DiscordCanary.exe"))
DISCORD_DOWNLOAD_URL = "https://discord.com/download"
DOTNET_DOWNLOAD_URL = "https://dotnet.microsoft.com/download/dotnet-framework/net48"

# 三種徽章的等級（名稱, 門檻）
HOURS_TIERS = [("Casual", 1), ("Recreational", 5), ("Dedicated", 20), ("Committed", 75), ("Serious", 150),
               ("Devoted", 300), ("Seasoned", 500), ("Ironclad", 1000), ("Unshakeable", 2000), ("Eternal", 5000)]
GAMES_TIERS = [("Sampler", 2), ("Dabbler", 5), ("Enthusiast", 10), ("Ranger", 15), ("Explorer", 20),
               ("Adventurer", 30), ("Voyager", 40), ("Maverick", 60), ("Polymath", 80), ("Universalist", 100)]
STREAM_TIERS = [("Newcomer", 1), ("Fledgling", 5), ("Breakout", 20), ("Standout", 75), ("Trendsetter", 150),
                ("Headliner", 300), ("Star", 500), ("Sensation", 1000), ("Visionary", 2000), ("Phenomenon", 5000)]

# 預設值（之後會記住你改過的值）
DEFAULT_SETTINGS = {
    "language": "auto",           # "auto"（跟著 Windows）/ "zh" / "en" / "id"
    "hours_current": 0,
    "hours_parallel": 1,
    "hours_game_id": "",
    "games_current": 0,
    "games_target": 100,
    "games_buffer": 5,
    "minutes_per_game": 15,
    "variety_parallel": 1,
    "then_hours": True,
    "minimized": False,
    "auto_start": False,
    "auto_stop": False,           # 掛時數掛滿幾小時後自動停止
    "auto_stop_hours": 8.0,
    "stream_current": 0,
    "hours_pick": "all",          # 時數分頁的遊戲清單範圍
    "stream_pick": "all",         # 直播分頁的遊戲清單範圍
    "check_updates": True,        # 開啟程式時檢查更新（最多每天一次）
    "last_update_check": 0.0,     # 上次成功檢查更新的時間
}

# 介面配色（Discord 深色風格）
COLORS = {
    "root": "#1E1F22",          # 最底層：標題、分頁標籤列、紀錄區
    "card": "#2B2D31",          # 狀態卡片、紀錄框
    "panel": "#313338",         # 分頁內容
    "field": "#1E1F22",         # 輸入框、遊戲清單
    "hover": "#3B3D44",
    "line": "#3F4147",          # 邊框、分隔線
    "text": "#DBDEE1",
    "bright": "#F2F3F5",
    "muted": "#949BA4",
    "accent": "#5865F2",        # Discord 藍紫色
    "accent_hover": "#4752C4",
    "accent_press": "#3C45A5",
    "button": "#4E5058",
    "button_hover": "#6D6F78",
    "button_press": "#5C5E66",
    "danger": "#DA373C",
    "danger_hover": "#A12828",
    "danger_press": "#8F2424",
    "disabled": "#3A3C42",
    "disabled_text": "#80848E",
}
GREEN, RED, GRAY = "#23A55A", "#F23F42", "#949BA4"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)   # 執行命令時不要跳出黑色視窗


# Menentukan folder data aplikasi: utamakan BADGE_IDLER_DATA untuk pengujian,
# kalau tidak ada pakai %LOCALAPPDATA%\BadgeIdler-Extra agar path-nya tetap
# sederhana dan tidak bergantung folder instalasi program.
def get_data_dir() -> Path:
    """資料都放在 %LOCALAPPDATA%\\BadgeIdler-Extra（純英文路徑，比較不會出問題）。"""
    custom = os.environ.get("BADGE_IDLER_DATA")      # 測試用，可以指定別的資料夾
    if custom:
        return Path(custom)
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "BadgeIdler-Extra"


# Menyalin state.json dan detectable.json dari folder data lama sekali saja,
# hanya bila folder baru belum punya state.json. Folder lama tidak diubah,
# dan kegagalan baca/tulis diabaikan supaya aplikasi tetap bisa mulai.
def migrate_old_data(new_dir=None, old_dir=None) -> bool:
    """改名成 BadgeIdler-Extra 之後，第一次啟動時把舊資料夾的設定和紀錄複製過來。
    只複製、不動舊資料夾，原版程式還能繼續用。回傳有沒有複製。"""
    if new_dir is None:
        if os.environ.get("BADGE_IDLER_DATA"):      # 測試用的自訂資料夾不搬
            return False
        new_dir = DATA_DIR
    if old_dir is None:
        old_dir = new_dir.parent / OLD_DATA_DIR_NAME
    try:
        if (new_dir / "state.json").exists() or not (old_dir / "state.json").is_file():
            return False
        new_dir.mkdir(parents=True, exist_ok=True)
        for name in ("state.json", "detectable.json"):
            source = old_dir / name
            if source.is_file():
                shutil.copy2(source, new_dir / name)
        return True
    except OSError:
        return False


DATA_DIR = get_data_dir()
GAMES_DIR = DATA_DIR / "games"        # 假遊戲 exe 放這裡：games\<遊戲ID>\<exe 路徑>
RUNNER_DIR = DATA_DIR / "runner"      # 編譯好的假遊戲執行器
CACHE_FILE = DATA_DIR / "detectable.json"
SOURCE_FILE = DATA_DIR / "detectable_source.txt"   # 快取的清單是從哪個網址下載的
KNOWN_FILE = DATA_DIR / "known_games.json"         # 看過的所有遊戲 ID，用來找出新遊戲
STATE_FILE = DATA_DIR / "state.json"
LOG_FILE = DATA_DIR / "log.txt"


# ============================================================================
# 語言（中文／English）：所有畫面上的文字都在這裡，每一項是 (中文, 英文)
# ============================================================================

LANGUAGES = ("zh", "en", "id")
LANGUAGE_CHOICES = ("auto", "zh", "en", "id")
LANGUAGE_LABELS = ("Auto / 自動", "繁體中文", "English", "Bahasa Indonesia")

STRINGS = {
    # ---- 共用 ----
    "app_name": ("BadgeIdler-Extra", "BadgeIdler-Extra"),
    "sep": ("、", ", "),
    "dur_hm": ("{h} 小時 {m} 分", "{h} h {m} min"),
    "dur_h": ("{h} 小時", "{h} h"),
    "dur_m": ("{m} 分鐘", "{m} min"),
    "need_tkinter": ("你的 Python 沒有 tkinter（圖形介面模組）。\n"
                     "請到 python.org 重新安裝 Python，安裝時勾選「tcl/tk and IDLE」。",
                     "Your Python doesn't include tkinter (the GUI module).\n"
                     "Reinstall Python from python.org and tick \"tcl/tk and IDLE\"."),
    "windows_only": ("這個程式只能在 Windows 上執行。", "This app only runs on Windows."),
    "already_running": ("程式已經在執行了，請看一下工作列。", "The app is already running. Check your taskbar."),

    # ---- 遊戲清單 ----
    "list_format_bad": ("遊戲清單的格式不正確", "The game list has an unexpected format"),
    "dl_list": ("下載遊戲清單：{url}", "Downloading the game list: {url}"),
    "list_invalid": ("清單內容不正確", "The list content looks wrong"),
    "dl_failed": ("下載失敗：{error}", "Download failed: {error}"),
    "dl_no_cache": ("沒辦法下載 Discord 的遊戲清單。\n請確認網路正常，再按「重新下載清單」。",
                    "Couldn't download Discord's game list.\n"
                    "Check your internet connection, then click \"Reload list\"."),
    "using_cache": ("改用之前下載的遊戲清單。", "Using the previously downloaded game list."),
    "no_usable_games": ("遊戲清單裡找不到可以用的遊戲。", "No usable games were found in the list."),

    # ---- 假遊戲執行器 ----
    "csc_missing": ("找不到 Windows 內建的 C# 編譯器 (csc.exe)。\n"
                    "請確認電腦有 .NET Framework 4（Windows 10/11 預設就有），或改用 exe 版。",
                    "Couldn't find the C# compiler that ships with Windows (csc.exe).\n"
                    "Make sure .NET Framework 4 is installed (it is by default on Windows 10/11), "
                    "or use the EXE build."),
    "runner_from_bundle": ("使用程式內附的假遊戲執行器。", "Using the dummy game runner bundled with the app."),
    "ask_open_dotnet": ("要開啟 .NET Framework 4.8 的下載頁面嗎？", "Open the .NET Framework 4.8 download page?"),
    "fatal_error": ("程式發生錯誤，沒辦法繼續執行：\n\n{error}\n\n詳細內容存在：{path}",
                    "The app hit an error and can't continue:\n\n{error}\n\nDetails were saved to: {path}"),
    "compiling": ("第一次使用：正在編譯假遊戲執行器…", "First run: compiling the dummy game runner…"),
    "compile_failed": ("編譯假遊戲執行器失敗：\n{output}", "Failed to compile the dummy game runner:\n{output}"),
    "compiled": ("假遊戲執行器編譯完成。", "Dummy game runner compiled."),
    "runner_hint": ("請從主程式按「停止」來結束", "Use Stop in the main app to end"),
    "unsafe_path": ("不安全的路徑：{exe}", "Unsafe path: {exe}"),
    "err_av": ("{error}（可能被防毒軟體擋下或隔離了）", "{error} (probably blocked or quarantined by antivirus)"),
    "err_policy": ("{error}（被 Windows 的安全性設定擋下，例如 Smart App Control 或群組原則）",
                   "{error} (blocked by a Windows security setting such as Smart App Control or Group Policy)"),
    "err_locked": ("{error}（檔案被鎖住或沒有權限，可能是防毒軟體正在掃描）",
                   "{error} (the file is locked or access was denied; antivirus may be scanning it)"),

    # ---- 掛機紀錄 ----
    "runner_missing": ("找不到假遊戲執行器（可能被防毒軟體刪掉了），請關掉程式再重新開啟。",
                       "The dummy game runner is missing (antivirus may have deleted it). "
                       "Close and reopen the app."),
    "launch_failed": ("無法啟動「{name}」：{error}", "Couldn't start \"{name}\": {error}"),
    "now_playing": ("開始假裝在玩：{name}", "Now pretending to play: {name}"),
    "none_started": ("沒有任何假遊戲成功啟動，請看上面的錯誤訊息。",
                     "No dummy game could be started. See the errors above."),
    "hours_started": ("開始掛時數（同時 {count} 款）。", "Hours mode started ({count} at once)."),
    "marked_bad": ("「{name}」標記為偵測不到，換一款。",
                   "Marked \"{name}\" as not detected; switching to another game."),
    "no_more_games": ("沒有其他遊戲可以換了。", "There are no other games left to switch to."),
    "no_unplayed": ("找不到還沒開過的遊戲了，可以在「遊戲款數」分頁清除紀錄。",
                    "No never-opened games are left. You can clear the history on the Games played tab."),
    "only_n_left": ("可以用的新遊戲只剩 {count} 款。", "Only {count} new games are available."),
    "variety_started": ("開始跑款數：共 {total} 款，每款 {duration}，同時 {parallel} 款。",
                        "Games-played mode started: {total} games, {duration} each, {parallel} at once."),
    "too_many_failures": ("連續好幾款都無法啟動，先停止。請看上面的錯誤訊息。",
                          "Several games in a row failed to start, so it stopped. See the errors above."),
    "variety_finished": ("款數模式完成！成功 {done} 款，跳過 {skipped} 款。",
                         "Games-played mode finished! {done} done, {skipped} skipped."),
    "switch_to_hours": ("自動切換到時數模式。", "Switching to hours mode automatically."),
    "last_summary": ("上次跑款數：完成 {done} 款，跳過 {skipped} 款。",
                     "Last games-played run: {done} done, {skipped} skipped."),
    "stopped_all": ("已停止所有假遊戲。", "Stopped all dummy games."),
    "user_closed": ("你關掉了「{name}」的視窗，這款先不玩了。",
                    "You closed the \"{name}\" window, so that game was dropped."),
    "crash_loop": ("「{name}」一直意外結束，跳過這款。", "\"{name}\" keeps exiting unexpectedly; skipping it."),
    "restarted": ("「{name}」意外結束了，已重新啟動。", "\"{name}\" exited unexpectedly and was restarted."),
    "restart_failed": ("無法重新啟動「{name}」：{error}", "Couldn't restart \"{name}\": {error}"),
    "game_done": ("完成第 {count} 款：{name}", "Finished game #{count}: {name}"),
    "hours_stopped_empty": ("沒有假遊戲在執行了，時數模式已停止。",
                            "No dummy games are running anymore, so hours mode stopped."),
    "auto_stop_set": ("再掛 {time}後會自動停止。", "Hours mode will stop automatically after {time} more of idling."),
    "auto_stop_off": ("已取消自動停止。", "Auto-stop is off."),
    "auto_stopped": ("設定的 {time}掛滿了，自動停止。", "The {time} you set is up, so hours mode stopped automatically."),
    "no_new_games_fallback": ("沒有可以用的新遊戲，改從全部遊戲裡挑。",
                              "No new games are available, so picking from all games instead."),

    # ---- 遊戲選擇 ----
    "search_label": ("搜尋遊戲：", "Search games:"),
    "random_pick": ("隨機挑一款", "Pick random"),
    "list_loading": ("遊戲清單載入中…", "Loading the game list…"),
    "picked": ("已選：{name}（假程式名稱：{exe}）", "Selected: {name} (dummy file: {exe})"),
    "picked_multi": ("已選 {count} 款：{names}（按 Ctrl／Shift 可多選）",
                     "{count} selected: {names} (Ctrl/Shift-click to select more)"),
    "search_count": ("符合條件的遊戲：{count}{more} 款。沒選的話會從這些裡面隨機挑。",
                     "{count}{more} matching games. If you don't pick one, a random one from these is used."),
    "filter_label": ("範圍：", "Show:"),
    "filter_all": ("全部遊戲", "All games"),
    "filter_opened": ("只看開過的", "Opened before"),
    "filter_unopened": ("只看沒開過的", "Never opened"),
    "filter_new": ("只看新遊戲", "New games"),
    "only_n_matched": ("符合條件的遊戲只有 {count} 款。", "Only {count} games match the filter."),
    "no_match": ("沒有符合條件的遊戲可以挑，可以把範圍改成「全部遊戲」。",
                 "No games match the filter. Try switching to \"All games\"."),

    # ---- 上方狀態列 ----
    "discord_checking": ("Discord：檢查中…", "Discord: checking…"),
    "discord_running": ("Discord：● 執行中", "Discord: ● running"),
    "discord_not_running": ("Discord：● 沒有開啟（假遊戲不會被記錄）",
                            "Discord: ● not running (dummy games won't be counted)"),
    "discord_unknown": ("Discord：● 無法判斷", "Discord: ● unknown"),
    "runner_preparing": ("假遊戲執行器：準備中…", "Dummy game runner: preparing…"),
    "runner_ready": ("假遊戲執行器：● 已就緒", "Dummy game runner: ● ready"),
    "runner_failed_short": ("假遊戲執行器：● 建立失敗", "Dummy game runner: ● failed"),
    "library_loading": ("遊戲清單：載入中…", "Game list: loading…"),
    "library_loaded": ("遊戲清單：Discord 共 {total:,} 款，可以模擬的有 {usable:,} 款",
                       "Game list: {total:,} games on Discord, {usable:,} can be simulated"),
    "library_failed_short": ("遊戲清單：● 載入失敗", "Game list: ● failed to load"),
    "reload_list": ("重新下載清單", "Reload list"),
    "stop_all": ("全部停止", "Stop all"),
    "log_title": ("紀錄", "Log"),
    "status_idle": ("目前狀態：待機中", "Status: idle"),
    "status_hours": ("目前狀態：掛時數中（{count} 款）｜本次 {time}",
                     "Status: hours mode ({count} running) | this session {time}"),
    "status_variety": ("目前狀態：跑款數中（完成 {done}／{total}）｜本次 {time}",
                       "Status: games-played mode ({done}/{total} done) | this session {time}"),
    "status_auto_stop": ("｜{time}後自動停止", " | stops in {time}"),
    "status_paused": ("｜Discord 沒開，暫停計時", " | Discord isn't running, timer paused"),
    "status_streaming": ("｜直播視窗開啟中", " | stream window open"),
    "total_idle": ("這個程式累計掛機：{hours:.1f} 小時（只算 Discord 有開的時間）",
                   "Total idled by this app: {hours:.1f} h (only while Discord was running)"),

    # ---- 分頁 ----
    "tab_hours": ("遊戲時數", "Game hours"),
    "tab_variety": ("遊戲款數", "Games played"),
    "tab_stream": ("直播", "Streaming"),
    "tab_help": ("說明", "Help"),

    # ---- 遊戲時數分頁 ----
    "hours_intro": ("持續執行假遊戲，讓 Discord 累積「遊玩時數」（UNSHAKEABLE → Eternal 需要 5,000 小時）。"
                    "電腦要保持開機、Discord 要開著。",
                    "Keeps a dummy game running so Discord adds to your play time "
                    "(UNSHAKEABLE → Eternal needs 5,000 hours). Keep the PC on and Discord open."),
    "parallel_label": ("同時執行（實驗）：", "Run at once (experimental):"),
    "games_unit": ("款", "games"),
    "minimize_windows": ("假遊戲視窗縮到最小", "Minimize dummy game windows"),
    "hours_current_label": ("Discord 上目前的遊戲時數：", "Current game hours on Discord:"),
    "boot_start": ("開機時自動開啟這個程式", "Open this app when Windows starts"),
    "auto_start": ("程式開啟後自動開始掛時數", "Start hours mode when the app opens"),
    "auto_stop_label": ("掛滿", "Stop automatically after"),
    "auto_stop_unit": ("小時後自動停止（Discord 沒開的時間不算）",
                       "hours of idling (time with Discord closed doesn't count)"),
    "start_hours": ("開始掛時數", "Start hours mode"),
    "stop_hours": ("停止掛時數", "Stop hours mode"),
    "swap_game": ("Discord 沒偵測到？換一款", "Not detected by Discord? Switch game"),
    "swap_back": ("◀ 回到上一款", "◀ Previous game"),
    "back_to": ("回到上一款：{name}", "Back to the previous game: {name}"),
    "no_previous": ("沒有上一款可以回去。", "There's no previous game to go back to."),
    "switched_to": ("改用：{name}", "Switched to: {name}"),
    "game_already_running": ("「{name}」已經在跑了。", "\"{name}\" is already running."),
    "tab_history": ("使用紀錄", "History"),
    "history_search": ("搜尋紀錄：", "Search history:"),
    "history_sort": ("排序：", "Sort:"),
    "sort_recent": ("最近使用", "Most recent"),
    "sort_count": ("次數最多", "Most used"),
    "sort_time": ("時間最長", "Longest time"),
    "sort_name": ("名稱 A–Z", "Name A–Z"),
    "col_game": ("遊戲", "Game"),
    "col_last": ("上次使用", "Last used"),
    "col_count": ("次數", "Times"),
    "col_time": ("累計時間", "Total time"),
    "history_use": ("用這款", "Use this game"),
    "history_clear": ("清除紀錄", "Clear history"),
    "history_summary": ("共 {count} 款，累計 {time}", "{count} games, {time} in total"),
    "history_empty": ("還沒有使用紀錄。", "No history yet."),
    "history_older": ("（舊紀錄）", "(older)"),
    "confirm_clear_history": ("確定要清除所有使用紀錄（{count} 款）嗎？\n「開過」的記號不會受影響。",
                              "Clear all history ({count} games)?\nThe \"opened\" marks are not affected."),
    "cleared_history": ("已清除使用紀錄。", "History cleared."),
    "history_pick_first": ("請先在清單裡選一款遊戲。", "Select a game from the list first."),
    "history_not_in_list": ("這款遊戲已經不在目前的遊戲清單裡了。", "That game is no longer in the current game list."),
    "history_selected": ("已選好「{name}」，按「開始掛時數」就會使用。",
                         "\"{name}\" selected. Click \"Start hours mode\" to use it."),
    "running_list": ("執行中：{names}", "Running: {names}"),
    "hours_calc": ("→ 下一級 {tier}（{need:,} 小時）還差 {left:,} 小時，24 小時掛機約 {days:.1f} 天",
                   "→ Next: {tier} ({need:,} h), {left:,} h to go, about {days:.1f} days running 24/7"),
    "hours_max": ("→ 已經是最高等級 Eternal 了！", "→ You're already at the top tier, Eternal!"),

    # ---- 遊戲款數分頁 ----
    "variety_intro": ("自動輪流執行「沒開過」的遊戲，每款玩幾分鐘就換下一款。"
                      "MAVERICK 60 款 → Polymath 80 款 → Universalist 100 款以上。",
                      "Cycles through games the app has never opened, a few minutes each. "
                      "MAVERICK 60 games → Polymath 80 → Universalist 100+."),
    "games_current_label": ("Discord 上目前已玩款數：", "Games played on Discord now:"),
    "games_target_label": ("目標款數：", "Target:"),
    "games_buffer_label": ("多跑幾款當備用（有些可能不會被計入）：", "Extra games as a buffer (some may not count):"),
    "minutes_label": ("每款玩幾分鐘：", "Minutes per game:"),
    "variety_parallel_label": ("同時執行幾款（實驗）：", "Games at once (experimental):"),
    "then_hours": ("全部跑完後，自動切換到「遊戲時數」模式繼續掛（用時數分頁的設定）",
                   "When finished, switch to hours mode automatically (using the Game hours tab settings)"),
    "start_variety": ("開始跑款數", "Start games-played mode"),
    "stop_variety": ("停止跑款數", "Stop games-played mode"),
    "clear_played": ("清除「開過」紀錄", "Clear opened history"),
    "tier_games": ("{tier}（{count} 款）", "{tier} ({count} games)"),
    "games_max": ("已經是最高等級了", "already at the top tier"),
    "variety_plan": ("會執行 {total} 款（還差 {need} 款＋備用 {buffer} 款），大約需要 {duration}。\n"
                     "接下來的等級：{tiers}",
                     "Will run {total} games ({need} needed + {buffer} buffer), about {duration}.\n"
                     "Next tiers: {tiers}"),
    "variety_plan_done": ("目前款數已經達到目標。接下來的等級：{tiers}",
                          "You've already reached the target. Next tiers: {tiers}"),
    "variety_part": ("{name}（剩 {time}）", "{name} ({time} left)"),
    "variety_info": ("目前：{parts}\n完成 {done} 款、跳過 {skipped} 款、還有 {queued} 款排隊｜預計還要 {eta}",
                     "Now: {parts}\n{done} done, {skipped} skipped, {queued} queued | about {eta} left"),
    "played_count": ("已記錄開過 {count} 款（款數模式不會再挑這些）。",
                     "{count} games recorded as opened (games-played mode won't pick them again)."),

    # ---- 直播分頁 ----
    "stream_intro": ("「直播給他人」的時數一定要有人在看才會累積，這個程式沒辦法假造觀眾。\n"
                     "1. 選一款遊戲，按「開啟直播視窗」。\n"
                     "2. 在 Discord 語音頻道按「分享你的螢幕」，選這個視窗開始直播。\n"
                     "3. 請朋友，或用你自己的另一個帳號（例如手機）進同一個語音頻道，點開直播觀看。",
                     "Hours \"streamed to others\" only count while someone is actually watching; "
                     "this app can't fake viewers.\n"
                     "1. Pick a game and click \"Open stream window\".\n"
                     "2. In a Discord voice channel, click \"Share Your Screen\" and pick that window.\n"
                     "3. Have a friend, or your own second account (for example on your phone), "
                     "join the same voice channel and open the stream."),
    "stream_current_label": ("Discord 上目前的直播時數：", "Current streaming hours on Discord:"),
    "stream_calc": ("→ 下一級 {tier}（{need:,} 小時）還差 {left:,} 小時「有人在看」的直播",
                    "→ Next: {tier} ({need:,} h), {left:,} more hours of streaming with viewers"),
    "stream_max": ("→ 已經是最高等級 Phenomenon 了！", "→ You're already at the top tier, Phenomenon!"),
    "open_stream": ("開啟直播視窗", "Open stream window"),
    "close_stream": ("關閉直播視窗", "Close stream window"),
    "stream_open_info": ("直播視窗開啟中：{name}", "Stream window open: {name}"),
    "stream_closed_info": ("直播視窗：未開啟", "Stream window: not open"),

    # ---- 說明分頁 ----
    "open_folder": ("開啟資料夾", "Open data folder"),
    "clear_bad": ("清除「偵測不到」名單", "Clear \"not detected\" list"),
    "delete_files": ("刪除所有假遊戲檔案", "Delete all dummy game files"),
    "help_text": (
        """【第一次使用】
1. 打開 Discord 電腦版並保持登入。
2. 到「遊戲時數」分頁按「開始掛時數」（沒選遊戲會隨機挑一款）。
3. 等大約 30 秒，確認 Discord 有偵測到：
   ・看自己頭像下方的狀態，有沒有顯示「正在玩 某某遊戲」；或
   ・Discord 設定 →「已登錄的遊戲」(Registered Games)，最上面會顯示目前偵測到的遊戲。
4. 有顯示就成功了。沒有的話按「Discord 沒偵測到？換一款」。

【三種徽章】
・遊戲時數：假遊戲在跑、Discord 開著，掛 1 小時就是 1 小時，沒辦法加速。
・遊戲款數：每款預設跑 15 分鐘就換下一款。開過的遊戲都會記下來，款數模式只挑沒開過的。
・遊戲清單的「範圍」可以切換：全部遊戲／只看開過的／只看沒開過的／只看新遊戲，隨機挑選也會照這個範圍。
・遊戲清單可以搜尋：不分大小寫和標點，也能用 exe 檔名，打錯一點也找得到。
・「回到上一款」可以回到剛剛被「換一款」換掉的遊戲。「使用紀錄」分頁列出用過的遊戲，雙擊就能換成那款。
・遊戲清單每天會自動更新。Discord 新增遊戲時程式會通知你，新遊戲前面有 ★（{days} 天內）。
・直播時數：一定要有人在看才會算，這個程式只提供可以拿來直播的假遊戲視窗。

【小提醒】
・掛機時程式會阻止電腦「自動」睡眠（螢幕還是會關）。手動睡眠、闔上筆電或關機就會中斷。
・時數分頁可以勾「掛滿 N 小時後自動停止」，時間到就會自己停（Discord 沒開的時間不算；
  掛到一半才勾選或修改的話，從那時候開始倒數）。
・徽章進度不一定即時更新，可能要過一段時間（甚至一天）才會變。
・如果徽章一直沒增加，可以到 Discord 設定的「活動隱私」，確認有開啟分享偵測到的活動。
・Discord 隨時可能改變偵測方式，不保證一定會被計入。
・這樣做可能違反 Discord 服務條款，最壞可能被重置徽章或處分帳號，請自行承擔風險。
・關掉這個程式，所有假遊戲都會一起停止。

【假遊戲是什麼？】
第一次開啟時，程式會用 Windows 內建的 C# 編譯器 (csc.exe) 做出一個很小的視窗程式，
再把它複製成遊戲的執行檔名稱（例如 xxx.exe）來執行。Discord 看到同名的程式在跑，
就會以為你在玩那款遊戲。這些檔案不是真的遊戲、不會連網，隨時可以刪除。
存放位置：{data_dir}

【實驗功能：同時執行多款】
同時開好幾款假遊戲。如果 Discord 是分開計算每款遊戲的時數，時數會累積得比較快；
但也可能只算一份。建議先開 2～3 款掛一天，再看徽章時數有沒有多增加，再決定要不要繼續用。
""",
        """GETTING STARTED
1. Open the Discord desktop app and stay signed in.
2. On the "Game hours" tab, click "Start hours mode" (a random game is used if you don't pick one).
3. Wait about 30 seconds and check that Discord detects it:
   • your status under your avatar shows "Playing <game>", or
   • Discord Settings → Registered Games shows the detected game at the top.
4. If it does, you're set. If not, click "Not detected by Discord? Switch game".

THE THREE BADGES
• Game hours: with a dummy game running and Discord open, 1 hour idled is 1 hour. It can't be sped up.
• Games played: by default each game runs 15 minutes, then the next one starts.
  Every game the app opens is remembered, and this mode only picks games it has never opened.
• The game list's "Show" menu switches between all games, games opened before, games never
  opened, and new games. Random picks follow that choice.
• You can search the game list: case, accents and punctuation don't matter, you can use the exe
  name, and small typos still find the game.
• "Previous game" goes back to the game that "Switch game" just replaced. The History tab lists
  the games you've used; double-click one to switch to it.
• The game list updates itself every day. When Discord adds games, the app tells you, and new
  games are marked with ★ for {days} days.
• Streaming: only counts while someone is actually watching. This app only provides a window you can stream.

GOOD TO KNOW
• While idling, the app stops Windows from going to sleep on its own (the screen can still turn off).
  Manual sleep, closing a laptop lid, or shutting down will interrupt it.
• On the Game hours tab, "Stop automatically after N hours of idling" stops hours mode by itself
  when the time is up. Time with Discord closed doesn't count. If you turn it on or change it while
  hours mode is running, the countdown starts from that moment.
• Badge progress may not update right away; it can take a while (even a day).
• If a badge never goes up, check Discord Settings → Activity Privacy and make sure
  sharing your detected activity is turned on.
• Discord can change how detection works at any time, so there's no guarantee it counts.
• This may violate Discord's Terms of Service. In the worst case your badges could be reset
  or your account actioned. Use at your own risk.
• Closing this app stops all dummy games.

WHAT IS A "DUMMY GAME"?
On first launch, the app uses the C# compiler that comes with Windows (csc.exe) to build a tiny
window program, then copies it under a game's executable name (for example xxx.exe) and runs it.
Discord sees a program with that name and thinks you're playing that game. These files aren't
real games, never go online, and can be deleted at any time.
Location: {data_dir}

EXPERIMENTAL: RUNNING SEVERAL AT ONCE
Runs several dummy games at the same time. If Discord counts each game's time separately, hours add
up faster; it may also count only once. Try 2-3 games for a day, check whether your badge hours went
up more than usual, then decide.
"""),

    # ---- 對話框與紀錄 ----
    "started_app": ("{app} v{version} 啟動。資料夾：{folder}", "{app} v{version} started. Data folder: {folder}"),
    "language_changed": ("已切換成中文介面。", "Switched the interface to English."),
    "tab_credits": ("鳴謝",
                   "Credits"),
    "credits_about": ("{app} 是 {original} 的 Discord Badge Idler（MIT 授權）的分支專案，由 {author} 加入新功能並持續維護。\n\n新增：印尼文介面、檢查更新、使用紀錄、更好用的搜尋、回到上一款，以及矮螢幕的版面修正。\n\n感謝 {original} 把原專案開源，讓這個分支專案得以誕生。",
                     "{app} is a fork of Discord Badge Idler by {original} (MIT License), extended and maintained by {author}.\n\nAdded: Indonesian interface, update checks, history, smarter search, going back to the previous game, and layout fixes for short screens.\n\nThanks to {original} for open-sourcing the original project."),
    "btn_discord_server": ("加入 Discord 伺服器",
                          "Join the Discord server"),
    "btn_website": ("網站",
                   "Website"),
    "btn_original": ("原專案（GitHub）",
                    "Original project (GitHub)"),
    "btn_project_page": ("本專案（GitHub）",
                        "This project (GitHub)"),
    "updates_heading": ("更新",
                       "Updates"),
    "btn_check_update": ("檢查更新",
                        "Check for updates"),
    "check_update_on_start": ("開啟程式時檢查更新（每天最多一次）",
                             "Check for updates when the app opens (at most once a day)"),
    "btn_update_download": ("下載新版本",
                           "Download the update"),
    "update_checking": ("正在檢查更新…",
                       "Checking for updates…"),
    "update_available": ("有新版本：v{latest}（你目前是 v{current}）",
                        "A new version is available: v{latest} (you have v{current})"),
    "update_current": ("已經是最新版本（v{current}）",
                      "You're on the latest version (v{current})"),
    "update_none": ("還沒有找到已發佈的版本。",
                   "No published release was found yet."),
    "update_failed": ("無法檢查更新：{error}",
                     "Couldn't check for updates: {error}"),
    "update_not_configured": ("尚未設定更新來源（程式碼裡的 GITHUB_REPO）。",
                             "The update source isn't set up yet (GITHUB_REPO in the code)."),
    "update_chip": ("有新版本 v{latest}",
                   "New version v{latest}"),
    "update_log": ("有新版本 v{latest} 可以下載（你目前是 v{current}）。",
                  "Version v{latest} is available (you have v{current})."),
    "ask_open_update": ("有新版本 v{latest}（你目前是 v{current}）。\n要開啟下載頁面嗎？",
                       "Version v{latest} is available (you have v{current}).\nOpen the download page?"),
    "error_occurred": ("發生錯誤：{error}", "An error occurred: {error}"),
    "error_dialog": ("發生錯誤：\n{error}\n\n詳細內容寫在：{path}",
                     "An error occurred:\n{error}\n\nDetails were written to: {path}"),
    "event_error": ("處理事件時發生錯誤：{error}", "Error while handling an event: {error}"),
    "internal_error": ("內部錯誤：{error}", "Internal error: {error}"),
    "runner_failed": ("假遊戲執行器建立失敗：\n\n{error}", "Couldn't set up the dummy game runner:\n\n{error}"),
    "runner_failed_log": ("假遊戲執行器建立失敗：{error}", "Couldn't set up the dummy game runner: {error}"),
    "library_ready_log": ("遊戲清單載入完成，可以模擬的有 {count:,} 款。",
                          "Game list loaded: {count:,} games can be simulated."),
    "library_failed_log": ("遊戲清單載入失敗：{error}", "Failed to load the game list: {error}"),
    "list_auto_refresh": ("遊戲清單超過一天沒更新了，自動重新下載。",
                          "The game list is over a day old, so it's being downloaded again."),
    "new_games_log": ("Discord 新增了 {count} 款可以掛的遊戲：{names}",
                      "Discord added {count} new games you can idle: {names}"),
    "new_games_dialog": ("Discord 新增了 {count} 款可以掛的遊戲：\n\n{names}\n\n"
                         "新遊戲在清單裡前面會有 ★（{days} 天內都算新的）。\n"
                         "要在「遊戲時數」的清單裡只顯示新遊戲嗎？",
                         "Discord added {count} new games you can idle:\n\n{names}\n\n"
                         "New games are marked with ★ in the list for {days} days.\n"
                         "Show only the new games in the Game hours list?"),
    "and_more": ("…還有 {count} 款", "…and {count} more"),
    "auto_starting": ("依照設定，自動開始掛時數。", "Starting hours mode automatically (as set)."),
    "stream_window_closed": ("直播視窗被關閉了。", "The stream window was closed."),
    "runner_not_ready": ("假遊戲執行器還在準備中，請稍等幾秒。",
                         "The dummy game runner is still being prepared. Please wait a few seconds."),
    "library_not_ready": ("遊戲清單還沒載入好，請稍等。", "The game list is still loading. Please wait."),
    "open_discord": ("開啟 Discord", "Open Discord"),
    "discord_launching": ("正在開啟 Discord…", "Opening Discord…"),
    "discord_launch_failed": ("沒辦法開啟 Discord：{error}", "Couldn't open Discord: {error}"),
    "discord_not_installed": ("這台電腦好像沒有安裝 Discord 電腦版。\n要開啟 Discord 的下載頁面嗎？",
                              "The Discord desktop app doesn't seem to be installed.\n"
                              "Open the Discord download page?"),
    "ask_launch_discord": ("Discord 沒有開，假遊戲不會被記錄。\n要幫你開啟 Discord 嗎？\n\n"
                           "是：開啟 Discord 並開始\n否：直接開始\n取消：先不要開始",
                           "Discord isn't running, so dummy games won't be counted.\nOpen Discord for you?\n\n"
                           "Yes: open Discord and start\nNo: start anyway\nCancel: don't start yet"),
    "ask_open_discord_now": ("要現在幫你開啟 Discord 嗎？", "Open Discord now?"),
    "check_fix": ("檢查並修復", "Check & repair"),
    "checking": ("正在檢查並修復…", "Checking and repairing…"),
    "check_title": ("檢查結果", "Check results"),
    "check_all_ok": ("全部正常！", "Everything looks good!"),
    "chk_app": ("程式：{detail}", "App: {detail}"),
    "chk_app_exe": ("exe 版（不需要另外安裝 Python）", "EXE build (no separate Python needed)"),
    "chk_app_py": ("Python {version}，tkinter 正常", "Python {version}, tkinter OK"),
    "chk_folder_ok": ("資料夾可以寫入", "The data folder is writable"),
    "chk_folder_fail": ("資料夾沒辦法寫入：{error}", "Can't write to the data folder: {error}"),
    "chk_runner_ok": ("假遊戲執行器正常", "Dummy game runner OK"),
    "chk_runner_fixed": ("假遊戲執行器原本不見了，已經重新建立", "The dummy game runner was missing and has been rebuilt"),
    "chk_runner_fail": ("假遊戲執行器建立失敗：{error}", "Couldn't build the dummy game runner: {error}"),
    "chk_launch_ok": ("試跑假遊戲成功（沒有被防毒擋下）", "Test launch of a dummy game worked (not blocked by antivirus)"),
    "chk_launch_fail": ("試跑假遊戲失敗：{error}", "Test launch of a dummy game failed: {error}"),
    "chk_list_ok": ("遊戲清單正常（{count:,} 款）", "Game list OK ({count:,} games)"),
    "chk_list_fixed": ("遊戲清單原本沒載入，已經重新下載（{count:,} 款）",
                       "The game list wasn't loaded; downloaded it again ({count:,} games)"),
    "chk_list_fail": ("遊戲清單載入失敗：{error}", "Couldn't load the game list: {error}"),
    "chk_discord_running": ("Discord 正在執行", "Discord is running"),
    "chk_discord_closed": ("Discord 有安裝，但現在沒有開", "Discord is installed but not running"),
    "chk_discord_missing": ("找不到 Discord 電腦版", "The Discord desktop app wasn't found"),
    "chk_discord_unknown": ("沒辦法判斷 Discord 有沒有開", "Couldn't tell whether Discord is running"),
    "self_test_title": ("自我測試", "Self test"),
    "confirm_no_discord": ("沒有偵測到 Discord 在執行，假遊戲不會被記錄。\n"
                           "（Discord 沒開的時候程式會暫停計時）\n\n還是要開始嗎？",
                           "Discord doesn't seem to be running, so dummy games won't be counted.\n"
                           "(The timer pauses while Discord is closed.)\n\nStart anyway?"),
    "confirm_stop_variety": ("正在跑款數，要停止並改成掛時數嗎？",
                             "Games-played mode is running. Stop it and switch to hours mode?"),
    "start_hours_first": ("請先按「開始掛時數」。", "Click \"Start hours mode\" first."),
    "target_reached": ("目前款數已經達到目標了，可以把「目標款數」調高。",
                       "You've already reached the target. Raise the target to keep going."),
    "confirm_stop_hours": ("正在掛時數，要停止並改成跑款數嗎？\n（跑款數的時候一樣會累積時數）",
                           "Hours mode is running. Stop it and switch to games-played mode?\n"
                           "(Hours still add up during games-played mode.)"),
    "no_played": ("目前沒有「開過」的紀錄。", "There's no opened history yet."),
    "confirm_clear_played": ("要清除 {count} 款「開過」紀錄嗎？\n清除後款數模式可能會重複挑到這些遊戲。",
                             "Clear the opened history for {count} games?\n"
                             "Games-played mode may pick them again afterwards."),
    "cleared_played": ("已清除「開過」紀錄。", "Cleared the opened history."),
    "bad_empty": ("「偵測不到」名單是空的。", "The \"not detected\" list is empty."),
    "confirm_clear_bad": ("要清除 {count} 款「偵測不到」的遊戲名單嗎？",
                          "Clear {count} games from the \"not detected\" list?"),
    "cleared_bad": ("已清除「偵測不到」名單。", "Cleared the \"not detected\" list."),
    "stream_already_open": ("直播視窗已經開著了。", "The stream window is already open."),
    "stream_open_failed": ("無法開啟直播視窗：{error}", "Couldn't open the stream window: {error}"),
    "stream_opened": ("已開啟直播視窗：{name}。到 Discord 語音頻道按「分享你的螢幕」選這個視窗。",
                      "Opened the stream window: {name}. In a Discord voice channel, "
                      "click \"Share Your Screen\" and pick this window."),
    "stream_closed_log": ("已關閉直播視窗。", "Closed the stream window."),
    "boot_on": ("已設定開機時自動開啟。", "The app will now open when Windows starts."),
    "boot_off": ("已取消開機自動開啟。", "The app will no longer open when Windows starts."),
    "setting_failed": ("設定失敗：{error}", "Couldn't change the setting: {error}"),
    "suggest_auto_start": ("要不要順便勾選「程式開啟後自動開始掛時數」？\n這樣電腦重開機後會自動繼續掛。",
                           "Also turn on \"Start hours mode when the app opens\"?\n"
                           "Then idling resumes by itself after the PC restarts."),
    "stop_first": ("請先按「全部停止」。", "Click \"Stop all\" first."),
    "confirm_delete_files": ("要刪除所有假遊戲檔案嗎？\n（下次掛機時會自動重新建立）",
                             "Delete all dummy game files?\n(They're recreated automatically next time.)"),
    "deleted_files": ("已刪除所有假遊戲檔案。", "Deleted all dummy game files."),
    "confirm_close": ("還在掛機中，關閉程式會停止所有假遊戲。\n確定要關閉嗎？",
                      "Idling is still running. Closing the app stops all dummy games.\nClose anyway?"),
}

# 印尼文（Bahasa Indonesia）。沒有翻譯到的項目會用英文。
STRINGS_ID = {
    "app_name": "BadgeIdler-Extra",
    "sep": ", ",
    "dur_hm": "{h} jam {m} mnt",
    "dur_h": "{h} jam",
    "dur_m": "{m} mnt",
    "need_tkinter": "Python kamu tidak menyertakan tkinter (modul untuk tampilan).\nInstal ulang Python dari python.org dan centang \"tcl/tk and IDLE\".",
    "windows_only": "Aplikasi ini hanya bisa dijalankan di Windows.",
    "already_running": "Aplikasi sudah berjalan. Cek taskbar kamu.",
    "list_format_bad": "Format daftar game tidak seperti yang diharapkan",
    "dl_list": "Mengunduh daftar game: {url}",
    "list_invalid": "Isi daftar game tampak salah",
    "dl_failed": "Gagal mengunduh: {error}",
    "dl_no_cache": "Tidak bisa mengunduh daftar game Discord.\nPeriksa koneksi internet kamu, lalu klik \"Muat ulang daftar\".",
    "using_cache": "Memakai daftar game yang diunduh sebelumnya.",
    "no_usable_games": "Tidak ada game yang bisa dipakai di dalam daftar.",
    "csc_missing": "Compiler C# bawaan Windows (csc.exe) tidak ditemukan.\nPastikan .NET Framework 4 terpasang (secara default sudah ada di Windows 10/11), atau pakai versi EXE.",
    "runner_from_bundle": "Memakai runner game tiruan yang sudah disertakan di aplikasi.",
    "ask_open_dotnet": "Buka halaman unduhan .NET Framework 4.8?",
    "fatal_error": "Aplikasi mengalami error dan tidak bisa dilanjutkan:\n\n{error}\n\nDetailnya disimpan di: {path}",
    "compiling": "Pertama kali dijalankan: mengompilasi runner game tiruan…",
    "compile_failed": "Gagal mengompilasi runner game tiruan:\n{output}",
    "compiled": "Runner game tiruan selesai dikompilasi.",
    "runner_hint": "Gunakan Stop di aplikasi utama untuk mengakhiri",
    "unsafe_path": "Path tidak aman: {exe}",
    "err_av": "{error} (kemungkinan diblokir atau dikarantina oleh antivirus)",
    "err_policy": "{error} (diblokir oleh pengaturan keamanan Windows seperti Smart App Control atau Group Policy)",
    "err_locked": "{error} (file terkunci atau aksesnya ditolak; mungkin antivirus sedang memindainya)",
    "runner_missing": "Runner game tiruan hilang (mungkin dihapus antivirus). Tutup lalu buka lagi aplikasinya.",
    "launch_failed": "Tidak bisa menjalankan \"{name}\": {error}",
    "now_playing": "Sekarang berpura-pura memainkan: {name}",
    "none_started": "Tidak ada game tiruan yang bisa dijalankan. Lihat error di atas.",
    "hours_started": "Mode jam dimulai ({count} sekaligus).",
    "marked_bad": "\"{name}\" ditandai tidak terdeteksi; berganti ke game lain.",
    "no_more_games": "Tidak ada game lain yang bisa dipakai untuk berganti.",
    "no_unplayed": "Tidak ada game yang belum pernah dibuka. Kamu bisa menghapus riwayat di tab Games played.",
    "only_n_left": "Hanya tersedia {count} game baru.",
    "variety_started": "Mode jumlah game dimulai: {total} game, masing-masing {duration}, {parallel} sekaligus.",
    "too_many_failures": "Beberapa game berturut-turut gagal dijalankan, jadi proses dihentikan. Lihat error di atas.",
    "variety_finished": "Mode jumlah game selesai! {done} selesai, {skipped} dilewati.",
    "switch_to_hours": "Berpindah otomatis ke mode jam.",
    "last_summary": "Mode jumlah game terakhir: {done} selesai, {skipped} dilewati.",
    "stopped_all": "Semua game tiruan dihentikan.",
    "user_closed": "Kamu menutup jendela \"{name}\", jadi game itu dibuang.",
    "crash_loop": "\"{name}\" terus keluar sendiri; dilewati.",
    "restarted": "\"{name}\" keluar sendiri dan dijalankan ulang.",
    "restart_failed": "Tidak bisa menjalankan ulang \"{name}\": {error}",
    "game_done": "Game ke-{count} selesai: {name}",
    "hours_stopped_empty": "Sudah tidak ada game tiruan yang berjalan, jadi mode jam dihentikan.",
    "auto_stop_set": "Mode jam akan berhenti otomatis setelah {time} lagi idle.",
    "auto_stop_off": "Berhenti otomatis dimatikan.",
    "auto_stopped": "Waktu {time} yang kamu atur sudah habis, jadi mode jam berhenti otomatis.",
    "no_new_games_fallback": "Tidak ada game baru, jadi memilih dari semua game.",
    "search_label": "Cari game:",
    "random_pick": "Pilih acak",
    "list_loading": "Memuat daftar game…",
    "picked": "Dipilih: {name} (file tiruan: {exe})",
    "picked_multi": "{count} dipilih: {names} (Ctrl/Shift-klik untuk memilih lebih banyak)",
    "search_count": "{count}{more} game cocok. Kalau kamu tidak memilih, salah satu dari ini dipakai secara acak.",
    "filter_label": "Tampilkan:",
    "filter_all": "Semua game",
    "filter_opened": "Pernah dibuka",
    "filter_unopened": "Belum pernah dibuka",
    "filter_new": "Game baru",
    "only_n_matched": "Hanya {count} game yang cocok dengan filter.",
    "no_match": "Tidak ada game yang cocok dengan filter. Coba ganti ke \"Semua game\".",
    "discord_checking": "Discord: memeriksa…",
    "discord_running": "Discord: ● berjalan",
    "discord_not_running": "Discord: ● tidak berjalan (game tiruan tidak akan dihitung)",
    "discord_unknown": "Discord: ● tidak diketahui",
    "runner_preparing": "Runner game tiruan: menyiapkan…",
    "runner_ready": "Runner game tiruan: ● siap",
    "runner_failed_short": "Runner game tiruan: ● gagal",
    "library_loading": "Daftar game: memuat…",
    "library_loaded": "Daftar game: {total:,} game di Discord, {usable:,} bisa disimulasikan",
    "library_failed_short": "Daftar game: ● gagal dimuat",
    "reload_list": "Muat ulang daftar",
    "stop_all": "Hentikan semua",
    "log_title": "Log",
    "status_idle": "Status: idle",
    "status_hours": "Status: mode jam ({count} berjalan) | sesi ini {time}",
    "status_variety": "Status: mode jumlah game ({done}/{total} selesai) | sesi ini {time}",
    "status_auto_stop": " | berhenti dalam {time}",
    "status_paused": " | Discord tidak berjalan, timer dijeda",
    "status_streaming": " | jendela stream terbuka",
    "total_idle": "Total idle oleh aplikasi ini: {hours:.1f} jam (hanya saat Discord berjalan)",
    "tab_hours": "Jam bermain",
    "tab_variety": "Jumlah game",
    "tab_stream": "Streaming",
    "tab_help": "Bantuan",
    "hours_intro": "Menjaga satu game tiruan tetap berjalan supaya Discord menambah jam bermainmu (UNSHAKEABLE → Eternal butuh 5.000 jam). Biarkan PC tetap menyala dan Discord terbuka.",
    "parallel_label": "Jalankan sekaligus (eksperimental):",
    "games_unit": "game",
    "minimize_windows": "Minimalkan jendela game tiruan",
    "hours_current_label": "Jam bermain saat ini di Discord:",
    "boot_start": "Buka aplikasi ini saat Windows dinyalakan",
    "auto_start": "Mulai mode jam saat aplikasi dibuka",
    "auto_stop_label": "Berhenti otomatis setelah",
    "auto_stop_unit": "jam idle (waktu saat Discord tertutup tidak dihitung)",
    "start_hours": "Mulai mode jam",
    "stop_hours": "Hentikan mode jam",
    "swap_game": "Tidak terdeteksi Discord? Ganti game",
    "swap_back": "◀ Game sebelumnya",
    "back_to": "Kembali ke game sebelumnya: {name}",
    "no_previous": "Tidak ada game sebelumnya untuk dikembalikan.",
    "switched_to": "Berganti ke: {name}",
    "game_already_running": "\"{name}\" sudah berjalan.",
    "tab_history": "Riwayat",
    "history_search": "Cari riwayat:",
    "history_sort": "Urutkan:",
    "sort_recent": "Terbaru",
    "sort_count": "Paling sering",
    "sort_time": "Paling lama",
    "sort_name": "Nama A–Z",
    "col_game": "Game",
    "col_last": "Terakhir dipakai",
    "col_count": "Kali",
    "col_time": "Total waktu",
    "history_use": "Pakai game ini",
    "history_clear": "Hapus riwayat",
    "history_summary": "{count} game, total {time}",
    "history_empty": "Belum ada riwayat.",
    "history_older": "(lama)",
    "confirm_clear_history": "Hapus semua riwayat ({count} game)?\nTanda \"pernah dibuka\" tidak terpengaruh.",
    "cleared_history": "Riwayat dihapus.",
    "history_pick_first": "Pilih sebuah game dari daftar dulu.",
    "history_not_in_list": "Game itu sudah tidak ada di daftar game saat ini.",
    "history_selected": "\"{name}\" dipilih. Klik \"Mulai mode jam\" untuk memakainya.",
    "running_list": "Berjalan: {names}",
    "hours_calc": "→ Berikutnya: {tier} ({need:,} jam), kurang {left:,} jam, sekitar {days:.1f} hari jika berjalan 24/7",
    "hours_max": "→ Kamu sudah di tingkat tertinggi, Eternal!",
    "variety_intro": "Berputar di antara game yang belum pernah dibuka aplikasi, beberapa menit untuk tiap game. MAVERICK 60 game → Polymath 80 → Universalist 100+.",
    "games_current_label": "Game yang dimainkan di Discord sekarang:",
    "games_target_label": "Target:",
    "games_buffer_label": "Game tambahan sebagai cadangan (sebagian mungkin tidak dihitung):",
    "minutes_label": "Menit per game:",
    "variety_parallel_label": "Game sekaligus (eksperimental):",
    "then_hours": "Setelah selesai, pindah otomatis ke mode jam (memakai pengaturan di tab Jam bermain)",
    "start_variety": "Mulai mode jumlah game",
    "stop_variety": "Hentikan mode jumlah game",
    "clear_played": "Hapus riwayat \"pernah dibuka\"",
    "tier_games": "{tier} ({count} game)",
    "games_max": "sudah di tingkat tertinggi",
    "variety_plan": "Akan menjalankan {total} game ({need} dibutuhkan + {buffer} cadangan), sekitar {duration}.\nTingkat berikutnya: {tiers}",
    "variety_plan_done": "Kamu sudah mencapai target. Tingkat berikutnya: {tiers}",
    "variety_part": "{name} (sisa {time})",
    "variety_info": "Sekarang: {parts}\n{done} selesai, {skipped} dilewati, {queued} antre | sisa sekitar {eta}",
    "played_count": "{count} game tercatat pernah dibuka (mode jumlah game tidak akan memilihnya lagi).",
    "stream_intro": "Jam \"streaming ke orang lain\" hanya dihitung saat ada orang yang benar-benar menonton; aplikasi ini tidak bisa memalsukan penonton.\n1. Pilih game lalu klik \"Buka jendela stream\".\n2. Di voice channel Discord, klik \"Share Your Screen\" dan pilih jendela itu.\n3. Minta teman, atau akun keduamu sendiri (misalnya di ponsel), masuk ke voice channel yang sama lalu membuka stream-nya.",
    "stream_current_label": "Jam streaming saat ini di Discord:",
    "stream_calc": "→ Berikutnya: {tier} ({need:,} jam), kurang {left:,} jam streaming dengan penonton",
    "stream_max": "→ Kamu sudah di tingkat tertinggi, Phenomenon!",
    "open_stream": "Buka jendela stream",
    "close_stream": "Tutup jendela stream",
    "stream_open_info": "Jendela stream terbuka: {name}",
    "stream_closed_info": "Jendela stream: tidak terbuka",
    "open_folder": "Buka folder data",
    "clear_bad": "Hapus daftar \"tidak terdeteksi\"",
    "delete_files": "Hapus semua file game tiruan",
    "help_text": "MEMULAI\n1. Buka aplikasi desktop Discord dan tetap masuk (login).\n2. Di tab \"Jam bermain\", klik \"Mulai mode jam\" (kalau kamu tidak memilih game, satu game dipilih secara acak).\n3. Tunggu sekitar 30 detik dan pastikan Discord mendeteksinya:\n   • status di bawah avatarmu menampilkan \"Playing <game>\", atau\n   • Discord Settings → Registered Games menampilkan game yang terdeteksi di bagian atas.\n4. Kalau terdeteksi, selesai. Kalau tidak, klik \"Tidak terdeteksi Discord? Ganti game\".\n\nTIGA BADGE\n• Jam bermain: selama game tiruan berjalan dan Discord terbuka, 1 jam idle dihitung 1 jam. Tidak bisa dipercepat.\n• Jumlah game: secara default tiap game berjalan 15 menit, lalu game berikutnya dimulai.\n  Setiap game yang dibuka aplikasi akan diingat, dan mode ini hanya memilih game yang belum pernah dibuka.\n• Menu \"Tampilkan\" di daftar game berpindah antara semua game, game yang pernah dibuka, game yang belum\n  pernah dibuka, dan game baru. Pilihan acak mengikuti pilihan itu.\n• Kamu bisa mencari di daftar game: huruf besar/kecil, aksen, dan tanda baca tidak berpengaruh, kamu bisa\n  memakai nama exe, dan salah ketik sedikit tetap ketemu.\n• \"Game sebelumnya\" kembali ke game yang baru saja diganti oleh \"Ganti game\". Tab Riwayat menampilkan\n  game yang pernah kamu pakai; klik dua kali salah satunya untuk berganti ke game itu.\n• Daftar game memperbarui dirinya setiap hari. Saat Discord menambah game, aplikasi memberi tahu kamu, dan\n  game baru ditandai ★ selama {days} hari.\n• Streaming: hanya dihitung saat ada orang yang benar-benar menonton. Aplikasi ini hanya menyediakan jendela untuk di-stream.\n\nBAIK UNTUK DIKETAHUI\n• Saat idle, aplikasi mencegah Windows tidur sendiri (layar tetap boleh mati).\n  Tidur manual, menutup layar laptop, atau mematikan PC akan menghentikannya.\n• Di tab Jam bermain, \"Berhenti otomatis setelah N jam idle\" menghentikan mode jam sendiri\n  saat waktunya habis. Waktu saat Discord tertutup tidak dihitung. Kalau kamu menyalakan atau mengubahnya saat\n  mode jam berjalan, hitung mundur dimulai dari saat itu.\n• Progres badge mungkin tidak langsung berubah; bisa butuh waktu (bahkan sehari).\n• Kalau badge tidak pernah naik, cek Discord Settings → Activity Privacy dan pastikan\n  berbagi aktivitas yang terdeteksi dinyalakan.\n• Discord bisa mengubah cara deteksi kapan saja, jadi tidak ada jaminan waktunya dihitung.\n• Ini bisa melanggar Ketentuan Layanan Discord. Dalam kasus terburuk badge-mu bisa direset\n  atau akunmu terkena tindakan. Gunakan dengan risikomu sendiri.\n• Menutup aplikasi ini menghentikan semua game tiruan.\n\nAPA ITU \"GAME TIRUAN\"?\nSaat pertama dijalankan, aplikasi memakai compiler C# bawaan Windows (csc.exe) untuk membuat program\njendela yang sangat kecil, lalu menyalinnya dengan nama executable sebuah game (misalnya xxx.exe) dan menjalankannya.\nDiscord melihat program dengan nama itu dan mengira kamu sedang memainkan game tersebut. File-file ini bukan\ngame sungguhan, tidak pernah online, dan bisa dihapus kapan saja.\nLokasi: {data_dir}\n\nEKSPERIMENTAL: MENJALANKAN BEBERAPA SEKALIGUS\nMenjalankan beberapa game tiruan pada waktu yang sama. Kalau Discord menghitung waktu tiap game secara terpisah, jam\nbertambah lebih cepat; bisa juga hanya dihitung sekali. Coba 2-3 game selama sehari, lihat apakah jam badge-mu\nnaik lebih banyak dari biasanya, lalu putuskan.\n",
    "started_app": "{app} v{version} dimulai. Folder data: {folder}",
    "language_changed": "Antarmuka diganti ke Bahasa Indonesia.",
    "error_occurred": "Terjadi error: {error}",
    "error_dialog": "Terjadi error:\n{error}\n\nDetailnya ditulis ke: {path}",
    "event_error": "Error saat memproses sebuah event: {error}",
    "internal_error": "Error internal: {error}",
    "runner_failed": "Tidak bisa menyiapkan runner game tiruan:\n\n{error}",
    "runner_failed_log": "Tidak bisa menyiapkan runner game tiruan: {error}",
    "library_ready_log": "Daftar game dimuat: {count:,} game bisa disimulasikan.",
    "library_failed_log": "Gagal memuat daftar game: {error}",
    "list_auto_refresh": "Daftar game sudah lebih dari sehari, jadi diunduh ulang.",
    "new_games_log": "Discord menambahkan {count} game baru yang bisa di-idle: {names}",
    "new_games_dialog": "Discord menambahkan {count} game baru yang bisa di-idle:\n\n{names}\n\nGame baru ditandai ★ di daftar selama {days} hari.\nTampilkan hanya game baru di daftar Jam bermain?",
    "and_more": "…dan {count} lagi",
    "auto_starting": "Memulai mode jam secara otomatis (sesuai pengaturan).",
    "stream_window_closed": "Jendela stream ditutup.",
    "runner_not_ready": "Runner game tiruan masih disiapkan. Tunggu beberapa detik.",
    "library_not_ready": "Daftar game masih dimuat. Mohon tunggu.",
    "open_discord": "Buka Discord",
    "discord_launching": "Membuka Discord…",
    "discord_launch_failed": "Tidak bisa membuka Discord: {error}",
    "discord_not_installed": "Aplikasi desktop Discord sepertinya belum terpasang.\nBuka halaman unduhan Discord?",
    "ask_launch_discord": "Discord tidak berjalan, jadi game tiruan tidak akan dihitung.\nBukakan Discord untukmu?\n\nYa: buka Discord lalu mulai\nTidak: mulai saja\nBatal: jangan mulai dulu",
    "ask_open_discord_now": "Buka Discord sekarang?",
    "check_fix": "Periksa & perbaiki",
    "checking": "Memeriksa dan memperbaiki…",
    "check_title": "Hasil pemeriksaan",
    "check_all_ok": "Semuanya terlihat baik!",
    "chk_app": "Aplikasi: {detail}",
    "chk_app_exe": "Versi EXE (tidak perlu Python terpisah)",
    "chk_app_py": "Python {version}, tkinter OK",
    "chk_folder_ok": "Folder data bisa ditulisi",
    "chk_folder_fail": "Tidak bisa menulis ke folder data: {error}",
    "chk_runner_ok": "Runner game tiruan OK",
    "chk_runner_fixed": "Runner game tiruan hilang dan sudah dibuat ulang",
    "chk_runner_fail": "Tidak bisa membuat runner game tiruan: {error}",
    "chk_launch_ok": "Uji coba menjalankan game tiruan berhasil (tidak diblokir antivirus)",
    "chk_launch_fail": "Uji coba menjalankan game tiruan gagal: {error}",
    "chk_list_ok": "Daftar game OK ({count:,} game)",
    "chk_list_fixed": "Daftar game belum dimuat; sudah diunduh ulang ({count:,} game)",
    "chk_list_fail": "Tidak bisa memuat daftar game: {error}",
    "chk_discord_running": "Discord berjalan",
    "chk_discord_closed": "Discord terpasang tetapi tidak berjalan",
    "chk_discord_missing": "Aplikasi desktop Discord tidak ditemukan",
    "chk_discord_unknown": "Tidak bisa memastikan apakah Discord berjalan",
    "self_test_title": "Uji mandiri",
    "confirm_no_discord": "Discord sepertinya tidak berjalan, jadi game tiruan tidak akan dihitung.\n(Timer dijeda saat Discord tertutup.)\n\nTetap mulai?",
    "confirm_stop_variety": "Mode jumlah game sedang berjalan. Hentikan dan pindah ke mode jam?",
    "start_hours_first": "Klik \"Mulai mode jam\" dulu.",
    "target_reached": "Kamu sudah mencapai target. Naikkan target untuk melanjutkan.",
    "confirm_stop_hours": "Mode jam sedang berjalan. Hentikan dan pindah ke mode jumlah game?\n(Jam tetap bertambah selama mode jumlah game.)",
    "no_played": "Belum ada riwayat \"pernah dibuka\".",
    "confirm_clear_played": "Hapus riwayat \"pernah dibuka\" untuk {count} game?\nMode jumlah game mungkin memilihnya lagi setelah ini.",
    "cleared_played": "Riwayat \"pernah dibuka\" dihapus.",
    "bad_empty": "Daftar \"tidak terdeteksi\" kosong.",
    "confirm_clear_bad": "Hapus {count} game dari daftar \"tidak terdeteksi\"?",
    "cleared_bad": "Daftar \"tidak terdeteksi\" dihapus.",
    "stream_already_open": "Jendela stream sudah terbuka.",
    "stream_open_failed": "Tidak bisa membuka jendela stream: {error}",
    "stream_opened": "Jendela stream dibuka: {name}. Di voice channel Discord, klik \"Share Your Screen\" dan pilih jendela ini.",
    "stream_closed_log": "Jendela stream ditutup.",
    "boot_on": "Aplikasi sekarang akan terbuka saat Windows dinyalakan.",
    "boot_off": "Aplikasi tidak akan lagi terbuka saat Windows dinyalakan.",
    "setting_failed": "Tidak bisa mengubah pengaturan: {error}",
    "suggest_auto_start": "Nyalakan juga \"Mulai mode jam saat aplikasi dibuka\"?\nDengan begitu idle berlanjut sendiri setelah PC dinyalakan ulang.",
    "stop_first": "Klik \"Hentikan semua\" dulu.",
    "confirm_delete_files": "Hapus semua file game tiruan?\n(File itu dibuat ulang otomatis di lain waktu.)",
    "deleted_files": "Semua file game tiruan dihapus.",
    "confirm_close": "Idle masih berjalan. Menutup aplikasi akan menghentikan semua game tiruan.\nTetap tutup?",
    "tab_credits": "Kredit",
    "credits_about": "{app} adalah fork dari Discord Badge Idler karya {original} (Lisensi MIT), dikembangkan dan dirawat oleh {author}.\n\nDitambahkan: antarmuka Bahasa Indonesia, pemeriksaan pembaruan, riwayat, pencarian yang lebih pintar, kembali ke game sebelumnya, dan perbaikan tata letak untuk layar pendek.\n\nTerima kasih kepada {original} yang telah membuka kode proyek aslinya.",
    "btn_discord_server": "Gabung server Discord",
    "btn_website": "Website",
    "btn_original": "Proyek asli (GitHub)",
    "btn_project_page": "Proyek ini (GitHub)",
    "updates_heading": "Pembaruan",
    "btn_check_update": "Periksa pembaruan",
    "check_update_on_start": "Periksa pembaruan saat aplikasi dibuka (maksimal sekali sehari)",
    "btn_update_download": "Unduh pembaruan",
    "update_checking": "Memeriksa pembaruan…",
    "update_available": "Versi baru tersedia: v{latest} (kamu memakai v{current})",
    "update_current": "Kamu sudah memakai versi terbaru (v{current})",
    "update_none": "Belum ada rilis yang dipublikasikan.",
    "update_failed": "Gagal memeriksa pembaruan: {error}",
    "update_not_configured": "Sumber pembaruan belum diatur (GITHUB_REPO di dalam kode).",
    "update_chip": "Versi baru v{latest}",
    "update_log": "Versi v{latest} tersedia (kamu memakai v{current}).",
    "ask_open_update": "Versi v{latest} tersedia (kamu memakai v{current}).\nBuka halaman unduhan?",
}

_current_language = "en"


# ID: Menentukan bahasa awal dari bahasa tampilan Windows (zh/id, selain itu en).
# BADGE_IDLER_LANG hanya override untuk pengujian; bila API Windows gagal,
# nama locale dipakai sebagai cadangan supaya aplikasi tetap bisa dibuka.
def detect_language() -> str:
    """依照 Windows 的顯示語言決定：中文 → zh、印尼文 → id，其他 → en。"""
    forced = os.environ.get("BADGE_IDLER_LANG")      # 測試用
    if forced in LANGUAGES:
        return forced
    if os.name == "nt":
        try:
            lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            primary = lang_id & 0x3FF
            return "zh" if primary == 0x04 else "id" if primary == 0x21 else "en"     # 0x04 = 中文、0x21 = 印尼文
        except Exception:
            pass
    try:
        import locale
        name = (locale.getlocale()[0] or "").lower()
    except Exception:
        name = ""
    return "zh" if name.startswith(("zh", "chinese")) else "id" if name.startswith(("id", "indonesian")) else "en"


# Mengubah pilihan bahasa di pengaturan menjadi bahasa yang benar-benar dipakai.
# Pilihan zh/en/id dipakai apa adanya, sedangkan auto atau nilai tak dikenal
# diteruskan ke detect_language() supaya mengikuti bahasa Windows/locale.
def resolve_language(choice: str) -> str:
    """設定值（auto / zh / en / id）→ 實際使用的語言。"""
    return choice if choice in LANGUAGES else detect_language()


def set_language(code: str) -> None:
    global _current_language
    _current_language = code if code in LANGUAGES else "en"


def current_language() -> str:
    return _current_language


# ID: Mengambil teks antarmuka sesuai bahasa aktif. Teks Indonesia yang belum
# ada di STRINGS_ID jatuh ke bahasa Inggris, dan placeholder seperti {name}
# hanya diisi bila pemanggil memberi values, jadi teks polos tidak error.
def t(key: str, **values) -> str:
    """取得目前語言的文字。t("now_playing", name="Minecraft") → 「開始假裝在玩：Minecraft」"""
    zh, en = STRINGS[key]
    if _current_language == "zh":
        text = zh
    elif _current_language == "id":
        text = STRINGS_ID.get(key, en)
    else:
        text = en
    return text.format(**values) if values else text


set_language(detect_language())


# ============================================================================
# 小工具
# ============================================================================

# Mengubah teks versi seperti "v1.8" menjadi tuple angka (1, 8) agar bisa
# dibandingkan per bagian; teks yang tidak diawali pola versi menghasilkan None,
# sehingga pemanggil dapat memperlakukannya sebagai versi tidak dikenal.
def parse_version(text):
    """"v1.8" → (1, 8)；看不懂就回傳 None。"""
    match = re.match(r"\s*[vV]?(\d+(?:\.\d+)*)", str(text))
    return tuple(int(part) for part in match.group(1).split(".")) if match else None


# ID: Membandingkan versi sebagai tuple angka, bukan teks, supaya 1.10 lebih
# baru dari 1.9. Kekurangan bagian versi diisi 0 sehingga 1.8 sama dengan
# 1.8.0; versi yang tidak terbaca dianggap tidak lebih baru.
def is_newer(latest, current) -> bool:
    """latest 是不是比 current 新（1.8 和 1.8.0 視為相同）。"""
    a, b = parse_version(latest), parse_version(current)
    if a is None or b is None:
        return False
    size = max(len(a), len(b))
    return a + (0,) * (size - len(a)) > b + (0,) * (size - len(b))


# Memastikan GITHUB_REPO sudah berbentuk pemilik/repo yang valid sebelum cek update.
# Placeholder YOUR_GITHUB_USERNAME dianggap belum diatur, jadi aplikasi tidak
# mencoba menghubungi repo contoh yang memang tidak ada.
def update_source_configured() -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", GITHUB_REPO)) and "YOUR_GITHUB_USERNAME" not in GITHUB_REPO


class UpdateNotFound(Exception):
    """這個倉庫還沒有發佈任何版本（或倉庫不存在）。"""


# ID: Memeriksa rilis terbaru lewat API GitHub dan mengembalikan tag + URL
# halaman unduh. Respons 404 diubah jadi UpdateNotFound, tag/URL divalidasi,
# dan URL yang mencurigakan diganti halaman rilis resmi repo tersebut.
def fetch_latest_release(repo: str, timeout: float = 10, opener=None):
    """向 GitHub 查詢最新發佈的版本，回傳 (版本標籤, 下載頁面網址)。只會連到 api.github.com。"""
    opener = opener or urllib.request.urlopen
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/releases/latest",
        headers={"User-Agent": f"BadgeIdler-Extra/{VERSION}", "Accept": "application/vnd.github+json"})
    try:
        with opener(request, timeout=timeout) as response:
            data = json.loads(response.read(1_000_000).decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise UpdateNotFound() from exc
        raise
    tag = data.get("tag_name") if isinstance(data, dict) else None
    if not isinstance(tag, str) or parse_version(tag) is None:
        raise ValueError("unexpected response")
    url = data.get("html_url")
    if not (isinstance(url, str) and url.lower().startswith(f"https://github.com/{repo}/".lower())):
        url = f"https://github.com/{repo}/releases/latest"
    return tag.strip()[:40], url


# Mengubah kegagalan cek update menjadi teks singkat yang aman ditampilkan.
# Error HTTP cukup ditampilkan kodenya, error jaringan alasannya, dan teks
# dibatasi 150 karakter supaya pesan panjang tidak memenuhi antarmuka/log.
def describe_update_error(exc) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    if isinstance(exc, urllib.error.URLError):
        return str(exc.reason)[:150]
    return (str(exc) or exc.__class__.__name__)[:150]


# Membuka tautan di browser bawaan, tetapi hanya untuk URL https.
# Pembatasan ini mencegah URL dari data luar menjalankan skema lain, dan
# kegagalan membuka browser diabaikan supaya aplikasi tetap berjalan.
def open_url(url: str) -> None:
    """用預設瀏覽器開網頁（只開 https 網址）。"""
    if isinstance(url, str) and url.startswith("https://"):
        try:
            webbrowser.open(url)
        except Exception:
            pass


# Memformat durasi detik menjadi jam:menit:detik dengan dua digit per bagian.
# Nilai negatif dianggap nol dan pecahan detik dibuang, cocok untuk timer
# berjalan yang cukup ditampilkan sampai ketelitian detik.
def fmt_duration(seconds: float) -> str:
    """秒數 → 時:分:秒"""
    seconds = max(0, int(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


# ID: Mengubah detik jadi teks jam/menit untuk tampilan. Detik dibulatkan ke
# atas ke menit terdekat supaya sisa waktu tidak terlihat lebih singkat dari
# aslinya, lalu bagian jam atau menit yang nol tidak ditampilkan.
def fmt_hours_minutes(seconds: float) -> str:
    """秒數 → 「3 小時 20 分」/ "3 h 20 min" """
    total_minutes = int(math.ceil(max(0.0, seconds) / 60))
    hours, minutes = divmod(total_minutes, 60)
    if hours and minutes:
        return t("dur_hm", h=hours, m=minutes)
    if hours:
        return t("dur_h", h=hours)
    return t("dur_m", m=minutes)


# Mencari tier pertama yang ambangnya belum tercapai dari daftar tiers,
# mengembalikan pasangan (nama, ambang) untuk ditampilkan sebagai target
# berikutnya; None berarti value sudah mencapai tier tertinggi.
def next_tier(value: int, tiers):
    """回傳下一個還沒達到的等級 (名稱, 門檻)；已經最高級回傳 None。"""
    for name, need in tiers:
        if value < need:
            return name, need
    return None


# Menambahkan satu baris ke log.txt di folder data, diawali tanggal hari ini.
# Folder dibuat bila belum ada, dan kegagalan menulis (OSError) diabaikan agar
# pencatatan log tidak pernah menghentikan program utama.
def write_log_file(line: str) -> None:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d ") + line + "\n")
    except OSError:
        pass


# Mengganti log.txt menjadi log.old.txt bila ukurannya melewati 1 MB,
# supaya file log tidak tumbuh tanpa batas. Kegagalan file diabaikan
# karena rotasi log tidak boleh menghentikan aplikasi.
def rotate_log() -> None:
    """紀錄檔超過 1MB 就換一個新的。"""
    try:
        if LOG_FILE.exists() and LOG_FILE.stat().st_size > 1_000_000:
            os.replace(LOG_FILE, LOG_FILE.with_name("log.old.txt"))
    except OSError:
        pass


# Mendekode output konsol Windows dengan encoding OEM lebih dulu, lalu
# UTF-8, karena output perintah Windows sering bukan UTF-8. Latin-1 jadi
# cadangan terakhir bila encoding itu tidak tersedia di sistem.
def decode_console(data: bytes) -> str:
    """Windows 命令輸出的編碼是「OEM 字碼頁」（台灣是 cp950）。"""
    for encoding in ("oem", "utf-8"):
        try:
            return data.decode(encoding, errors="replace")
        except LookupError:      # 非 Windows 沒有 "oem" 這個編碼
            continue
    return data.decode("latin-1")


# Menyimpan detail crash ke crash_log.txt dengan penanda waktu, untuk diagnosis
# setelah program tertutup. Kegagalan menulis diabaikan, tetapi path file tetap
# dikembalikan ke pemanggil.
def write_crash_log(details: str) -> Path:
    path = DATA_DIR / "crash_log.txt"
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(time.strftime("==== %Y-%m-%d %H:%M:%S ====\n") + details + "\n")
    except OSError:
        pass
    return path


# Menampilkan error lewat MessageBox Windows tanpa bergantung pada tkinter,
# supaya tetap terlihat saat tkinter rusak atau exe tidak punya jendela konsol.
# Di luar Windows, atau bila MessageBox gagal, pesan ditulis ke stderr.
def show_native_error(title: str, message: str) -> None:
    """不靠 tkinter 跳出錯誤視窗（tkinter 壞掉、或 exe 沒有黑色視窗時也看得到）。"""
    if os.name == "nt":
        try:
            ctypes.windll.user32.MessageBoxW(None, message, title, 0x10)
            return
        except Exception:
            pass
    if sys.stderr is not None:
        sys.stderr.write(message + "\n")


# Mencari file pendamping (misalnya ikon) di folder program, lalu di folder
# sementara PyInstaller (_MEIPASS) untuk versi exe. Mengembalikan path pertama
# yang benar-benar ada sebagai file, atau None bila tidak ditemukan.
def bundled_file(name: str):
    """exe 版會把檔案包在程式裡，這裡找出它解開後的位置；找不到回傳 None。"""
    folders = [Path(__file__).resolve().parent]
    if getattr(sys, "_MEIPASS", None):
        folders.append(Path(sys._MEIPASS))
    for folder in folders:
        path = folder / name
        if path.is_file():
            return path
    return None


# Mengembalikan path exe program ini untuk keperluan autostart. Versi beku
# PyInstaller memakai sys.executable, versi Nuitka memakai argv0 aslinya, dan
# menjalankan dari source memakai path absolut argumen pertama.
def app_executable() -> str:
    """exe 版的 exe 檔路徑。"""
    if getattr(sys, "frozen", False):                  # PyInstaller
        return sys.executable
    compiled = globals().get("__compiled__")           # Nuitka
    original = getattr(compiled, "original_argv0", None)
    return os.path.abspath(original or sys.argv[0])


# ============================================================================
# 遊戲清單
# ============================================================================

# Menormalkan teks untuk pencarian: huruf kecil, aksen dibuang, dan tanda baca
# diganti spasi, supaya "Pokémon" tetap ketemu saat dicari "pokemon".
# Huruf non-Latin seperti CJK dipertahankan apa adanya.
def fold_text(text) -> str:
    """搜尋用：轉小寫、去掉重音符號、標點換成空白。CJK 等非拉丁文字原樣保留。"""
    text = unicodedata.normalize("NFKD", str(text).lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^0-9a-z\u0080-\U0010ffff]+", " ", text).strip()


class Game:
    """清單裡的一款遊戲。exe 是小寫、用 / 分隔的路徑，例如 "bin/game.exe"。"""
    __slots__ = ("id", "name", "exe")

    def __init__(self, app_id: str, name: str, exe: str):
        self.id = app_id
        self.name = name
        self.exe = exe

    def __repr__(self) -> str:
        return f"Game({self.id!r}, {self.name!r}, {self.exe!r})"


_ID_RE = re.compile(r"\d{5,25}")
_BAD_PATH_CHARS = set('<>:"|?*')
_RESERVED_NAMES = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)}


# Membersihkan nama exe dari daftar game jadi huruf kecil dengan pemisah "/".
# Mengembalikan None untuk nama yang tidak aman dibuat file palsunya, misalnya
# path absolut, "..", karakter terlarang Windows, atau nama cadangan CON/NUL.
def normalize_exe_name(raw):
    """把清單裡的 exe 名稱整理成小寫、用 / 分隔。不安全或不適合模擬的回傳 None。"""
    if not isinstance(raw, str):
        return None
    name = raw.replace("\\", "/").lower()
    if not name or name.startswith(">") or name.startswith("/"):
        return None                       # ">" 開頭代表要完整路徑比對，不適合用假程式模擬
    if len(name) > 120 or not name.endswith(".exe"):
        return None
    if any(ch in _BAD_PATH_CHARS or ord(ch) < 32 for ch in name):
        return None
    for part in name.split("/"):
        if part in ("", ".", ".."):       # 防止路徑跑到資料夾外面
            return None
        if part != part.strip() or part.endswith("."):
            return None                   # Windows 會自動刪掉結尾的空白和句點，會對不上
        if part.split(".")[0] in _RESERVED_NAMES:
            return None                   # CON、NUL 這類是 Windows 保留名稱
    return name


# Membuat kunci pembanding dari nama exe untuk mendeteksi tabrakan antar-game:
# hanya nama file-nya yang dipakai, dan penanda 64-bit seperti "_64"/"x64"
# dibuang supaya versi 32/64-bit dari game yang sama dianggap satu.
def match_key(raw):
    """判斷「exe 檔名會不會和別的遊戲撞名」用的 key。"""
    if not isinstance(raw, str):
        return None
    base = raw.strip().replace("\\", "/").lower().lstrip(">").rsplit("/", 1)[-1]
    for token in ("_64", ".x64", "x64", "64"):
        base = base.replace(token, "")
    return base or None


# Memilih exe Windows pertama dari data sebuah game yang bisa disimulasikan:
# bukan launcher dan tidak butuh argumen tambahan, lalu namanya divalidasi
# lewat normalize_exe_name. Mengembalikan None bila tidak ada yang cocok.
def pick_windows_exe(app: dict):
    """從一款遊戲的資料裡挑出可以模擬的 Windows 執行檔名稱。"""
    for entry in app.get("executables") or []:
        if not isinstance(entry, dict):
            continue
        if entry.get("os") != "win32" or entry.get("is_launcher") or entry.get("arguments"):
            continue                      # 只要 Windows 版、不是啟動器、不需要額外參數的
        name = normalize_exe_name(entry.get("name"))
        if name:
            return name
    return None


# Membersihkan nama game dari daftar Discord sebelum ditampilkan dan disimpan.
# Karakter tak tercetak (baris baru, tab) jadi spasi, spasi beruntun dirapikan,
# lalu nama dipotong 80 karakter; nama yang kosong diganti "Unknown".
def clean_game_name(raw) -> str:
    text = "".join(ch if ch.isprintable() else " " for ch in str(raw))   # 換行、Tab 等換成空白
    text = re.sub(r"\s+", " ", text).strip()
    return text[:80] or "Unknown"


class GameLibrary:
    """整理好、可以拿來模擬的遊戲清單。"""

    # Menyimpan daftar game yang sudah lolos saringan dalam urutan nama A-Z,
    # supaya tampilan dan pencarian selalu rapi; by_id memudahkan mencari game
    # dari ID-nya, lalu indeks pencarian dibangun; source diisi pemanggil nanti.
    def __init__(self, games, total_apps: int):
        self.games = sorted(games, key=lambda g: g.name.lower())
        self.by_id = {g.id: g for g in self.games}
        self.total_apps = total_apps
        self._build_index()
        self.source = ""                  # 清單是從哪個網址來的（用來判斷是不是 Discord 官方清單）

    # Mengubah daftar mentah Discord jadi GameLibrary yang aman dipakai:
    # ID ganda/tidak valid, nama kosong, exe yang dipakai game lain (risiko
    # salah dikenali Discord), dan path Windows terlalu panjang dibuang.
    @classmethod
    def from_raw(cls, raw, games_dir=None, max_path: int = 240) -> GameLibrary:
        if not isinstance(raw, list):
            raise ValueError(t("list_format_bad"))
        apps = [a for a in raw if isinstance(a, dict)]

        # 1) 統計每個 exe 檔名被幾款遊戲用到。撞名的不要用，不然 Discord 可能認成別款。
        key_count = {}
        for app in apps:
            keys = set()
            for entry in app.get("executables") or []:
                if isinstance(entry, dict):
                    key = match_key(entry.get("name"))
                    if key:
                        keys.add(key)
            for key in keys:
                key_count[key] = key_count.get(key, 0) + 1

        # 2) 挑出安全、名稱唯一、路徑不會太長的遊戲
        prefix_len = len(str(games_dir)) if games_dir else 0
        games, seen = [], set()
        for app in apps:
            app_id = str(app.get("id", ""))
            name = app.get("name")
            if not _ID_RE.fullmatch(app_id) or app_id in seen:
                continue
            if not isinstance(name, str) or not name.strip():
                continue
            exe = pick_windows_exe(app)
            if not exe or key_count.get(match_key(exe), 0) != 1:
                continue
            if prefix_len and prefix_len + len(app_id) + len(exe) + 2 > max_path:
                continue                  # Windows 路徑太長會出錯
            seen.add(app_id)
            games.append(Game(app_id, clean_game_name(name), exe))
        return cls(games, len(apps))

    # Menyiapkan teks pembanding pencarian sekali saja untuk tiap game: nama
    # ternormalisasi, nama tanpa spasi, dan nama file exe-nya. Dengan begitu
    # search() tidak perlu menormalisasi ulang ribuan nama di tiap ketikan.
    def _build_index(self) -> None:
        """替每款遊戲先算好比對用的文字（只做一次）：名稱、去空白的名稱、exe 檔名。"""
        self._index = []
        for game in self.games:
            name = fold_text(game.name)
            exe = fold_text(game.exe.rsplit("/", 1)[-1])
            self._index.append((game, name, name.replace(" ", ""), exe))

    # Mencari game dari teks pengguna, tanpa peduli huruf besar/kecil, aksen,
    # tanda baca, atau spasi; bisa juga lewat nama exe dan ID. Hasil diurutkan
    # dari yang paling mirip; bila kosong, ejaan meleset dicoba dicocokkan samar.
    def search(self, text: str, limit: int = 300, keep=None):
        """搜尋遊戲。不分大小寫、重音符號，標點和空白不影響（"counter strike" 找得到 "Counter-Strike"）。
        也可以用 exe 檔名或遊戲 ID 搜尋。排序：完全相同 > 開頭符合 > 每個字都是某個單字的開頭 >
        去掉空白後包含 > 每個字都包含 > exe 檔名 / ID。找不到時才用模糊比對補上拼錯的字。
        keep(game) 回傳 False 的會被排除。"""
        query = fold_text(text)
        if not query:
            out = []
            for game, *_rest in self._index:
                if keep is not None and not keep(game):
                    continue
                out.append(game)
                if len(out) >= limit:
                    break
            return out
        tokens = query.split()
        compact = query.replace(" ", "")
        scored = []
        for game, name, compact_name, exe in self._index:
            if keep is not None and not keep(game):
                continue
            if name == query:
                score = 0
            elif name.startswith(query):
                score = 1
            else:
                words = name.split()
                if all(any(w.startswith(tok) for w in words) for tok in tokens):
                    score = 2
                elif compact in compact_name:
                    score = 3
                elif all(tok in name for tok in tokens):
                    score = 4
                elif compact in exe or (len(compact) >= 4 and compact.isdigit() and game.id.startswith(compact)):
                    score = 5
                else:
                    continue
            scored.append((score, game))
        scored.sort(key=lambda item: item[0])          # 穩定排序：同分的維持名稱順序
        results = [game for _score, game in scored[:limit]]
        if not results and len(compact) >= 4:
            candidates = {}
            for game, name, _compact, _exe in self._index:
                if keep is None or keep(game):
                    candidates.setdefault(name, []).append(game)
            for match in difflib.get_close_matches(query, list(candidates), n=20, cutoff=0.6):
                results.extend(candidates[match])
            results = results[:limit]
        return results

    # Ambil sejumlah game secara acak tanpa pengulangan, melewati ID di exclude.
    # Jumlah yang diminta dibatasi antara nol dan isi pool, jadi meminta lebih
    # banyak daripada game yang tersedia tidak membuat random.sample error.
    def pick_random(self, count: int, exclude=()):
        """隨機挑 count 款（不重複、排除 exclude 裡的遊戲 ID）。"""
        exclude = set(exclude)
        pool = [g for g in self.games if g.id not in exclude]
        return random.sample(pool, min(max(0, int(count)), len(pool)))


# Unduh daftar game mentah dari URL dan kembalikan isinya sebagai bytes.
# Header User-Agent browser dan Accept JSON dipakai supaya sumber daftar
# mau melayani permintaan; parsing dan validasi dilakukan pemanggilnya.
def download_list(url: str, timeout: float = 60) -> bytes:
    request = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
        "Accept": "application/json",
    })
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


# Catat URL asal cache daftar beserta ukuran dan waktu ubah file cache.
# Pasangan ukuran dan mtime ini jadi sidik jari: kalau cache diganti program
# lain, catatannya tidak cocok lagi. Kegagalan menulis catatan diabaikan.
def remember_list_source(url: str) -> None:
    """記下快取清單是從哪個網址下載的，連同快取檔的大小和修改時間（快取被別的程式改過就對不上）。"""
    try:
        info = CACHE_FILE.stat()
        SOURCE_FILE.write_text(json.dumps({"url": url, "size": info.st_size, "mtime_ns": info.st_mtime_ns}),
                               encoding="utf-8")
    except OSError:
        pass


# Kembalikan URL asal cache hanya bila ukuran dan mtime cache masih sama
# persis dengan catatan remember_list_source. Cache yang diganti, catatan
# rusak, atau URL bukan teks menghasilkan string kosong.
def cached_list_source() -> str:
    """快取清單的來源網址。快取被別的程式（例如舊版）換過、或紀錄壞掉時回傳空字串。"""
    try:
        data = json.loads(SOURCE_FILE.read_text(encoding="utf-8"))
        info = CACHE_FILE.stat()
        if data.get("size") == info.st_size and data.get("mtime_ns") == info.st_mtime_ns:
            url = data.get("url")
            return url if isinstance(url, str) else ""
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return ""


# Muat GameLibrary: unduh ulang bila cache kedaluwarsa atau dipaksa, coba
# tiap sumber sampai valid, dan bila semua gagal pakai cache lama. Tanpa
# cache atau tanpa game yang bisa dipakai, lempar RuntimeError.
def load_library(force_download: bool = False, log=print) -> GameLibrary:
    """讀取遊戲清單：太舊或強制更新就重新下載，下載失敗就用之前存的。"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    raw, source = None, ""
    fresh = CACHE_FILE.exists() and time.time() - CACHE_FILE.stat().st_mtime < LIST_MAX_AGE
    if force_download or not fresh:
        for url in DETECTABLE_SOURCES:
            try:
                log(t("dl_list", url=url))
                data = download_list(url)
                parsed = json.loads(data.decode("utf-8"))
                if not isinstance(parsed, list) or len(parsed) < 100:
                    raise ValueError(t("list_invalid"))
                temp = CACHE_FILE.with_suffix(".tmp")
                temp.write_bytes(data)
                os.replace(temp, CACHE_FILE)
                remember_list_source(url)
                raw, source = parsed, url
                break
            except Exception as exc:      # 網路錯誤、格式錯誤都換下一個來源
                log(t("dl_failed", error=exc))
    if raw is None:
        if not CACHE_FILE.exists():
            raise RuntimeError(t("dl_no_cache"))
        if force_download or not fresh:
            log(t("using_cache"))
        raw = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        source = cached_list_source()
    library = GameLibrary.from_raw(raw, GAMES_DIR)
    library.source = source
    if not library.games:
        raise RuntimeError(t("no_usable_games"))
    return library


_known_lock = threading.Lock()


# Bandingkan daftar resmi Discord dengan ID yang pernah dilihat untuk menemukan game baru.
# Pertama kali atau saat aturan seleksi berubah, daftar saat ini hanya dicatat tanpa notifikasi.
# ID lama tetap disimpan agar game yang sempat hilang lalu kembali tidak dilaporkan lagi.
def find_new_games(library, path=None) -> list:
    """跟之前看過的遊戲比對，找出 Discord 新增的遊戲（回傳 Game 清單）。

    只拿 Discord 官方清單來比（備用來源的清單比較舊，比了會誤報）。
    第一次使用、或挑選規則改過時，只把目前的遊戲記下來，不算新遊戲。
    """
    if library.source != DETECTABLE_SOURCES[0]:
        return []
    path = KNOWN_FILE if path is None else path
    with _known_lock:                     # 兩個背景工作同時比對時，才不會重複通知
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            text = None                   # 第一次使用
        except ValueError:
            text = ""                     # 不是正常的文字檔 → 當成壞掉
        except OSError:
            return []                     # 暫時讀不到（例如被防毒鎖住）→ 這次先不比，下次再說
        known = set()
        if text:
            try:
                data = json.loads(text)
                ids = data.get("ids")
                if data.get("rules") == GAME_RULES_VERSION and isinstance(ids, list):
                    known = {str(x) for x in ids}
            except (ValueError, TypeError, AttributeError):
                pass                      # 壞掉或規則改過 → 重新記錄，這次不通知
        current = {g.id for g in library.games}
        new_games = [g for g in library.games if g.id not in known] if known else []
        if not current <= known:          # 記下來的是「看過的全部」，Discord 暫時拿掉的遊戲回來也不會再通知
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                temp = path.with_suffix(".tmp")
                temp.write_text(json.dumps({"rules": GAME_RULES_VERSION, "ids": sorted(known | current)}),
                                encoding="utf-8")
                os.replace(temp, path)
            except OSError:
                return []                 # 記不下來就先不通知，免得之後每次都通知同一批
        return new_games


# ============================================================================
# 假遊戲執行器（C# 小程式，第一次執行時自動用 Windows 內建的 csc.exe 編譯）
# ============================================================================

RUNNER_SOURCE = r"""// BadgeIdler-Extra - dummy game window
// Compiled automatically by badge_idler_extra.py (C# 5 / .NET Framework 4)
using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace BadgeIdler
{
    public class RunnerForm : Form
    {
        private readonly string gameTitle;
        private readonly string hintText;
        private readonly bool streamMode;
        private readonly DateTime startTime;
        private readonly System.Windows.Forms.Timer timer;
        private readonly Font titleFont;
        private readonly Font clockFont;
        private readonly Font hintFont;
        private readonly bool startMinimized;

        public bool ClosedByUser { get; private set; }

        [System.Runtime.InteropServices.DllImport("user32.dll", EntryPoint = "ShowWindow")]
        private static extern bool NativeShowWindow(IntPtr hWnd, int nCmdShow);

        public RunnerForm(string gameTitle, string hintText, int slot, bool streamMode, bool minimized)
        {
            this.gameTitle = gameTitle;
            this.hintText = hintText;
            this.streamMode = streamMode;
            this.startMinimized = minimized;
            this.startTime = DateTime.Now;

            Text = gameTitle;
            DoubleBuffered = true;
            ResizeRedraw = true;
            BackColor = Color.FromArgb(30, 31, 34);
            ForeColor = Color.White;

            string fontName = "Microsoft JhengHei UI";
            if (streamMode)
            {
                titleFont = new Font(fontName, 30f, FontStyle.Bold);
                clockFont = new Font(fontName, 54f, FontStyle.Regular);
                hintFont = new Font(fontName, 12f, FontStyle.Regular);
                FormBorderStyle = FormBorderStyle.Sizable;
                ClientSize = new Size(1280, 720);
                StartPosition = FormStartPosition.CenterScreen;
            }
            else
            {
                titleFont = new Font(fontName, 11f, FontStyle.Bold);
                clockFont = new Font(fontName, 18f, FontStyle.Regular);
                hintFont = new Font(fontName, 8f, FontStyle.Regular);
                FormBorderStyle = FormBorderStyle.FixedSingle;
                MaximizeBox = false;
                ClientSize = new Size(340, 110);
                StartPosition = FormStartPosition.Manual;
                Rectangle area = Screen.PrimaryScreen.WorkingArea;
                int w = Width + 8;
                int h = Height + 8;
                int perColumn = Math.Max(1, (area.Height - 8) / h);
                int columns = Math.Max(1, (area.Width - 8) / w);
                int perLayer = perColumn * columns;
                int layer = slot / perLayer;
                int index = slot % perLayer;
                int col = index / perColumn;
                int row = index % perColumn;
                int offset = (layer % 8) * 24;
                int x = Math.Max(area.Left, area.Right - w * (col + 1) - offset);
                int y = Math.Max(area.Top, area.Bottom - h * (row + 1) - offset);
                Location = new Point(x, y);
            }
            timer = new System.Windows.Forms.Timer();
            timer.Interval = streamMode ? 40 : 1000;
            timer.Tick += OnTimerTick;
            timer.Start();
        }

        protected override bool ShowWithoutActivation
        {
            get { return !streamMode; }
        }

        // Minimize with SW_SHOWMINNOACTIVE so the window that is in use keeps the focus
        protected override void OnShown(EventArgs e)
        {
            base.OnShown(e);
            if (startMinimized)
            {
                NativeShowWindow(Handle, 7);
            }
        }

        private void OnTimerTick(object sender, EventArgs e)
        {
            Invalidate();
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            if (e.CloseReason == CloseReason.UserClosing || e.CloseReason == CloseReason.TaskManagerClosing)
            {
                ClosedByUser = true;
            }
            base.OnFormClosing(e);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            Graphics g = e.Graphics;
            int w = ClientSize.Width;
            int h = ClientSize.Height;
            TimeSpan t = DateTime.Now - startTime;
            string clock = string.Format("{0:00}:{1:00}:{2:00}", (int)t.TotalHours, t.Minutes, t.Seconds);

            if (streamMode)
            {
                g.SmoothingMode = SmoothingMode.AntiAlias;
                double s = t.TotalSeconds;
                for (int i = 0; i < 6; i++)
                {
                    double a = s * (0.25 + i * 0.07) + i * 1.7;
                    int r = Math.Max(20, h / 8 + i * h / 30);
                    int cx = (int)(w / 2 + Math.Cos(a) * w / 3);
                    int cy = (int)(h / 2 + Math.Sin(a * 1.3) * h / 3);
                    using (SolidBrush b = new SolidBrush(Color.FromArgb(60, 88 + i * 25, 101, 242)))
                    {
                        g.FillEllipse(b, cx - r, cy - r, r * 2, r * 2);
                    }
                }
                DrawLine(g, gameTitle, titleFont, h / 2 - 110, 70);
                DrawLine(g, clock, clockFont, h / 2 - 30, 100);
                DrawLine(g, "BadgeIdler-Extra", hintFont, h - 40, 30);
            }
            else
            {
                DrawLine(g, gameTitle, titleFont, 8, 28);
                DrawLine(g, clock, clockFont, 36, 40);
                DrawLine(g, hintText, hintFont, 80, 22);
            }
        }

        private void DrawLine(Graphics g, string text, Font font, int y, int height)
        {
            Rectangle rect = new Rectangle(8, y, ClientSize.Width - 16, height);
            TextRenderer.DrawText(g, text, font, rect, Color.White,
                TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter |
                TextFormatFlags.SingleLine | TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing)
            {
                timer.Dispose();
                titleFont.Dispose();
                clockFont.Dispose();
                hintFont.Dispose();
            }
            base.Dispose(disposing);
        }

        // When the Python app exits or crashes, stdin breaks and this window closes itself (no orphans).
        private static void WatchStdin()
        {
            try
            {
                using (System.IO.Stream input = Console.OpenStandardInput())
                {
                    byte[] buffer = new byte[256];
                    while (input.Read(buffer, 0, buffer.Length) > 0)
                    {
                    }
                }
            }
            catch (Exception)
            {
            }
            Environment.Exit(0);
        }

        [STAThread]
        public static int Main(string[] args)
        {
            string title = "Game";
            string hint = "Use Stop in the main app to end";
            int slot = 0;
            bool stream = false;
            bool minimized = false;
            bool watchStdin = false;
            for (int i = 0; i < args.Length; i++)
            {
                string a = args[i];
                if (a == "--title" && i + 1 < args.Length)
                {
                    i++;
                    title = args[i];
                }
                else if (a == "--hint" && i + 1 < args.Length)
                {
                    i++;
                    hint = args[i];
                }
                else if (a == "--slot" && i + 1 < args.Length)
                {
                    i++;
                    int.TryParse(args[i], out slot);
                }
                else if (a == "--stream")
                {
                    stream = true;
                }
                else if (a == "--min")
                {
                    minimized = true;
                }
                else if (a == "--watch-stdin")
                {
                    watchStdin = true;
                }
            }
            if (slot < 0)
            {
                slot = 0;
            }

            if (watchStdin)
            {
                System.Threading.Thread watcher = new System.Threading.Thread(new System.Threading.ThreadStart(WatchStdin));
                watcher.IsBackground = true;
                watcher.Start();
            }

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            RunnerForm form = new RunnerForm(title, hint, slot, stream, minimized);
            Application.Run(form);
            return form.ClosedByUser ? 2 : 0;
        }
    }
}
"""

RUNNER_VERSION = hashlib.sha1(RUNNER_SOURCE.encode("utf-8")).hexdigest()[:12]


# Cari csc.exe bawaan .NET Framework 4, utamakan versi 64-bit lalu 32-bit.
# Compiler ini dipakai membangun runner palsu tanpa memasang SDK tambahan.
# Kembalikan None bila tidak ditemukan supaya pemanggil bisa menampilkan error yang jelas.
def find_csc():
    """找 Windows 內建的 C# 編譯器（.NET Framework 4 附的，Windows 10/11 都有）。"""
    windir = os.environ.get("WINDIR", r"C:\Windows")
    for sub in ("Framework64", "Framework"):
        path = Path(windir) / "Microsoft.NET" / sub / "v4.0.30319" / "csc.exe"
        if path.is_file():
            return path
    return None


class CscMissingError(RuntimeError):
    """電腦上找不到 C# 編譯器。"""


# Siapkan BadgeIdlerRunner.exe dan pakai ulang bila cap versinya masih sama dengan sumber saat ini.
# Pada build frozen, runner bawaan disalin; selain itu sumber C# dikompilasi dengan csc Windows.
# Kegagalan kompilasi diteruskan sebagai RuntimeError berisi potongan output terakhir compiler.
def build_runner(log=print) -> Path:
    """準備假遊戲執行器：exe 版直接用內附的；否則用 csc 編譯。已經準備好而且版本相同就直接用。"""
    RUNNER_DIR.mkdir(parents=True, exist_ok=True)
    exe = RUNNER_DIR / "BadgeIdlerRunner.exe"
    stamp = RUNNER_DIR / "version.txt"
    if exe.is_file() and stamp.is_file() and stamp.read_text(encoding="utf-8").strip() == RUNNER_VERSION:
        return exe
    bundled = bundled_file("BadgeIdlerRunner.exe") if IS_FROZEN else None
    if bundled is not None:
        shutil.copyfile(str(bundled), str(exe))
        stamp.write_text(RUNNER_VERSION, encoding="utf-8")
        log(t("runner_from_bundle"))
        return exe
    csc = find_csc()
    if csc is None:
        raise CscMissingError(t("csc_missing"))
    log(t("compiling"))
    source = RUNNER_DIR / "BadgeIdlerRunner.cs"
    source.write_text(RUNNER_SOURCE, encoding="utf-8-sig")
    command = [str(csc), "/nologo", "/noconfig", "/target:winexe", "/optimize+", "/codepage:65001",
               "/r:System.dll", "/r:System.Drawing.dll", "/r:System.Windows.Forms.dll",
               "/out:" + str(exe), str(source)]
    result = subprocess.run(command, capture_output=True, timeout=180, creationflags=CREATE_NO_WINDOW)
    if result.returncode != 0 or not exe.is_file():
        output = decode_console(result.stdout + result.stderr).strip()
        raise RuntimeError(t("compile_failed", output=output[-1500:]))
    stamp.write_text(RUNNER_VERSION, encoding="utf-8")
    log(t("compiled"))
    return exe


# 這些 Windows 錯誤代碼代表「環境擋住了程式」（防毒、權限、安全性原則），不是遊戲本身的問題
_ENVIRONMENT_WINERRORS = {5, 32, 225, 226, 1260, 4551}


# Terjemahkan kode error Windows saat runner gagal dibuka menjadi penjelasan yang bisa ditindaklanjuti.
# Kode antivirus, kebijakan keamanan, dan file terkunci dibedakan karena cara mengatasinya berbeda.
# Error lain dikembalikan apa adanya agar detail aslinya tidak hilang.
def explain_launch_error(exc) -> str:
    code = getattr(exc, "winerror", None)
    if code in (225, 226):
        return t("err_av", error=exc)
    if code in (1260, 4551):
        return t("err_policy", error=exc)
    if code in (5, 32):
        return t("err_locked", error=exc)
    return str(exc)


# Bentuk path exe palsu di bawah folder game berdasarkan ID dan path exe dari daftar Discord.
# Path akhir wajib tetap di dalam folder dasar; bila keluar, lempar ValueError.
# Pemeriksaan ini menjadi pengaman terakhir sebelum file runner disalin atau dijalankan.
def fake_exe_path(game: Game, games_dir=None) -> Path:
    """假遊戲 exe 的位置：games\\<遊戲ID>\\<清單上的 exe 路徑>"""
    base = Path(games_dir) if games_dir else GAMES_DIR
    path = base.joinpath(game.id, *game.exe.split("/"))
    base_abs = os.path.abspath(str(base))
    if os.path.commonpath([base_abs, os.path.abspath(str(path))]) != base_abs:
        raise ValueError(t("unsafe_path", exe=game.exe))     # 再保險一次，路徑不能跑出資料夾
    return path


class FakeGame:
    """一個假遊戲程式（一個視窗）。"""

    # Satu FakeGame mewakili satu jendela game palsu: game yang ditiru,
    # runner yang disalin jadi exe-nya, slot, dan mode tampilannya.
    # play_seconds dan crash_times dipakai menghitung waktu main dan crash berulang.
    def __init__(self, game: Game, runner, slot: int = 0, minimized: bool = False,
                 stream: bool = False, games_dir=None):
        self.game = game
        self.runner = Path(runner)
        self.slot = slot
        self.minimized = minimized
        self.stream = stream
        self.games_dir = games_dir
        self.proc = None
        self.play_seconds = 0.0       # Discord 開著時累積的執行時間
        self.crash_times = []         # 最近意外結束的時間，用來判斷是不是一直當掉

    @property
    def exe_path(self) -> Path:
        return fake_exe_path(self.game, self.games_dir)

    # Salin runner ke path exe game bila belum ada atau isinya berbeda, lalu
    # jalankan dengan judul, slot, dan opsi minimize/stream sesuai mode.
    # Pipe stdin (--watch-stdin) membuat game palsu ikut mati bila program utama mati.
    def start(self) -> None:
        path = self.exe_path
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.is_file() or not filecmp.cmp(str(self.runner), str(path), shallow=False):
            shutil.copy(str(self.runner), str(path))           # 複製成遊戲的 exe 名稱
        args = [str(path), "--title", self.game.name, "--slot", str(self.slot),
                "--hint", t("runner_hint"), "--watch-stdin"]
        if self.minimized:
            args.append("--min")
        if self.stream:
            args.append("--stream")
        self._close_pipe()
        # stdin 接一條管線：Python 這邊結束時管線會斷，假遊戲就會自己關掉
        self.proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, cwd=str(path.parent))

    # None berarti proses masih jalan; angka berarti sudah berakhir dengan
    # kode itu. Belum pernah start() dianggap -1, bukan None, supaya
    # pemanggil tidak mengira game palsu sedang berjalan.
    def exit_code(self):
        """還在執行回傳 None；已經結束回傳結束代碼。"""
        if self.proc is None:
            return -1
        return self.proc.poll()

    def is_running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    # Minta proses berhenti (terminate) dan tunggu paling lama 3 detik;
    # kegagalan atau timeout diabaikan supaya menutup aplikasi tidak macet.
    # Pipe stdin selalu ditutup sesudahnya, yang juga memicu runner menutup diri.
    def stop(self) -> None:
        proc = self.proc
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                pass
        self._close_pipe()

    def _close_pipe(self) -> None:
        if self.proc is not None and self.proc.stdin is not None:
            try:
                self.proc.stdin.close()
            except OSError:
                pass


# Uji coba jalankan game palsu contoh selama beberapa detik untuk memastikan
# runner tidak diblokir antivirus atau kebijakan Windows. Kembalikan None
# bila masih jalan saat dicek, atau teks penyebabnya bila gagal/mati sendiri.
def self_test_launch(runner, seconds: float = 2.0, games_dir=None):
    """試跑一個假遊戲幾秒鐘，確認沒有被防毒或系統擋下。成功回傳 None，失敗回傳原因。"""
    game = Game("1000000000000000000", t("self_test_title"), "selftest/badge_idler_selftest.exe")
    fake = FakeGame(game, runner, minimized=True, games_dir=games_dir)
    try:
        fake.start()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return explain_launch_error(exc)
    try:
        time.sleep(seconds)
        code = fake.exit_code()
        return None if code is None else f"exit code {code}"
    finally:
        fake.stop()


# ============================================================================
# 狀態存檔（玩過哪些遊戲、累計時間、設定）
# ============================================================================

class State:
# State menyimpan semua data yang harus bertahan antar sesi di satu file JSON.
    # played/opened/bad_ids mencegah game yang sama dipilih ulang atau yang bermasalah dicoba lagi.
    # history dan settings dimulai kosong/default, lalu diisi load() dari file bila ada.
    def __init__(self, path: Path):
        self.path = path
        self.played_ids = set()       # 款數模式已經跑完的遊戲
        self.opened_ids = set()       # 這個程式開過的所有遊戲（任何模式）
        self.bad_ids = set()          # 偵測不到或一直當掉的遊戲，之後不再挑
        self.new_games = {}           # Discord 新增的遊戲：遊戲 ID → 發現的時間（秒）
        self.total_seconds = 0.0      # 這個程式總共掛了多久
        self.history = {}             # 使用紀錄：遊戲 ID → {name, first, last, count, seconds, mode}
        self.settings = dict(DEFAULT_SETTINGS)

    # load membaca state.json dengan hati-hati: file rusak/bukan dict berarti mulai dari default.
    # Tiap field divalidasi tipenya, jadi edit manual yang salah tidak membuat program crash.
    # opened_ids digabung played_ids karena versi lama hanya menyimpan played_ids.
    def load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(data, dict):
            return
        self.played_ids = {str(x) for x in data.get("played_ids", []) if isinstance(x, (str, int))}
        self.bad_ids = {str(x) for x in data.get("bad_ids", []) if isinstance(x, (str, int))}
        self.opened_ids = {str(x) for x in data.get("opened_ids", []) if isinstance(x, (str, int))}
        self.opened_ids |= self.played_ids          # 舊版只有 played_ids
        try:
            self.total_seconds = float(data.get("total_seconds", 0) or 0)
        except (TypeError, ValueError):
            self.total_seconds = 0.0
        new_games = data.get("new_games")
        if isinstance(new_games, dict):
            self.new_games = {key: float(value) for key, value in new_games.items()
                              if _ID_RE.fullmatch(str(key)) and type(value) in (int, float) and math.isfinite(value)}
        self.prune_new_games()
        self.history = self._load_history(data.get("history"))
        settings = data.get("settings")
        if isinstance(settings, dict):
            for key, default in DEFAULT_SETTINGS.items():
                value = settings.get(key, default)
                if type(value) is type(default):
                    self.settings[key] = value
        if self.settings["language"] not in LANGUAGE_CHOICES:
            self.settings["language"] = "auto"
        for key in ("hours_pick", "stream_pick"):
            if self.settings[key] not in PICK_MODES:
                self.settings[key] = "all"
        low, high = AUTO_STOP_LIMITS
        if not low <= self.settings["auto_stop_hours"] <= high:      # 超出範圍（或 NaN）就用預設
            self.settings["auto_stop_hours"] = DEFAULT_SETTINGS["auto_stop_hours"]

    # save menulis state ke file .tmp dulu lalu os.replace ke file asli.
    # Cara ini membuat file lama tetap utuh bila program mati di tengah penulisan.
    # Kegagalan OSError diabaikan supaya menyimpan state tidak pernah mengganggu sesi yang jalan.
    def save(self) -> None:
        data = {
            "played_ids": sorted(self.played_ids),
            "bad_ids": sorted(self.bad_ids),
            "opened_ids": sorted(self.opened_ids),
            "new_games": {key: round(value) for key, value in sorted(self.new_games.items())},
            "total_seconds": round(self.total_seconds, 1),
            "history": {key: {**entry, "seconds": round(entry["seconds"], 1)}
                        for key, entry in sorted(self.history.items())},
            "settings": self.settings,
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix(".tmp")
            temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(temp, self.path)
        except OSError:
            pass

    HISTORY_MAX = 1000

    # _load_history membersihkan riwayat dari file: entri ID/nama tidak valid dibuang.
    # Angka negatif atau tidak finite diganti 0, mode tak dikenal dianggap "hours".
    # Hasilnya dict riwayat yang aman dipakai UI tanpa cek ulang di mana-mana.
    @staticmethod
    def _load_history(raw) -> dict:
        """讀取使用紀錄；格式不對的項目直接略過（舊版存檔沒有這一欄）。"""
        history = {}
        if not isinstance(raw, dict):
            return history

        def number(value, default=0.0):
            return float(value) if type(value) in (int, float) and math.isfinite(value) and value >= 0 else default

        for key, entry in raw.items():
            if not _ID_RE.fullmatch(str(key)) or not isinstance(entry, dict):
                continue
            name = entry.get("name")
            if not isinstance(name, str) or not name.strip():
                continue
            mode = entry.get("mode")
            history[str(key)] = {"name": name[:200], "first": number(entry.get("first")),
                                 "last": number(entry.get("last")), "count": int(number(entry.get("count"))),
                                 "seconds": number(entry.get("seconds")),
                                 "mode": mode if mode in ("hours", "variety", "stream") else "hours"}
        return history

    # note_used mencatat satu kali pemakaian game: count naik, last dan mode diperbarui.
    # Entri baru dibuat dengan first=last=sekarang bila game belum pernah dipakai.
    # Riwayat dibatasi HISTORY_MAX, yang paling lama tidak dipakai dibuang lebih dulu.
    def note_used(self, game, mode: str, now=None) -> None:
        """記下「用了這款遊戲一次」。"""
        now = time.time() if now is None else now
        entry = self.history.get(game.id)
        if entry is None:
            entry = {"name": game.name, "first": now, "last": now, "count": 0, "seconds": 0.0, "mode": mode}
            self.history[game.id] = entry
        entry.update(name=game.name, last=now, mode=mode)
        entry["count"] += 1
        if len(self.history) > self.HISTORY_MAX:           # 太多就丟掉最久沒用的
            oldest = sorted(self.history, key=lambda key: self.history[key]["last"])
            for key in oldest[:len(self.history) - self.HISTORY_MAX]:
                del self.history[key]

# Tambahkan detik main ke entri riwayat yang sudah dibuat note_used.
    # Kalau ID-nya tidak ada, entri baru tidak dibuat di sini, supaya
    # pencatatan jumlah pemakaian dan durasi mainnya tetap terpisah.
    def add_history_seconds(self, game_id: str, seconds: float) -> None:
        entry = self.history.get(game_id)
        if entry is not None:
            entry["seconds"] += seconds

    # Catat game yang baru ditemukan beserta waktu penemuannya.
    # setdefault menjaga waktu penemuan pertama, jadi game yang sama
    # tidak terlihat baru lagi setiap daftar Discord diperiksa ulang.
    def add_new_games(self, games, now=None) -> None:
        now = time.time() if now is None else now
        for game in games:
            self.new_games.setdefault(game.id, now)
        self.prune_new_games(now)

    # Buang game dari daftar baru setelah lewat NEW_GAME_DAYS hari.
    # Batasnya dihitung dari waktu penemuan yang tersimpan, bukan dari
    # kapan game itu terakhir dimainkan atau diperiksa.
    def prune_new_games(self, now=None) -> None:
        """發現超過 NEW_GAME_DAYS 天的遊戲就不算新遊戲了。"""
        now = time.time() if now is None else now
        limit = NEW_GAME_DAYS * 86400
        self.new_games = {key: found for key, found in self.new_games.items() if now - found < limit}


# ============================================================================
# 掛機邏輯（時數模式、款數模式）。GUI 每秒呼叫一次 tick()。
# ============================================================================

class Idler:
    # Idler mengatur sesi main palsu: runner dan library diisi saat
    # persiapan selesai, slots berisi FakeGame yang sedang berjalan,
    # dan mode membedakan sesi jam dari sesi giliran banyak game.
    def __init__(self, state: State, log):
        self.state = state
        self.log = log
        self.runner = None
        self.library = None
        self.games_dir = None             # None = 用預設的 GAMES_DIR
        self.discord_running = True       # Discord 沒開時暫停計時
        self.mode = None                  # None / "hours" / "variety"
        self.slots = []                   # 正在執行的 FakeGame
        self.parallel = 1
        self.minimized = False
        self.pick_mode = "all"            # 隨機挑遊戲的範圍：all / opened / unopened
        self.stop_after = None            # 時數模式：本次掛到第幾秒時自動停止（None = 不會自動停止）
        self.stop_limit = None            # 設定的自動停止時間長度（秒）
        self.auto_stopped = None          # 上次自動停止時設定的時間長度（給介面顯示）
        self.session_seconds = 0.0
        self.main_history = []            # 時數模式換掉的主遊戲（可以「回到上一款」）：[(Game, 是不是被我們標成偵測不到)]
        # 款數模式
        self.queue = []
        self.variety_total = 0
        self.variety_done = 0
        self.variety_skipped = 0
        self.variety_seconds = 900.0
        self.then_hours = None
        self.last_result = None           # 上次跑款數的結果 (完成, 跳過)
        self._launch_failures = 0
        self._last_tick = None
        self._last_save = 0.0

    @property
    def ready(self) -> bool:
        return self.runner is not None and self.library is not None

    def running_ids(self):
        return {fg.game.id for fg in self.slots}

    # Pilih game acak dari library sesuai cakupan pick_mode: semua,
    # yang pernah dibuka, yang belum pernah, atau yang baru ditemukan.
    # Game bermasalah dan ID di exclude selalu dilewati.
    def pick_games(self, count: int, pick_mode: str = "all", exclude=()):
        """依照範圍（全部／開過的／沒開過的／新遊戲）隨機挑 count 款，排除 exclude 和偵測不到的遊戲。"""
        exclude = set(exclude) | self.state.bad_ids
        opened = self.state.opened_ids
        pool = []
        for game in self.library.games:
            if game.id in exclude:
                continue
            if pick_mode == "opened" and game.id not in opened:
                continue
            if pick_mode == "unopened" and game.id in opened:
                continue
            if pick_mode == "new" and game.id not in self.state.new_games:
                continue
            pool.append(game)
        return random.sample(pool, min(max(0, int(count)), len(pool)))

    # Cari nomor slot terkecil yang belum dipakai FakeGame yang sedang berjalan.
    # Nomor ini dipakai lagi setelah slot kosong, jadi jendela game palsu tidak
    # terus naik nomornya setiap kali ada game yang diganti.
    def _free_slot(self) -> int:
        used = {fg.slot for fg in self.slots}
        slot = 0
        while slot in used:
            slot += 1
        return slot

    MAIN_HISTORY_MAX = 50

    # Jalankan satu game palsu, lalu masukkan ke slots dan catat riwayatnya.
    # Runner yang hilang dihitung sebagai kegagalan beruntun karena mencoba lagi
    # tidak akan membantu, dan error lingkungan tidak menandai game sebagai buruk.
    def _launch(self, game: Game, slot=None, record: bool = True):
        if not Path(self.runner).is_file():
            self._launch_failures += 3          # 執行器不見了，再試也沒用
            self.log(t("runner_missing"))
            return None
        fake = FakeGame(game, self.runner, slot=self._free_slot() if slot is None else slot,
                        minimized=self.minimized, games_dir=self.games_dir)
        try:
            fake.start()
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            self._launch_failures += 1
            if getattr(exc, "winerror", None) not in _ENVIRONMENT_WINERRORS:
                self.state.bad_ids.add(game.id)          # 環境的問題不算這款遊戲的錯
            self.log(t("launch_failed", name=game.name, error=explain_launch_error(exc)))
            return None
        self._launch_failures = 0
        self.slots.append(fake)
        self.state.opened_ids.add(game.id)
        if record:
            self.state.note_used(game, self.mode or "hours")
        self.log(t("now_playing", name=game.name))
        return fake

    def _begin(self) -> None:
        self.session_seconds = 0.0
        self._last_tick = None
        self._set_awake(True)

    # ---------- 時數模式 ----------
    # Mulai mode jam: game utama pilihan pengguna diisi dulu, sisanya dipilih
    # acak sesuai pick_mode sampai mencapai jumlah paralel yang diminta.
    # Bila tidak ada game baru yang bisa dipakai, pilihan kembali ke semua game.
    def start_hours(self, main_game=None, parallel: int = 1, minimized: bool = False,
                    pick_mode: str = "all", stop_after=None, main_games=None) -> bool:
        """stop_after：掛滿幾秒後自動停止（None = 一直掛到手動停止）。"""
        if not self.ready:
            return False
        self.stop(quiet=True)
        self.auto_stopped = None
        self.main_history.clear()
        chosen = list(main_games) if main_games else ([main_game] if main_game is not None else [])
        games, seen = [], set()
        for game in chosen:                      # 使用者自己挑的全部一起跑，重複的只算一次
            if game is not None and game.id not in seen:
                seen.add(game.id)
                games.append(game)
        games = games[:MAX_PARALLEL]
        self.parallel = max(len(games), max(1, min(MAX_PARALLEL, int(parallel))))
        self.minimized = bool(minimized)
        self.pick_mode = pick_mode if pick_mode in PICK_MODES else "all"
        need = self.parallel - len(games)
        picks = self.pick_games(need, self.pick_mode, {g.id for g in games})
        if not games and not picks and self.pick_mode == "new":   # 新遊戲都不能用了 → 改從全部遊戲挑，才不會掛不起來
            self.log(t("no_new_games_fallback"))
            self.pick_mode = "all"
            picks = self.pick_games(need, self.pick_mode)
        if len(picks) < need:
            self.log(t("only_n_matched", count=len(picks)))
        games += picks
        if not games:
            self.log(t("no_match"))
            return False
        self.mode = "hours"
        for game in games:
            self._launch(game)
        if not self.slots:
            self.log(t("none_started"))
            self.stop(quiet=True)
            return False
        self._begin()
        self.log(t("hours_started", count=len(self.slots)))
        self.set_stop_after(stop_after)
        return True

    # Atur batas berhenti otomatis mode jam, dihitung dari detik sesi saat ini.
    # Mengubah batas di tengah sesi memulai hitungan dari saat perubahan, dan
    # nilai yang sama persis diabaikan supaya hitungan tidak terulang tanpa sengaja.
    def set_stop_after(self, seconds) -> None:
        """設定時數模式再掛幾秒後自動停止（None 或 0 = 不自動停止）。

        從設定的這一刻開始倒數：開始掛時就是從頭算；掛到一半才勾或改，也是從那時候開始算，
        不會因為已經掛很久而一勾就停。設定沒變就什麼都不做（不會重新倒數）。
        """
        seconds = float(seconds) if seconds else None
        if seconds == self.stop_limit:
            return
        self.stop_limit = seconds
        self.stop_after = None if seconds is None else self.session_seconds + seconds
        if self.mode == "hours":
            self.log(t("auto_stop_set", time=fmt_hours_minutes(seconds)) if seconds else t("auto_stop_off"))

    # Ganti game utama mode jam yang tidak terdeteksi dengan pilihan acak lain.
    # Game lama ditandai bermasalah dan disimpan di main_history, jadi pengguna
    # masih bisa kembali ke game itu lewat restore_previous.
    def replace_main(self):
        """時數模式：目前的主要遊戲偵測不到 → 標記起來、換一款。換掉的那款可以用 restore_previous() 回來。"""
        if self.mode != "hours" or not self.slots:
            return None
        old = self.slots[0]
        was_bad = old.game.id in self.state.bad_ids
        old.stop()
        self.slots.remove(old)
        self.state.bad_ids.add(old.game.id)
        self._push_main(old.game, marked=not was_bad)
        self.log(t("marked_bad", name=old.game.name))
        picks = self.pick_games(1, self.pick_mode, self.running_ids())
        if not picks:
            self.log(t("no_more_games"))
            return None
        fake = self._launch(picks[0], slot=old.slot)
        if fake is not None:
            self.slots.remove(fake)
            self.slots.insert(0, fake)
        return fake

        # Simpan game utama sebelumnya ke riwayat supaya bisa dikembalikan lewat
        # restore_previous; marked menandai apakah game itu ditandai bermasalah oleh
        # replace_main, dan riwayat dibatasi MAIN_HISTORY_MAX entri terakhir.
    def _push_main(self, game: Game, marked: bool) -> None:
        self.main_history.append((game, marked))
        del self.main_history[:-self.MAIN_HISTORY_MAX]

        # Kembali ke game sebelumnya hanya masuk akal saat mode jam berjalan, ada
        # game utama yang aktif, dan riwayat game utama tidak kosong; di luar itu
        # restore_previous tidak punya tujuan yang aman untuk ditukar.
    def can_restore(self) -> bool:
        return self.mode == "hours" and bool(self.slots) and bool(self.main_history)

        # Tukar game di slot pertama (game utama) tanpa menandai game lama bermasalah;
        # bila game baru gagal jalan, game lama dijalankan lagi tanpa dicatat ulang,
        # dan hasil True hanya bila game baru benar-benar berhasil dimulai.
    def _swap_slot0(self, game: Game) -> bool:
        """把第一個位置的遊戲換成 game（不標記偵測不到）。新遊戲開不起來就換回原本那款。"""
        current = self.slots[0]
        current.stop()
        self.slots.remove(current)
        fake = self._launch(game, slot=current.slot)
        ok = fake is not None
        if fake is None:
            fake = self._launch(current.game, slot=current.slot, record=False)       # 還原
        if fake is not None:
            self.slots.remove(fake)
            self.slots.insert(0, fake)
        return ok

        # Kembalikan game utama sebelumnya dari riwayat, melewati game yang ternyata
        # sudah berjalan di slot lain; tanda bermasalah dicabut hanya bila game itu
        # memang ditandai oleh replace_main, dan entri disimpan lagi bila gagal jalan.
    def restore_previous(self):
        """時數模式：回到上一款主遊戲。上次是被「換一款」標成偵測不到的，會一併取消標記。"""
        if not self.can_restore():
            return None
        running = self.running_ids()
        while self.main_history:
            game, marked = self.main_history.pop()
            if game.id in running:                     # 已經在別的位置跑了，往更早的找
                continue
            if self._swap_slot0(game):
                if marked:
                    self.state.bad_ids.discard(game.id)
                self.log(t("back_to", name=game.name))
                return self.slots[0]
            self.main_history.append((game, marked))   # 開不起來，留著下次再試
            return None
        self.log(t("no_previous"))
        return None

        # Ganti game utama ke game pilihan pengguna (misalnya dari riwayat) dan simpan
        # game lama ke riwayat tanpa tanda bermasalah; game yang sudah berjalan ditolak,
        # sedangkan tanda bermasalah game pilihan dicabut karena dipilih dengan sengaja.
    def switch_main(self, game: Game):
        """時數模式：把主遊戲換成指定的遊戲（例如從使用紀錄挑）。原本那款放進「上一款」。"""
        if self.mode != "hours" or not self.slots:
            return None
        if game.id in self.running_ids():
            self.log(t("game_already_running", name=game.name))
            return None
        previous = self.slots[0].game
        if not self._swap_slot0(game):
            return None
        self._push_main(previous, marked=False)
        self.state.bad_ids.discard(game.id)           # 你特地挑的，就不當作偵測不到
        self.log(t("switched_to", name=game.name))
        return self.slots[0]

    # ---------- 款數模式 ----------
    # Mulai mode giliran: pilih game yang belum pernah dibuka, antrekan semuanya,
    # lalu jalankan sebanyak parallel sekaligus masing-masing selama minutes menit.
    # then_hours disimpan agar sesi jam bisa dilanjutkan otomatis setelah antrean habis.
    def start_variety(self, count: int, minutes: float, parallel: int = 1,
                      minimized: bool = False, then_hours=None) -> bool:
        if not self.ready:
            return False
        self.stop(quiet=True)
        self.auto_stopped = None
        picks = self.pick_games(count, "unopened", self.state.played_ids)
        if not picks:
            self.log(t("no_unplayed"))
            return False
        if len(picks) < count:
            self.log(t("only_n_left", count=len(picks)))
        self.mode = "variety"
        self.queue = list(picks)
        self.variety_total = len(picks)
        self.variety_done = 0
        self.variety_skipped = 0
        self.variety_seconds = max(1.0, float(minutes) * 60.0)
        self.parallel = max(1, min(MAX_PARALLEL, int(parallel)))
        self.minimized = bool(minimized)
        self.then_hours = then_hours
        self._launch_failures = 0
        self._begin()
        self.log(t("variety_started", total=self.variety_total,
                   duration=fmt_hours_minutes(self.variety_seconds), parallel=self.parallel))
        self._fill_variety()
        return self.mode == "variety"

    # Isi slot kosong dari antrean sampai jumlah parallel terpenuhi atau antrean habis.
    # Game yang gagal jalan dihitung sebagai dilewati, dan tiga kegagalan beruntun
    # menghentikan sesi supaya tidak mencoba terus saat lingkungan bermasalah.
    def _fill_variety(self) -> None:
        while self.mode == "variety" and len(self.slots) < self.parallel and self.queue:
            game = self.queue.pop(0)
            if self._launch(game) is None:
                self.variety_skipped += 1
                if self._launch_failures >= 3:
                    self.log(t("too_many_failures"))
                    self.stop(quiet=True)
                    return

    # Selesaikan mode giliran setelah antrean dan slot kosong: simpan hasil lewat
    # stop(), catat jumlah selesai dan dilewati, lalu mulai mode jam bila then_hours
    # memang disiapkan sejak awal sesi.
    def _finish_variety(self) -> None:
        then = self.then_hours
        self.stop(quiet=True)              # stop() 會順便記下 last_result
        done, skipped = self.last_result
        self.log(t("variety_finished", done=done, skipped=skipped))
        if then is not None:
            self.log(t("switch_to_hours"))
            self.start_hours(then.get("game"), then.get("parallel", 1), then.get("minimized", False),
                             then.get("pick_mode", "all"), then.get("stop_after"),
                             main_games=then.get("games"))

    # Perkirakan sisa waktu mode giliran dari sisa durasi game yang sedang berjalan
    # ditambah durasi penuh game di antrean, lalu dibagi jumlah parallel.
    # Ini perkiraan kasar untuk tampilan, jadi di luar mode giliran hasilnya nol.
    def variety_eta_seconds(self) -> float:
        if self.mode != "variety":
            return 0.0
        remaining = sum(max(0.0, self.variety_seconds - fg.play_seconds) for fg in self.slots)
        remaining += len(self.queue) * self.variety_seconds
        return remaining / max(1, self.parallel)

    # ---------- 共用 ----------
    # Hentikan sesi apa pun: tutup semua game palsu, kosongkan slot dan antrean,
    # matikan penahan sleep, lalu simpan state. Hasil mode giliran dicatat dulu
    # ke last_result sebelum dibersihkan, dan quiet menekan pesan log berhenti.
    def stop(self, quiet: bool = False) -> None:
        was_running = self.mode is not None
        if self.mode == "variety":
            self.last_result = (self.variety_done, self.variety_skipped)
        for fake in self.slots:
            fake.stop()
        self.slots = []
        self.queue = []
        self.mode = None
        self.then_hours = None
        self.stop_after = None
        self.stop_limit = None
        self._set_awake(False)
        self.state.save()
        if was_running and not quiet:
            self.log(t("stopped_all"))

    # Idler.tick: dipanggil berkala; dt dibatasi 5 detik agar tidur komputer tidak
    # ikut terhitung, dan waktu hanya bertambah bila Discord berjalan. Game yang
    # ditutup pengguna dibuang, crash 3x semenit ditandai bermasalah, selain itu
    # dihidupkan lagi; batas mode jam, giliran mode variety, dan simpan state
    # tiap menit juga ditangani di sini.
    def tick(self, now=None) -> None:
        now = time.monotonic() if now is None else now
        if self.mode is None:
            self._last_tick = now
            return
        # 距離上次 tick 的秒數（最多算 5 秒，電腦睡眠回來不會多算）
        dt = 0.0 if self._last_tick is None else min(max(now - self._last_tick, 0.0), 5.0)
        self._last_tick = now
        counting = bool(self.discord_running)

        # 1) 檢查每個假遊戲還在不在
        for fake in list(self.slots):
            code = fake.exit_code()
            if code is None:
                if counting:
                    fake.play_seconds += dt
                    self.state.add_history_seconds(fake.game.id, dt)
                continue
            if code == USER_CLOSED_EXIT_CODE:
                self.log(t("user_closed", name=fake.game.name))
                self._drop(fake)
                continue
            fake.crash_times = [x for x in fake.crash_times if now - x < 60] + [now]
            if len(fake.crash_times) >= 3:
                self.log(t("crash_loop", name=fake.game.name))
                self.state.bad_ids.add(fake.game.id)
                self._drop(fake)
                continue
            try:
                fake.start()
                self.log(t("restarted", name=fake.game.name))
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                self.log(t("restart_failed", name=fake.game.name, error=explain_launch_error(exc)))
                self._drop(fake)

        # 2) 累計時間（Discord 有開才算）
        if self.slots and counting:
            self.session_seconds += dt
            self.state.total_seconds += dt

        # 3) 時數模式：掛滿設定的時間就自動停止
        if self.mode == "hours" and self.stop_after is not None and self.session_seconds >= self.stop_after:
            limit = self.stop_limit
            self.stop(quiet=True)
            self.auto_stopped = limit
            self.log(t("auto_stopped", time=fmt_hours_minutes(limit)))
            return

        # 4) 款數模式：玩夠久的換下一款
        if self.mode == "variety":
            for fake in list(self.slots):
                if fake.play_seconds >= self.variety_seconds:
                    fake.stop()
                    self.slots.remove(fake)
                    self.state.played_ids.add(fake.game.id)
                    self.variety_done += 1
                    self.log(t("game_done", count=self.variety_done, name=fake.game.name))
            self._fill_variety()
            if self.mode == "variety" and not self.slots and not self.queue:
                self._finish_variety()
                return
        elif self.mode == "hours" and not self.slots:
            self.log(t("hours_stopped_empty"))
            self.stop(quiet=True)
            return

        # 5) 每分鐘存檔一次
        if now - self._last_save >= 60:
            self.state.save()
            self._last_save = now

    # Idler._drop: hentikan satu FakeGame dan keluarkan dari slots; di mode giliran
    # game yang dibuang ini dihitung sebagai dilewati (variety_skipped), bukan
    # selesai, supaya laporan akhir _finish_variety tetap jujur.
    def _drop(self, fake: FakeGame) -> None:
        fake.stop()
        if fake in self.slots:
            self.slots.remove(fake)
        if self.mode == "variety":
            self.variety_skipped += 1

    # Idler._set_awake: cegah Windows tidur otomatis selama sesi berjalan lewat
    # SetThreadExecutionState (layar tetap boleh mati); dipanggil stop() dengan
    # False untuk melepasnya, dan kegagalan apa pun diabaikan diam-diam.
    @staticmethod
    def _set_awake(on: bool) -> None:
        """掛機時防止電腦「自動」睡眠（螢幕還是可以關）。"""
        if os.name != "nt":
            return
        try:
            set_state = ctypes.windll.kernel32.SetThreadExecutionState
            set_state.argtypes = [ctypes.c_uint32]
            set_state.restype = ctypes.c_uint32
            ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
            set_state(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0))
        except Exception:
            pass


# ============================================================================
# Windows 相關：Discord 有沒有開、開機自動啟動、只允許開一個
# ============================================================================

# is_discord_running: cek proses Discord lewat tasklist; True/False bila
# berhasil dibaca, None bila bukan Windows, tasklist gagal, atau outputnya
# kosong, supaya pemanggil tidak menganggap Discord mati padahal tak terbaca.
def is_discord_running():
    """回傳 True / False；沒辦法判斷時回傳 None。"""
    if os.name != "nt":
        return None
    try:
        output = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, timeout=30,
                                creationflags=CREATE_NO_WINDOW).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    text = output.decode("ascii", errors="ignore")
    if not text.strip():
        return None
    for line in text.splitlines():
        name = line.split(",", 1)[0].strip().strip('"').lower()
        if name in DISCORD_PROCESS_NAMES:
            return True
    return False


# find_discord: cari instalasi Discord di %LOCALAPPDATA% menurut daftar
# DISCORD_INSTALLS (varian stabil/PTB/Canary); kembalikan path Update.exe dan
# nama exe-nya untuk launch_discord, atau None bila tidak ada yang terpasang.
def find_discord():
    """回傳 (Update.exe 路徑, Discord 執行檔名稱)；沒安裝回傳 None。"""
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        return None
    for folder, exe_name in DISCORD_INSTALLS:
        updater = Path(base) / folder / "Update.exe"
        if updater.is_file():
            return updater, exe_name
    return None


# launch_discord: buka Discord desktop lewat Update.exe hasil find_discord
# dengan --processStart, mengikuti cara launcher Discord, bukan exe langsung.
# Belum terpasang -> False; gagal membuka proses -> OSError naik ke pemanggil.
def launch_discord() -> bool:
    """開啟 Discord 電腦版。沒安裝回傳 False；開啟失敗會丟出 OSError。"""
    found = find_discord()
    if found is None:
        return False
    updater, exe_name = found
    subprocess.Popen([str(updater), "--processStart", exe_name], creationflags=CREATE_NO_WINDOW)
    return True


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "BadgeIdler-Extra"


# autostart_command: perintah yang ditulis ke registry Run untuk autostart.
# Versi frozen cukup exe + --autostart; versi source memakai pythonw.exe bila
# ada supaya tidak muncul jendela konsol, lalu path script ini + --autostart.
def autostart_command() -> str:
    if IS_FROZEN:
        return f'"{app_executable()}" --autostart'
    exe = Path(sys.executable)
    windowless = exe.with_name("pythonw.exe")      # 用 pythonw 開機時才不會跳出黑色視窗
    if windowless.is_file():
        exe = windowless
    return f'"{exe}" "{Path(__file__).resolve()}" --autostart'


# get_autostart: autostart dianggap aktif hanya bila value BadgeIdler-Extra
# ada di HKCU ...\CurrentVersion\Run; isi perintahnya tidak dicek di sini.
# winreg tidak tersedia atau key/value tidak ada -> False.
def get_autostart() -> bool:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, RUN_VALUE)
        return True
    except (ImportError, OSError):
        return False


# set_autostart: tulis atau hapus value BadgeIdler-Extra di HKCU Run.
# Menghapus saat value sudah tidak ada diabaikan, jadi mematikan dua kali
# tetap aman; error registry lain tetap naik ke pemanggil.
def set_autostart(enabled: bool) -> None:
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, RUN_VALUE, 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(key, RUN_VALUE)
            except FileNotFoundError:
                pass


_instance_mutex = None


# acquire_single_instance: kunci satu instance lewat named mutex Windows
# Local\BadgeIdler-Extra supaya dua program tidak berebut file state.
# Error 183 (sudah ada) -> False; di luar Windows atau mutex gagal dibuat,
# program tetap boleh jalan. Handle disimpan global agar tidak tertutup.
def acquire_single_instance() -> bool:
    """同時只能開一個，避免兩個程式搶著改存檔。"""
    global _instance_mutex
    if os.name != "nt":
        return True
    try:
        from ctypes import wintypes
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        handle = kernel32.CreateMutexW(None, False, "Local\\BadgeIdler-Extra")
        if handle and ctypes.get_last_error() == 183:      # ERROR_ALREADY_EXISTS
            return False
        _instance_mutex = handle
    except Exception:
        pass
    return True


# Bungkus piksel RGBA mentah jadi berkas PNG utuh (IHDR, IDAT, IEND).
# Tiap chunk dilengkapi panjang dan CRC32 sesuai format PNG, data piksel
# dikompresi zlib level 9; dipakai ikon/checkbox yang digambar sendiri.
def _png_bytes(width: int, height: int, raw: bytes) -> bytes:
    """把 RGBA 像素（每列前面加一個 0）包成 PNG 檔。"""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) \
        + chunk(b"IEND", b"")


# Ubah warna hex "#rrggbb" jadi tuple (r, g, b) berisi angka 0-255.
# Tiap pasangan digit hex dibaca sebagai satu kanal warna, supaya
# warna tema bisa langsung dipakai saat menggambar PNG.
def _hex_rgb(color: str):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


# Tentukan titik x ada di dalam poligon dari daftar titik potong garis
# horizontal yang sudah terurut: tiap melewati satu potongan, status
# dalam/luar berbalik (aturan even-odd untuk mengisi bentuk).
def _inside_crossings(crossings, x: float) -> bool:
    """crossings 是一條水平線跟多邊形的交點（排好序），回傳 x 在不在多邊形裡面。"""
    inside = False
    for crossing in crossings:
        if x < crossing:
            break
        inside = not inside
    return inside


# Cek titik (x, y) ada di dalam persegi panjang bersudut melengkung.
# Titik dijepit ke daerah tengah yang lurus, lalu jaraknya ke titik
# jepit itu dibandingkan dengan radius sudut.
def _in_rounded_rect(x: float, y: float, left: float, top: float, right: float, bottom: float, radius: float) -> bool:
    if x < left or x > right or y < top or y > bottom:
        return False
    nx = min(max(x, left + radius), right - radius)
    ny = min(max(y, top + radius), bottom - radius)
    return (x - nx) ** 2 + (y - ny) ** 2 <= radius * radius


# Jarak terpendek dari titik (px, py) ke ruas garis a-b.
# Proyeksi titik ke garis dijepit ke rentang 0..1 supaya titik terdekat
# tidak lari melewati ujung ruas; dipakai menggambar garis/centang.
def _distance_to_segment(px: float, py: float, a, b) -> float:
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    k = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - k * dx, py - ay - k * dy)


# Render PNG dari fungsi paint(x, y) yang mengembalikan warna dan opasitas titik.
# Tiap piksel dirata-rata dari steps x steps titik contoh supaya tepian bentuk
# terlihat halus (anti-aliasing), lalu hasilnya dibungkus _png_bytes.
def _render_png(width: int, height: int, paint, steps: int = 4) -> bytes:
    """用 paint(x, y) → (r, g, b, 不透明度) 畫一張 PNG；每個像素取 steps×steps 點平均，邊緣才平滑。"""
    raw = bytearray()
    for y in range(height):
        raw.append(0)                           # PNG 每一列開頭的 filter 類型
        for x in range(width):
            r = g = b = a = 0.0
            for sy in range(steps):
                for sx in range(steps):
                    pr, pg, pb, pa = paint(x + (sx + 0.5) / steps, y + (sy + 0.5) / steps)
                    r, g, b, a = r + pr * pa, g + pg * pa, b + pb * pa, a + pa
            raw += bytes((round(r / a), round(g / a), round(b / a), round(255 * a / steps ** 2))) if a else bytes(4)
    return _png_bytes(width, height, raw)


# Gambar kotak centang sebagai PNG: kosong berupa bingkai gelap, tercentang
# berupa latar aksen dengan tanda centang putih, dan hover mencerahkan tepinya.
# Parameter gap menambah ruang transparan di kanan agar tidak menempel teks.
def make_checkbox_png(size: int, checked: bool, hover: bool = False, gap: int = 0) -> bytes:
    """勾選框圖片：沒勾是深色圓角框，勾了是藍紫色底加白色勾勾。右邊多留 gap 像素透明的空間，跟文字隔開。"""
    box = _hex_rgb(COLORS["accent_hover" if hover else "accent"] if checked else COLORS["field"])
    edge = box if checked else _hex_rgb("#B5BAC1" if hover else "#6D6F78")
    radius, border, margin = size * 0.24, max(1.0, size / 11), 0.5
    tick = [(0.27 * size, 0.52 * size), (0.43 * size, 0.68 * size), (0.74 * size, 0.35 * size)]
    stroke = size * 0.13

    def paint(x, y):
        if not _in_rounded_rect(x, y, margin, margin, size - margin, size - margin, radius):
            return 0, 0, 0, 0.0
        if checked:
            near = min(_distance_to_segment(x, y, tick[0], tick[1]), _distance_to_segment(x, y, tick[1], tick[2]))
            return (255, 255, 255, 1.0) if near <= stroke / 2 else box + (1.0,)
        inner = _in_rounded_rect(x, y, margin + border, margin + border, size - margin - border,
                                 size - margin - border, max(radius - border, 0.0))
        return (box if inner else edge) + (1.0,)
    return _render_png(size + gap, size, paint)


# Gambar ikon program (kotak membulat warna aksen dengan bintang putih)
# murni dengan Python, tanpa berkas gambar terpisah. Tiap piksel dihitung
# cakupannya dari contoh 4x4 titik supaya sudut dan bintang tepinya halus.
def make_icon_png(size: int = 64) -> bytes:
    """畫程式圖示（Discord 藍紫色圓角方塊＋白色星星），用純 Python 輸出 PNG，不需要另外的圖檔。"""
    accent = _hex_rgb(COLORS["accent"])
    radius = size * 0.23
    cx, cy = size / 2, size * 0.53
    outer, inner = size * 0.34, size * 0.145
    star = []
    for i in range(10):
        r = outer if i % 2 == 0 else inner
        angle = math.pi / 2 + i * math.pi / 5
        star.append((cx + r * math.cos(angle), cy - r * math.sin(angle)))
    edges = list(zip(star, star[1:] + star[:1]))
    steps = 4                                   # 每個像素取 4×4 個點，邊緣才會平滑
    raw = bytearray()
    for y in range(size):
        cover, white = [0] * size, [0] * size
        for sy in range(steps):
            py = y + (sy + 0.5) / steps
            dy = max(radius - py, py - (size - radius), 0.0)       # 圓角方塊在這條線上的左右範圍
            if dy >= radius:
                continue
            left = radius - math.sqrt(radius * radius - dy * dy)
            right = size - left
            crossings = sorted(x1 + (py - y1) * (x2 - x1) / (y2 - y1)
                               for (x1, y1), (x2, y2) in edges if (y1 <= py) != (y2 <= py))
            for x in range(size):
                for sx in range(steps):
                    px = x + (sx + 0.5) / steps
                    if left <= px <= right:
                        cover[x] += 1
                        if _inside_crossings(crossings, px):
                            white[x] += 1
        raw.append(0)
        for x in range(size):
            mix = white[x] / cover[x] if cover[x] else 0.0
            raw += bytes([round(c + (255 - c) * mix) for c in accent] + [round(255 * cover[x] / steps ** 2)])
    return _png_bytes(size, size, raw)


# Bungkus ikon PNG beberapa ukuran menjadi satu berkas .ico Windows untuk
# exe hasil kemasan. Header mencatat ukuran, panjang, dan offset tiap gambar;
# ukuran 256 ditulis 0 sesuai format ICO.
def make_icon_ico(sizes=(256, 64, 48, 32, 16)) -> bytes:
    """Windows 的 .ico 圖示檔（打包 exe 時用），每種尺寸都存成 PNG。"""
    images = [make_icon_png(size) for size in sizes]
    offset = 6 + 16 * len(images)
    entries = b""
    for size, data in zip(sizes, images):
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    return struct.pack("<HHH", 0, 1, len(images)) + entries + b"".join(images)


# Minta Windows 10/11 menggambar title bar jendela dengan mode gelap lewat
# DwmSetWindowAttribute, sekalian menyamakan warnanya dengan tema program.
# Di luar Windows atau bila API gagal, diam saja dan tampilan bawaan dipakai.
def use_dark_title_bar(window) -> None:
    """Windows 10／11：把視窗的標題列改成深色（不支援的 Windows 就維持原樣）。"""
    if os.name != "nt":
        return
    try:
        user32, dwmapi = ctypes.WinDLL("user32"), ctypes.WinDLL("dwmapi")
        dwmapi.DwmSetWindowAttribute.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
        user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p] + [ctypes.c_int] * 4 + [ctypes.c_uint]
        window.update_idletasks()
        hwnd = int(window.wm_frame(), 16)
        on = ctypes.c_int(1)
        for attribute in (20, 19):               # DWMWA_USE_IMMERSIVE_DARK_MODE（舊版 Windows 10 是 19）
            if dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(on), ctypes.sizeof(on)) == 0:
                break
        color = ctypes.c_int(0x00221F1E)         # Windows 11 標題列顏色 #1E1F22（COLORREF 是 0x00BBGGRR）
        dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(color), ctypes.sizeof(color))
        user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0020)   # 讓標題列馬上重畫
    except Exception:
        pass


# Di Windows, tandai proses sadar DPI supaya teks tidak buram di layar
# resolusi tinggi; coba SetProcessDpiAwareness dulu, lalu cara lama
# SetProcessDPIAware sebagai cadangan, dan diam saja bila keduanya gagal.
def enable_dpi_awareness() -> None:
    """高解析度螢幕上字才不會糊。"""
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


# ============================================================================
# 圖形介面
# ============================================================================

_TkFrame = ttk.Frame if tk is not None else object


class GamePicker(_TkFrame):
    """搜尋框＋遊戲清單，讓使用者挑遊戲（multi=True 時可 Ctrl／Shift 多選）。"""
    MAX_SHOW = 300

    # Bangun pemilih game: kotak cari, filter cakupan, tombol acak, dan
    # listbox hasil (multi=True berarti bisa Ctrl/Shift multi-pilih);
    # mode_key menyimpan cakupan, "new" yang kedaluwarsa kembali ke "all".
    def __init__(self, master, app, height: int = 7, mode_key=None, multi: bool = False):
        super().__init__(master)
        self.app = app
        self.mode_key = mode_key          # 把「範圍」存在設定的哪個欄位
        self.multi = bool(multi)          # True = 可多選，挑的全部一起執行
        self.shown = []
        self.search_var = tk.StringVar()
        self._search_job = None
        self.search_var.trace_add("write", lambda *args: self._schedule_refresh())

        row = ttk.Frame(self)
        row.pack(fill="x")
        row.columnconfigure(0, weight=1)
        search_box = ttk.Frame(row)                       # 搜尋標籤＋搜尋框＋✕
        search_box.grid(row=0, column=0, sticky="ew")
        filter_box = ttk.Frame(row)                       # 範圍＋隨機挑
        filter_box.grid(row=0, column=1, sticky="e")
        self._row, self._search_box, self._filter_box, self._narrow = row, search_box, filter_box, False
        row.bind("<Configure>", self._relayout_row)
        app.translate(ttk.Label(search_box), "search_label").pack(side="left")
        self.entry = ttk.Entry(search_box, textvariable=self.search_var, width=10)    # 寬度可以縮小，放大時會自己撐開
        self.entry.pack(side="left", fill="x", expand=True, padx=(6, 4))
        ttk.Button(search_box, text="\u2715", width=3, style="Small.TButton",
                   command=self._clear_search).pack(side="left", padx=(0, 12))
        self.entry.bind("<Return>", self._on_enter)
        self.entry.bind("<Escape>", lambda event: self._clear_search())
        self.entry.bind("<Down>", self._focus_list)
        app.translate(ttk.Label(filter_box), "filter_label").pack(side="left", padx=(0, 6))
        self.cmb_filter = ttk.Combobox(filter_box, state="readonly", width=12)
        self.cmb_filter.pack(side="left", padx=(0, 8))
        self.cmb_filter.bind("<<ComboboxSelected>>", self._on_filter_changed)
        app.translate(ttk.Button(filter_box, command=self.pick_random, style="Small.TButton"),
                      "random_pick").pack(side="left")

        self.hint = ttk.Label(self, text=t("list_loading"), style="Muted.TLabel")
        self.hint.pack(side="bottom", anchor="w", pady=(6, 0))
        box = ttk.Frame(self, style="Field.TFrame")
        box.pack(fill="both", expand=True, pady=(8, 0))
        self.listbox = tk.Listbox(box, height=height, exportselection=False, activestyle="none",
                                  selectmode="extended" if self.multi else "browse",
                                  font=app.font_normal, **app._text_colors(COLORS["field"]))
        bar = ttk.Scrollbar(box, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=bar.set)
        self.listbox.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=6)
        bar.pack(side="right", fill="y")
        self.listbox.bind("<<ListboxSelect>>", lambda event: self.update_hint())

        saved = app.state.settings.get(mode_key, "all") if mode_key else "all"
        if saved == "new" and not app.state.new_games:     # 新遊戲都過期了 → 改回全部遊戲（開機自動掛才挑得到遊戲）
            saved = "all"
            app.state.settings[mode_key] = saved
        self.cmb_filter.configure(values=self._filter_labels())
        self.cmb_filter.current(PICK_MODES.index(saved) if saved in PICK_MODES else 0)

    @staticmethod
    def _filter_labels():
        return [t("filter_all"), t("filter_opened"), t("filter_unopened"), t("filter_new")]

    # Cakupan pilihan saat ini dari indeks combobox, salah satu dari
    # all/opened/unopened/new; indeks di luar daftar dianggap "all"
    # supaya pemanggil tidak perlu memeriksa indeks combobox sendiri.
    def mode(self) -> str:
        """目前的範圍：all / opened / unopened / new"""
        index = self.cmb_filter.current()
        return PICK_MODES[index] if 0 <= index < len(PICK_MODES) else "all"

    # Ganti cakupan secara programatis dan simpan ke setting bila ada
    # mode_key; clear_search mengosongkan pencarian, sedangkan False
    # mempertahankan teks cari dan game yang sedang dipilih (ensure).
    def set_mode(self, mode: str, clear_search: bool = True) -> None:
        """切換範圍。clear_search=True 會清掉搜尋文字（才看得到這個範圍的全部遊戲）；
        False 則保留搜尋文字和目前選的遊戲。"""
        keep = None if clear_search else self._selected_now()
        self.cmb_filter.current(PICK_MODES.index(mode))
        if clear_search:
            self.search_var.set("")
        if self.mode_key:
            self.app.state.settings[self.mode_key] = self.mode()
            self.app.state.save()
        self.refresh(ensure=keep)

    # Setelah bahasa berganti, isi ulang label filter dengan bahasa baru
    # sambil mempertahankan indeks pilihan, lalu perbarui hint di bawah
    # daftar supaya teksnya ikut berganti.
    def update_texts(self) -> None:
        """切換語言時更新下拉選單的文字。"""
        index = self.cmb_filter.current()
        self.cmb_filter.configure(values=self._filter_labels())
        self.cmb_filter.current(index if 0 <= index < len(PICK_MODES) else 0)
        self.update_hint()

    def _on_filter_changed(self, event=None) -> None:
        if self.mode_key:
            self.app.state.settings[self.mode_key] = self.mode()
            self.app.state.save()
        self.refresh()

    def _keep(self, game: Game) -> bool:
        mode = self.mode()
        if mode == "opened":
            return game.id in self.app.state.opened_ids
        if mode == "unopened":
            return game.id not in self.app.state.opened_ids
        if mode == "new":
            return game.id in self.app.state.new_games
        return True

    def _relayout_row(self, event=None) -> None:
        """視窗太窄時，把「範圍」和「隨機挑」移到搜尋框下面一行，才不會被擠到看不見。"""
        need = self._search_box.winfo_reqwidth() + self._filter_box.winfo_reqwidth() + 8
        narrow = self._row.winfo_width() < need
        if narrow == self._narrow:
            return
        self._narrow = narrow
        if narrow:
            self._filter_box.grid_configure(row=1, column=0, sticky="w", pady=(6, 0))
        else:
            self._filter_box.grid_configure(row=0, column=1, sticky="e", pady=0)

    def _schedule_refresh(self) -> None:
        """打字時稍等一下才重新搜尋（連續打字不會每個字都重畫清單）。"""
        if self._search_job is not None:
            self.after_cancel(self._search_job)
        self._search_job = self.after(120, self._run_scheduled_refresh)

    def _run_scheduled_refresh(self) -> None:
        self._search_job = None
        self.refresh()

    def _clear_search(self) -> None:
        self.search_var.set("")
        self.entry.focus_set()

    def _on_enter(self, event=None):
        """在搜尋框按 Enter：立刻搜尋，並選取第一個結果。"""
        self.refresh()
        if self.shown and self.selected() is None:
            self.listbox.selection_set(0)
            self.listbox.see(0)
            self.update_hint()
        return "break"

    def _focus_list(self, event=None):
        """在搜尋框按 ↓：跳到清單，可以用方向鍵挑。"""
        if self._search_job is not None:
            self.refresh()
        if self.shown:
            if self.selected() is None:
                self.listbox.selection_set(0)
            self.listbox.focus_set()
            self.update_hint()
        return "break"

    def refresh(self, ensure=None) -> None:
        if self._search_job is not None:
            self.after_cancel(self._search_job)
            self._search_job = None
        library = self.app.library
        self.listbox.delete(0, "end")
        self.shown = []
        if library is None:
            self.update_hint()
            return
        results = library.search(self.search_var.get(), self.MAX_SHOW, keep=self._keep)
        ensured = [] if ensure is None else (list(ensure) if isinstance(ensure, (list, tuple)) else [ensure])
        missing = [g for g in ensured if all(g.id != r.id for r in results)]
        if missing:
            results = missing + results[: max(0, self.MAX_SHOW - len(missing))]
        self.shown = results
        opened, new_games = self.app.state.opened_ids, self.app.state.new_games
        for game in results:
            marks = (OPENED_MARK if game.id in opened else "") + (NEW_MARK if game.id in new_games else "")
            self.listbox.insert("end", marks + game.name)
        if ensured:
            wanted = {g.id for g in ensured}
            self.listbox.selection_clear(0, "end")
            for index, game in enumerate(results):
                if game.id in wanted:
                    self.listbox.selection_set(index)
                    self.listbox.see(index)
        self.update_hint()

    def update_hint(self) -> None:
        if self.app.library is None:
            self.hint.configure(text=t("list_loading"))
            return
        games = self.selected_games()
        if len(games) > 1:
            self.hint.configure(text=t("picked_multi", count=len(games),
                                       names=", ".join(g.name for g in games)))
        elif games:
            self.hint.configure(text=t("picked", name=games[0].name, exe=games[0].exe))
        else:
            more = "+" if len(self.shown) >= self.MAX_SHOW else ""
            self.hint.configure(text=t("search_count", count=len(self.shown), more=more))

    def selected_games(self):
        """目前選的全部遊戲（多選清單會回傳多款，順序照清單）。"""
        return [self.shown[int(i)] for i in self.listbox.curselection()
                if 0 <= int(i) < len(self.shown)]

    def selected(self):
        games = self.selected_games()
        return games[0] if games else None

    def select_game(self, game: Game) -> None:
        """選取一款遊戲（不在目前清單裡的話會放到最上面）。"""
        self.refresh(ensure=game)

    def _selected_now(self):
        """目前選的遊戲（清單重新下載過的話，換成新清單裡的同一款；新清單沒有就回傳 None）。"""
        games = self.selected_games()
        library = self.app.library
        if library is not None:
            games = [library.by_id[g.id] for g in games if g.id in library.by_id]
        return games if self.multi else (games[0] if games else None)

    def refresh_keep(self) -> None:
        """重新整理清單（更新「開過」「新遊戲」記號），保留目前選的遊戲。"""
        self.refresh(ensure=self._selected_now())

    def pick_random(self) -> None:
        if self.app.library is None:
            return
        picks = self.app.idler.pick_games(1, self.mode())
        if picks:
            self.select_game(picks[0])
        else:
            messagebox.showinfo(t("app_name"), t("no_match"))


class App:
    def __init__(self, root, autostart: bool = False):
        self.root = root
        self.autostart = autostart
        self.events = queue.Queue()          # 背景執行緒 → 主執行緒 的訊息
        self.state = State(STATE_FILE)
        self.state.load()
        set_language(resolve_language(self.state.settings["language"]))
        self.library = None
        self.library_error = None
        self.runner = None
        self.runner_error = None
        self.discord_running = None
        self.discord_checked = False
        self.stream_game = None
        self._auto_started = False
        self._opened_seen = -1               # 用來發現「開過」名單有變動，更新清單上的記號
        self._checking = False               # 「檢查並修復」進行中
        self._library_loading = True         # 遊戲清單下載／讀取中
        self._library_loaded_at = time.time()  # 上次開始載入遊戲清單的時間
        self._new_games_dialog_open = False
        self._auto_stop_job = None           # 自動停止設定「等一下再套用」的計時器
        self._language_updaters = []         # 切換語言時要重新設定文字的元件
        self.idler = Idler(self.state, self.log)

        self._init_vars()
        self._build_ui()
        self._bind_traces()
        self.apply_language()
        self.root.report_callback_exception = self._report_error
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        if self.var_boot.get():
            try:
                set_autostart(True)          # 資料夾搬過的話，更新開機啟動的路徑
            except Exception:
                pass

        self.log(t("started_app", app=t("app_name"), version=VERSION, folder=DATA_DIR))
        threading.Thread(target=self._setup_worker, daemon=True).start()
        threading.Thread(target=self._discord_worker, daemon=True).start()
        self.root.after(200, self._poll_events)
        self.root.after(1000, self._tick)
        self.root.after(LIST_CHECK_MS, self._auto_refresh_library)
        self.root.after(5000, self._auto_check_updates)
        self.root.after(50, lambda: use_dark_title_bar(self.root))

    # ---------- 變數 ----------
    def _init_vars(self) -> None:
        s = self.state.settings
        self.var_hours_current = tk.IntVar(value=s["hours_current"])
        self.var_hours_parallel = tk.IntVar(value=s["hours_parallel"])
        self.var_games_current = tk.IntVar(value=s["games_current"])
        self.var_games_target = tk.IntVar(value=s["games_target"])
        self.var_games_buffer = tk.IntVar(value=s["games_buffer"])
        self.var_minutes = tk.IntVar(value=s["minutes_per_game"])
        self.var_variety_parallel = tk.IntVar(value=s["variety_parallel"])
        self.var_then_hours = tk.BooleanVar(value=s["then_hours"])
        self.var_minimized = tk.BooleanVar(value=s["minimized"])
        self.var_auto_start = tk.BooleanVar(value=s["auto_start"])
        self.var_auto_stop = tk.BooleanVar(value=s["auto_stop"])
        self.var_auto_stop_hours = tk.DoubleVar(value=s["auto_stop_hours"])
        self.var_boot = tk.BooleanVar(value=get_autostart())
        self.var_stream_current = tk.IntVar(value=s["stream_current"])
        self.var_check_updates = tk.BooleanVar(value=s["check_updates"])
        self._update_state = ()          # ("checking",) / ("available", 版本, 網址) / ("current",) / ("none",) / ("error", 原因) / ("notcfg",)
        self._update_checking = False
        self._update_url = ""

    def _bind_traces(self) -> None:
        for var in (self.var_hours_current, self.var_games_current, self.var_games_target,
                    self.var_games_buffer, self.var_minutes, self.var_variety_parallel,
                    self.var_stream_current):
            var.trace_add("write", lambda *args: self._refresh_calcs())
        self.var_auto_stop_hours.trace_add("write", self._apply_auto_stop)    # 打字、按箭頭、滾輪都算

    @staticmethod
    def _int(var, default: int, low: int, high: int) -> int:
        """安全地讀取數字輸入框（打錯字就用預設值）。"""
        try:
            value = int(var.get())
        except (tk.TclError, ValueError, TypeError):
            return default
        return max(low, min(high, value))

    def _read_auto_stop_hours(self):
        """自動停止輸入框裡的小時數（可以有小數）；打錯字、太小或太大就回傳 None。"""
        try:
            value = float(self.var_auto_stop_hours.get())
        except (tk.TclError, ValueError, TypeError):
            return None
        low, high = AUTO_STOP_LIMITS
        return value if math.isfinite(value) and low <= value <= high else None

    def _auto_stop_seconds(self):
        """有勾「掛滿幾小時後自動停止」就回傳秒數，沒勾回傳 None。輸入框打錯就用上次有效的值。"""
        if not self.var_auto_stop.get():
            return None
        hours = self._read_auto_stop_hours()
        if hours is None:
            hours = self.state.settings["auto_stop_hours"]
        return hours * 3600

    # ---------- 語言 ----------
    def translate(self, widget, key: str):
        """設定元件上的文字，之後切換語言時會自動換成另一種語言。"""
        def update():
            widget.configure(text=t(key))
        update()
        self._language_updaters.append(update)
        return widget

    def _add_tab(self, notebook, tab, key: str) -> None:
        notebook.add(tab, text=t(key))
        self._language_updaters.append(lambda: notebook.tab(tab, text=t(key)))

    def apply_language(self) -> None:
        """把整個畫面換成目前的語言。"""
        self.root.title(f"{t('app_name')} v{VERSION}")
        for update in self._language_updaters:
            update()
        self._render_top_labels()
        self._render_help()
        self.picker_hours.update_texts()
        self.picker_stream.update_texts()
        self._refresh_calcs()
        self._refresh_status()

    def _on_language_selected(self, event=None) -> None:
        index = self.cmb_language.current()
        choice = LANGUAGE_CHOICES[index] if 0 <= index < len(LANGUAGE_CHOICES) else "auto"
        self.state.settings["language"] = choice
        self.state.save()
        set_language(resolve_language(choice))
        self.apply_language()
        self.log(t("language_changed"))

    # ---------- 介面 ----------
    def _setup_fonts(self) -> None:
        families = set(tkfont.families(self.root))
        family = next((f for f in ("Microsoft JhengHei UI", "Microsoft JhengHei", "Segoe UI") if f in families), None)
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
            try:
                font = tkfont.nametofont(name)
                if family:
                    font.configure(family=family, size=10)
            except tk.TclError:
                pass
        self.font_normal = tkfont.nametofont("TkDefaultFont")
        self.font_bold = self.font_normal.copy()
        self.font_bold.configure(weight="bold")
        self.font_small = self.font_normal.copy()
        self.font_small.configure(size=9)
        self.font_small_bold = self.font_normal.copy()
        self.font_small_bold.configure(size=9, weight="bold")
        self.font_status = self.font_normal.copy()
        self.font_status.configure(size=11, weight="bold")
        self.font_title = self.font_normal.copy()
        self.font_title.configure(size=15, weight="bold")

    def _setup_theme(self) -> None:
        """Discord 風格的深色主題：用 tkinter 內建的 clam 主題重新上色，不需要另外安裝任何東西。"""
        c = COLORS
        root = self.root
        root.configure(background=c["root"])
        style = ttk.Style(root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", background=c["panel"], foreground=c["text"], fieldbackground=c["field"],
                        bordercolor=c["line"], lightcolor=c["panel"], darkcolor=c["panel"],
                        troughcolor=c["field"], focuscolor=c["accent"], selectbackground=c["accent"],
                        selectforeground="#FFFFFF", insertcolor=c["bright"], arrowcolor=c["muted"],
                        font=self.font_normal)

        # 背景：root（最底層）、card（卡片）、panel（分頁內容，預設）
        style.configure("TFrame", background=c["panel"])
        style.configure("Root.TFrame", background=c["root"])
        style.configure("Card.TFrame", background=c["card"])
        style.configure("Field.TFrame", background=c["field"])
        style.configure("TLabel", background=c["panel"], foreground=c["text"])
        style.configure("Muted.TLabel", background=c["panel"], foreground=c["muted"])
        style.configure("Root.TLabel", background=c["root"], foreground=c["text"])
        style.configure("RootMuted.TLabel", background=c["root"], foreground=c["muted"], font=self.font_small)
        style.configure("Section.TLabel", background=c["root"], foreground=c["muted"], font=self.font_small_bold)
        style.configure("Title.TLabel", background=c["root"], foreground=c["bright"], font=self.font_title)
        style.configure("Pill.TLabel", background=c["accent"], foreground="#FFFFFF", font=self.font_small_bold,
                        padding=(8, 1))
        style.configure("Card.TLabel", background=c["card"], foreground=c["text"])
        style.configure("CardMuted.TLabel", background=c["card"], foreground=c["muted"])
        style.configure("Status.TLabel", background=c["card"], foreground=c["bright"], font=self.font_status)
        style.configure("TSeparator", background=c["line"])

        # 按鈕：一般（灰）、Accent（藍紫，主要動作）、Danger（紅，停止）。拿掉舊式的虛線焦點框。
        style.layout("TButton", [("Button.border", {"sticky": "nswe", "border": "1", "children": [
            ("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})]})])
        for name, normal, hover, press in (("TButton", "button", "button_hover", "button_press"),
                                           ("Accent.TButton", "accent", "accent_hover", "accent_press"),
                                           ("Danger.TButton", "danger", "danger_hover", "danger_press")):
            colors = [("disabled", c["disabled"]), ("pressed", c[press]), ("active", c[hover])]
            style.configure(name, background=c[normal], foreground="#FFFFFF", bordercolor=c[normal],
                            lightcolor=c[normal], darkcolor=c[normal], relief="flat", padding=(16, 6),
                            anchor="center", font=self.font_bold)
            style.map(name, background=colors, bordercolor=colors, lightcolor=colors, darkcolor=colors,
                      foreground=[("disabled", c["disabled_text"])])
        style.configure("Small.TButton", padding=(12, 3), font=self.font_normal)      # 跟輸入框一樣高的小按鈕

        # 使用紀錄的表格
        style.configure("Treeview", background=c["field"], fieldbackground=c["field"], foreground=c["text"],
                        bordercolor=c["field"], lightcolor=c["field"], darkcolor=c["field"], borderwidth=0,
                        rowheight=26, font=self.font_normal)
        style.map("Treeview", background=[("selected", c["accent"])], foreground=[("selected", "#FFFFFF")])
        style.configure("Treeview.Heading", background=c["card"], foreground=c["muted"], relief="flat",
                        borderwidth=0, padding=(8, 5), font=self.font_small_bold)
        style.map("Treeview.Heading", background=[("active", c["hover"])])

        # 勾選框：自己畫的圓角勾選框圖片（畫不出來就用 clam 原本的）
        indicator = "Checkbutton.indicator"
        try:
            size, gap = max(14, round(16 * self.ui_scale)), round(7 * self.ui_scale)
            images = {}
            for name, checked, hover in (("off", False, False), ("off_hover", False, True),
                                         ("on", True, False), ("on_hover", True, True)):
                png = make_checkbox_png(size, checked, hover, gap)
                images[name] = tk.PhotoImage(master=root, data=base64.b64encode(png).decode("ascii"))
            self._check_images = images                  # 要留著，不然圖片會被回收
            style.element_create("Badge.Checkbutton.indicator", "image", images["off"],
                                 ("selected", "active", images["on_hover"]), ("selected", images["on"]),
                                 ("active", images["off_hover"]), sticky="")
            indicator = "Badge.Checkbutton.indicator"
        except Exception:
            write_log_file("[ERROR] " + traceback.format_exc())
        style.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
            (indicator, {"side": "left", "sticky": ""}),
            ("Checkbutton.label", {"side": "left", "sticky": "nswe"})]})])
        style.configure("TCheckbutton", background=c["panel"], foreground=c["text"], indicatorbackground=c["field"],
                        indicatorforeground="#FFFFFF", upperbordercolor=c["line"], lowerbordercolor=c["line"],
                        indicatormargin=(0, 0, 8, 0), padding=(0, 2))
        style.map("TCheckbutton", background=[("active", c["panel"])],
                  foreground=[("disabled", c["disabled_text"]), ("active", c["bright"])],
                  indicatorbackground=[("selected", c["accent"]), ("active", c["hover"])],
                  upperbordercolor=[("selected", c["accent"])], lowerbordercolor=[("selected", c["accent"])])

        # 輸入框、數字框、下拉選單
        for name in ("TEntry", "TSpinbox", "TCombobox"):
            style.configure(name, fieldbackground=c["field"], foreground=c["bright"], background=c["field"],
                            bordercolor=c["line"], lightcolor=c["field"], darkcolor=c["field"],
                            arrowcolor=c["muted"], insertcolor=c["bright"], padding=(6, 3))
            style.map(name, bordercolor=[("focus", c["accent"])], lightcolor=[("focus", c["field"])],
                      fieldbackground=[("disabled", c["disabled"]), ("readonly", c["field"])],
                      foreground=[("disabled", c["disabled_text"])], arrowcolor=[("active", c["bright"])],
                      background=[("pressed", c["hover"]), ("active", c["hover"])])
        style.map("TCombobox", selectbackground=[("readonly", c["field"])],
                  selectforeground=[("readonly", c["bright"])])
        for option, value in (("background", c["card"]), ("foreground", c["text"]),
                              ("selectBackground", c["accent"]), ("selectForeground", "#FFFFFF"),
                              ("font", self.font_normal), ("borderWidth", 0), ("relief", "flat")):
            root.option_add("*TCombobox*Listbox." + option, value)      # 下拉選單展開後的清單

        # 分頁標籤
        style.configure("TNotebook", background=c["root"], borderwidth=0, bordercolor=c["root"],
                        lightcolor=c["root"], darkcolor=c["root"], tabmargins=(0, 0, 0, 0))
        style.layout("TNotebook.Tab", [("Notebook.tab", {"sticky": "nswe", "children": [
            ("Notebook.padding", {"side": "top", "sticky": "nswe", "children": [
                ("Notebook.label", {"side": "top", "sticky": ""})]})]})])
        style.configure("TNotebook.Tab", background=c["root"], foreground=c["muted"], padding=(18, 8),
                        bordercolor=c["root"], lightcolor=c["root"], darkcolor=c["root"], font=self.font_bold)
        tab_colors = [("selected", c["panel"]), ("active", c["card"])]
        style.map("TNotebook.Tab", background=tab_colors, bordercolor=tab_colors, lightcolor=tab_colors,
                  darkcolor=tab_colors, foreground=[("selected", c["bright"]), ("active", c["text"])],
                  padding=[("selected", (18, 8))], expand=[("selected", (0, 0, 0, 0))])

        # 進度條、捲軸（沒有上下箭頭的細捲軸）
        style.configure("Horizontal.TProgressbar", troughcolor=c["field"], background=c["accent"],
                        bordercolor=c["field"], lightcolor=c["accent"], darkcolor=c["accent"], thickness=10)
        style.layout("Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
            ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
        for name, trough in (("Vertical.TScrollbar", c["field"]), ("Card.Vertical.TScrollbar", c["card"])):
            style.configure(name, troughcolor=trough, background=c["button"], bordercolor=trough,
                            lightcolor=c["button"], darkcolor=c["button"], arrowsize=10, gripcount=0)
            thumb = [("pressed", c["button_hover"]), ("active", c["button_hover"])]
            style.map(name, background=thumb, lightcolor=thumb, darkcolor=thumb)

    @staticmethod
    def _text_colors(background: str) -> dict:
        """tk.Text、tk.Listbox 的深色設定（這兩種元件不吃 ttk 主題）。"""
        c = COLORS
        return {"background": background, "foreground": c["text"], "selectbackground": c["accent"],
                "selectforeground": "#FFFFFF", "relief": "flat", "borderwidth": 0, "highlightthickness": 0}

    def _make_icons(self) -> None:
        """程式圖示（視窗左上角、工作列）。畫不出來也沒關係，就用預設圖示。"""
        self.icon_large = self.icon_small = None
        try:
            self.icon_large = tk.PhotoImage(master=self.root, data=base64.b64encode(make_icon_png(64)).decode("ascii"))
            self.icon_small = tk.PhotoImage(master=self.root, data=base64.b64encode(make_icon_png(32)).decode("ascii"))
            self.root.iconphoto(True, self.icon_large, self.icon_small)
        except Exception:
            write_log_file("[ERROR] " + traceback.format_exc())

    def _build_ui(self) -> None:
        root = self.root
        try:      # 螢幕縮放 125%、150% 時，視窗跟著放大，並且不要超出螢幕
            factor = max(1.0, float(root.tk.call("tk", "scaling")) / (96 / 72))
            width = min(int(880 * factor), root.winfo_screenwidth() - 40)
            height = min(int(820 * factor), root.winfo_screenheight() - 80)
        except (tk.TclError, ValueError, TypeError):
            factor, width, height = 1.0, 880, 820
        self.wrap = int(800 * factor)            # 說明文字的換行寬度
        self.ui_scale = factor
        root.geometry(f"{width}x{height}")
        root.minsize(min(int(780 * factor), width), min(int(640 * factor), height))
        self._setup_fonts()
        self._setup_theme()
        self._make_icons()

        # ---- 標題列：圖示、名稱、版本、語言 ----
        header = ttk.Frame(root, style="Root.TFrame", padding=(16, 12, 16, 2))
        header.pack(fill="x")
        if self.icon_small is not None:
            ttk.Label(header, image=self.icon_small, style="Root.TLabel").pack(side="left", padx=(0, 10))
        self.translate(ttk.Label(header, style="Title.TLabel"), "app_name").pack(side="left")
        ttk.Label(header, text="v" + VERSION, style="Pill.TLabel").pack(side="left", padx=(10, 0))
        self.lbl_update_chip = ttk.Label(header, text="", style="Pill.TLabel", cursor="hand2")     # 有新版本時才會顯示
        self.lbl_update_chip.bind("<Button-1>", lambda event: self.open_update_page())
        language_box = ttk.Frame(header, style="Root.TFrame")
        language_box.pack(side="right")
        ttk.Label(language_box, text="語言 / Language / Bahasa", style="RootMuted.TLabel").pack(side="left", padx=(0, 6))
        self.cmb_language = ttk.Combobox(language_box, state="readonly", width=16, values=LANGUAGE_LABELS)
        self.cmb_language.current(LANGUAGE_CHOICES.index(self.state.settings["language"]))
        self.cmb_language.bind("<<ComboboxSelected>>", self._on_language_selected)
        self.cmb_language.pack(side="left")

        # ---- 狀態卡片：目前狀態、全部停止、Discord／執行器／遊戲清單 ----
        card = ttk.Frame(root, style="Card.TFrame", padding=(16, 12))
        card.pack(fill="x", padx=12, pady=(10, 0))
        card.columnconfigure(0, weight=1)
        self.lbl_status = ttk.Label(card, style="Status.TLabel")
        self.lbl_status.grid(row=0, column=0, sticky="w")
        self.lbl_total = ttk.Label(card, text="", style="CardMuted.TLabel")
        self.lbl_total.grid(row=1, column=0, sticky="w", pady=(2, 0))
        self.btn_stop_all = self.translate(ttk.Button(card, command=self.stop_all, style="Danger.TButton"),
                                           "stop_all")
        self.btn_stop_all.grid(row=0, column=1, rowspan=2, sticky="e")
        ttk.Separator(card).grid(row=2, column=0, columnspan=2, sticky="ew", pady=10)
        chips = ttk.Frame(card, style="Card.TFrame")
        chips.grid(row=3, column=0, columnspan=2, sticky="ew")
        chips.columnconfigure(3, weight=1)
        self.lbl_discord = ttk.Label(chips, style="Card.TLabel")
        self.lbl_discord.grid(row=0, column=0, sticky="w")
        self.btn_discord = self.translate(ttk.Button(chips, command=self.open_discord, style="Small.TButton"),
                                          "open_discord")
        self.btn_discord.grid(row=0, column=1, sticky="w", padx=(8, 0))
        self.lbl_runner = ttk.Label(chips, style="Card.TLabel")
        self.lbl_runner.grid(row=0, column=2, sticky="w", padx=(28, 0))
        self.lbl_library = ttk.Label(chips, style="CardMuted.TLabel")
        self.lbl_library.grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self.btn_reload = self.translate(ttk.Button(chips, command=self.reload_library, state="disabled",
                                                    style="Small.TButton"), "reload_list")
        self.btn_reload.grid(row=1, column=3, sticky="e", pady=(6, 0))

        # ---- 紀錄（先放在最下面，視窗太矮時才不會被擠掉）----
        log_box = ttk.Frame(root, style="Root.TFrame", padding=(12, 0, 12, 12))
        log_box.pack(side="bottom", fill="x")
        self._log_box, self._log_hidden, self._log_level, self._layout_job = log_box, False, 0, None
        self.translate(ttk.Label(log_box, style="Section.TLabel"), "log_title").pack(anchor="w", pady=(0, 4))
        log_card = ttk.Frame(log_box, style="Card.TFrame")
        log_card.pack(fill="x")
        self.txt_log = tk.Text(log_card, height=5, wrap="word", state="disabled", font=self.font_small,
                               padx=12, pady=8, **self._text_colors(COLORS["card"]))
        scroll = ttk.Scrollbar(log_card, orient="vertical", command=self.txt_log.yview,
                               style="Card.Vertical.TScrollbar")
        self.txt_log.configure(yscrollcommand=scroll.set)
        self.txt_log.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y", pady=4)

        notebook = ttk.Notebook(root)
        notebook.pack(fill="both", expand=True, padx=12, pady=(12, 12))
        self.notebook = notebook
        self._build_hours_tab(notebook)
        self._build_variety_tab(notebook)
        self._build_stream_tab(notebook)
        self._build_history_tab(notebook)
        self._build_help_tab(notebook)
        self._build_credits_tab(notebook)
        root.bind("<Configure>", self._on_root_configure)
        root.after(200, self._apply_height_layout)

    # 視窗高度（縮放前的像素）低於這些值時，先把紀錄縮成 2 行、再整個收起來，
    # 把空間留給遊戲清單；不然矮螢幕上遊戲清單和搜尋列會被壓到看不見。
    LOG_SHORT_BELOW = 800
    LOG_HIDE_BELOW = 740

    def _on_root_configure(self, event) -> None:
        if event.widget is not self.root:
            return
        if self._layout_job is not None:
            self.root.after_cancel(self._layout_job)
        self._layout_job = self.root.after(60, self._apply_height_layout)

    def _apply_height_layout(self) -> None:
        self._layout_job = None
        height = self.root.winfo_height() / max(self.ui_scale, 1.0)
        level = 2 if height < self.LOG_HIDE_BELOW else 1 if height < self.LOG_SHORT_BELOW else 0
        if level == self._log_level:
            return
        self._log_level = level
        if level == 2:
            if not self._log_hidden:
                self._log_box.pack_forget()
                self._log_hidden = True
            return
        self.txt_log.configure(height=2 if level == 1 else 5)
        if self._log_hidden:
            self._log_box.pack(side="bottom", fill="x", before=self.notebook)
            self._log_hidden = False

    def _build_hours_tab(self, notebook) -> None:
        tab = ttk.Frame(notebook, padding=(16, 14))
        self.tab_hours = tab
        self._add_tab(notebook, tab, "tab_hours")
        self.translate(ttk.Label(tab, justify="left", wraplength=self.wrap, style="Muted.TLabel"),
                       "hours_intro").pack(anchor="w")

        # 下面的設定和按鈕從底部往上排：視窗太矮時只會縮短遊戲清單，按鈕不會被擠掉
        self.lbl_hours_info = ttk.Label(tab, text="", wraplength=self.wrap, justify="left", style="Muted.TLabel")
        self.lbl_hours_info.pack(side="bottom", anchor="w", pady=(8, 0))

        row = ttk.Frame(tab)
        row.pack(side="bottom", fill="x", pady=(14, 0))
        self.btn_hours = ttk.Button(row, command=self.toggle_hours, style="Accent.TButton")
        self.btn_hours.pack(side="left")
        self.btn_back = self.translate(ttk.Button(row, command=self.back_hours_game, state="disabled"), "swap_back")
        self.btn_back.pack(side="left", padx=(8, 0))
        self.btn_swap = self.translate(ttk.Button(row, command=self.swap_hours_game, state="disabled"), "swap_game")
        self.btn_swap.pack(side="left", padx=(8, 0))

        row = ttk.Frame(tab)
        row.pack(side="bottom", fill="x", pady=(8, 0))
        self.translate(ttk.Checkbutton(row, variable=self.var_boot, command=self.toggle_boot),
                       "boot_start").pack(side="left")
        self.translate(ttk.Checkbutton(row, variable=self.var_auto_start, command=self._save_settings),
                       "auto_start").pack(side="left", padx=(24, 0))

        row = ttk.Frame(tab)
        row.pack(side="bottom", fill="x", pady=(8, 0))
        self.translate(ttk.Checkbutton(row, variable=self.var_auto_stop, command=self._apply_auto_stop),
                       "auto_stop_label").pack(side="left")
        low, high = AUTO_STOP_LIMITS
        spin = ttk.Spinbox(row, from_=low, to=high, increment=0.5, width=7, textvariable=self.var_auto_stop_hours)
        spin.pack(side="left", padx=(6, 0))
        spin.bind("<FocusOut>", self._tidy_auto_stop_text)    # 數字改了會自動套用（見 _bind_traces）
        self.translate(ttk.Label(row), "auto_stop_unit").pack(side="left", padx=(6, 0))

        row = ttk.Frame(tab)
        row.pack(side="bottom", fill="x", pady=(8, 0))
        self.translate(ttk.Label(row), "hours_current_label").pack(side="left")
        ttk.Spinbox(row, from_=0, to=1000000, width=8, textvariable=self.var_hours_current).pack(side="left",
                                                                                               padx=(6, 0))
        self.lbl_hours_calc = ttk.Label(row, text="", style="Muted.TLabel")
        self.lbl_hours_calc.pack(side="left", padx=(10, 0))

        row = ttk.Frame(tab)
        row.pack(side="bottom", fill="x", pady=(10, 0))
        self.translate(ttk.Label(row), "parallel_label").pack(side="left")
        ttk.Spinbox(row, from_=1, to=MAX_PARALLEL, width=4, textvariable=self.var_hours_parallel).pack(side="left",
                                                                                                     padx=(6, 0))
        self.translate(ttk.Label(row), "games_unit").pack(side="left", padx=(6, 24))
        self.translate(ttk.Checkbutton(row, variable=self.var_minimized), "minimize_windows").pack(side="left")

        self.picker_hours = GamePicker(tab, self, height=6, mode_key="hours_pick", multi=True)
        self.picker_hours.pack(fill="both", expand=True, pady=(12, 0))

    def _build_variety_tab(self, notebook) -> None:
        tab = ttk.Frame(notebook, padding=(16, 14))
        self._add_tab(notebook, tab, "tab_variety")
        self.translate(ttk.Label(tab, justify="left", wraplength=self.wrap, style="Muted.TLabel"),
                       "variety_intro").pack(anchor="w")

        grid = ttk.Frame(tab)
        grid.pack(fill="x", pady=(12, 0))
        fields = [
            ("games_current_label", self.var_games_current, 0, 100000),
            ("games_target_label", self.var_games_target, 1, 100000),
            ("games_buffer_label", self.var_games_buffer, 0, 100),
            ("minutes_label", self.var_minutes, 1, 240),
            ("variety_parallel_label", self.var_variety_parallel, 1, MAX_PARALLEL),
        ]
        for index, (key, var, low, high) in enumerate(fields):
            self.translate(ttk.Label(grid), key).grid(row=index, column=0, sticky="w", pady=3)
            ttk.Spinbox(grid, from_=low, to=high, width=8, textvariable=var).grid(row=index, column=1, sticky="w",
                                                                                  padx=(10, 0), pady=3)

        self.lbl_variety_plan = ttk.Label(tab, text="", wraplength=self.wrap, justify="left")
        self.lbl_variety_plan.pack(anchor="w", pady=(10, 0))
        self.translate(ttk.Checkbutton(tab, variable=self.var_then_hours), "then_hours").pack(anchor="w", pady=(8, 0))

        row = ttk.Frame(tab)
        row.pack(fill="x", pady=(14, 0))
        self.btn_variety = ttk.Button(row, command=self.toggle_variety, style="Accent.TButton")
        self.btn_variety.pack(side="left")
        self.translate(ttk.Button(row, command=self.clear_played), "clear_played").pack(side="left", padx=(8, 0))

        self.progress = ttk.Progressbar(tab, mode="determinate", maximum=1)
        self.progress.pack(fill="x", pady=(14, 0))
        self.lbl_variety_info = ttk.Label(tab, text="", wraplength=self.wrap, justify="left")
        self.lbl_variety_info.pack(anchor="w", pady=(8, 0))
        self.lbl_played = ttk.Label(tab, text="", style="Muted.TLabel")
        self.lbl_played.pack(anchor="w", pady=(4, 0))

    def _build_stream_tab(self, notebook) -> None:
        tab = ttk.Frame(notebook, padding=(16, 14))
        self._add_tab(notebook, tab, "tab_stream")
        self.translate(ttk.Label(tab, justify="left", wraplength=self.wrap, style="Muted.TLabel"),
                       "stream_intro").pack(anchor="w")

        self.lbl_stream_info = ttk.Label(tab, text="", style="Muted.TLabel")
        self.lbl_stream_info.pack(side="bottom", anchor="w", pady=(8, 0))

        row = ttk.Frame(tab)
        row.pack(side="bottom", fill="x", pady=(14, 0))
        self.btn_stream_open = self.translate(ttk.Button(row, command=self.open_stream, style="Accent.TButton"),
                                              "open_stream")
        self.btn_stream_open.pack(side="left")
        self.btn_stream_close = self.translate(ttk.Button(row, command=self.close_stream, state="disabled"),
                                               "close_stream")
        self.btn_stream_close.pack(side="left", padx=(8, 0))

        row = ttk.Frame(tab)
        row.pack(side="bottom", fill="x", pady=(10, 0))
        self.translate(ttk.Label(row), "stream_current_label").pack(side="left")
        ttk.Spinbox(row, from_=0, to=1000000, width=8, textvariable=self.var_stream_current).pack(side="left",
                                                                                                padx=(6, 0))
        self.lbl_stream_calc = ttk.Label(row, text="", style="Muted.TLabel")
        self.lbl_stream_calc.pack(side="left", padx=(10, 0))

        self.picker_stream = GamePicker(tab, self, height=6, mode_key="stream_pick")
        self.picker_stream.pack(fill="both", expand=True, pady=(12, 0))

    HISTORY_SORTS = ("recent", "count", "time", "name")

    def _history_sort_labels(self):
        return [t("sort_recent"), t("sort_count"), t("sort_time"), t("sort_name")]

    def _build_history_tab(self, notebook) -> None:
        tab = ttk.Frame(notebook, padding=(16, 14))
        self.tab_history = tab
        self._add_tab(notebook, tab, "tab_history")

        row = ttk.Frame(tab)
        row.pack(fill="x")
        self.translate(ttk.Label(row), "history_search").pack(side="left")
        self.var_history_search = tk.StringVar()
        ttk.Entry(row, textvariable=self.var_history_search, width=10).pack(side="left", fill="x", expand=True,
                                                                           padx=(6, 12))
        self.var_history_search.trace_add("write", lambda *args: self._refresh_history())
        self.translate(ttk.Label(row), "history_sort").pack(side="left", padx=(0, 6))
        self.cmb_history_sort = ttk.Combobox(row, state="readonly", width=14, values=self._history_sort_labels())
        self.cmb_history_sort.current(0)
        self.cmb_history_sort.pack(side="left")
        self.cmb_history_sort.bind("<<ComboboxSelected>>", lambda event: self._refresh_history())

        # 下面的資訊和按鈕從底部往上排：視窗太矮時只會縮短表格
        self.lbl_history_info = ttk.Label(tab, text="", style="Muted.TLabel")
        self.lbl_history_info.pack(side="bottom", anchor="w", pady=(8, 0))
        row = ttk.Frame(tab)
        row.pack(side="bottom", fill="x", pady=(12, 0))
        self.translate(ttk.Button(row, command=self.use_history_game, style="Accent.TButton"),
                       "history_use").pack(side="left")
        self.translate(ttk.Button(row, command=self.clear_history), "history_clear").pack(side="left", padx=(8, 0))

        box = ttk.Frame(tab, style="Field.TFrame")
        box.pack(fill="both", expand=True, pady=(10, 0))
        self.tree_history = ttk.Treeview(box, columns=("name", "last", "count", "time"), show="headings",
                                         selectmode="browse", height=6)
        for column, width, anchor, stretch in (("name", 260, "w", True), ("last", 130, "w", False),
                                               ("count", 60, "e", False), ("time", 110, "e", False)):
            self.tree_history.column(column, width=width, minwidth=50, anchor=anchor, stretch=stretch)
        bar = ttk.Scrollbar(box, orient="vertical", command=self.tree_history.yview)
        self.tree_history.configure(yscrollcommand=bar.set)
        self.tree_history.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=6)
        bar.pack(side="right", fill="y")
        self.tree_history.bind("<Double-1>", lambda event: self.use_history_game())
        notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        self._language_updaters.append(self._update_history_texts)
        self._update_history_texts()

    def _update_history_texts(self) -> None:
        for column, key in (("name", "col_game"), ("last", "col_last"), ("count", "col_count"),
                            ("time", "col_time")):
            self.tree_history.heading(column, text=t(key))
        index = self.cmb_history_sort.current()
        self.cmb_history_sort.configure(values=self._history_sort_labels())
        self.cmb_history_sort.current(index if 0 <= index < len(self.HISTORY_SORTS) else 0)
        self._refresh_history()

    def _on_tab_changed(self, event=None) -> None:
        try:
            current = self.notebook.select()
        except tk.TclError:
            return
        if current == str(self.tab_history):
            self._refresh_history()

    def _history_rows(self):
        """(遊戲 ID, 名稱, 上次使用時間, 次數, 累計秒數)。舊版只記「開過」的遊戲也列出來（沒有詳細資料）。"""
        rows = [(key, entry["name"], entry["last"], entry["count"], entry["seconds"])
                for key, entry in self.state.history.items()]
        if self.library is not None:
            for key in self.state.opened_ids:
                game = self.library.by_id.get(key)
                if key not in self.state.history and game is not None:
                    rows.append((key, game.name, 0.0, 0, 0.0))
        return rows

    def _refresh_history(self) -> None:
        if not hasattr(self, "tree_history"):
            return
        query = fold_text(self.var_history_search.get())
        rows = [row for row in self._history_rows() if not query or query in fold_text(row[1])]
        sort = self.HISTORY_SORTS[max(0, self.cmb_history_sort.current())]
        if sort == "count":
            rows.sort(key=lambda row: (-row[3], row[1].lower()))
        elif sort == "time":
            rows.sort(key=lambda row: (-row[4], row[1].lower()))
        elif sort == "name":
            rows.sort(key=lambda row: row[1].lower())
        else:
            rows.sort(key=lambda row: (-row[2], row[1].lower()))
        selected = self.tree_history.selection()
        self.tree_history.delete(*self.tree_history.get_children())
        for key, name, last, count, seconds in rows:
            if count:
                values = (name, time.strftime("%Y-%m-%d %H:%M", time.localtime(last)), count,
                          fmt_hours_minutes(seconds))
            else:
                values = (name, t("history_older"), "-", "-")
            self.tree_history.insert("", "end", iid=key, values=values)
        for key in selected:
            if self.tree_history.exists(key):
                self.tree_history.selection_set(key)
                self.tree_history.see(key)
                break
        if rows:
            total = sum(row[4] for row in rows)
            self.lbl_history_info.configure(text=t("history_summary", count=len(rows), time=fmt_hours_minutes(total)))
        else:
            self.lbl_history_info.configure(text=t("history_empty"))

    def use_history_game(self) -> None:
        """用選到的遊戲：正在掛時數就直接換成這款（原本那款可以按「回到上一款」回去）；沒在掛就先選好。"""
        selected = self.tree_history.selection()
        if not selected:
            messagebox.showinfo(t("app_name"), t("history_pick_first"))
            return
        if not self._check_ready():
            return
        game = self.library.by_id.get(selected[0])
        if game is None:
            messagebox.showinfo(t("app_name"), t("history_not_in_list"))
            return
        if self.idler.mode == "hours":
            if game.id in self.idler.running_ids():
                messagebox.showinfo(t("app_name"), t("game_already_running", name=game.name))
                return
            if self.idler.switch_main(game) is None:
                return
            self.picker_hours.select_game(game)
            self._save_settings()
            self._refresh_status()
        else:
            self.picker_hours.select_game(game)
            self.notebook.select(self.tab_hours)
            self.log(t("history_selected", name=game.name))

    def clear_history(self) -> None:
        count = len(self._history_rows())
        if count == 0:
            messagebox.showinfo(t("app_name"), t("history_empty"))
            return
        if messagebox.askyesno(t("app_name"), t("confirm_clear_history", count=count)):
            self.state.history.clear()
            self.state.save()
            self.log(t("cleared_history"))
            self._refresh_history()

    def _build_credits_tab(self, notebook) -> None:
        tab = ttk.Frame(notebook, padding=(16, 14))
        self.tab_credits = tab
        self._add_tab(notebook, tab, "tab_credits")
        self.lbl_credits_title = ttk.Label(tab, font=self.font_title)
        self.lbl_credits_title.pack(anchor="w")
        self.lbl_credits_about = ttk.Label(tab, justify="left", wraplength=self.wrap, style="Muted.TLabel")
        self.lbl_credits_about.pack(anchor="w", pady=(8, 0))

        links = ttk.Frame(tab)
        links.pack(anchor="w", pady=(14, 0))
        self.translate(ttk.Button(links, style="Accent.TButton", command=lambda: open_url(DISCORD_INVITE_URL)),
                       "btn_discord_server").pack(side="left")
        self.translate(ttk.Button(links, command=lambda: open_url(WEBSITE_URL)),
                       "btn_website").pack(side="left", padx=(8, 0))
        self.translate(ttk.Button(links, command=lambda: open_url(ORIGINAL_REPO_URL)),
                       "btn_original").pack(side="left", padx=(8, 0))
        self.btn_project_page = self.translate(ttk.Button(links, command=lambda: open_url(f"https://github.com/{GITHUB_REPO}"),
                                                          state="normal" if update_source_configured() else "disabled"),
                                               "btn_project_page")
        self.btn_project_page.pack(side="left", padx=(8, 0))

        ttk.Separator(tab).pack(fill="x", pady=14)
        heading = ttk.Label(tab, font=self.font_bold)
        heading.pack(anchor="w")
        self.translate(heading, "updates_heading")
        row = ttk.Frame(tab)
        row.pack(anchor="w", pady=(8, 0))
        self.btn_check_update = self.translate(ttk.Button(row, command=lambda: self.check_updates(manual=True)),
                                               "btn_check_update")
        self.btn_check_update.pack(side="left")
        self.btn_update_download = self.translate(ttk.Button(row, command=self.open_update_page, state="disabled",
                                                             style="Accent.TButton"), "btn_update_download")
        self.btn_update_download.pack(side="left", padx=(8, 0))
        self.lbl_update_status = ttk.Label(tab, text="", justify="left", wraplength=self.wrap, style="Muted.TLabel")
        self.lbl_update_status.pack(anchor="w", pady=(8, 0))
        self.translate(ttk.Checkbutton(tab, variable=self.var_check_updates, command=self._save_settings),
                       "check_update_on_start").pack(anchor="w", pady=(8, 0))
        self._language_updaters.append(self._render_credits)
        self._render_credits()

    def _render_credits(self) -> None:
        self.lbl_credits_title.configure(text=f"{t('app_name')} v{VERSION}")
        self.lbl_credits_about.configure(text=t("credits_about", app=t("app_name"), author=FORK_AUTHOR,
                                                original=ORIGINAL_AUTHOR))
        self._render_update_status()

    def _render_update_status(self) -> None:
        if not hasattr(self, "lbl_update_status"):
            return
        state = self._update_state or ("",)
        kind = state[0]
        text = ""
        if kind == "checking":
            text = t("update_checking")
        elif kind == "available":
            text = t("update_available", latest=state[1], current=VERSION)
        elif kind == "current":
            text = t("update_current", current=VERSION)
        elif kind == "none":
            text = t("update_none")
        elif kind == "error":
            text = t("update_failed", error=state[1])
        elif kind == "notcfg":
            text = t("update_not_configured")
        self.lbl_update_status.configure(text=text)
        if kind == "available":
            self.lbl_update_chip.configure(text=t("update_chip", latest=state[1]))
            if not self.lbl_update_chip.winfo_manager():
                self.lbl_update_chip.pack(side="left", padx=(8, 0))
            self.btn_update_download.configure(state="normal")
        else:
            if self.lbl_update_chip.winfo_manager():
                self.lbl_update_chip.pack_forget()
            self.btn_update_download.configure(state="disabled")

    def open_update_page(self) -> None:
        if self._update_url:
            open_url(self._update_url)

    def check_updates(self, manual: bool) -> None:
        """到 GitHub 查有沒有新版本（背景執行，不會卡住畫面）。manual=True 是按鈕觸發，有新版會問要不要開下載頁面。"""
        if not update_source_configured():
            if manual:
                self._update_state = ("notcfg",)
                self._render_update_status()
            return
        if self._update_checking:
            return
        self._update_checking = True
        self.btn_check_update.configure(state="disabled")
        if manual:
            self._update_state = ("checking",)
            self._render_update_status()
        threading.Thread(target=self._update_worker, args=(manual,), daemon=True).start()

    def _update_worker(self, manual: bool) -> None:
        try:
            tag, url = fetch_latest_release(GITHUB_REPO)
            result = ("ok", tag, url)
        except UpdateNotFound:
            result = ("none",)
        except Exception as exc:
            result = ("error", describe_update_error(exc))
        self.events.put(("update_result", (manual, result)))

    def _on_update_result(self, manual: bool, result) -> None:
        self._update_checking = False
        self.btn_check_update.configure(state="normal")
        kind = result[0]
        if kind == "ok":
            tag, url = result[1], result[2]
            self.state.settings["last_update_check"] = time.time()
            if is_newer(tag, VERSION):
                latest = ".".join(str(part) for part in parse_version(tag))
                self._update_url = url
                self._update_state = ("available", latest, url)
                self.log(t("update_log", latest=latest, current=VERSION))
                self._render_update_status()
                if manual and messagebox.askyesno(t("app_name"), t("ask_open_update", latest=latest, current=VERSION)):
                    open_url(url)
            else:
                self._update_url = ""
                self._update_state = ("current",)
                self._render_update_status()
        elif kind == "none":
            self.state.settings["last_update_check"] = time.time()
            self._update_state = ("none",)
            self._render_update_status()
        else:
            if manual or self._update_state[:1] == ("checking",):
                self._update_state = ("error", result[1])
                self._render_update_status()
        self.state.save()

    def _auto_check_updates(self) -> None:
        """開著程式時，每小時看一次：超過一天沒檢查，而且你沒有關掉這個功能，就檢查更新。"""
        try:
            settings = self.state.settings
            last = settings.get("last_update_check", 0.0)
            now = time.time()
            stale = not (isinstance(last, float) and math.isfinite(last)) or last > now + 3600 or now - last >= UPDATE_CHECK_SECONDS
            if settings.get("check_updates") and stale:
                self.check_updates(manual=False)
        finally:
            self.root.after(LIST_CHECK_MS, self._auto_check_updates)

    def _build_help_tab(self, notebook) -> None:
        tab = ttk.Frame(notebook, padding=(16, 14))
        self._add_tab(notebook, tab, "tab_help")
        row = ttk.Frame(tab)
        row.pack(side="bottom", fill="x", pady=(12, 0))
        self.btn_check = self.translate(ttk.Button(row, command=self.run_self_check, style="Accent.TButton"),
                                        "check_fix")
        self.btn_check.pack(side="left", padx=(0, 8))
        self.translate(ttk.Button(row, command=self.open_data_dir), "open_folder").pack(side="left")
        self.translate(ttk.Button(row, command=self.clear_bad), "clear_bad").pack(side="left", padx=(8, 0))
        self.translate(ttk.Button(row, command=self.delete_fake_files), "delete_files").pack(side="left", padx=(8, 0))

        box = ttk.Frame(tab, style="Field.TFrame")
        box.pack(fill="both", expand=True)
        self.txt_help = tk.Text(box, wrap="word", font=self.font_normal, height=12, state="disabled",
                                padx=14, pady=10, spacing1=1, spacing3=1, **self._text_colors(COLORS["field"]))
        scroll = ttk.Scrollbar(box, orient="vertical", command=self.txt_help.yview)
        self.txt_help.configure(yscrollcommand=scroll.set)
        self.txt_help.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

    def _render_help(self) -> None:
        text = t("help_text", data_dir=DATA_DIR, days=NEW_GAME_DAYS)
        self.txt_help.configure(state="normal")
        self.txt_help.delete("1.0", "end")
        self.txt_help.insert("1.0", text)
        self.txt_help.tag_configure("heading", font=self.font_bold, foreground=COLORS["bright"], spacing1=4)
        for number, line in enumerate(text.splitlines(), start=1):      # 小標題（【…】或全大寫）用粗體
            line = line.strip()
            if (line.startswith("\u3010") and line.endswith("\u3011")) or (line and line.isupper()):   # 【】
                self.txt_help.tag_add("heading", f"{number}.0", f"{number}.end")
        self.txt_help.configure(state="disabled")

    def _render_top_labels(self) -> None:
        """上方三個狀態（Discord、執行器、遊戲清單）。"""
        if self.discord_running is True:
            text, color = t("discord_running"), GREEN
        elif self.discord_running is False:
            text, color = t("discord_not_running"), RED
        elif self.discord_checked:
            text, color = t("discord_unknown"), GRAY
        else:
            text, color = t("discord_checking"), ""
        self.lbl_discord.configure(text=text, foreground=color)
        self.btn_discord.configure(state="disabled" if self.discord_running is True else "normal")

        if self.runner is not None:
            text, color = t("runner_ready"), GREEN
        elif self.runner_error:
            text, color = t("runner_failed_short"), RED
        else:
            text, color = t("runner_preparing"), ""
        self.lbl_runner.configure(text=text, foreground=color)

        if self.library is not None:
            text, color = t("library_loaded", total=self.library.total_apps, usable=len(self.library.games)), ""
        elif self.library_error:
            text, color = t("library_failed_short"), RED
        else:
            text, color = t("library_loading"), ""
        self.lbl_library.configure(text=text, foreground=color)

    # ---------- 紀錄 ----------
    def log(self, message: str) -> None:
        if threading.current_thread() is not threading.main_thread():
            self.events.put(("log", message))      # 背景執行緒不能直接動介面
            return
        line = f"[{time.strftime('%H:%M:%S')}] {message}"
        write_log_file(line)
        self.txt_log.configure(state="normal")
        self.txt_log.insert("end", line + "\n")
        lines = int(self.txt_log.index("end-1c").split(".")[0])
        if lines > 500:
            self.txt_log.delete("1.0", f"{lines - 500}.0")
        self.txt_log.see("end")
        self.txt_log.configure(state="disabled")

    def _report_error(self, exc_type, exc_value, exc_tb) -> None:
        details = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        write_log_file("[ERROR] " + details)
        try:
            self.log(t("error_occurred", error=exc_value))
        except Exception:
            pass
        messagebox.showerror(t("app_name"), t("error_dialog", error=exc_value, path=LOG_FILE))

    # ---------- 背景工作 ----------
    def _setup_worker(self, force_download: bool = False, build: bool = True, quiet: bool = False) -> None:
        """quiet=True：背景自動更新清單，失敗時只寫紀錄、不跳錯誤視窗。"""
        post = self.events.put
        if build:
            try:
                post(("runner_ok", build_runner(log=lambda m: post(("log", m)))))
            except Exception as exc:
                post(("runner_error", (str(exc), isinstance(exc, CscMissingError))))
        try:
            self._load_library_job(force_download, post)
        except Exception as exc:
            post(("library_error", (str(exc), quiet)))

    @staticmethod
    def _load_library_job(force_download: bool, post):
        """（背景執行緒）載入遊戲清單，再跟之前看過的比對，找出 Discord 新增的遊戲。"""
        library = load_library(force_download, log=lambda m: post(("log", m)))
        post(("library_ok", library))
        try:
            new_games = find_new_games(library)
        except Exception:
            write_log_file("[ERROR] " + traceback.format_exc())
            new_games = []
        if new_games:
            post(("new_games", new_games))
        return library

    def _start_library_load(self, force_download: bool, quiet: bool = False) -> None:
        self._library_loading = True
        self._library_loaded_at = time.time()
        self.btn_reload.configure(state="disabled")
        threading.Thread(target=self._setup_worker, daemon=True,
                         kwargs={"force_download": force_download, "build": False, "quiet": quiet}).start()

    def _auto_refresh_library(self) -> None:
        """程式一直開著掛機時，遊戲清單每天自動更新一次（才會發現 Discord 新增的遊戲）。"""
        try:
            before = len(self.state.new_games)
            self.state.prune_new_games()
            if len(self.state.new_games) != before and self.library is not None:   # 有遊戲過了期限，拿掉 ★
                for picker in (self.picker_hours, self.picker_stream):
                    if picker.mode() == "new" and not self.state.new_games:
                        picker.set_mode("all", clear_search=False)   # 一款新遊戲都不剩了，清單才不會變空的
                    else:
                        picker.refresh_keep()
            try:
                age = time.time() - CACHE_FILE.stat().st_mtime     # 清單多久沒成功下載了
            except OSError:
                age = float("inf")
            since_try = time.time() - self._library_loaded_at
            retry = 3600 if self.library is None else LIST_RETRY_SECONDS
            if age >= LIST_MAX_AGE and since_try >= retry and not self._library_loading:
                self.log(t("list_auto_refresh"))
                self._start_library_load(force_download=False, quiet=True)
        finally:
            self.root.after(LIST_CHECK_MS, self._auto_refresh_library)

    def _discord_worker(self) -> None:
        while True:
            self.events.put(("discord", is_discord_running()))
            time.sleep(15)

    def _poll_events(self) -> None:
        try:
            while True:
                try:
                    kind, payload = self.events.get_nowait()
                except queue.Empty:
                    break
                try:
                    self._handle_event(kind, payload)
                except Exception as exc:
                    write_log_file("[ERROR] " + traceback.format_exc())
                    self.log(t("event_error", error=exc))
        finally:
            self.root.after(200, self._poll_events)

    def _handle_event(self, kind: str, payload) -> None:
        if kind == "log":
            self.log(payload)
        elif kind == "runner_ok":
            self.runner = payload
            self.idler.runner = payload
            self.runner_error = None
            self._render_top_labels()
            self._maybe_autostart()
        elif kind == "runner_error":
            message, csc_missing = payload
            self.runner_error = message
            self._render_top_labels()
            self.log(t("runner_failed_log", error=message))
            messagebox.showerror(t("app_name"), t("runner_failed", error=message))
            if csc_missing and messagebox.askyesno(t("app_name"), t("ask_open_dotnet")):
                webbrowser.open(DOTNET_DOWNLOAD_URL)
        elif kind == "update_result":
            self._on_update_result(*payload)
        elif kind == "library_ok":
            first = self.library is None
            self.library = payload
            self.library_error = None
            self.idler.library = payload
            self._library_loading = False
            self.btn_reload.configure(state="normal")
            self._render_top_labels()
            if first:
                self.picker_hours.refresh()
                self.picker_stream.refresh()
                saved = payload.by_id.get(self.state.settings.get("hours_game_id", ""))
                if saved is not None:
                    self.picker_hours.select_game(saved)
            else:                                   # 重新下載清單：保留目前選的遊戲
                self.picker_hours.refresh_keep()
                self.picker_stream.refresh_keep()
            self.log(t("library_ready_log", count=len(payload.games)))
            self._refresh_history()
            self._maybe_autostart()
        elif kind == "library_error":
            message, quiet = payload
            self._library_loading = False
            self.btn_reload.configure(state="normal")
            self.library_error = message
            self._render_top_labels()
            self.log(t("library_failed_log", error=message))
            if not quiet:
                messagebox.showerror(t("app_name"), message)
        elif kind == "new_games":
            self._on_new_games(payload)
        elif kind == "discord":
            self.discord_running = payload
            self.discord_checked = True
            self.idler.discord_running = payload is not False
            self._render_top_labels()
        elif kind == "selfcheck_done":
            self._show_self_check(*payload)

    def _maybe_autostart(self) -> None:
        if self._auto_started or self.runner is None or self.library is None:
            return
        self._auto_started = True
        if self.var_auto_start.get() and self.idler.mode is None:
            self.log(t("auto_starting"))
            if self.discord_running is False and find_discord() is not None:
                self.open_discord()
            self.start_hours(confirm=False)

    def reload_library(self) -> None:
        self._start_library_load(force_download=True)

    # ---------- 新遊戲 ----------
    def _on_new_games(self, games) -> None:
        """Discord 新增了遊戲：記下來、在清單上標記、寫紀錄，並跳出通知。"""
        games = [game for game in games if game.id not in self.state.new_games]    # 已經通知過的不再通知
        if not games:
            return
        self.state.add_new_games(games)
        self.state.save()
        self.picker_hours.refresh_keep()
        self.picker_stream.refresh_keep()
        names = [game.name for game in games]
        short = t("sep").join(names[:10]) + (t("and_more", count=len(names) - 10) if len(names) > 10 else "")
        self.log(t("new_games_log", count=len(names), names=short))
        # 通知視窗用 after 另外開：視窗開著沒人按的時候，其他事件（Discord 狀態等）還是會繼續處理
        self.root.after(0, self._ask_show_new_games, names)

    def _ask_show_new_games(self, names) -> None:
        if self._new_games_dialog_open:             # 上一個通知還沒關，就不要再疊一個
            return
        listed = "\n".join("• " + name for name in names[:15])
        if len(names) > 15:
            listed += "\n" + t("and_more", count=len(names) - 15)
        self._new_games_dialog_open = True
        try:
            show = messagebox.askyesno(t("app_name"), t("new_games_dialog", count=len(names), names=listed,
                                                        days=NEW_GAME_DAYS))
        finally:
            self._new_games_dialog_open = False
        if show:
            self.show_new_games()

    def show_new_games(self) -> None:
        """切到「遊戲時數」分頁，清單只顯示新遊戲。"""
        self.notebook.select(self.tab_hours)
        self.picker_hours.set_mode("new")

    # ---------- 每秒更新 ----------
    def _tick(self) -> None:
        try:
            self.idler.tick()
            if self.stream_game is not None and self.stream_game.exit_code() is not None:
                self.stream_game.stop()
                self.stream_game = None
                self.log(t("stream_window_closed"))
            if self.library is not None and len(self.state.opened_ids) != self._opened_seen:
                self._opened_seen = len(self.state.opened_ids)
                self.picker_hours.refresh_keep()
                self.picker_stream.refresh_keep()
            self._refresh_status()
        except Exception as exc:
            write_log_file("[ERROR] " + traceback.format_exc())
            self.log(t("internal_error", error=exc))
        finally:
            self.root.after(1000, self._tick)

    def _refresh_calcs(self) -> None:
        hours = self._int(self.var_hours_current, 0, 0, 10 ** 6)
        tier = next_tier(hours, HOURS_TIERS)
        if tier:
            left = tier[1] - hours
            self.lbl_hours_calc.configure(text=t("hours_calc", tier=tier[0], need=tier[1], left=left,
                                                 days=left / 24))
        else:
            self.lbl_hours_calc.configure(text=t("hours_max"))

        current = self._int(self.var_games_current, 0, 0, 10 ** 6)
        target = self._int(self.var_games_target, 100, 1, 10 ** 6)
        buffer = self._int(self.var_games_buffer, 0, 0, 1000)
        minutes = self._int(self.var_minutes, 15, 1, 240)
        parallel = self._int(self.var_variety_parallel, 1, 1, MAX_PARALLEL)
        need = max(0, target - current)
        upcoming = [t("tier_games", tier=name, count=count) for name, count in GAMES_TIERS if count > current][:2]
        upcoming_text = t("sep").join(upcoming) if upcoming else t("games_max")
        if need:
            total = need + buffer
            seconds = math.ceil(total / parallel) * minutes * 60
            plan = t("variety_plan", total=total, need=need, buffer=buffer,
                     duration=fmt_hours_minutes(seconds), tiers=upcoming_text)
        else:
            plan = t("variety_plan_done", tiers=upcoming_text)
        self.lbl_variety_plan.configure(text=plan)

        streamed = self._int(self.var_stream_current, 0, 0, 10 ** 6)
        tier = next_tier(streamed, STREAM_TIERS)
        if tier:
            self.lbl_stream_calc.configure(text=t("stream_calc", tier=tier[0], need=tier[1], left=tier[1] - streamed))
        else:
            self.lbl_stream_calc.configure(text=t("stream_max"))

    def _refresh_status(self) -> None:
        idler = self.idler
        session = fmt_duration(idler.session_seconds)
        if idler.mode == "hours":
            text = t("status_hours", count=len(idler.slots), time=session)
            if idler.stop_after is not None:
                text += t("status_auto_stop", time=fmt_hours_minutes(idler.stop_after - idler.session_seconds))
        elif idler.mode == "variety":
            text = t("status_variety", done=idler.variety_done, total=idler.variety_total, time=session)
        else:
            text = t("status_idle")
        if idler.mode is not None and not idler.discord_running:
            text += t("status_paused")
        if self.stream_game is not None:
            text += t("status_streaming")
        self.lbl_status.configure(text=text)
        self.lbl_total.configure(text=t("total_idle", hours=self.state.total_seconds / 3600))
        busy = idler.mode is not None or self.stream_game is not None       # 沒在掛機時「全部停止」變灰色
        self.btn_stop_all.configure(state="normal" if busy else "disabled",
                                    style="Danger.TButton" if busy else "TButton")

        # 時數分頁
        if idler.mode == "hours":
            names = t("sep").join(fake.game.name for fake in idler.slots)
            self.lbl_hours_info.configure(text=t("running_list", names=names))
            self.btn_hours.configure(text=t("stop_hours"), style="Danger.TButton")
            self.btn_swap.configure(state="normal")
            self.btn_back.configure(state="normal" if idler.can_restore() else "disabled")
        else:
            stopped = t("auto_stopped", time=fmt_hours_minutes(idler.auto_stopped)) if idler.auto_stopped else ""
            self.lbl_hours_info.configure(text=stopped)
            self.btn_hours.configure(text=t("start_hours"), style="Accent.TButton")
            self.btn_swap.configure(state="disabled")
            self.btn_back.configure(state="disabled")

        # 款數分頁
        if idler.mode == "variety":
            parts = [t("variety_part", name=fake.game.name,
                       time=fmt_duration(idler.variety_seconds - fake.play_seconds)) for fake in idler.slots]
            self.progress.configure(maximum=max(1, idler.variety_total),
                                    value=idler.variety_done + idler.variety_skipped)
            self.lbl_variety_info.configure(text=t(
                "variety_info", parts=t("sep").join(parts) or "—", done=idler.variety_done,
                skipped=idler.variety_skipped, queued=len(idler.queue),
                eta=fmt_hours_minutes(idler.variety_eta_seconds())))
            self.btn_variety.configure(text=t("stop_variety"), style="Danger.TButton")
        else:
            if idler.last_result is not None:
                done, skipped = idler.last_result
                self.lbl_variety_info.configure(text=t("last_summary", done=done, skipped=skipped))
            else:
                self.lbl_variety_info.configure(text="")
            self.btn_variety.configure(text=t("start_variety"), style="Accent.TButton")
        self.lbl_played.configure(text=t("played_count", count=len(self.state.opened_ids)))

        # 直播分頁
        if self.stream_game is not None:
            self.btn_stream_open.configure(state="disabled")
            self.btn_stream_close.configure(state="normal")
            self.lbl_stream_info.configure(text=t("stream_open_info", name=self.stream_game.game.name))
        else:
            self.btn_stream_open.configure(state="normal")
            self.btn_stream_close.configure(state="disabled")
            self.lbl_stream_info.configure(text=t("stream_closed_info"))

    # ---------- 按鈕 ----------
    def _check_ready(self) -> bool:
        if self.runner is None:
            if self.runner_error:
                messagebox.showerror(t("app_name"), t("runner_failed", error=self.runner_error))
            else:
                messagebox.showinfo(t("app_name"), t("runner_not_ready"))
            return False
        if self.library is None:
            messagebox.showinfo(t("app_name"), t("library_not_ready"))
            return False
        return True

    def _confirm_discord(self) -> bool:
        """Discord 沒開的話：有安裝就問要不要幫忙開，沒安裝就確認要不要照樣開始。"""
        if self.discord_running is not False:
            return True
        if find_discord() is None:
            return messagebox.askyesno(t("app_name"), t("confirm_no_discord"))
        answer = messagebox.askyesnocancel(t("app_name"), t("ask_launch_discord"))
        if answer is None:
            return False
        if answer:
            self.open_discord()
        return True

    def open_discord(self) -> None:
        try:
            launched = launch_discord()
        except OSError as exc:
            messagebox.showerror(t("app_name"), t("discord_launch_failed", error=exc))
            return
        if launched:
            self.log(t("discord_launching"))
            threading.Thread(target=self._wait_for_discord, daemon=True).start()
        elif messagebox.askyesno(t("app_name"), t("discord_not_installed")):
            webbrowser.open(DISCORD_DOWNLOAD_URL)

    def _wait_for_discord(self) -> None:
        """剛開 Discord 時，每 5 秒檢查一次，最多 30 秒，讓狀態早點更新。"""
        for _ in range(6):
            time.sleep(5)
            running = is_discord_running()
            self.events.put(("discord", running))
            if running:
                return

    # ---------- 檢查並修復 ----------
    def run_self_check(self) -> None:
        if self._checking:
            return
        self._checking = True
        self.btn_check.configure(state="disabled")
        self.log(t("checking"))
        threading.Thread(target=self._self_check_worker, args=(self.library,), daemon=True).start()

    def _self_check_worker(self, library) -> None:
        post = self.events.put
        results = []          # (記號, 說明)
        actions = []          # 檢查完要問你的事
        detail = t("chk_app_exe") if IS_FROZEN else t("chk_app_py", version=platform.python_version())
        results.append(("✓", t("chk_app", detail=detail)))

        try:                                                   # 1) 資料夾能不能寫
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            probe = DATA_DIR / "write_test.tmp"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            results.append(("✓", t("chk_folder_ok")))
        except OSError as exc:
            results.append(("✗", t("chk_folder_fail", error=exc)))

        missing = not (RUNNER_DIR / "BadgeIdlerRunner.exe").is_file()
        try:                                                   # 2) 假遊戲執行器：不見就重建，再試跑
            runner = build_runner(log=lambda m: post(("log", m)))
            post(("runner_ok", runner))
            results.append(("✓", t("chk_runner_fixed") if missing else t("chk_runner_ok")))
            error = self_test_launch(runner)
            results.append(("✓", t("chk_launch_ok")) if error is None else ("✗", t("chk_launch_fail", error=error)))
        except Exception as exc:
            results.append(("✗", t("chk_runner_fail", error=exc)))
            if isinstance(exc, CscMissingError):
                actions.append("dotnet")

        if library is None:                                    # 3) 遊戲清單：沒載入就重新下載
            try:
                library = self._load_library_job(True, post)
                results.append(("✓", t("chk_list_fixed", count=len(library.games))))
            except Exception as exc:
                results.append(("✗", t("chk_list_fail", error=exc)))
        else:
            results.append(("✓", t("chk_list_ok", count=len(library.games))))

        running = is_discord_running()                         # 4) Discord
        post(("discord", running))
        if running is True:
            results.append(("✓", t("chk_discord_running")))
        elif find_discord() is None:
            results.append(("✗", t("chk_discord_missing")))
            actions.append("discord_download")
        elif running is False:
            results.append(("!", t("chk_discord_closed")))
            actions.append("discord_launch")
        else:
            results.append(("!", t("chk_discord_unknown")))
        post(("selfcheck_done", (results, actions)))

    def _show_self_check(self, results, actions) -> None:
        self._checking = False
        self.btn_check.configure(state="normal")
        lines = [f"{mark} {text}" for mark, text in results]
        for line in lines:
            self.log(line)
        if all(mark == "✓" for mark, _ in results):
            lines += ["", t("check_all_ok")]
        messagebox.showinfo(t("check_title"), "\n".join(lines))
        if "dotnet" in actions and messagebox.askyesno(t("app_name"), t("ask_open_dotnet")):
            webbrowser.open(DOTNET_DOWNLOAD_URL)
        if "discord_launch" in actions and messagebox.askyesno(t("app_name"), t("ask_open_discord_now")):
            self.open_discord()
        if "discord_download" in actions and messagebox.askyesno(t("app_name"), t("discord_not_installed")):
            webbrowser.open(DISCORD_DOWNLOAD_URL)

    def toggle_hours(self) -> None:
        if self.idler.mode == "hours":
            self.idler.stop()
        else:
            self.start_hours()
        self._refresh_status()

    def start_hours(self, confirm: bool = True) -> None:
        if not self._check_ready():
            return
        if confirm:
            if self.idler.mode == "variety" and not messagebox.askyesno(t("app_name"), t("confirm_stop_variety")):
                return
            if not self._confirm_discord():
                return
        games = self.picker_hours.selected_games()
        parallel = max(len(games), self._int(self.var_hours_parallel, 1, 1, MAX_PARALLEL))
        if self.idler.start_hours(None, parallel, self.var_minimized.get(), self.picker_hours.mode(),
                                  self._auto_stop_seconds(), main_games=games):
            self._save_settings()
        self._refresh_status()

    def _apply_auto_stop(self, *args) -> None:
        """勾選或改了自動停止的時數：停 0.8 秒沒再改才套用（按住箭頭、打字到一半時不會一直套用）。"""
        if self._auto_stop_job is not None:
            self.root.after_cancel(self._auto_stop_job)
        self._auto_stop_job = self.root.after(800, self._apply_auto_stop_now)

    def _apply_auto_stop_now(self) -> None:
        """記住設定；正在掛時數的話，從現在開始倒數（設定沒變就不會重新倒數）。"""
        self._auto_stop_job = None
        self._save_settings()
        seconds = self._auto_stop_seconds()
        if self.idler.mode == "hours":
            self.idler.set_stop_after(seconds)
        elif self.idler.mode == "variety" and self.idler.then_hours is not None:
            self.idler.then_hours["stop_after"] = seconds          # 款數跑完接著掛時數時用
        self._refresh_status()

    def _tidy_auto_stop_text(self, event=None) -> None:
        """離開輸入框時，打錯字或超出範圍的數字改回目前有效的值。"""
        if self._read_auto_stop_hours() is None:
            self.var_auto_stop_hours.set(self.state.settings["auto_stop_hours"])

    def swap_hours_game(self) -> None:
        if self.idler.mode != "hours":
            messagebox.showinfo(t("app_name"), t("start_hours_first"))
            return
        fake = self.idler.replace_main()
        if fake is not None:
            self.picker_hours.select_game(fake.game)
            self._save_settings()
        self._refresh_status()

    def back_hours_game(self) -> None:
        """回到上一款主遊戲（被「換一款」換掉的，或從使用紀錄換掉的）。"""
        if self.idler.mode != "hours":
            messagebox.showinfo(t("app_name"), t("start_hours_first"))
            return
        if not self.idler.main_history:
            messagebox.showinfo(t("app_name"), t("no_previous"))
            return
        fake = self.idler.restore_previous()
        if fake is not None:
            self.picker_hours.select_game(fake.game)
            self._save_settings()
        self._refresh_status()

    def toggle_variety(self) -> None:
        if self.idler.mode == "variety":
            self.idler.stop()
        else:
            self.start_variety()
        self._refresh_status()

    def start_variety(self) -> None:
        if not self._check_ready():
            return
        current = self._int(self.var_games_current, 0, 0, 10 ** 6)
        target = self._int(self.var_games_target, 100, 1, 10 ** 6)
        buffer = self._int(self.var_games_buffer, 0, 0, 1000)
        minutes = self._int(self.var_minutes, 15, 1, 240)
        parallel = self._int(self.var_variety_parallel, 1, 1, MAX_PARALLEL)
        need = max(0, target - current)
        if need == 0:
            messagebox.showinfo(t("app_name"), t("target_reached"))
            return
        if self.idler.mode == "hours" and not messagebox.askyesno(t("app_name"), t("confirm_stop_hours")):
            return
        if not self._confirm_discord():
            return
        then = None
        if self.var_then_hours.get():
            then = {"games": self.picker_hours.selected_games(),
                    "parallel": self._int(self.var_hours_parallel, 1, 1, MAX_PARALLEL),
                    "minimized": self.var_minimized.get(),
                    "pick_mode": self.picker_hours.mode(),
                    "stop_after": self._auto_stop_seconds()}
        if self.idler.start_variety(need + buffer, minutes, parallel, self.var_minimized.get(), then):
            self._save_settings()
        self._refresh_status()

    def clear_played(self) -> None:
        count = len(self.state.opened_ids | self.state.played_ids)
        if count == 0:
            messagebox.showinfo(t("app_name"), t("no_played"))
            return
        if messagebox.askyesno(t("app_name"), t("confirm_clear_played", count=count)):
            self.state.played_ids.clear()
            self.state.opened_ids.clear()
            self.state.save()
            self.log(t("cleared_played"))
            self._refresh_status()

    def clear_bad(self) -> None:
        count = len(self.state.bad_ids)
        if count == 0:
            messagebox.showinfo(t("app_name"), t("bad_empty"))
            return
        if messagebox.askyesno(t("app_name"), t("confirm_clear_bad", count=count)):
            self.state.bad_ids.clear()
            self.state.save()
            self.log(t("cleared_bad"))

    def open_stream(self) -> None:
        if not self._check_ready():
            return
        if self.stream_game is not None:
            messagebox.showinfo(t("app_name"), t("stream_already_open"))
            return
        game = self.picker_stream.selected()
        if game is None:
            picks = self.idler.pick_games(1, self.picker_stream.mode())
            if not picks:
                messagebox.showinfo(t("app_name"), t("no_match"))
                return
            game = picks[0]
            self.picker_stream.select_game(game)
        fake = FakeGame(game, self.runner, stream=True)
        try:
            fake.start()
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            messagebox.showerror(t("app_name"), t("stream_open_failed", error=explain_launch_error(exc)))
            return
        self.stream_game = fake
        self.state.opened_ids.add(game.id)
        self.state.note_used(game, "stream")
        self.log(t("stream_opened", name=game.name))
        self._refresh_status()

    def close_stream(self) -> None:
        if self.stream_game is not None:
            self.stream_game.stop()
            self.stream_game = None
            self.log(t("stream_closed_log"))
        self._refresh_status()

    def stop_all(self) -> None:
        self.idler.stop()
        self.close_stream()

    def toggle_boot(self) -> None:
        want = self.var_boot.get()
        try:
            set_autostart(want)
            self.log(t("boot_on") if want else t("boot_off"))
        except Exception as exc:
            self.var_boot.set(not want)
            messagebox.showerror(t("app_name"), t("setting_failed", error=exc))
            return
        if want and not self.var_auto_start.get() and messagebox.askyesno(t("app_name"), t("suggest_auto_start")):
            self.var_auto_start.set(True)
            self._save_settings()

    def open_data_dir(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if hasattr(os, "startfile"):
            os.startfile(str(DATA_DIR))

    def delete_fake_files(self) -> None:
        if self.idler.mode is not None or self.stream_game is not None:
            messagebox.showinfo(t("app_name"), t("stop_first"))
            return
        if messagebox.askyesno(t("app_name"), t("confirm_delete_files")):
            shutil.rmtree(GAMES_DIR, ignore_errors=True)
            self.log(t("deleted_files"))

    def _save_settings(self) -> None:
        s = self.state.settings
        s["hours_current"] = self._int(self.var_hours_current, s["hours_current"], 0, 10 ** 6)
        s["hours_parallel"] = self._int(self.var_hours_parallel, s["hours_parallel"], 1, MAX_PARALLEL)
        s["games_current"] = self._int(self.var_games_current, s["games_current"], 0, 10 ** 6)
        s["games_target"] = self._int(self.var_games_target, s["games_target"], 1, 10 ** 6)
        s["games_buffer"] = self._int(self.var_games_buffer, s["games_buffer"], 0, 1000)
        s["minutes_per_game"] = self._int(self.var_minutes, s["minutes_per_game"], 1, 240)
        s["variety_parallel"] = self._int(self.var_variety_parallel, s["variety_parallel"], 1, MAX_PARALLEL)
        s["stream_current"] = self._int(self.var_stream_current, s["stream_current"], 0, 10 ** 6)
        s["then_hours"] = bool(self.var_then_hours.get())
        s["minimized"] = bool(self.var_minimized.get())
        s["auto_start"] = bool(self.var_auto_start.get())
        s["auto_stop"] = bool(self.var_auto_stop.get())
        s["check_updates"] = bool(self.var_check_updates.get())
        hours = self._read_auto_stop_hours()
        if hours is not None:
            s["auto_stop_hours"] = hours
        if self.idler.mode == "hours" and self.idler.slots:
            s["hours_game_id"] = self.idler.slots[0].game.id
        else:
            game = self.picker_hours.selected()
            if game is not None:
                s["hours_game_id"] = game.id
        self.state.save()

    def on_close(self) -> None:
        busy = self.idler.mode is not None or self.stream_game is not None
        if busy and not messagebox.askyesno(t("app_name"), t("confirm_close")):
            return
        self._save_settings()
        self.idler.stop(quiet=True)
        if self.stream_game is not None:
            self.stream_game.stop()
            self.stream_game = None
        self.root.destroy()


# ============================================================================
# 程式進入點
# ============================================================================

def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    migrate_old_data()
    saved = State(STATE_FILE)
    saved.load()
    set_language(resolve_language(saved.settings["language"]))     # 開視窗前的訊息也用你選的語言
    if tk is None:
        show_native_error(t("app_name"), t("need_tkinter"))
        return 1
    if os.name != "nt":
        show_native_error(t("app_name"), t("windows_only"))
        return 1
    enable_dpi_awareness()
    if not acquire_single_instance():
        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo(t("app_name"), t("already_running"))
        root.destroy()
        return 0
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    rotate_log()
    root = tk.Tk()
    App(root, autostart="--autostart" in argv)
    if "--autostart" in argv:
        root.iconify()            # 開機自動啟動時先縮到工作列
    root.mainloop()
    return 0


def run() -> int:
    """程式入口：任何沒處理到的錯誤都會跳出錯誤視窗並存成 crash_log.txt，不會無聲無息地關掉。"""
    try:
        return main()
    except KeyboardInterrupt:
        return 130
    except SystemExit:
        raise
    except BaseException:
        details = traceback.format_exc()
        if sys.stderr is not None:
            sys.stderr.write(details)
        path = write_crash_log(details)
        last_line = details.strip().splitlines()[-1] if details.strip() else "?"
        show_native_error(t("app_name"), t("fatal_error", error=last_line, path=path))
        return 1


if __name__ == "__main__":
    sys.exit(run())
