******

### Release history

******

# v0.1.4

###### 2026/12/04

* `Improvement` Added instructions shown in Plugin Center in five parts: getting started, main features, using it in scripts, requirements and FAQ
* `Improvement` Updated the links to autojs6.com to their GitHub addresses (the domain expires in March 2027)

# v0.1.3

###### 2026/10/05

* `Improvement` Plugin Center icons use the sizes, positions, light and dark artwork, and circular backgrounds adjusted in Icon Studio, retaining reproducible sources and parameters
* `Improvement` Android App info icons share Icon Studio artwork and light/dark backgrounds while preserving transparent Plugin Center artwork and existing launcher choices

# v0.1.2

###### 2026/09/19

* `Fix` SDK XML v4 parsing warnings with AGP 9.1 and APK native alignment checks incorrectly triggered by JVM unit-test assembly tasks, using shared build plugins 1.8.3
* `Improvement` Raise compileSdk and targetSdk to 37 (Android 17); the plugin's behavior does not depend on the new target

# v0.1.1

###### 2026/09/11

* `Improvement` Build verification of 16 KB page alignment for 64-bit native libraries, including manifest contract checks and JSON reports
* `Improvement` Add protected host activation, accurate installed-package metadata and signed release collection; standardize localized resources and read-only documentation checks
* `Improvement` Extend native ABI packaging and plugin metadata to arm64-v8a, armeabi-v7a, x86 and x86_64, with matching universal and per-ABI APKs

# v0.1.0-rc.2

###### 2026/08/27

* `Hint` This remains a locally validated signed-packaging candidate: no public tag or GitHub Release exists, and the immutable receipt still says `deviceVerified=false/runtimeVerified=false`
* `Hint` The arm64-v8a physical-device smoke and seven-day production soak were descoped by owner decision; the completed two-day evidence and frozen standard remain archived, while long-run stability follows fix-on-report
* `Feature` Added controlled coroutines, `autojs.now()`, `console.info/warn`, the Provider side of `ui.toast.v1`, crash diagnostics and `AutoJs6LuaWatchdog` events
* `Feature` Implemented negotiated `storage.kv.v1` with file-script-isolated Host persistence, fixed get/put/remove/clear shapes, bounded canonical values and no retry, and completed Host-delivered `ui.toast.v1`
* `Feature` Added text module snapshots, read-only execution arguments and the device-information bridge while carrying deadlines, cancellation, memory and output quotas across every path
* `Feature` Ships arm64-v8a and x86_64 native libraries and archives real-Host x86_64 evidence on API 24, 31, 36 and 37
* `Fix` A tiny deadline expiring before `start()` arrives now yields one deterministic `TIMEOUT/QUEUE` terminal instead of leaving a session without a terminal state
* `Fix` Tightened `math.randomseed` and Host-capability rejection mapping so ungranted calls terminate deterministically as `HOST_CAPABILITY`
* `Improvement` Replaced four Boolean build modes with explicit `providerDebug/providerRelease/nativeTestDebug/faultTestDebug` variants and physically isolated production discovery from the destructive fault harness
* `Improvement` Migrated to the sibling-plugin `.python/generate_markdown.py` + `.readme/` + `.changelog/` convention, with complete documentation in 10 languages and `zh-Hans` as the root README default
* `Improvement` Split R5 out of `ROADMAP-R4.md` into `ROADMAP-R5.md` and removed the obsolete Traditional-Chinese-slot task now superseded by the complete 10-language set
* `Improvement` Added exact logical and OS-level PFD accounting, a one-command offline gate, resilient CI, release artifact validation and fault-harness exclusion audits
* `Dependency` Pins PUC Lua 5.4.8, Android NDK 28.2.13676358 and CMake 3.22.1

# v0.1.0-rc.1

###### 2026/08/13

* `Hint` The first Provider-enabled local candidate was signed and device-tested, but no public tag or release was created
* `Feature` Introduced the independent `:lua_runtime` process, text Lua execution, console output, scalar results and AutoJs6 Binder Provider discovery
* `Fix` Rejected malformed or excessive requests through fail-closed protocol, source digest, UTF-8, deadline, memory and output validation
* `Improvement` Established reviewable evidence for protocol AARs, Lua source, ABIs, 16 KiB alignment, signing and rollback matrices
* `Dependency` Built on standard PUC Lua 5.4.8 and the frozen AutoJs6 Lua protocol 1.0
