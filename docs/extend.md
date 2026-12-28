# 给 Mimico 一种起点

本页的初始模板、运行程序和文本上下文适用于 Native 兼容模式。默认的 DSH 主脑使用 [配置与插件](dsh.md)。

Mimico 把模型的一轮输出当作输入交给可改写的运行程序。宿主只执行程序给出的下一步决策。一个实例可以同时负责很多领域，应用、工具和子智能体都不需要预先声明所属领域。

## 进阶设置 · 初始模板（Template）

将下列内容保存到 `templates/observer.json`。已有的示例见 [templates](../templates)。

```json
{
  "name": "Observer",
  "description": "保留来源，跟踪证据的变化。",
  "prompt": "Keep source references. Revisit uncertain observations when useful.",
  "clm": true,
  "agents": true,
  "program": "brain.py"
}
```

把 `program` 指向 `templates/` 下自己的 Python 文件，或复制 [brain.py](../templates/brain.py) 修改。新建目录运行 `MIMICO_HOME=.var/observer MIMICO_TEMPLATE=observer python -m mimico`。也可在「更多 → 智能体 → 创建智能体 → 高级选项」中展开初始模板，选择该模板。不展开时使用 Default。模板文件是受信任的宿主配置。实例内的运行程序有单独的版本历史，不会改写模板文件。已在使用的模板名称和初始提示需要保持稳定，以便校验上下文检查点。要改变初始提示，请新建模板。

升级旧部署时，将额外创建的自定义模板和脚本从旧目录复制到 `templates/`，保留原有文件名。原来的 `MIMICO_SEED` 和创建智能体参数 `seed` 仍可读取。新客户端使用 `MIMICO_TEMPLATE`、`spawn(template=...)`、`/api/state` 响应中的 `templates` 和 `agents[].template`，数据目录不变。

## 一次活动的协议

每步启动一个短时 Python 进程，标准输入为一个 JSON 对象，标准输出为一个 JSON 决策。调试信息写 stderr。每个运行程序都有独立的持久化 `/work` 目录，与执行 bash 的目录分开。命令、工具和应用的文件系统边界见[隔离说明](sandbox.md)。

| 输入字段 | 内容 |
| --- | --- |
| `agent`、`goals`、`events` | 当前 ID、主脑的活跃目标及本次唤醒消息。子智能体只接收分配的任务和消息 |
| `phase` | `wake` 收到唤醒，`response` 模型返回，`receipt` 工具执行完毕 |
| `messages`、`tools` | 当前历史与可用工具的 JSON Schema。工具回执位于最后一条 tool 消息 |
| `reply` | 模型刚返回的 assistant 消息，仅在 response 阶段有值 |
| `state` | 本次活动内的自定义状态，初值为空对象。下一次唤醒时重置 |

程序可以返回以下决策。任一决策都可附加 `state`。

```json
{"action":"model","note":"Read the last observation before deciding."}
```

```json
{"action":"tool","name":"set_wakeup","args":{"seconds":300,"reason":"核实上次操作产生的反馈"}}
```

```json
{"action":"rest","text":"已保存本轮观察，五分钟后再次检查。"}
```

`model` 也可传入 `messages`，必须保留受保护前缀，并保持服务商所需的工具请求与回执配对。自定义模板可以自行选择记忆组织策略。启用 `clm` 后，bash 命令开始前宿主会把可编辑部分写到 `/work/LIVE_CTX_MAIN.txt`，命令返回时解析变动。保留所需的 `[[CTX_TURN …]]` 标记。工作历史发生变化时，已经执行的操作和时间线仍会保留。超出上下文预算时会尝试恢复并提示核对已执行操作。

工具回执按 UTF-8 编码计量。超过 8,000 字节的 JSON 会保存到该智能体的 bash 工作区，模型历史中仅保留有效的 JSON 摘要，包括 `bytes`、`preview`、`notice` 和保存成功时的 `result_file`。用 bash 里的 Python 读取这个路径并按需计算，避免把整份文件再次打印到上下文。编辑上下文或回滚不会删除文件。相同内容复用同一路径，智能体可自行删除不再需要的文件。每份回执上限 16 MiB，每个工作区的 `receipt-*.json` 最多 1,024 份、共 64 MiB。超限或写入失败时摘要会说明仅有预览，宿主不会自动重试已经执行的操作。

