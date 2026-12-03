Lua Runtime lets AutoJs6 run Lua scripts: when you run a `.lua` file in AutoJs6, the source goes to this plugin and runs on Lua 5.4.8 in this plugin's separate process. Scripts can use the common parts of the Lua standard library, plus console output, device information, data storage and toasts from the `autojs` module.

### Getting started

1. Make sure this plugin is enabled in the AutoJs6 Plugin Center.
2. Create a file ending in `.lua` in AutoJs6 and write Lua code in it; see the example below.
3. Run the file as usual; the output appears in the AutoJs6 console.

### Main features

- **Standard Lua**: uses the official Lua 5.4.8 implementation, with the basic functions and the string, math, table, utf8 and coroutine libraries.
- **Separate process**: scripts run in this plugin's process, so errors or hangs do not affect AutoJs6.
- **AutoJs6 features**: the `autojs` module provides console output, the current time, script arguments, device information, data storage and toasts.
- **Modules**: an entry file can load other Lua files from its sibling `.modules` directory with `require`.
- **Run limits**: every run has time, memory and output limits, so endless loops or endless output are stopped promptly.

### Using it in scripts

The script below prints the device model, counts its runs and shows a toast:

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

To reuse code, create a sibling directory `job.modules/` for the entry file `job.lua`, put `helper.lua` in it and load it with `require`:

```lua
-- job.modules/helper.lua
local helper = {}
function helper.greet(name) return "hello, " .. name end
return helper

-- job.lua
local helper = require("helper")
print(helper.greet("AutoJs6"))
```

- `print` and `warn` also write to the AutoJs6 console. Data saved with `autojs.storage` can still be read the next time the same script runs.
- For isolation and resource control, `io`, `os`, `debug`, `load`, `dofile`, `pcall`, `setmetatable` and a few others are turned off on purpose; scripts cannot reach files or other processes, and cannot load binary chunks or C modules.
- Each run lasts at most 60 seconds and uses at most 32 MiB of memory by default; only one Lua script runs at a time.

### Requirements

- Android 7.0 or later and AutoJs6 6.8.0 or later.
- AutoJs6 and this plugin must be signed with the same signature.
- arm64-v8a, armeabi-v7a, x86_64 and x86 devices are supported. This plugin needs no extra permission.

### FAQ

**The run reports "Lua Runtime is unavailable"**

This plugin is not installed, is turned off in the Plugin Center, or has a different signature from AutoJs6. Enable this plugin in the Plugin Center and make sure both come from the same release source.

**The run reports `TIMEOUT` or `MEMORY_LIMIT`**

The script went over the time limit (60 seconds by default) or the memory limit (32 MiB by default) of a single run. Do less work per run and check for endless loops.

**Calling `pcall` or similar functions reports a nil value**

These functions are turned off on purpose and cannot be used. See the notes above for the available libraries.

**The run reports `HOST_CAPABILITY`**

The script called an AutoJs6 feature that this run was not granted. `autojs.storage`, for one, is only available when a saved `.lua` file is run.

See [AutoJs6 documentation > Lua Runtime](https://supermonster003.github.io/AutoJs6-Documentation/#/luaRuntime) for every function of the `autojs` module, and the [project homepage](https://github.com/SuperMonster003/AutoJs6-Plugin-Lua-Runtime) for more information.
