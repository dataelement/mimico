# 用 DeepSeek Harness 运行 Mimico

一个实例可以接收多个目标。主脑和每个内部智能体各自拥有一个 DSH 会话和工作区。DSH 的 `sdk-minimal` 负责模型与工具之间的循环、上下文和会话。Mimico 控制台负责保存目标、接收反馈、安排唤醒、转发模型请求及校验外部操作。

## 启动新实例

使用 [Docker Compose](docker.zh-CN.md) 可直接启动。以下是手动部署步骤。

准备 [README](../README.zh-CN.md) 中的 Python 环境和隔离工具。安装本机 Docker，使用能访问 `/var/run/docker.sock` 的专用 Linux 账号。Docker 套接字权限很高，请将服务部署在可信环境中。仅在 rootless Docker 且需要将容器内 UID 0 映射到运行用户时，设置 `MIMICO_DSH_ROOTLESS_UID0=1`。

从仓库根目录运行以下命令。地址和模型 ID 两项可以省略，稍后在控制台填写。使用支持工具调用的 OpenAI 兼容 Chat Completions 服务。

```sh
docker build -t mimico-harness:0.3.0rc2 harness
export MIMICO_HOME="$PWD/.var/dsh-demo"
export OPENAI_BASE_URL=https://your-provider.example/v1
export MIMICO_MODEL=your-model-id
python -m mimico --profile mimico --port 3001 --extension integrations.connections
```