为兼容直接处理工具结果的程序，紧接工具执行的 `receipt` 阶段和时间线对不超过 64,000 字节的回执仍提供完整 JSON，更大的结果使用上述摘要。运行程序和看板的 `/work` 与 bash 相互隔离，需要读取文件时可让运行程序发出 bash 动作。接入外部工具时，请在工具返回前去除密钥和不需要保留的敏感信息。

默认程序一次处理一个工具调用。调用 `source` 读取 `runtime-root` 或 `runtime-<agent>`，通过 `install` 发布自己的新版本，下一步就会运行新程序。新版本需要能处理前一个程序的回执。宿主只试跑一个空历史的 wake 包，不能保证其他阶段都正确。如果改坏，在「工具 → 历史版本」恢复旧版，核对状态后唤醒。避免将真实业务变更作为发布测试。

## 工具与看板

`install` 接收 `kind`、`name`、`title`、`description`、`code`，可选 `probe` 和 `html`。名称以小写英文字母开头，最多 48 字符，其余字符可包含数字、下划线和连字符。运行程序使用保留的 `runtime-` 前缀。发布会在临时目录用 probe（默认空对象）试运行，要求标准输出是单个 JSON 值。试运行成功后再切换版本。

智能体发布应用时可以在 bash 中生成独立的 UTF-8 页面，再用 `html_file="/work/report.html"` 代替 `html`。发布只保存该文件当时的内容，页面需要的数据应嵌在页面内。版本切换不会重新读取源文件。文件必须是该智能体工作区内的普通文件，不能是链接。静态页面的 Python 后端也要输出 JSON，例如 `print('{}')`。

例如在控制台创建名为 `scale` 的工具，输入以下 Python 并用 `{"cm":120}` 试调用，结果应为 `{"m":1.2}`。

```python
import json
import sys

request = json.load(sys.stdin)
print(json.dumps({"m": request.get("cm", 0) / 100}))
```

选择 `app` 时附带 HTML。下列前端与上面的后端即可组成一个简单看板。

```html
<output id="reading"></output>
<script>
  window.mimico.call({cm: 120}).then(({m}) => {
    document.getElementById("reading").textContent = m + " m"
  })
</script>
```

页面运行在独立的 sandbox iframe 内。仅使用内联脚本和样式，`window.mimico.call(payload)` 调用当前应用自己的后端。切换后端版本后必须重新打开页面。模型通过 `invoke` 调用同一后端。应用可把业务状态保存在 /work，更新程序版本会保留这些文件。示例应用提供了原子写入和业务反馈的完整实现，见 [media](../examples/media)、[portfolio](../examples/portfolio)、[solar](../examples/solar)。

主脑和程序创建者可以使用该工具或应用，也能通过 `share` 指定某个原生智能体或全体。撤销共享不会清除接收者已经取得的结果。外部执行设备有各自的工作区与权限，无法直接使用内部文件。

## 示例库

- 每个示例的说明、程序和页面分别在 `examples/<id>/meta.json`、`backend.py` 和 `index.html`。离线演示由同目录的 `workflow.py` 驱动，只能调用绑定的模拟看板。它不能调用外部服务或模型。重复运行同一版本时复用现有的演示记录。
- 添加看板或运行示例不会把模拟工具加入主脑的工具列表。「作为目标」提交 `POST /api/action/goal`，其中 `text` 是可编辑的目标，`name` 是示例 ID。只有明确关联且仍活跃的目标会向主脑提供相应版本的模拟工具。普通目标只需传 `text`。
- 看板版本的 `example_id` 表明示例来源。编辑后发布的新版本作为自建看板管理。演示不会自动转向自建版本。升级时只识别内容与已知版本一致的旧示例，无法确认来源的版本保留为自建应用。旧目标没有记录示例关联，升级时不会根据目标文字推断授权。
- 推荐草稿在 [examples/ui/goal-ideas.config.js](../examples/ui/goal-ideas.config.js)，内置示例译文和历史页面适配在 [examples/ui/locales.js](../examples/ui/locales.js)。只有 `examples/ui/` 中的文件会作为控制台静态资源公开。请勿在此目录存放密钥或后端程序。

## 主脑与人类交流

