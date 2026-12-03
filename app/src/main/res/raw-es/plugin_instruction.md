Lua Runtime permite que AutoJs6 ejecute scripts Lua: cuando ejecuta un archivo `.lua` en AutoJs6, el código fuente pasa a este plugin y se ejecuta con Lua 5.4.8 en el proceso independiente de este plugin. Los scripts pueden usar las partes habituales de la biblioteca estándar de Lua, además de la salida de consola, la información del dispositivo, el almacenamiento de datos y los toasts del módulo `autojs`.

### Primeros pasos

1. Compruebe que este plugin está activado en el Centro de plugins de AutoJs6.
2. Cree en AutoJs6 un archivo que termine en `.lua` y escriba código Lua en él; vea el ejemplo más abajo.
3. Ejecute el archivo como de costumbre; la salida aparece en la consola de AutoJs6.

### Funciones principales

- **Lua estándar**: usa la implementación oficial de Lua 5.4.8, con las funciones básicas y las bibliotecas string, math, table, utf8 y coroutine.
- **Proceso independiente**: los scripts se ejecutan en el proceso de este plugin, así que los errores o bloqueos no afectan a AutoJs6.
- **Funciones de AutoJs6**: el módulo `autojs` ofrece salida de consola, la hora actual, los argumentos del script, información del dispositivo, almacenamiento de datos y toasts.
- **Módulos**: un archivo de entrada puede cargar otros archivos Lua de su directorio hermano `.modules` con `require`.
- **Límites de ejecución**: cada ejecución tiene límites de tiempo, memoria y salida, así que los bucles o salidas sin fin se detienen a tiempo.

### Uso en scripts

El script siguiente muestra el modelo del dispositivo, cuenta sus ejecuciones y muestra un toast:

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

Para reutilizar código, cree el directorio hermano `job.modules/` del archivo de entrada `job.lua`, ponga `helper.lua` en él y cárguelo con `require`:

```lua
-- job.modules/helper.lua
local helper = {}
function helper.greet(name) return "hello, " .. name end
return helper

-- job.lua
local helper = require("helper")
print(helper.greet("AutoJs6"))
```

- `print` y `warn` también escriben en la consola de AutoJs6. Los datos guardados con `autojs.storage` se pueden leer la próxima vez que se ejecute el mismo script.
- Por aislamiento y control de recursos, `io`, `os`, `debug`, `load`, `dofile`, `pcall`, `setmetatable` y algunas más están desactivadas a propósito; los scripts no pueden acceder a archivos ni a otros procesos, ni cargar código binario o módulos C.
- De forma predeterminada, cada ejecución dura como máximo 60 segundos y usa como máximo 32 MiB de memoria; solo se ejecuta un script Lua a la vez.

### Requisitos

- Android 7.0 o posterior y AutoJs6 6.8.0 o posterior.
- AutoJs6 y este plugin deben estar firmados con la misma firma.
- Se admiten dispositivos arm64-v8a, armeabi-v7a, x86_64 y x86. Este plugin no necesita permisos adicionales.

### Preguntas frecuentes

**La ejecución indica "Lua Runtime no está disponible"**

Este plugin no está instalado, está desactivado en el Centro de plugins o tiene una firma distinta de la de AutoJs6. Active este plugin en el Centro de plugins y asegúrese de que ambos procedan de la misma fuente de publicación.

**La ejecución indica `TIMEOUT` o `MEMORY_LIMIT`**

El script superó el límite de tiempo (60 segundos de forma predeterminada) o de memoria (32 MiB de forma predeterminada) de una ejecución. Reduzca el trabajo de cada ejecución y busque bucles sin fin.

**Llamar a `pcall` o funciones similares indica un valor nil**

Estas funciones están desactivadas a propósito y no se pueden usar. Vea las notas anteriores para las bibliotecas disponibles.

**La ejecución indica `HOST_CAPABILITY`**

El script llamó a una función de AutoJs6 que no se concedió a esta ejecución. `autojs.storage`, por ejemplo, solo está disponible al ejecutar un archivo `.lua` guardado.

Todas las funciones del módulo `autojs` están en [Documentación de AutoJs6 > Lua Runtime](https://supermonster003.github.io/AutoJs6-Documentation/#/luaRuntime); más información en la [página del proyecto](https://github.com/SuperMonster003/AutoJs6-Plugin-Lua-Runtime).
