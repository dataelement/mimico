# Codex 与 Claude Code 外部执行节点

Mimico 将任务放进 SQLite 队列。Linux 或 macOS 上的 worker 主动向服务端领取匹配的任务，服务器无需访问设备上的端口。每个任务是一次独立的 CLI 执行，设备上的工作目录可以跨任务保留。主脑应在指令中交代本次需要的上下文。没有内置的 CLI 对话恢复或跨设备迁移。

## 接入一台设备

1. 在独立的开发机或虚拟机中安装 Python 3.11+、Codex CLI 或 Claude Code，使用厂商支持的登录方式在本机授权。为一个信任范围准备一个独立工作目录。CLI 使用本机凭据，真实调用可能计费。
2. 在服务端与 worker 端的密钥管理器分别注入相同的 `MIMICO_RELAY_TOKEN`，使用随机的至少 24 个无空格 ASCII 字符，例如在安全终端用 `python3 -c "import secrets; print(secrets.token_urlsafe(32))"` 生成。配置后重启服务。在多设备场景中，建议仅在服务端注入 `MIMICO_RELAY_KEYS`，取值为从设备 ID 到不同随机密钥的 JSON 对象。非空映射优先于共享令牌。每台 worker 仍只接收自己的 `MIMICO_RELAY_TOKEN`。服务端未配置凭据时，队列仍能接收任务，但不会向设备派发。
3. 在 Mimico 源码根目录执行。Worker 仅使用 Python 标准库。远程服务需要可直接访问且有有效 TLS 证书的 HTTPS 地址，HTTP 只允许回环地址。使用控制台所在的端口。若控制台由外部登录代理保护，需要为 worker 提供可直达 Bearer 鉴权接口的可信入口，浏览器登录 Cookie 不会自动转发。

```sh
mkdir -p "$HOME/mimico-tasks"
python3 -m connector.worker --url http://127.0.0.1:3000 \
  --device laptop --workspace "$HOME/mimico-tasks" --runtime codex
```

如需同时接入两种工具，在同一条命令后加 `--runtime claude`。将 `--runtime codex` 换为 `--runtime claude` 即可仅接入 Claude Code。每个设备 ID 同时只接一个任务；标识符必须稳定，不能在其他主机共用。可用 `--once` 仅轮询一次，空队列时退出。默认任务超时 1800 秒，可用 `--timeout` 设置。任务参数通过标准输入传递，工作目录在设备上固定配置。

Codex 默认 `--sandbox read-only`，Claude 默认 `--permission-mode dontAsk --tools Read,Glob,Grep`。仅在可信隔离目录内显式开启 `--allow-edits`。此时 Codex 使用 `workspace-write`，Claude 使用 `acceptEdits` 并额外开放 Edit 和 Write。CLI 权限与操作系统隔离是两层措施。建议用无关凭据、敏感文件、工作区 hooks 和 MCP 均已清理的独立账户。Relay 令牌不传递给 CLI 子进程。CLI 的最终标准输出将回传至主脑和控制台，最多保留 64000 个字符，请勿将密钥写入任务或结果。

## 离线与结果核对

- 空闲 worker 每 5 秒轮询，执行时约每 10 秒发送心跳。超过 45 秒未见设备即显示离线，运行中的任务显示 `unknown`。恢复执行中的心跳后可回到 `running`，迟到的完成回执也可直接被接收。
- 断网期间，已启动的 CLI 可以继续工作。worker 将完成回执写入本地日志，重连后重发。控制端按设备、任务与领取凭证核对；终态回执重复提交不改写历史。
- 断电时，使用原设备 ID、原状态目录和相同的运行时重新启动 worker。领取请求丢失可用原凭证找回任务。若 CLI 可能已启动且没有持久化回执，worker 标记任务结果未知并退出，不重跑。先检查 CLI、工作区、提交历史与平台回执。确认原进程已结束后，才可按实际情况核销。
- 执行中的取消是请求。设备须在有连接时收到并停止进程才会确认。若此前已经完成则以实际完成结果为准。取消、失败或超时均不会撤回之前的写入。

核销示例，使用与首次启动相同的参数，报告文件填写实际查证到的结果。可选 `succeeded`、`failed`、`cancelled`。提交后 worker 退出，需要重新启动以继续领任务。

```sh
python3 -m connector.worker --url http://127.0.0.1:3000 \
  --device laptop --workspace "$HOME/mimico-tasks" --runtime codex \
  --resolve succeeded --result-file "$HOME/verified-receipt.txt"
```

本地领取和回执日志位于 `~/.mimico-worker/<device>/journal.json`，可用 `--state-dir` 指定持久目录。日志含敏感信息，须放在工作区之外。请维护备份。若主机与日志永久丢失，任务保持待核对，无法仅凭设备 ID 复用旧领取凭证。系统不会将结果未知的任务自动派给其他设备。

## 本地验证

```sh
python3 -m unittest discover -s tests -p test_relay.py -v
```

测试在临时工作区中创建模拟可执行文件，覆盖断线、并发领取、延迟回执、取消、崩溃核对和子进程输入。不会访问外部模型、真实 Claude 或 Codex 服务。
