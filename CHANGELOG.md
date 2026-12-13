# 更新紀錄 / Changelog

每個版本都可以在 [Releases](../../releases) 下載。
Every version can be downloaded from [Releases](../../releases).
v1.6 及以前是原專案 CW106/discord-badge-idler 的版本。
Versions up to v1.6 are from the original project, CW106/discord-badge-idler.
# 更新紀錄 / Changelog

每個版本都可以在 [Releases](../../releases) 下載。
Every version can be downloaded from [Releases](../../releases).
v1.6 及以前是原專案 CW106/discord-badge-idler 的版本。
Versions up to v1.6 are from the original project, CW106/discord-badge-idler.

## v1.9

**全新介面**
- 介面全面改版（CustomTkinter）：左側導覽列切換頁面（遊戲時數／遊戲款數／直播／使用紀錄／設定／說明／鳴謝）、上方狀態卡片、可以收合的紀錄區；視窗高度不夠時，紀錄會自動縮小或收起來
- 新增第一次開啟的教學：歡迎與風險確認、運作方式、快速設定（語言、開機啟動、自動檢查更新）、快速檢查；之後可以在「設定」頁重新看
- 新增「設定」頁：語言、介面（新／舊）、啟動選項、資料與維護
- 舊介面保留：沒有安裝 customtkinter、新介面啟動失敗，或在「設定」選了舊介面時，會自動使用舊介面（設定環境變數 BADGE_IDLER_UI=classic 也可以強制使用）
- Python 版的 start.bat 會自動安裝 customtkinter；EXE 版已經內含

**New interface**
- The interface was rebuilt with CustomTkinter: a sidebar to switch pages (Game hours / Games played / Streaming / History / Settings / Help / Credits), a status card at the top and a collapsible log; when the window is short the log shrinks or hides by itself
- New first-run tutorial: welcome and risk confirmation, how it works, quick setup (language, start with Windows, update checks) and a quick check; replay it any time from Settings
- New Settings page: language, interface (new / classic), startup options, data and maintenance
- The classic interface stays: it's used automatically when customtkinter isn't installed, when the new interface fails to start, or when you pick it in Settings (setting the environment variable BADGE_IDLER_UI=classic forces it too)
- start.bat for the Python version installs customtkinter automatically; the EXE already includes it

## v1.8

**BadgeIdler-Extra：新功能與更名**
- 專案更名為 BadgeIdler-Extra（CW106 的 Discord Badge Idler 的分支專案，MIT 授權）。執行檔、壓縮檔和資料夾都改名；第一次啟動時會把舊版資料夾（DiscordBadgeIdler）裡的設定和使用紀錄複製過來，舊資料夾不會被動到
- 新增印尼文介面（Bahasa Indonesia）；語言選單有三個選項，「自動」也認得印尼文版的 Windows
- 新增「鳴謝」分頁：原專案和作者、Discord 伺服器與網站的連結
- 新增檢查更新：可以手動按鈕檢查；開啟程式時預設每天最多自動檢查一次（可以在「鳴謝」分頁關掉），有新版本時標題列會出現提示。只會連到 GitHub（api.github.com）

**搜尋、上一款、使用紀錄**
- 遊戲清單的搜尋更聰明：不分大小寫、重音符號和標點（"counter strike" 找得到 "Counter-Strike"），詞的順序不影響，也能用 exe 檔名或遊戲 ID 搜尋，打錯一點也找得到；結果依符合程度排序
- 搜尋框旁新增 ✕ 清除鈕；按 Enter 選取第一個結果、按 ↓ 跳到清單、按 Esc 清除；打字時稍等一下才重新搜尋
- 遊戲時數分頁新增「回到上一款」：按「換一款」之後可以回到被換掉的遊戲（並取消它的「偵測不到」標記），最多可以往回 50 款
- 新的「使用紀錄」分頁：列出用過的遊戲、上次使用時間、次數和累計時間，可以搜尋和排序；雙擊（或按「用這款」）就能換成那款，也能按「清除紀錄」
- 使用紀錄存在 state.json（最多 1,000 款），舊版的存檔照樣可以讀取
- 修正：螢幕縮放 125% 以上時視窗可以縮到比內容還小，搜尋列等控制項會被擠掉；現在最小視窗大小會跟著縮放，搜尋框也可以縮小，太窄時「範圍」和「隨機挑」會換到下一行
- 修正：螢幕比較矮（例如 768 像素高）時，遊戲清單和搜尋列會被壓到看不見；現在視窗高度不夠時，會先把紀錄區縮成 2 行，再整個收起來，把空間留給遊戲清單

