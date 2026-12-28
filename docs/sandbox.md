# 离线命令执行器

`mimico.sandbox.run(workspace, command, stdin="", readonly=(), timeout=10)` 在一次性的 Linux 命名空间中运行 `/bin/sh -c`，将 UTF-8 输入从标准输入传入。返回 `code`、`stdout`、`stderr`。调用方只应在退出码为零时使用输出，应用层还需检查业务错误。

## Docker Compose

[Compose 部署](docker.zh-CN.md)使用一次性的 Docker 工作容器，保留独立进程空间、只读根目录、断网、系统调用白名单、资源和输出限制。仅挂载指定的数据卷子目录。短任务从标准输入读取命令和数据，独立看门狗限制执行时间，另留 20 秒启动预算。容器能看到镜像文件和自己的 /proc，无法看到控制台的文件系统和环境变量。启动探测失败时拒绝调度。

## 手动部署

已用 Linux x86-64、Bubblewrap 0.12、libseccomp.so.2、util-linux 的 prlimit、Debian 系统 Python 3 验证。主机需允许非特权用户创建 user、mount、pid、network 等命名空间。Bubblewrap 需支持 `--bind-fd`、`--ro-bind-fd`、`--disable-userns`。服务以普通用户运行，探测及实测命令如下。

```sh
python3 -c 'from mimico.sandbox import available; assert available()'
python3 -m unittest discover -v -s tests -p test_sandbox.py
```

在限制嵌套隔离的宿主上探测会失败，执行相关测试会显示 skipped。保留拒绝执行的默认行为，使用具备必要隔离能力的 Linux 工作节点。不要给服务添加特权或直接在宿主 shell 执行模型代码。

## 范围

- 宿主选择专用、无凭据的目录，先创建工作目录，序列化对同一目录的写操作。仅 `/work` 持久可写，初始目录和 HOME 在此，`/tmp` 指向同一目录。附加只读目录按顺序出现在 `/ro/0`、`/ro/1` 等。禁止挂载根目录、符号链接、硬链接文件及特殊文件。目录树应由宿主控制，不含子挂载点。
- 容器只带系统二进制和库、`/dev/null`、显式挂载及输入。清空宿主环境，不挂载 /proc；禁用外部网络和嵌套用户命名空间。seccomp 只开放常用 shell 和 Python 所需的系统调用，不支持 socket、软硬链接等。宿主库目录本身不得存放私密数据。此模式支持短任务，应用后端通过 stdin/stdout 接口提供服务。
- 标准输入上限 8 MiB，stdout 和 stderr 合计预算 256 KiB，默认超时 10 秒。宿主的管道读取器和 Bubblewrap 监控进程上的独立内核计时器共同限制运行时间。单进程地址空间 512 MiB，文件大小 16 MiB，进程配额 32，禁用 core dump。超时返回 124，输出超限或前置检查失败返回 125；bwrap 初始化失败会带原始非零退出码与诊断。始终检查实际返回值。
- 命令异常退出后已写入的状态可能保留。临界业务写入应采用原子替换和业务幂等键。宿主读取所有输出时按不可信内容处理，包括文件名和网页。
- 资源限制主要作用于单进程或单文件。对不可信工作负载，在工作节点另加磁盘与 inode 配额、cgroup 总内存和 CPU 限制，保持内核与运行库更新。外部 Agent 和模型服务有各自的运行边界。
