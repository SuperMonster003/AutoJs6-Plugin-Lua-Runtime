Lua Runtime은 AutoJs6가 Lua 스크립트를 실행하게 합니다. AutoJs6에서 `.lua` 파일을 실행하면 소스 코드가 이 플러그인으로 전달되어 이 플러그인의 별도 프로세스에서 Lua 5.4.8로 실행됩니다. 스크립트는 Lua 표준 라이브러리의 자주 쓰는 부분과 `autojs` 모듈이 제공하는 콘솔 출력, 기기 정보, 데이터 저장, toast를 사용할 수 있습니다.

### 시작하기

1. AutoJs6 플러그인 센터에서 이 플러그인이 활성화되어 있는지 확인합니다.
2. AutoJs6에서 `.lua`로 끝나는 파일을 새로 만들고 Lua 코드를 작성합니다. 예시는 아래를 참고하세요.
3. 평소처럼 파일을 실행합니다. 출력은 AutoJs6 콘솔에 표시됩니다.

### 주요 기능

- **표준 Lua**: 공식 Lua 5.4.8 구현을 사용하며 기본 함수와 string, math, table, utf8, coroutine 라이브러리를 쓸 수 있습니다.
- **별도 프로세스**: 스크립트는 이 플러그인의 프로세스에서 실행되므로 오류가 나거나 멈춰도 AutoJs6에 영향을 주지 않습니다.
- **AutoJs6 기능**: `autojs` 모듈은 콘솔 출력, 현재 시각, 스크립트 인수, 기기 정보, 데이터 저장, toast를 제공합니다.
- **모듈**: 진입 파일은 같은 위치의 `.modules` 디렉터리에 있는 다른 Lua 파일을 `require`로 불러올 수 있습니다.
- **실행 한도**: 실행마다 시간, 메모리, 출력 한도가 있어 무한 루프나 끝없는 출력은 곧바로 중단됩니다.

### 스크립트에서 사용하기

아래 스크립트는 기기 모델을 출력하고 실행 횟수를 기록한 뒤 toast를 표시합니다:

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

코드를 재사용하려면 진입 파일 `job.lua`와 같은 위치에 `job.modules/` 디렉터리를 만들고 `helper.lua`를 넣은 뒤 `require`로 불러옵니다:

```lua
-- job.modules/helper.lua
local helper = {}
function helper.greet(name) return "hello, " .. name end
return helper

-- job.lua
local helper = require("helper")
print(helper.greet("AutoJs6"))
```

- `print`와 `warn`도 AutoJs6 콘솔에 씁니다. `autojs.storage`로 저장한 데이터는 같은 스크립트를 다음에 실행할 때도 읽을 수 있습니다.
- 격리와 자원 관리를 위해 `io`, `os`, `debug`, `load`, `dofile`, `pcall`, `setmetatable` 등은 의도적으로 꺼 두었습니다. 스크립트는 파일과 다른 프로세스에 접근할 수 없고 바이너리 코드나 C 모듈도 불러올 수 없습니다.
- 한 번의 실행은 기본적으로 최대 60초, 메모리는 최대 32 MiB이며 한 번에 하나의 Lua 스크립트만 실행됩니다.

### 요구 사항

- Android 7.0 이상, AutoJs6 6.8.0 이상.
- AutoJs6와 이 플러그인은 같은 서명을 사용해야 합니다.
- arm64-v8a, armeabi-v7a, x86_64, x86 기기를 지원합니다. 이 플러그인은 추가 권한이 필요하지 않습니다.

### 자주 묻는 질문

**실행 시 "Lua Runtime을 사용할 수 없습니다"가 표시되는 경우**

이 플러그인이 설치되지 않았거나, 플러그인 센터에서 꺼져 있거나, AutoJs6와 서명이 다릅니다. 플러그인 센터에서 이 플러그인을 활성화하고 둘이 같은 배포처에서 받은 것인지 확인하세요.

**실행 시 `TIMEOUT` 또는 `MEMORY_LIMIT`가 표시되는 경우**

스크립트가 한 번의 실행에 대한 시간 (기본 60초) 또는 메모리 (기본 32 MiB) 한도를 넘었습니다. 한 번에 하는 작업을 줄이고 무한 루프가 없는지 확인하세요.

**`pcall` 등의 함수를 호출하면 nil 값 오류가 나는 경우**

이 함수들은 의도적으로 꺼 두었으므로 사용할 수 없습니다. 사용할 수 있는 라이브러리는 위 설명을 참고하세요.

**실행 시 `HOST_CAPABILITY`가 표시되는 경우**

스크립트가 이번 실행에 허용되지 않은 AutoJs6 기능을 호출했습니다. 예를 들어 `autojs.storage`는 저장된 `.lua` 파일을 실행할 때만 사용할 수 있습니다.

`autojs` 모듈의 모든 함수는 [AutoJs6 문서 > Lua Runtime](https://supermonster003.github.io/AutoJs6-Documentation/#/luaRuntime)에서, 그 밖의 정보는 [프로젝트 페이지](https://github.com/SuperMonster003/AutoJs6-Plugin-Lua-Runtime)에서 확인하세요.
