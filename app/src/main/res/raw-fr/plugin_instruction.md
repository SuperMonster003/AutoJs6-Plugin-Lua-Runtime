Lua Runtime permet à AutoJs6 d'exécuter des scripts Lua: quand vous exécutez un fichier `.lua` dans AutoJs6, le code source est confié à ce plugin et s'exécute sur Lua 5.4.8 dans le processus séparé de ce plugin. Les scripts peuvent utiliser les parties courantes de la bibliothèque standard de Lua, ainsi que la sortie console, les informations sur l'appareil, le stockage de données et les toasts du module `autojs`.

### Prise en main

1. Vérifiez que ce plugin est activé dans le Centre des plugins d'AutoJs6.
2. Créez dans AutoJs6 un fichier qui se termine par `.lua` et écrivez-y du code Lua; voir l'exemple ci-dessous.
3. Exécutez le fichier comme d'habitude; la sortie apparaît dans la console d'AutoJs6.

### Fonctionnalités principales

- **Lua standard**: utilise l'implémentation officielle de Lua 5.4.8, avec les fonctions de base et les bibliothèques string, math, table, utf8 et coroutine.
- **Processus séparé**: les scripts s'exécutent dans le processus de ce plugin; les erreurs ou les blocages n'affectent pas AutoJs6.
- **Fonctions d'AutoJs6**: le module `autojs` fournit la sortie console, l'heure actuelle, les arguments du script, les informations sur l'appareil, le stockage de données et les toasts.
- **Modules**: un fichier d'entrée peut charger d'autres fichiers Lua de son répertoire voisin `.modules` avec `require`.
- **Limites d'exécution**: chaque exécution a des limites de temps, de mémoire et de sortie; les boucles ou sorties sans fin sont arrêtées rapidement.

### Utilisation dans les scripts

Le script ci-dessous affiche le modèle de l'appareil, compte ses exécutions et affiche un toast:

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

Pour réutiliser du code, créez le répertoire voisin `job.modules/` du fichier d'entrée `job.lua`, placez-y `helper.lua` et chargez-le avec `require`:

```lua
-- job.modules/helper.lua
local helper = {}
function helper.greet(name) return "hello, " .. name end
return helper

-- job.lua
local helper = require("helper")
print(helper.greet("AutoJs6"))
```

- `print` et `warn` écrivent aussi dans la console d'AutoJs6. Les données enregistrées avec `autojs.storage` restent lisibles à la prochaine exécution du même script.
- Pour l'isolation et le contrôle des ressources, `io`, `os`, `debug`, `load`, `dofile`, `pcall`, `setmetatable` et quelques autres sont désactivés volontairement; les scripts n'accèdent ni aux fichiers ni aux autres processus, et ne peuvent pas charger de code binaire ni de modules C.
- Par défaut, chaque exécution dure au plus 60 secondes et utilise au plus 32 MiB de mémoire; un seul script Lua s'exécute à la fois.

### Prérequis

- Android 7.0 ou version ultérieure et AutoJs6 6.8.0 ou version ultérieure.
- AutoJs6 et ce plugin doivent être signés avec la même signature.
- Les appareils arm64-v8a, armeabi-v7a, x86_64 et x86 sont pris en charge. Ce plugin ne demande aucune autorisation supplémentaire.

### Questions fréquentes

**L'exécution signale "Lua Runtime n'est pas disponible"**

Ce plugin n'est pas installé, est désactivé dans le Centre des plugins ou n'a pas la même signature qu'AutoJs6. Activez ce plugin dans le Centre des plugins et vérifiez que les deux proviennent de la même source de publication.

**L'exécution signale `TIMEOUT` ou `MEMORY_LIMIT`**

Le script a dépassé la limite de temps (60 secondes par défaut) ou de mémoire (32 MiB par défaut) d'une exécution. Réduisez le travail de chaque exécution et cherchez les boucles sans fin.

**L'appel de `pcall` ou de fonctions semblables signale une valeur nil**

Ces fonctions sont désactivées volontairement et ne peuvent pas être utilisées. Voir les remarques ci-dessus pour les bibliothèques disponibles.

**L'exécution signale `HOST_CAPABILITY`**

Le script a appelé une fonction d'AutoJs6 qui n'a pas été accordée à cette exécution. `autojs.storage`, par exemple, n'est disponible que lorsqu'un fichier `.lua` enregistré est exécuté.

Toutes les fonctions du module `autojs` sont décrites dans [Documentation d'AutoJs6 > Lua Runtime](https://supermonster003.github.io/AutoJs6-Documentation/#/luaRuntime); pour plus d'informations, voir la [page du projet](https://github.com/SuperMonster003/AutoJs6-Plugin-Lua-Runtime).
