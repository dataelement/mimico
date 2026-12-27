# 旧版 Native 的 DeepSeek Harness 子 Agent

本页仅适用于旧版主脑额外创建的执行器。新实例的主脑和内部智能体请参阅 [DSH 配置与插件](dsh.md)。

当主脑需要一个隔离的编程执行器时，可在 `spawn` 里选择 `runtime="deepseek-harness"`。执行器使用 [DeepSeek Harness Python SDK](https://github.com/deepseek-ai/deepseek-harness/tree/master/python/sdk) 的 `sdk-minimal`，镜像固定版本 0.3.0rc2。每次活动创建独立容器和全新的 SDK 会话，只保留该 Agent 专属的工作目录。相同的会话标识可用于关联日志，不能恢复旧 PTY 或等待中的命令。

## 准备

使用 Linux、可访问本机 `/var/run/docker.sock` 的普通账号和支持资源限制的 Docker。安装主项目依赖后，从仓库根目录构建镜像并做离线验收。

```sh
docker build -t mimico-harness:0.3.0rc2 harness
MIMICO_TEST_DSH=1 python3 -m unittest discover -s tests -p test_harness.py -v
```

若构建网络需要企业 CA，可在构建命令中添加 `--secret id=proxy_ca,src=/etc/ssl/certs/ca-certificates.crt`，指定包含代理 CA 的可信证书集合。该文件仅在安装依赖时临时挂载。若 Docker 看不到宿主的临时目录，把测试进程的 `TMPDIR` 指向 Docker 可挂载的专用临时目录。

离线验收使用模拟的模型服务和真实的 SDK、Bash。工具先向临时文件追加一次内容。下一次模型请求收到模拟的 HTTP 503，测试检查 SDK 是否带着相同的工具回执重试、最终回复是否正确，以及文件是否只写了一次。不设置 `MIMICO_TEST_DSH` 时跳过容器测试。启用实际模型调用会产生费用。通过服务进程的密钥管理方式提供 `DEEPSEEK_API_KEY`，然后设置以下环境变量并重启服务。

**从旧镜像升级**　SDK 版本仍为 0.3.0rc2，但容器内的 HTTP 桥已更新。升级宿主代码时，请在部署机上使用上面的构建命令重新构建镜像，运行离线验收并重启服务。若宿主发现旧镜像不支持传递 HTTP 错误，遇到上游错误时会终止本次活动并提示重建。升级前已写入工作目录的内容会保留，重新派发任务前请检查这些内容。

在共享开发机上，可为上述测试命令再设置 `MIMICO_TEST_DSH_LOCAL_RUNNER=1`，临时以只读方式挂载当前仓库的 `harness/runner.py`。这个选项只用于离线测试，不会更新镜像。部署验收时请去掉该选项，验证镜像内置的入口。

| 配置 | 行为 |
| --- | --- |
| `MIMICO_HARNESS=1` | 与密钥、已构建镜像共同启用运行器，缺任一项均拒绝调用 |
| `MIMICO_DSH_MODEL` | 默认为 `deepseek-v4-flash`，需在 DeepSeek 官方 Messages 接口可用 |
| `MIMICO_DSH_NO_COMPACT=1` | 可选，启动时加载 `harness/context.patch.yml` |
| `MIMICO_DSH_ROOTLESS_UID0=1` | 仅适用于将宿主用户映射为容器 UID 0 的 rootless Docker。默认使用服务用户 UID 和 GID |

## 隔离与预算

上游 [极简配置](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/bundle/sdk-minimal/README.zh.md) 使用 `danger-full-access`。执行器仅在 Docker 中启动，关闭网络、移除 Linux capabilities、根文件系统只读。临时目录支持 SDK 的原生库加载，退出时清除。仅向 `/work` 挂载一个可写目录。不要放入密钥、其他 Agent 的文件或对宿主有特殊意义的套接字。工作目录需额外配置磁盘配额。SDK 的工作产物仍然是不受信任的输入。

容器中 SDK 仅收到占位密钥，通过本机回环接口和标准输入输出传递模型请求。宿主仅向 `https://api.deepseek.com/anthropic/v1/messages` 转发允许字段，固定服务端模型、请求路径和密钥。没有通用 HTTP 代理、模型列表发现或 Files 上传接口。模型可通过消息和工具输出读取工作目录中的内容，调用实际模型前确认数据可发送给 DeepSeek。不要把 Docker socket 传给内部执行器。

模型服务返回 HTTP 4xx 或 5xx 时，宿主只向容器传递状态码和通过校验的 `Retry-After` 等待秒数（0–60 的十进制整数）。日期、超出范围的值、其他响应头和错误正文都会丢弃。容器在本地生成简短错误，保留原 HTTP 状态码，由 SDK 决定是否重试模型请求。宿主不会重跑任务或重放工具调用。

一次活动限制 8 次模型请求，包括 SDK 的重试。每次最多 4096 输出 token，请求与响应的宿主通信有字节数上限。容器看门狗为 300 秒，HTTP 请求另设 90 秒 I/O 超时。失败后检查工作目录，执行已写入的内容不会自动回滚。

## 上下文边界

[上游配置](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/bundle/sdk-minimal/cordis.patch.yml) 的提示、投影、压缩、工具和 Agent Loop 分别由 Cordis 插件提供。可选 overlay 通过 ID 停用 `compaction-basic` 和 `image-offload`。该配置适合需要避免自动摘要的短任务，超出上下文可能导致模型请求失败。默认沿用上游配置。

Mimico 的原生主脑由 Live Context 管理可编辑历史。该状态没有同步给子 Agent，后者仅接收发送的任务文本。停用压缩不会让 SDK 自动获得 Live Context。若迁移主脑，需要接入会话投影、系统头、工具回执和检查点恢复，并用长对话与异常中断分别验证。这里不宣称两个运行时已实现状态互换。
