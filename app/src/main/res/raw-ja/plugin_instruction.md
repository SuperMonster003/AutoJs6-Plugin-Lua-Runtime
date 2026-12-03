Lua Runtime は AutoJs6 で Lua スクリプトを実行できるようにします. AutoJs6 で `.lua` ファイルを実行すると, ソースコードは本プラグインに渡され, 本プラグインの独立したプロセスで Lua 5.4.8 によって実行されます. スクリプトは Lua 標準ライブラリのよく使う部分と, `autojs` モジュールが提供するコンソール出力, デバイス情報, データの保存, toast を使えます.

### はじめに

1. AutoJs6 のプラグインセンターで本プラグインが有効になっていることを確認します.
2. AutoJs6 で `.lua` で終わるファイルを新規作成し, Lua のコードを書きます. 例は下記を参照してください.
3. いつも通りファイルを実行します. 出力は AutoJs6 のコンソールに表示されます.

### 主な機能

- **標準の Lua**: 公式の Lua 5.4.8 実装を使い, 基本関数と string, math, table, utf8, coroutine ライブラリが使えます.
- **独立したプロセス**: スクリプトは本プラグインのプロセスで実行されるため, エラーやフリーズが起きても AutoJs6 に影響しません.
- **AutoJs6 の機能**: `autojs` モジュールはコンソール出力, 現在時刻, スクリプト引数, デバイス情報, データの保存, toast を提供します.
- **モジュール**: エントリーファイルは同じ階層の `.modules` ディレクトリにある他の Lua ファイルを `require` で読み込めます.
- **実行の上限**: 実行ごとに時間, メモリ, 出力の上限があり, 無限ループや際限のない出力はすぐに止められます.

### スクリプトでの使い方

次のスクリプトはデバイスのモデルを出力し, 実行回数を記録して toast を表示します:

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

コードを再利用するときは, エントリーファイル `job.lua` と同じ階層に `job.modules/` ディレクトリを作り, そこに `helper.lua` を置いて `require` で読み込みます:

```lua
-- job.modules/helper.lua
local helper = {}
function helper.greet(name) return "hello, " .. name end
return helper

-- job.lua
local helper = require("helper")
print(helper.greet("AutoJs6"))
```

- `print` と `warn` も AutoJs6 のコンソールに書き込みます. `autojs.storage` で保存したデータは, 同じスクリプトを次に実行したときにも読み取れます.
- 隔離とリソース管理のため, `io`, `os`, `debug`, `load`, `dofile`, `pcall`, `setmetatable` などは意図的に無効にしています. スクリプトはファイルや他のプロセスにアクセスできず, バイナリコードや C モジュールも読み込めません.
- 1 回の実行は既定で最長 60 秒, メモリは 32 MiB までです. 同時に実行される Lua スクリプトは 1 つだけです.

### 動作要件

- Android 7.0 以降, AutoJs6 6.8.0 以降.
- AutoJs6 と本プラグインは同じ署名である必要があります.
- arm64-v8a, armeabi-v7a, x86_64, x86 のデバイスに対応します. 本プラグインは追加の権限を必要としません.

### よくある質問

**実行時に "Lua Runtime を利用できません" と表示される**

本プラグインがインストールされていないか, プラグインセンターでオフになっているか, AutoJs6 と署名が異なります. プラグインセンターで本プラグインを有効にし, 両者が同じ配布元から入手したものか確認してください.

**実行時に `TIMEOUT` または `MEMORY_LIMIT` と表示される**

スクリプトが 1 回の実行の時間 (既定 60 秒) またはメモリ (既定 32 MiB) の上限を超えました. 1 回あたりの処理を減らし, 無限ループがないか確認してください.

**`pcall` などの関数を呼ぶと nil 値のエラーになる**

これらの関数は意図的に無効にしているため使えません. 使えるライブラリは上の説明を参照してください.

**実行時に `HOST_CAPABILITY` と表示される**

スクリプトが, この実行で許可されていない AutoJs6 の機能を呼び出しました. たとえば `autojs.storage` は, 保存済みの `.lua` ファイルを実行したときだけ使えます.

`autojs` モジュールのすべての関数は [AutoJs6 ドキュメント > Lua Runtime](https://supermonster003.github.io/AutoJs6-Documentation/#/luaRuntime) を, その他の情報は [プロジェクトページ](https://github.com/SuperMonster003/AutoJs6-Plugin-Lua-Runtime) を参照してください.
