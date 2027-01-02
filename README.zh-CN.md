<p align="center">
  <img src="web/art/avatar.svg" width="70" alt="">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="web/art/wordmark.svg" />
    <img src="docs/assets/wordmark-light.svg" width="210" alt="Mimico">
  </picture>
</p>

<h1 align="center">An Agent That Builds Itself.</h1>

<p align="center"><em>How far can an agent go if it can continuously rewrite itself?</em></p>

<p align="center"><a href="README.md">English</a>&thinsp;·&thinsp;<strong>简体中文</strong>&thinsp;·&thinsp;<a href="README.ja.md">日本語</a>&thinsp;·&thinsp;<a href="README.es.md">Español</a>&thinsp;·&thinsp;<a href="README.fr.md">Français</a></p>

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/flight.png" />
    <img src="docs/assets/two-ways.gif" width="100%" alt="为了去对岸看花，Mimico 可以造一双翅膀飞过去，也可以搭一座桥走过去。" />
  </picture>
</p>

你告诉 Mimico 要去哪里，怎么过去由它自己决定。为了实现目标，这个 AI 智能体可以自己编写工具、改写插件，也可以创建其他智能体一起工作。我们用 Mimico 探索递归自我改进（RSI）。它还可以自己开发看板，让你从实际结果判断这些改变是否有用。

[Mimico 的核心设计思想](docs/design.zh-CN.md)

## 快速体验

推荐在可信主机上使用 **Docker Compose**，需要 Docker Engine 26+ 和新版 Compose V2。控制台需要访问 Docker 套接字。长期运行建议部署在常开服务器上。本地试用可在 macOS 或 Windows 上用 Docker Desktop 运行 Linux 容器。目前仅在 Linux x86-64 上完成验证。