**BadgeIdler-Extra: new features and rename**
- The project is now called BadgeIdler-Extra (a fork of Discord Badge Idler by CW106, MIT License). The exe, the ZIP and the folders are renamed; on first start the settings and history from the old DiscordBadgeIdler folder are copied over, and the old folder is left untouched
- New Indonesian interface (Bahasa Indonesia); the language menu has three choices and "Auto" also recognizes Indonesian Windows
- New Credits tab: the original project and author, and links to the Discord server and website
- New update check: run it manually with a button; by default the app also checks at most once a day when it opens (can be turned off in the Credits tab) and shows a notice in the title bar when a new version exists. It only contacts GitHub (api.github.com)

**Search, previous game and history**
- Smarter game search: ignores case, accents and punctuation ("counter strike" finds "Counter-Strike"), doesn't care about word order, also matches exe names and game IDs, and tolerates small typos; results are ranked by how well they match
- A ✕ button clears the search box; Enter selects the first result, ↓ jumps to the list, Esc clears; the list waits a moment while you type
- New "Previous game" button on the Game hours tab: after "Switch game" you can go back to the replaced game (its "not detected" mark is removed too), up to 50 steps back
- New History tab: lists the games you've used with last used time, times used and total time, with search and sorting; double-click (or "Use this game") to switch to one, or "Clear history"
- History is stored in state.json (up to 1,000 games); older save files still load
- Fix: at 125%+ display scaling the window could be shrunk smaller than its content, squeezing the search row and other controls out; the minimum window size now scales too, the search box can shrink, and *Show* / *Pick random* move to a second row when the window is narrow
- Fix: on short screens (e.g. 768 px tall) the game list and search row were squeezed out of view; when the window is too short the log area now shrinks to 2 lines and then hides completely, leaving the space to the game list

## v1.6

**介面全面改版**
- Discord 風格的深色介面：Discord 配色、藍紫色主要按鈕，掛機中按鈕會變成紅色「停止」
- 目前狀態、Discord、遊戲清單的狀況集中在上方的卡片
- 新的程式圖示（視窗、工作列和 EXE 都有），Windows 10／11 的標題列也變成深色
- 圓角勾選框；「說明」分頁的小標題改成粗體
- 視窗太矮或螢幕縮放比較大時，只會縮短遊戲清單，按鈕不會被擠掉

**Redesigned interface**
- Dark, Discord-style theme with Discord colors and blurple buttons; the start button turns into a red Stop button while idling
- Status, Discord, dummy game runner and game list info grouped in a card at the top
- New app icon (window, taskbar and EXE) and a dark title bar on Windows 10/11
- Rounded checkboxes and bold section headings on the Help tab
- When the window is short or display scaling is high, only the game list shrinks, so the buttons stay visible

## v1.5

**新遊戲通知**
- 遊戲清單每天自動更新，程式一直開著掛機也會更新
- Discord 新增遊戲時會跳出通知，列出是哪幾款；新遊戲在清單裡前面有 ★（14 天內）
- 遊戲清單的範圍多了「只看新遊戲」
- 第一次開這個版本時，會先記下現有的遊戲，之後新增的才會通知

**自動停止的改進**
- 掛到一半才勾選或修改時間，改成從那時候開始倒數（v1.4 如果已經掛超過設定的時間，一勾就會停）
- 打字打到一半不會套用，打錯的數字會改回原本的值

**New game notifications**
- The game list updates itself every day, even while the app keeps idling
- When Discord adds games, a pop-up lists them, and new games get a ★ in the list for 14 days
- New "New games" option in the Show menu
- The first run of this version records the current games; you're notified about games added after that

**Auto-stop improvements**
- Turning auto-stop on or changing it mid-session now starts the countdown from that moment (in v1.4 it could stop right away if you had already idled longer than the limit)
- Half-typed values aren't applied, and invalid numbers revert to the last valid one

## v1.4

**定時自動停止**
- 新增「掛滿 N 小時後自動停止」（遊戲時數分頁）：可以填小數，只算 Discord 開著的時間；時間到會停掉所有假遊戲，電腦也會恢復自動睡眠
- 跑完款數、自動接著掛時數時，也會照這個設定停止

**Auto-stop**
- New "Stop automatically after N hours of idling" option on the Game hours tab: decimals are allowed and only time with Discord open counts; when the time is up, all dummy games stop and Windows can sleep again
- Also applies when games-played mode switches to hours mode at the end

## v1.3

**EXE 版與檢查並修復**
- 第一個 EXE 版：不需要安裝 Python，下載就能用
- 新增「檢查並修復」：自動檢查並修好資料夾、假遊戲執行器（不見就重建，並試跑看有沒有被防毒擋下）、遊戲清單和 Discord
- 新增「開啟 Discord」按鈕；Discord 沒開時按開始，會問要不要幫你開
- 程式當掉時會跳出錯誤視窗，並把詳細內容存成 crash_log.txt
- start.bat 找不到 Python 時可以自動安裝，啟動時的錯誤會存成 last_error.txt
- 缺少 .NET Framework 時會提示下載

