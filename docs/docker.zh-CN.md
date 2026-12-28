# Docker Compose 部署与恢复

[English](docker.md) / **简体中文**

在可信主机上运行。控制台需要使用 Docker 套接字，拥有管理该引擎的权限。能控制 Docker 的人也能访问两个数据卷。请限制管理员和控制台的访问范围。

## 启动与恢复

使用 Docker Engine 26 或更高版本和新版 Compose V2，建议保持更新。macOS 和 Windows 使用 Docker Desktop 的 Linux 容器模式。已在 Linux x86-64 完成验证。Docker 必须支持卷子目录挂载、资源限制和本机 Unix 套接字。套接字路径不同时可设置 `MIMICO_DOCKER_SOCKET`。

首次使用或升级前，请检查[联网范围](#联网范围)，默认允许访问公网 HTTPS。在仓库根目录执行以下命令。

```sh
docker compose up -d --build
```

打开[控制台](http://127.0.0.1:3000/)配置模型。默认仅本机可访问，端口可用 `MIMICO_PORT` 调整。远程访问需使用有身份验证的隧道，或启用认证和 TLS 的反向代理。保持同一个 Compose 项目名，默认名为 `mimico`。更换项目名会选用另一组数据卷。

| 操作 | 命令 |
| --- | --- |
| 检查启动状态 | `docker compose ps` |
| 查看启动错误 | `docker compose logs --tail 60 console` |
| 主动停止 | `docker compose stop` |
| 使用原数据重新启动 | `docker compose up -d` |

服务采用 `restart: unless-stopped`。上次没有手动停止时，Docker 引擎启动后会自动拉起服务。关机和休眠期间本地实例无法执行任务，长期任务建议放在常开服务器。

恢复后无需重新提交目标。调度器会处理已到期的唤醒，手动暂停保持有效。检查点确认正在等待模型响应时，DSH 可以继续运行。外部操作结果不明时，请先核对回执再恢复。跨服务操作无法保证只执行一次。

## 联网范围

默认模式为 `MIMICO_NETWORK=public`，升级后同样生效。主脑和内部智能体可以在 DSH 的 Bash 中访问公网网站和 API。每次模型成功响应后，容器内的 `HTTPS_PROXY` 向 Python 的 `urllib.request` 等客户端开放，直至下一次模型请求或会话结束。控制台解析目标地址，校验并连接选定的公网 IP，仅允许 443 端口，拒绝内网地址。每条隧道限时 120 秒，双向合计最多传输 32 MiB。

**程序可以向外发送它能读取的任何数据。** 代理只检查目标地址，不检查隧道内容，也不附加凭据。如需关闭此通道，请先在仓库根目录的 `.env` 中设置 `MIMICO_NETWORK=offline`。修改后执行 `docker compose up -d` 生效。手动部署时，在启动服务前导出同名环境变量。两种模式都允许调用模型和已授权的工具，包括单独启用的搜索工具。

如果网络要求使用上游代理，可在控制台进程的 `HTTPS_PROXY` 中配置无需认证的 HTTP 代理地址。代理须支持通过 CONNECT 连接指定的 IP。控制台可以从 `SSL_CERT_FILE` 提取公开的 CA 证书供工作容器使用，原始文件和上游代理地址留在控制台。

工作容器仍使用 `--network=none` 限制外部直连。DSH 启动检查允许 Docker Desktop 中已知且停用的 Linux 隧道设备。启用的非回环网卡或未知设备会导致检查失败。短任务容器不提供此代理。

## 密钥与备份

默认启用连接、搜索和新手引导扩展，`web_search` 工具初始关闭。弹窗保存的模型地址、模型 ID、密钥、付费搜索凭据、已配置的工具令牌和已注册服务的多字段凭据使用 AES-256-GCM 加密。宿主在调度前解密并加载到内存。移除连接会清除当前保存的凭据，服务商发放的密钥和历史备份仍需单独管理。

| 默认卷名 | 内容 |
| --- | --- |
| `mimico_data` | `/data` 中的数据库、目标、事件、工作区、DSH 会话、应用数据和密文 `connections.enc` |
| `mimico_keys` | 首次启动自动生成的 32 字节主密钥 `/keys/master` |

**不要用 `docker compose down -v` 重启服务。** 它会删除两个卷。备份前先停服务，单独保护主密钥备份。还原时保留文件所有者和权限。已有密文但主密钥缺失或不匹配时，服务会拒绝启动。请恢复匹配的主密钥，丢失时需向服务商重新申请凭据。加密范围仅限连接配置，业务消息和工作文件须另行保护。

DSH 工作容器和短任务容器只挂载各自需要的子目录，无法访问控制台数据库、主密钥或 Docker 套接字。短任务还受系统调用白名单、资源上限和超时限制。控制台启动时先验证工作容器。验证失败时检查套接字权限、本地镜像和卷子目录支持。

## 已有 Linux 部署

沿用[手动启动方式](../README.zh-CN.md#快速体验)时，启用 `integrations.connections`，将 `MIMICO_VAULT_KEY_FILE` 指向 `MIMICO_HOME` 之外的绝对路径。文件须由服务用户持有，恰好包含 32 个随机字节，禁止组和其他用户访问，不得使用链接。可由服务用户在私有目录中首次创建。

```sh
export MIMICO_VAULT_KEY_FILE="$HOME/.mimico-master"
python3 -c 'import os; f=os.open(os.environ["MIMICO_VAULT_KEY_FILE"],os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600); os.write(f,os.urandom(32)); os.close(f)'
```

每次启动沿用该配置。未配置主密钥的新手动部署仍只在内存中保存凭据。过去只在内存中的凭据需重新填写一次。宿主提供的连接优先。Compose 使用独立数据卷，不会自动导入已有手动部署。切换前先停原实例，避免重复操作同一个外部账户。

## 验证

在仓库根目录运行 `python3 scripts/check_compose.py`。脚本使用独立项目、本地模拟模型和真实 DSH 容器，重建控制台后验证连接、目标、会话和文件，再删除凭据并重启核验。结束时仅清理独立测试项目及其临时卷。首次构建需联网，无需真实模型密钥。