**DSH 程序默认可以通过 HTTPS 向公网发送数据**，升级后同样生效。如需[关闭此通道](docs/docker.zh-CN.md#联网范围)，请先在仓库根目录的 `.env` 中设置 `MIMICO_NETWORK=offline`。模型和宿主预先配置的工具仍可使用。主脑创建的 HTTPS 工具需要开启公网模式。

在仓库根目录执行以下命令。

```sh
docker compose up -d --build
```

新建实例或首次从无账号版本升级时，请在控制台启动后运行以下命令。在 15 分钟内将一次性设置码填入[控制台](http://127.0.0.1:3000/)，创建首位管理员。之后使用用户名和密码登录。

```sh
docker compose exec -u 1000 -w /opt/app console python -m mimico.accounts setup
```

接入模型，然后[给 Mimico 设定目标](#给-mimico-设定目标)。Compose 默认加载初次体验、连接服务和搜索扩展。`web_search` 工具初始关闭，不预装示例。

执行 `docker compose stop` 停止服务，执行 `docker compose up -d` 重新启动。除非手动停止过服务，Docker 重启后 Mimico 会自动启动。

更新代码后，执行 `docker compose up -d --build` 重新构建。若是手动安装，请在虚拟环境中执行 `python -m pip install -r requirements.txt`，再重启 Mimico。

Compose 将加密后的连接配置存入 `data` 卷，主密钥存入 `keys` 卷。请保留两个卷并分开备份。**请勿执行 `docker compose down -v`**，这会删除两个卷。详见 [Docker 部署与验证](docs/docker.zh-CN.md)。

新实例默认通过 [DeepSeek Harness（DSH）](docs/dsh.md) 的 `sdk-minimal` 运行主脑和内部智能体。已有数据目录会保留原内核。

### 在 Linux 上手动安装并体验示例（可选）

在支持非特权用户命名空间的 Linux 主机上，使用专用的普通账号运行。已验证 Python 3.12、Bubblewrap 0.12、`libseccomp.so.2`、`util-linux` 和系统 Python 3。部分发行版的 Bubblewrap 版本过低，先做[隔离检查](docs/sandbox.md)。隔离不可用时，服务会拒绝启动原生智能体。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -c 'from mimico.sandbox import available; assert available()'
docker build -t mimico-harness:0.3.0rc2 harness
python -m mimico --examples
```

构建的镜像固定使用 SDK 0.3.0rc2。服务进程需要能访问本机 `/var/run/docker.sock`。仅体验离线示例时可跳过镜像构建，改用 `MIMICO_HOME=.var/examples python -m mimico --profile native --examples`。

首次设置时，在仓库根目录另开一个终端，激活相同的虚拟环境，使用与服务相同的 `MIMICO_HOME` 运行 `python -m mimico.accounts setup`。在控制台输入设置码，创建首位管理员。

### 无需模型，先体验示例

打开 [本机控制台](http://127.0.0.1:3000/)。第一次体验无需模型。默认界面为英文，右上角的地球按钮可以选择 English、简体中文、日本語、Español 或 Français。选择保存在当前浏览器。以下操作说明使用简体中文界面。

首页是一座全屏浮岛。将鼠标悬停在右上角的方格按钮上，或直接点击、轻触按钮，即可展开「更多」菜单。也可以按 Ctrl + K 或 ⌘ + K。

1. 点「更多 → 示例库」，在「家庭光储分析」上点「运行示例」。结果会原地显示，包括 0、4、8 kWh 三种方案的比较。
2. 点击看板，在新标签页（`#board/<版本号>`）调节电池容量，核对晚间购电量和电费。试算不会覆盖已保存的配置。
3. 从「更多」进入「最近进展」，点击「回放过程」。拖动进度条或单步前进可以查看当时的操作和结果，回放不会重新执行命令。

示例库还包含「科技号编辑室」和「组合收益回放」。每个示例都是独立目录，数据仅保存在本地。「运行示例」只执行示例目录里的离线程序，不占正式智能体名额，也不会唤醒主脑。

点击「作为目标」并提交后由主脑自己决策，需要先[接入模型](#接入模型)。只有对应的目标处于活跃状态时，主脑才会收到这项模拟工具的说明。启动时去掉 `--examples` 可从空白实例开始，已安装的版本会保留。

### 给 Mimico 设定目标

接入模型之后，点首页底部的「和 Mimico 对话」或小精灵，选择「新建目标」，输入目标，按 Enter 提交，Shift + Enter 换行。

**在对话中发图片。** 点击回形针选择图片，也可以直接粘贴截图或将图片拖入输入框。对话可以只发图片，新建目标还需填写文字说明。附件仅支持 PNG、JPEG 和 WebP 静态图片。每条消息最多附 4 张，单张不超过 8 MiB，合计不超过 12 MiB。

请为主脑或内部智能体接入支持图片的模型。Mimico 会移除图片元数据，缩小尺寸过大的图片，将处理后的图片保存在实例数据库中，并发送给当前配置的模型。发送前请遮挡敏感信息。

对话里会显示当前工作和下次唤醒安排。打开「更多 → 运行计划」（`#schedule`），可以查看哪些智能体正在工作、下次唤醒的本地时间和原因。列表会标出自动重试，单独列出已暂停的安排。点击首页左上角的状态，可以查看详情、暂停或继续工作。

需要调整方向时，切换到「对话」发送消息，或针对回放中的某一步提出反馈。选中看板上的文字或数字，点「引用到反馈」后可以编辑再发送。留言会自动带上看板名称及版本，页面会显示送达状态和主脑随后的进展。看板发生更新时，可以自行选择何时切换。

点击浮岛上的木路牌，可以查看岛上的伙伴、工具和看板。新建智能体后，点它的形象就能查看任务和状态。发布工具或接入外部接口后，岛上会出现工坊。发布自建看板后，可以从观测站打开它。示例和已停止的伙伴不计入浮岛。

Mimico 可以主动在对话里留言，未读时首页对话按钮会亮起。它也可以在头顶短暂展示一句话和自画的像素动画。在「更多」可以查看时间线、管理智能体、检查记忆和工具。

## 初次体验、联网搜索与连接服务

Compose 已加载这些扩展。在 Linux 上手动启动时，可以按需添加以下参数。

```sh
python -m mimico --extension integrations.welcome \
  --extension integrations.search --extension integrations.connections
```

[初次体验](docs/first-steps.md)先选择语言，再接入模型，随时可以跳过。猜名试玩使用隔离实例。完成后可以选一张卡片，改好第一个正式目标再提交。电商广告、模型优化、行业情报、开源运营、美股模拟交易和 X 账号运营都是可编辑的目标草稿。选择卡片不安装工具，不会直接操作账户。

- 打开「设置 → 连接服务」或点击对话框里的钥匙按钮，可填写模型地址、模型 ID、API 密钥及搜索和工具所需的凭据。弹窗会说明密钥的保存方式，也可在这里移除密钥。首次调用时验证连接。请勿把密钥写入目标或对话。
- 主脑创建 HTTPS 工具后，在聊天卡片上核对请求方法和网址，再在独立表单中填写新凭据或选择已有来源。授权后可多次调用该接口。你可以在「工具」页管理授权。
- 主机名和认证请求头一致时，可选择原始连接中的 API 密钥或 Bearer 令牌，逐个工具点击「授权复用」，无需重填。服务凭据仅可用于宿主明确允许的 `GET` 请求。更换或撤销原始凭据后，复用它的工具需重新授权。
- 使用 [OAuth 2.0](docs/docker.zh-CN.md#oauth-20) 时，从卡片复制回调地址到服务商的应用设置，再到服务商官网登录授权。服务商提供刷新令牌时，Mimico 会在调用前按需续期。复用账号的新操作需单独确认。
- `web_search` 支持免密钥的 Mwmbl、自托管的 SearXNG 和自备密钥的 Brave Search、Tavily。Mwmbl 默认关闭。在「连接服务」中打开「使用 Mwmbl」开关，再点击「应用」。仅在下拉列表中切换选项不会停用当前搜索服务。启用前请阅读[用途、许可和隐私限制](docs/first-steps.md#联网搜索与凭据)。

普通 `python -m mimico` 不加载上述扩展。

## 接入模型

### OpenAI 兼容的 Chat Completions

OpenAI 兼容的 Chat Completions 适合编程和多工具任务。模型要支持函数调用和 `parallel_tool_calls=false`。启用 `integrations.connections` 后，打开 `/#connect/model`，填写服务商的 HTTPS 根地址（例如 `https://your-provider.example/v1`）、模型 ID 和密钥。服务会追加 `/chat/completions`。更换地址或模型 ID 需重新输入密钥。展开「模型高级设置」，按服务商实际限制设置上下文窗口和最大输出，默认分别为 128,000 和 4,096 tokens。下次唤醒生效。

若由宿主统一管理模型，在宿主的密钥管理器中注入 `OPENAI_API_KEY` 并设置以下环境变量。控制台不能覆盖宿主管理的连接。

```sh
export OPENAI_BASE_URL=https://your-provider.example/v1
export MIMICO_MODEL=your-model-id
python -m mimico
```

### 本地 Qwen3

本地 Qwen3 适合无密钥的功能验收。另需 Node.js 22+、npm、匹配平台的 `node-llama-cpp` 预编译包，以及自行下载的 [Qwen3-1.7B GGUF](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF)。验证使用 Q8_0 和 Node.js 24。权重不随仓库分发。

```sh
npm ci --prefix local
MIMICO_HOME=.var/qwen python -m mimico --gguf /path/to/qwen.gguf --label 'Qwen3 · 1.7B' --examples
```

在首页打开对话，发送「调用 bash 工具执行 pwd。」可在时间线打开工具回执核对 `/work`。本地侧车串行执行，使用 Qwen3 的原生工具格式和 256 token 输出上限。冷启动和长输入较慢，小模型可能选错工具。复杂的自改写与委派建议用更强的编程模型。模型调用与外部业务操作可能产生费用。

## 程序调用工具

Mimico 可以在 Python 程序里通过 `from mimico import tools` 发现和调用工具，直接根据反馈执行下一步，再把汇总结果交回模型。主脑和内部智能体都可以把这样的程序发布成可复用工具。详见[用 Python 组合工具](docs/program-tools.md)。

## 一个实例，一颗主脑

- **目标与反馈**。多个领域共用一个主脑。人类可以从看板、时间线或对话直接发送反馈。休眠时立即入队唤醒，工作时在推理请求前后检查人类反馈，尚未交付的旧决定会让位给新消息。手动暂停期间保留消息。已发生的外部操作无法撤回。
- **可改写的插件**。智能体可以在自己的工作区编写 Cordis 插件。下次唤醒时加载，启动失败可回退。配置和插件入口收在高级设置中。见[运行与恢复](docs/dsh.md)。
- **上下文**。智能体通过 [Live Context](plugins/live-context/README.md) 编辑 DSH 下一次推理看到的历史。原始事件、数据库中的人类目标以及操作回执分别保留。
- **其他智能体**。内部智能体有独立的 DSH 会话与工作区。[Codex 与 Claude Code](docs/connectors.md) 通过外部设备接入。失去心跳时保留待核对状态，避免在另一台机器重复执行。
- **旧版兼容**。已有 Native 实例和本地 GGUF 保留 [Python 运行程序和模板](docs/extend.md)。隔离的猜名试玩也沿用旧执行方式。预置示例由[独立的离线流程](docs/extend.md#示例库)运行。旧版可选的 [DSH 子执行器](docs/harness.md) 单独配置。
- **业务能力**。主脑决定何时创建或分享工具。需要凭据的 HTTPS 操作由你逐项授权。请为外部操作设置独立的权限范围、幂等键和用量上限。

## 部署约定

仅为可信人员创建[账号](docs/accounts.zh-CN.md)。所有用户共享同一个主脑和历史记录。成员可以对话和新建目标，这些操作可能产生模型费用或触发外部操作。管理员还可以管理用户、工具和连接。

Compose 默认仅将控制台端口映射到宿主机的回环地址。远程访问请使用 HTTPS 反向代理，并按[设备文档](docs/connectors.md)单独保护 worker 路由。请勿直接公开服务端口。建议使用独立的 Linux 账号或虚拟机，并限制工作区的磁盘、CPU 和内存用量。

| 变量 | 默认 | 用途 |
| --- | --- | --- |
| `MIMICO_HOME` | `.var/`，Compose 为 `/data` | SQLite、工作区、应用数据和可选的 `environment.json`。一个目录只运行一个进程 |
| `MIMICO_VAULT_KEY_FILE` | 默认未设，Compose 为 `/keys/master` | 手动部署时可指定 `MIMICO_HOME` 之外、仅服务账号可读的 32 字节密钥文件，启用加密保存。未设置时，界面输入的密钥仅保留在内存中，重启后失效。 |
| `MIMICO_TEMPLATE` | `default` | 仅 Native 初始化时使用 |
| `MIMICO_MAX_AGENTS` | 16 | 包含主脑在内的未停止智能体上限 |
| `MIMICO_TURNS` | 12 | DSH 每次活动成功推理次数上限，旧版为循环预算 |
| `MIMICO_IDLE_SECONDS` | 0 | 设为至少 60 时，有活跃目标且未设闹钟的主脑会定期检查进度 |
| `MIMICO_GGUF` | 空 | 本地 Qwen3 权重路径，优先于远端模型 |

应用源码、消息和日志可能含业务信息。先停服务再备份整个数据目录，启用加密保存后还需单独备份主密钥。恢复旧代码版本会保留现有业务数据。异常重启后，明确在等待模型回应的 DSH 活动可自动恢复。外部操作结果不确定时请先核对再恢复。

[验收方法与边界](docs/verification.md) · [隔离机制](docs/sandbox.md) · [接入外部设备](docs/connectors.md) · [DeepSeek Harness](docs/dsh.md)

Live Context、上下文预算、媒体处理和模型传输代码基于组织内部项目 [dataelement/CSI-brain](https://github.com/dataelement/CSI-brain/tree/b7ddd4e0b64e4208c7bc4208f6bbf16b3fa7a794) 改编。