**EXE build and Check & repair**
- First EXE build: no Python needed
- New Check & repair button: checks and fixes the data folder, the dummy game runner (rebuilt if missing, plus a test launch that catches antivirus blocks), the game list and Discord
- New Open Discord button; starting while Discord is closed offers to open it
- Crashes show an error pop-up and save the details to crash_log.txt
- start.bat can install Python for you and saves startup errors to last_error.txt
- Points you to the .NET Framework download if the C# compiler is missing

## v1.2

**同時執行與遊戲範圍**
- 「同時執行」上限從 10 款提高到 100 款
- 遊戲清單可以選擇範圍：全部遊戲／只看開過的／只看沒開過的，隨機挑選也會照這個範圍

**Run at once and game filter**
- "Run at once" now goes up to 100 games (was 10)
- New Show menu in the game list: all games, opened before, or never opened; random picks follow it

## v1.8

**BadgeIdler-Extra：新功能與更名**
- 專案更名為 BadgeIdler-Extra（CW106 的 Discord Badge Idler 的分支專案，MIT 授權）。執行檔、壓縮檔和資料夾都改名；第一次啟動時會把舊版資料夾（DiscordBadgeIdler）裡的設定和使用紀錄複製過來，舊資料夾不會被動到
- 新增印尼文介面（Bahasa Indonesia）；語言選單有三個選項，「自動」也認得印尼文版的 Windows
- 新增「鳴謝」分頁：原專案和作者、Discord 伺服器與網站的連結
- 新增檢查更新：可以手動按鈕檢查；開啟程式時預設每天最多自動檢查一次（可以在「鳴謝」分頁關掉），有新版本時標題列會出現提示。只會連到 GitHub（api.github.com）

**搜尋、上一款、使用紀錄**
- 遊戲清單的搜尋更聰明：不分大小寫、重音符號和標點（"counter strike" 找得到 "Counter-Strike"），詞的順序不影響，也能用 exe 檔名或遊戲 ID 搜尋，打錯一點也找得到；結果依符合程度排序
- 搜尋框旁新增 ✕ 清除鈕；按 Enter 選取第一個結果、按 ↓ 跳到清單、按 Esc 清除；打字時稍等一下才重新搜尋
- 遊戲時數分頁新增「回到上一款」：按「換一款」之後可以回到被換掉的遊戲（並取消它的「偵測不到」標記），最多可以往回 50 款
- 新的「使用紀錄」分頁：列出用過的遊戲、上次使用時間、次數和累計時間，可以搜尋和排序；雙擊（或按「用這款」）就能換成那款，也能按「清除紀錄」
- 使用紀錄存在 state.json（最多 1,000 款），舊版的存檔照樣可以讀取
- 修正：螢幕縮放 125% 以上時視窗可以縮到比內容還小，搜尋列等控制項會被擠掉；現在最小視窗大小會跟著縮放，搜尋框也可以縮小，太窄時「範圍」和「隨機挑」會換到下一行
- 修正：螢幕比較矮（例如 768 像素高）時，遊戲清單和搜尋列會被壓到看不見；現在視窗高度不夠時，會先把紀錄區縮成 2 行，再整個收起來，把空間留給遊戲清單

**BadgeIdler-Extra: new features and rename**
- The project is now called BadgeIdler-Extra (a fork of Discord Badge Idler by CW106, MIT License). The exe, the ZIP and the folders are renamed; on first start the settings and history from the old DiscordBadgeIdler folder are copied over, and the old folder is left untouched
- New Indonesian interface (Bahasa Indonesia); the language menu has three choices and "Auto" also recognizes Indonesian Windows
- New Credits tab: the original project and author, and links to the Discord server and website
- New update check: run it manually with a button; by default the app also checks at most once a day when it opens (can be turned off in the Credits tab) and shows a notice in the title bar when a new version exists. It only contacts GitHub (api.github.com)

**Search, previous game and history**
- Smarter game search: ignores case, accents and punctuation ("counter strike" finds "Counter-Strike"), doesn't care about word order, also matches exe names and game IDs, and tolerates small typos; results are ranked by how well they match
- A ✕ button clears the search box; Enter selects the first result, ↓ jumps to the list, Esc clears; the list waits a moment while you type
- New "Previous game" button on the Game hours tab: after "Switch game" you can go back to the replaced game (its "not detected" mark is removed too), up to 50 steps back
- New History tab: lists the games you've used with last used time, times used and total time, with search and sorting; double-click (or "Use this game") to switch to one, or "Clear history"
- History is stored in state.json (up to 1,000 games); older save files still load
- Fix: at 125%+ display scaling the window could be shrunk smaller than its content, squeezing the search row and other controls out; the minimum window size now scales too, the search box can shrink, and *Show* / *Pick random* move to a second row when the window is narrow
- Fix: on short screens (e.g. 768 px tall) the game list and search row were squeezed out of view; when the window is too short the log area now shrinks to 2 lines and then hides completely, leaving the space to the game list

