Lua Runtime 讓 AutoJs6 運行 Lua 腳本: 在 AutoJs6 中運行 `.lua` 文件時, 源碼交給本插件, 在本插件的獨立進程中由 Lua 5.4.8 執行. 腳本可以使用 Lua 標準庫的常用部分, 以及 `autojs` 模組提供的控制台輸出, 設備信息, 數據存儲與 toast.

### 開始使用

1. 確認 AutoJs6 插件中心裏本插件已啟用.
2. 在 AutoJs6 中新建以 `.lua` 結尾的文件, 寫入 Lua 代碼, 示例見下文.
3. 照常運行該文件, 輸出顯示在 AutoJs6 的控制台中.

### 主要功能

- **標準 Lua**: 使用官方 Lua 5.4.8 實現, 可用基礎函數與 string, math, table, utf8, coroutine 庫.
- **獨立進程**: 腳本在本插件的進程中運行, 出錯或卡住都不影響 AutoJs6.
- **AutoJs6 功能**: `autojs` 模組提供控制台輸出, 當前時間, 腳本參數, 設備信息, 數據存儲與 toast.
- **模組**: 入口文件可以用 `require` 加載同級 `.modules` 目錄中的其他 Lua 文件.
- **運行限額**: 每次運行都有時間, 內存與輸出上限, 死循環或無限輸出會被及時結束.

### 在腳本中使用

下面的腳本輸出設備型號, 記錄運行次數並顯示 toast:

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

需要重用代碼時, 為入口文件 `job.lua` 建立同級目錄 `job.modules/`, 把 `helper.lua` 放進去, 再用 `require` 加載:

```lua
-- job.modules/helper.lua
local helper = {}
function helper.greet(name) return "hello, " .. name end
return helper

-- job.lua
local helper = require("helper")
print(helper.greet("AutoJs6"))
```

- `print` 與 `warn` 也會寫入 AutoJs6 的控制台. `autojs.storage` 保存的數據在下次運行同一腳本時仍可讀取.
- 為了隔離與資源控制, `io`, `os`, `debug`, `load`, `dofile`, `pcall` 與 `setmetatable` 等被有意關閉; 腳本不能存取文件與其他進程, 也不能加載二進制代碼或 C 模組.
- 每次運行預設最長 60 秒, 內存不超過 32 MiB; 同一時間只運行一個 Lua 腳本.

### 運行要求

- Android 7.0 或更高版本, AutoJs6 6.8.0 或更高版本.
- AutoJs6 與本插件須使用相同的簽名.
- 支援 arm64-v8a, armeabi-v7a, x86_64 與 x86 設備. 本插件不需要額外的權限.

### 常見問題

**運行時提示 "Lua 運行時不可用"**

本插件沒有安裝, 在插件中心被關閉, 或與 AutoJs6 的簽名不同. 請在插件中心啟用本插件, 並確認兩者來自同一發佈來源.

**運行時提示 `TIMEOUT` 或 `MEMORY_LIMIT`**

腳本超過了單次運行的時間 (預設 60 秒) 或內存 (預設 32 MiB) 上限. 請減少單次運行的工作量, 並檢查是否有死循環.

**調用 `pcall` 等函數時提示 nil 值**

這些函數被有意關閉, 不能使用. 可用的庫見上文說明.

**運行時提示 `HOST_CAPABILITY`**

腳本調用了本次運行沒有獲得的 AutoJs6 功能. 其中 `autojs.storage` 只在運行已保存的 `.lua` 文件時可用.

`autojs` 模組的全部函數見 [AutoJs6 文檔 > Lua 運行時 (Lua Runtime)](https://supermonster003.github.io/AutoJs6-Documentation/#/luaRuntime), 其他信息見 [項目主頁](https://github.com/SuperMonster003/AutoJs6-Plugin-Lua-Runtime).