- `contact_human({"text":"我能读取库存，但缺少补货接口。能提供一个吗？"})` 在控制台对话里主动留言。正文为 1 至 16000 个字符。最近的留言会单独保留在状态响应里，浏览器轮询时更新未读提示。若需等待人类，主脑发完消息后可以结束本轮。人类回复会走原有反馈和唤醒路径。不会发送邮件或系统推送。
- `express({"text":"我在比较两种补货方案"})` 为首页提供最长 80 个字符的短句。可选的 `frames` 为 2 至 8 帧 12×12 单色像素图，每帧用 36 个十六进制字符表示，每行 3 个字符，最高位对应左上角。最新一条展示约 40 秒，可在最近进展里回放。休眠、暂停或异常时优先展示真实运行状态。

两种调用都返回事件 ID 并写入时间线。它们不会向主脑发送人类反馈或产生额外唤醒。表达的内容来自模型，业务结果以实际回执为准。

## 外部接口（可选）

主脑接收目标与可调用的工具，无需先新建环境。工具的同步返回可以直接作为反馈。若操作延时完成，可返回任务 ID，主脑用闹钟安排稍后查询。业务回执和人类消息分开保存。

仅当需要对接外部 HTTPS 服务时，才需在服务启动前在数据目录下放置 `environment.json`，再通过宿主的凭据管理器设置对应密钥。以下为占位示例。

```json
[
  {
    "name": "meter",
    "description": "传入 { station: string } 获取当日用电量，单位 kWh。",
    "url": "https://example.invalid/api/meter",
    "token_env": "METER_API_TOKEN",
    "agents": []
  }
]
```

宿主将 `invoke` 的 payload 作为 HTTPS POST 的 JSON 请求体，按需添加 Bearer 凭据，返回业务服务的 JSON。主脑始终可以调用，`agents` 可列出额外获准的原生智能体 ID 或 `"*"`。外部授权名单由宿主设置。需动态组合时，主脑可以先获取数据，再交给自建工具处理或交给看板保存。应用本身没有网络连接。

对具有副作用的操作，业务接口应实现幂等、范围限制、限额与查询回执。模型可能重复调用工具。业务接口返回的内容可进入模型上下文及运行日志，请在服务端脱敏。

## 可选宿主扩展

只在启动命令中使用 `--extension` 加载已审查的 Python 模块。宿主调用模块的 `register(app)`，可以挂载独立的路由，也可以在调度开始前注册工具。扩展与宿主拥有相同权限。禁止将模型生成的脚本目录、远程包名或聊天输入直接交给扩展加载器。

```python
def register(app):
    def convert(data):
        return {"metres": data["cm"] / 100}

    app.state.engine.assets.attach(
        "convert", "Convert centimetres to metres.", convert,
        parameters={
            "type": "object", "required": ["cm"], "additionalProperties": False,
            "properties": {"cm": {"type": "number"}},
        },
    )
```

带 JSON Schema 的工具直接暴露为 `ext_convert`。没有声明参数结构的工具仍走 `invoke`。两者都复用同一个工具目录、授权、校验和回执路径。默认为主脑可用，其他原生智能体须由宿主在 `agents=[...]` 中明确列出。工具应限制副作用、输入输出大小和超时，返回可序列化的 JSON。凭据留在宿主，绝不能写入工具说明、返回值和异常消息。

[初次体验和联网搜索](first-steps.md) 展示了如何用模块分别提供一个隔离的互动任务和一个真实的外部接口。主脑看不到其他扩展未注册的工具，也没有这些任务专用的系统指令。

## 为外部服务提供多个凭据字段

可信宿主模块可以在自己的 `register(app)` 中调用 `integrations.connections.add_service`，传入服务标识、显示名 `label`、固定目标 `host`、字段名到显示标签的字典 `fields`、配置函数 `configure` 和布尔状态函数 `connected`。请按接收方固定 `host` 和服务标识，变更后原凭据不会转移到新服务。恢复时可能再次调用 `configure`，配置函数不要执行业务操作。可用 `notice` 传入按界面语言组织的说明。启动时同时启用 `--extension integrations.connections`。控制台的 `/#connect/服务标识` 链接可以直接打开相应弹窗。`/#connect/model` 用于模型配置，请为自定义服务选择其他标识。

配置函数只在宿主内运行。它接收全部声明字段，空字典表示移除连接。应在切换前验证新凭据，由[连接扩展](docker.zh-CN.md)负责可选的加密存储，拒绝重定向并限制服务端接口与返回字段。模型和看板只能通过另行授权的工具读取必要的业务结果。请勿通过网址、异常、日志或回执传递密钥。
