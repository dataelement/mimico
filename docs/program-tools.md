# 用 Python 组合工具

主脑和内部智能体可以在 Bash 里写 Python，直接读取工具定义，根据返回值决定下一次操作，再把结论交回模型。同一段程序里可以连续调用多个工具。模型只看到程序最终输出的内容和运行状态。已发布的 Python 工具和应用后端由智能体调用时也能使用这套接口。

在 DSH 主脑或 Native 兼容模式的 Bash 中运行以下代码。SDK 由宿主只读挂载，无需安装。外部设备上的 Codex、Claude Code 和旧版独立 Harness worker 沿用各自的权限边界。

```python
from mimico import tools

print(tools.list())
print(tools.describe("core.set_wakeup"))
```

| 接口 | 行为 |
| --- | --- |
| `tools.list()` | 列出当前授权的名称。每次调用都会重新查询权限。 |
| `tools.describe(name)` | 返回 `name`、`description` 和 `parameters`。最后一项是参数的 JSON Schema。 |
| `tools.call(name, args)` | 同步提交一个 JSON 对象，缺省为 `{}`。返回原始 JSON 值。调用失败时抛出 `mimico.ToolError`，可通过 `RuntimeError` 捕获。 |

环境工具和自建工具使用注册名。例如模型调用名为 `ext_sensor` 的外部工具时，程序按注册名 `sensor` 调用。宿主操作使用 `core.` 前缀，避免与业务工具重名。`core.goal` 等操作仍受原来的角色限制。程序已有 Python 执行环境，可以按工具名直接调用，无需嵌套调用 `bash` 或 `invoke`。DSH 内部插件提供的专用工具不属于宿主目录。

## 申请 OAuth 2.0 授权

默认部署中，DSH 主脑可通过 `tools.describe("create_http_tool")` 查看当前参数。声明工具时，已有密钥使用 `fields`，OAuth 2.0 使用 `oauth2`，二选一。工具参数只包含公开信息。请从实际服务商文档获取地址、客户端类型和所需权限。以下地址只说明格式。

```python
from mimico import tools

tools.call("create_http_tool", {
    "name": "read_events",
    "title": "查看日程",
    "description": "读取近期日程以生成每日简报",
    "method": "GET",
    "url": "https://api.example.org/v1/events",
    "oauth2": {
        "authorization_url": "https://login.example.org/authorize",
        "token_url": "https://api.example.org/token",
        "scopes": ["events.read"],
        "client_auth": "basic",
    },
})
```

`client_auth` 可选 `basic`、`post` 或 `none`。用户从[授权卡片](docker.zh-CN.md#oauth-20)连接后，主脑在下一次唤醒时可调用 `tools.call("read_events", {"query": {"limit": 10}})`。无需读取密钥或自行维护令牌。对同一 API 主机申请新操作时，改用 `"oauth2": {"connection": "read_events"}` 可请求复用原账号，须经用户单独批准。原授权不会自动获得新权限。

## 让程序根据反馈决定下一步

假设宿主注册了 `sensor` 工具，接受通道编号，返回 `{"value": 12}`。下面的脚本在读数达到阈值时提前返回。它不需要把每次读数都交给模型。

```python
from mimico import tools

for channel in range(10):
    reading = tools.call("sensor", {"channel": channel})
    if reading["value"] >= 10:
        print({"channel": channel, "value": reading["value"]})
        break
else:
    print("No matching channel")
```

如果要将这个能力发布成新工具，可在 Python 后端中使用同一接口。发布时用空对象作离线试跑，实际调用时传入 `{"channels": [1, 3, 5]}`。

```python
import json
import sys
from mimico import tools

request = json.load(sys.stdin)
values = [
    tools.call("sensor", {"channel": n})["value"]
    for n in request.get("channels", [])
]
print(json.dumps({"maximum": max(values, default=None)}))
```

## 权限和故障处理

- 宿主绑定调用者身份、校验参数并代管凭据。DSH 复用容器内部回环通道，Bubblewrap 用独立管道，两者都不依赖公网代理。工具服务仍需自行清理敏感返回值。
- DSH 的 Bash 程序另有默认开启的[公网 HTTPS 通道](dsh.md#公网访问)，可以发送已读到的工具结果。已发布的工具和应用后端在独立短任务中执行，不继承该通道。
- 嵌套调用只可使用调用者和调用链上各个工具所有者都能访问的能力。跨所有者的程序不开放 `core.*`。运行中的已发布程序不能嵌套发布或恢复版本。安装试跑、用户直接操作看板、离线示例不会获得智能体授权。
- 每次唤醒最多 4,096 个 SDK 请求，包括查询和嵌套调用。自建程序最多嵌套 8 层，拒绝循环调用。单次请求上限 256 KiB，响应上限 8 MiB，均包含协议字段。原有的命令、程序超时和终端输出限制仍生效。处理大结果时只打印需要报告的摘要。
- 宿主记录调用者、工具名和调用链。SDK 不额外记录参数和完整结果，工具自身原有的业务记录、模型输出和终端输出仍然会保存。请勿在脚本中写入密钥。
- 暂停或新的人工反馈会阻止后续调用。已经交给服务的操作可能仍然完成。程序调用失败、超时或结果过大时不会自动重发，有副作用的操作应先核对实际状态。宿主扩展要自行设置服务请求超时。

## 离线验证

需要本机 Linux 沙箱和 [DSH 测试镜像](dsh.md)。测试使用模拟模型和临时工具，不需要真实凭据。

```sh
python3 -B -m unittest discover -s tests -p 'test_pipes.py'
MIMICO_TEST_DSH=1 python3 -B -m unittest discover -s tests -p 'test_*programs.py'
```
