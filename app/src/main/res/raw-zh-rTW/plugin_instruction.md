Lua Runtime 讓 AutoJs6 執行 Lua 指令碼: 在 AutoJs6 中執行 `.lua` 檔案時, 原始碼交給本外掛, 在本外掛的獨立行程中由 Lua 5.4.8 執行. 指令碼可以使用 Lua 標準程式庫的常用部分, 以及 `autojs` 模組提供的主控台輸出, 裝置資訊, 資料儲存與 toast.

### 開始使用

1. 確認 AutoJs6 外掛中心裡本外掛已啟用.
2. 在 AutoJs6 中新增以 `.lua` 結尾的檔案, 寫入 Lua 程式碼, 範例見下文.
3. 照常執行該檔案, 輸出顯示在 AutoJs6 的主控台中.

### 主要功能

- **標準 Lua**: 使用官方 Lua 5.4.8 實作, 可用基礎函式與 string, math, table, utf8, coroutine 程式庫.
- **獨立行程**: 指令碼在本外掛的行程中執行, 出錯或卡住都不影響 AutoJs6.
- **AutoJs6 功能**: `autojs` 模組提供主控台輸出, 目前時間, 指令碼參數, 裝置資訊, 資料儲存與 toast.
- **模組**: 進入點檔案可以用 `require` 載入同層 `.modules` 目錄中的其他 Lua 檔案.
- **執行限額**: 每次執行都有時間, 記憶體與輸出上限, 無窮迴圈或無限輸出會被及時結束.

### 在指令碼中使用

下面的指令碼輸出裝置型號, 記錄執行次數並顯示 toast:

```lua
local autojs = require("autojs")

autojs.console.log("hello from Lua")
local device = autojs.device.info()
autojs.console.info("running on: " .. device.manufacturer .. " " .. device.model)

local runCount = (autojs.storage.get("run_count") or 0) + 1
autojs.storage.put("run_count", runCount)
autojs.ui.toast(("Lua run #%d complete"):format(runCount))
return runCount
```

需要重複使用程式碼時, 為進入點檔案 `job.lua` 建立同層目錄 `job.modules/`, 把 `helper.lua` 放進去, 再用 `require` 載入:

```lua
-- job.modules/helper.lua
local helper = {}
function helper.greet(name) return "hello, " .. name end
return helper

-- job.lua
local helper = require("helper")
print(helper.greet("AutoJs6"))
```

- `print` 與 `warn` 也會寫入 AutoJs6 的主控台. `autojs.storage` 儲存的資料在下次執行同一指令碼時仍可讀取.
- 為了隔離與資源控制, `io`, `os`, `debug`, `load`, `dofile`, `pcall` 與 `setmetatable` 等被刻意關閉; 指令碼不能存取檔案與其他行程, 也不能載入二進位程式碼或 C 模組.
- 每次執行預設最長 60 秒, 記憶體不超過 32 MiB; 同一時間只執行一個 Lua 指令碼.

### 執行需求

- Android 7.0 或更高版本, AutoJs6 6.8.0 或更高版本.
- AutoJs6 與本外掛須使用相同的簽章.
- 支援 arm64-v8a, armeabi-v7a, x86_64 與 x86 裝置. 本外掛不需要額外的權限.

### 常見問題

**執行時提示 "Lua 執行時無法使用"**

本外掛沒有安裝, 在外掛中心被關閉, 或與 AutoJs6 的簽章不同. 請在外掛中心啟用本外掛, 並確認兩者來自同一發布來源.

**執行時提示 `TIMEOUT` 或 `MEMORY_LIMIT`**

指令碼超過了單次執行的時間 (預設 60 秒) 或記憶體 (預設 32 MiB) 上限. 請減少單次執行的工作量, 並檢查是否有無窮迴圈.

**呼叫 `pcall` 等函式時提示 nil 值**

這些函式被刻意關閉, 不能使用. 可用的程式庫見上文說明.

**執行時提示 `HOST_CAPABILITY`**

指令碼呼叫了本次執行沒有取得的 AutoJs6 功能. 其中 `autojs.storage` 只在執行已儲存的 `.lua` 檔案時可用.

`autojs` 模組的全部函式見 [AutoJs6 文件 > Lua 執行階段 (Lua Runtime)](https://supermonster003.github.io/AutoJs6-Documentation/#/luaRuntime), 其他資訊見 [專案首頁](https://github.com/SuperMonster003/AutoJs6-Plugin-Lua-Runtime).