打开[本机控制台](http://127.0.0.1:3001/)。首次设置时，在仓库根目录另开一个终端，激活相同的虚拟环境，运行 `MIMICO_HOME="$PWD/.var/dsh-demo" python -m mimico.accounts setup`。在网页上输入设置码，[创建首位管理员](accounts.zh-CN.md)。

登录后通过「设置 → 连接服务」确认或编辑 API 根地址、模型 ID 并填入密钥，或在启动前通过密钥管理器注入 `OPENAI_API_KEY`。手动部署未配置主密钥时，界面输入的密钥只在本次服务进程中有效。实际推理和业务 API 可能产生费用。主脑无需设置 `MIMICO_HARNESS` 或 `DEEPSEEK_API_KEY`。

在新目录运行 `python -m mimico` 默认使用上述 DSH 配置。指定 `--gguf` 或 `--profile native` 可在新目录使用旧内核。重启时不带 `--profile` 可自动沿用原目录的内核。显式指定冲突的内核会被拒绝。要并行试用，请选择不同的 `MIMICO_HOME` 和端口。旧会话没有自动转换。Python 嵌入调用可显式传入 `create(profile="mimico")` 或 `profile="auto"`，省略该参数时保留旧版默认值。

## 配置与插件

[启动入口](../profiles/mimico/session.py) 使用官方 Python SDK `deepseek-harness-sdk==0.3.0rc2`。每次唤醒启动一个使用 `--network=none` 的容器，按智能体 ID 新建或恢复会话。容器中只有当前智能体的 `/work` 和 `/state` 持久化可写。SDK 配置目录每次重建，会话日志保存在 `/state/sessions`。模型密钥、控制台数据库和 Docker 套接字不挂载到容器。

| 组件 | 用法 |
| --- | --- |
| [控制台插件](../plugins/console/index.cjs) | 把允许调用的操作注册为 DSH 工具，例如发布看板、建立内部智能体、委派给外部设备、留言和安排唤醒。宿主逐次校验调用。 |
| [Live Context](../plugins/live-context/README.md) | 智能体用 `live_context({})` 获取可见事件 ID，再用 `start`、`end` 和 `text` 替换一段上下文。保留原始事件，保护系统消息和工具调用配对。与 DSH 自动压缩共存。 |
| [工作区插件与回退](../plugins/revisions/README.md) | 智能体可以用 Bash 写入 `/work/mimico-plugin.mjs`，导出 `apply(ctx)`。下次唤醒时加载。初始化失败会尝试上一份能启动的版本，再尝试基础配置。失败源码保留，内容不变时跳过。 |

回退只覆盖初始化。它不会撤销已经发生的交易、文件写入等操作，也不保证通过初始化的代码在业务上正确。工作区插件与 SDK 在同一容器内，能更改本智能体的状态。手动部署使用 Bubblewrap 隔离 Python 工具、看板和示例程序，Compose 使用一次性工作容器。外部设备的状态确认见[设备接入](connectors.md)。

[默认补丁](../profiles/mimico/cordis.patch.yml) 接入控制台已有的多目标队列。另提供独立的 [DSH 单目标补丁](../profiles/mimico/goal.patch.yml)，供直接使用 SDK 的开发者在单目标场景中启用官方 goal、tool-goal 和 goal-round-driver 插件。默认控制台未启用这套单目标驱动。

## 上下文预算

在「连接服务 → 模型 → 模型高级设置」填写总窗口和最大输出，下一次唤醒生效。总窗口默认 128,000 tokens，可配置 8,192 至 2,000,000。单次输出默认 4,096，最多占窗口的一半。请按服务商实际限制填写。手动部署可用 `MIMICO_CONTEXT_WINDOW` 和 `MIMICO_MAX_TOKENS` 设置宿主默认值。

`live_context({})` 区分服务商上次报告的输入量（含缓存）与 DSH 对当前上下文的估算。主脑可以主动整理历史。DSH 在窗口的 80% 和「总窗口减去最大输出与预留空间」中取较小值作为自动压缩阈值。预留空间取窗口的八分之一，最多 8,192 tokens。默认阈值为 102,400 tokens。摘要会损失细节，原始事件仍会保留。

模型请求和响应序列化为 UTF-8 JSON。每条消息的内存保护上限按窗口每 token 12 字节计算，下限 4 MiB，上限 32 MiB。字节数与 token 数没有固定换算关系。非模型工具请求仍受独立限制。详见[运行时测试](../tests/test_context_runtime.py)。

## 公网访问

主脑和内部智能体在 DSH 的 Bash 中默认可以访问公网 HTTPS。支持 `HTTPS_PROXY` 或 `https_proxy` 的客户端（如 Python 的 `urllib.request`）可通过容器回环代理建立 HTTP CONNECT 隧道。宿主在每次模型成功响应后开放代理，下一次请求模型时暂停。每条隧道只连接通过校验的公网 IP 的 443 端口，限时 120 秒，双向合计最多传输 32 MiB。工作区插件与本次会话共享联网权限。程序可以向外发送可读数据，代理不会附加宿主凭据。

手动部署时，可在启动前执行 `export MIMICO_NETWORK=offline` 关闭此代理及主脑创建的 HTTPS 工具。Compose 用户请修改 [`.env` 设置](docker.zh-CN.md#联网范围)。宿主预先注册的工具和模型服务独立于此开关。短任务、Native 兼容模式与试玩不使用此代理。

启用连接扩展后，主脑可用 `ext_create_http_tool` 声明公开的工具名称、用途、HTTPS 地址、方法和凭据字段。人从[授权卡片](first-steps.md#联网搜索与凭据)填写凭据或完成 [OAuth 2.0 浏览器授权](docker.zh-CN.md#oauth-20)。下一次唤醒时，主脑可通过 `ext_<名称>` 调用，程序通过工具原名调用。宿主每次重新校验公网地址，只连接选定的 IP，并验证原域名的 TLS 证书。工具不跟随重定向，不自动重试，最多接收 1 MiB JSON。

## 程序调用工具

在 DSH 的 Bash 中可直接导入 `from mimico import tools`。SDK 复用本次唤醒的宿主通道，支持发现、查看和调用已授权工具。安装方法、权限和调用限制见[用 Python 组合工具](program-tools.md)。

## 更新已有实例

先确认主脑和子智能体没有在途操作，记录目标状态、下一次唤醒时间和需要恢复的外部连接。准备好密钥，留出在下次唤醒前完成更新的时间。未开启持久化的密钥随进程退出而失效，部分服务在重新连接时会发送新消息并提前唤醒主脑。

停止原进程后，单独备份启用持久化时使用的主密钥。备份整个 `MIMICO_HOME`，包括 SQLite、智能体工作区、SDK 会话、看板数据和扩展状态。用新版代码、原数据目录及相同的宿主扩展启动单个实例。核对目标、会话和唤醒时间，恢复连接并确认没有重复提交目标。不要让两个运行中的实例同时连接同一组业务接口。需要回退时，先核对外部操作结果，恢复数据库不会撤销外部操作。

## 故障恢复

- 短暂的模型请求失败由 DSH 处理。宿主传递 HTTP 状态码及 0 到 60 秒的数字型 `Retry-After`。网络传输故障按 503 处理。
- 对 408、429、500、502、503、504，短期重试耗尽后，控制台持久化下次唤醒时间并释放容器。等待约 1、2、4、8、16 分钟，之后最多 30 分钟，加入约 10% 的随机浮动。首次成功推理会重置退避。保留更早的闹钟，手动暂停优先。401 和 403 等错误需要检查配置。
- 重启后保留已安排的重试。进程异常中断时，明确停在等待模型响应的会话会重新入队。工具执行结果不确定时暂停，需先核对外部状态。业务接口仍应自行提供幂等键。
- 单次活动默认最多 12 次成功推理，可通过 `MIMICO_TURNS` 调整。模型尝试次数上限为该值的 6 倍，控制台工具调用上限为 4 倍。容器有 15 分钟的运行上限。

## 离线验收

构建当前镜像后，从仓库根目录运行。测试通过模拟模型响应驱动真实 DSH，不需要模型密钥。

```sh
MIMICO_TEST_DSH=1 python3 -m unittest discover -s tests -p test_dsh_profile.py -v
python3 -B plugins/revisions/test_revisions.py
```

第一组覆盖控制台工具、看板、插件加载、单次 503、持续 503、重启后回执保留和推理期间收到人类反馈。持续故障测试把测试时钟推进到唤醒点。第二组检查插件启用、损坏回退和替换。查看 [Live Context 的独立测试](../plugins/live-context/README.md#offline-integration-test) 可核对实际模型请求中的上下文变化。