## v1.6

**介面全面改版**
- Discord 風格的深色介面：Discord 配色、藍紫色主要按鈕，掛機中按鈕會變成紅色「停止」
- 目前狀態、Discord、遊戲清單的狀況集中在上方的卡片
- 新的程式圖示（視窗、工作列和 EXE 都有），Windows 10／11 的標題列也變成深色
- 圓角勾選框；「說明」分頁的小標題改成粗體
- 視窗太矮或螢幕縮放比較大時，只會縮短遊戲清單，按鈕不會被擠掉

**Redesigned interface**
- Dark, Discord-style theme with Discord colors and blurple buttons; the start button turns into a red Stop button while idling
- Status, Discord, dummy game runner and game list info grouped in a card at the top
- New app icon (window, taskbar and EXE) and a dark title bar on Windows 10/11
- Rounded checkboxes and bold section headings on the Help tab
- When the window is short or display scaling is high, only the game list shrinks, so the buttons stay visible

## v1.5

**新遊戲通知**
- 遊戲清單每天自動更新，程式一直開著掛機也會更新
- Discord 新增遊戲時會跳出通知，列出是哪幾款；新遊戲在清單裡前面有 ★（14 天內）
- 遊戲清單的範圍多了「只看新遊戲」
- 第一次開這個版本時，會先記下現有的遊戲，之後新增的才會通知

**自動停止的改進**
- 掛到一半才勾選或修改時間，改成從那時候開始倒數（v1.4 如果已經掛超過設定的時間，一勾就會停）
- 打字打到一半不會套用，打錯的數字會改回原本的值

**New game notifications**
- The game list updates itself every day, even while the app keeps idling
- When Discord adds games, a pop-up lists them, and new games get a ★ in the list for 14 days
- New "New games" option in the Show menu
- The first run of this version records the current games; you're notified about games added after that

**Auto-stop improvements**
- Turning auto-stop on or changing it mid-session now starts the countdown from that moment (in v1.4 it could stop right away if you had already idled longer than the limit)
- Half-typed values aren't applied, and invalid numbers revert to the last valid one

## v1.4

**定時自動停止**
- 新增「掛滿 N 小時後自動停止」（遊戲時數分頁）：可以填小數，只算 Discord 開著的時間；時間到會停掉所有假遊戲，電腦也會恢復自動睡眠
- 跑完款數、自動接著掛時數時，也會照這個設定停止

**Auto-stop**
- New "Stop automatically after N hours of idling" option on the Game hours tab: decimals are allowed and only time with Discord open counts; when the time is up, all dummy games stop and Windows can sleep again
- Also applies when games-played mode switches to hours mode at the end

## v1.3

**EXE 版與檢查並修復**
- 第一個 EXE 版：不需要安裝 Python，下載就能用
- 新增「檢查並修復」：自動檢查並修好資料夾、假遊戲執行器（不見就重建，並試跑看有沒有被防毒擋下）、遊戲清單和 Discord
- 新增「開啟 Discord」按鈕；Discord 沒開時按開始，會問要不要幫你開
- 程式當掉時會跳出錯誤視窗，並把詳細內容存成 crash_log.txt
- start.bat 找不到 Python 時可以自動安裝，啟動時的錯誤會存成 last_error.txt
- 缺少 .NET Framework 時會提示下載

**EXE build and Check & repair**
- First EXE build: no Python needed
- New Check & repair button: checks and fixes the data folder, the dummy game runner (rebuilt if missing, plus a test launch that catches antivirus blocks), the game list and Discord
- New Open Discord button; starting while Discord is closed offers to open it
- Crashes show an error pop-up and save the details to crash_log.txt
- start.bat can install Python for you and saves startup errors to last_error.txt
- Points you to the .NET Framework download if the C# compiler is missing

## v1.2

**同時執行與遊戲範圍**
- 「同時執行」上限從 10 款提高到 100 款
- 遊戲清單可以選擇範圍：全部遊戲／只看開過的／只看沒開過的，隨機挑選也會照這個範圍

**Run at once and game filter**
- "Run at once" now goes up to 100 games (was 10)
- New Show menu in the game list: all games, opened before, or never opened; random picks follow it
