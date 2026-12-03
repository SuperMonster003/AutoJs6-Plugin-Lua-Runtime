Lua Runtime 让 AutoJs6 运行 Lua 脚本: 在 AutoJs6 中运行 `.lua` 文件时, 源码交给本插件, 在本插件的独立进程中由 Lua 5.4.8 执行. 脚本可以使用 Lua 标准库的常用部分, 以及 `autojs` 模块提供的控制台输出, 设备信息, 数据存储与 toast.

### 开始使用

1. 确认 AutoJs6 插件中心里本插件已启用.
2. 在 AutoJs6 中新建以 `.lua` 结尾的文件, 写入 Lua 代码, 示例见下文.
3. 照常运行该文件, 输出显示在 AutoJs6 的控制台中.

### 主要功能

- **标准 Lua**: 使用官方 Lua 5.4.8 实现, 可用基础函数与 string, math, table, utf8, coroutine 库.
- **独立进程**: 脚本在本插件的进程中运行, 出错或卡住都不影响 AutoJs6.
- **AutoJs6 功能**: `autojs` 模块提供控制台输出, 当前时间, 脚本参数, 设备信息, 数据存储与 toast.
- **模块**: 入口文件可以用 `require` 加载同级 `.modules` 目录中的其他 Lua 文件.
- **运行限额**: 每次运行都有时间, 内存与输出上限, 死循环或无限输出会被及时结束.

### 在脚本中使用

下面的脚本输出设备型号, 记录运行次数并显示 toast:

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

需要复用代码时, 为入口文件 `job.lua` 创建同级目录 `job.modules/`, 把 `helper.lua` 放进去, 再用 `require` 加载:

```lua
-- job.modules/helper.lua
local helper = {}
function helper.greet(name) return "hello, " .. name end
return helper

-- job.lua
local helper = require("helper")
print(helper.greet("AutoJs6"))
```

- `print` 与 `warn` 也会写入 AutoJs6 的控制台. `autojs.storage` 保存的数据在下次运行同一脚本时仍可读取.
- 为了隔离与资源控制, `io`, `os`, `debug`, `load`, `dofile`, `pcall` 与 `setmetatable` 等被有意关闭; 脚本不能访问文件与其他进程, 也不能加载二进制代码或 C 模块.
- 每次运行默认最长 60 秒, 内存不超过 32 MiB; 同一时间只运行一个 Lua 脚本.

### 运行要求

- Android 7.0 或更高版本, AutoJs6 6.8.0 或更高版本.
- AutoJs6 与本插件须使用相同的签名.
- 支持 arm64-v8a, armeabi-v7a, x86_64 与 x86 设备. 本插件不需要额外的权限.

### 常见问题

**运行时提示 "Lua 运行时不可用"**

本插件没有安装, 在插件中心被关闭, 或与 AutoJs6 的签名不同. 请在插件中心启用本插件, 并确认两者来自同一发布来源.

**运行时提示 `TIMEOUT` 或 `MEMORY_LIMIT`**

脚本超过了单次运行的时间 (默认 60 秒) 或内存 (默认 32 MiB) 上限. 请减少单次运行的工作量, 并检查是否有死循环.

**调用 `pcall` 等函数时提示 nil 值**

这些函数被有意关闭, 不能使用. 可用的库见上文说明.

**运行时提示 `HOST_CAPABILITY`**

脚本调用了本次运行没有获得的 AutoJs6 功能. 其中 `autojs.storage` 只在运行已保存的 `.lua` 文件时可用.

`autojs` 模块的全部函数见 [AutoJs6 文档 > Lua 运行时 (Lua Runtime)](https://supermonster003.github.io/AutoJs6-Documentation/#/luaRuntime), 其他信息见 [项目主页](https://github.com/SuperMonster003/AutoJs6-Plugin-Lua-Runtime).
