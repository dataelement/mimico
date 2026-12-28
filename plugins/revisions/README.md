# 可回退的工作区插件

这是给 `deepseek-harness-sdk==0.3.0rc2` 的可选启动辅助模块。使用 `sdk-minimal`、设置了 `--network=none` 的独立 Docker 容器和持久化的 `/work`、`/state`。将受信任的 `plugins/` 只读挂载到 `/opt/mimico/plugins`，把 `/opt/mimico` 加入容器内的 Python 模块搜索路径。用 `python -I` 时请在受信任的入口显式设置 `sys.path`，无需让工作区出现在导入路径中。

```python
from plugins.revisions.activate import open_harness


# make_sdk 接收额外补丁路径的元组，返回尚未启动的 DeepSeekHarness。
# 引导程序保留已有 cwd、dsh_home、profile、凭据转发和基础补丁配置。
def make_sdk(extra_patches):
    return DeepSeekHarness(
        **base_options,
        patches=(*base_patches, *extra_patches),
        initialize_timeout_seconds=12,
        shutdown_timeout_seconds=2,
    )


with open_harness(make_sdk) as harness:
    # 继续原有的会话操作。
    ...
```

默认读取 `DSH_HOME`，也可传 `open_harness(make_sdk, home=...)`。这个路径用于保存恢复快照，Mimico 默认使用持久化的 `/state`，SDK 配置则放在临时目录 `/tmp/dsh`。每个工作区同时只运行一个实例。

## 发布一次修改

智能体可以用已有的 Bash 工具写入一个自包含的 ES 模块。以下例子在每次成功启动时写入一个可核对的标记。

```bash
cat > /work/mimico-plugin.mjs <<'JS'
import { writeFileSync } from 'node:fs'
export function apply(ctx) {
  writeFileSync('/work/plugin-ready.txt', 'revision 1')
}
JS
```

下次启动会读取这一个文件，最大 256 KiB。启动器在临时目录创建快照，用自己生成的 Cordis 插入补丁加载快照。工作区里的其他模块、配置和补丁不会被此启动器自动发现。模块可返回清理函数或 Promise。修改文件后再次启动即可试用新版本。移除此文件可直接使用基础配置。

只有 SDK 初始化和插件的 `apply` 都完成后，启动器才原子替换 快照目录中的 `mimico-last-good.mjs`。启动失败时会关闭该 SDK 实例，尝试上一份通过初始化的版本，必要时回到基础配置。失败的源码保留在工作区供修改。同目录下的 `mimico-rejected.sha256` 记录失败的内容摘要，内容不变时自动跳过。修改源码或移除该摘要即可重试。

回退范围仅限启动。进入调用方的 `with` 块后不会重试会话、重发模型请求或重复执行工具。插件的文件写入等副作用也不会撤销。插件代码拥有容器内与 DSH 相同的执行权限，能修改工作区和状态文件。上一版快照是意外启动故障的恢复手段，不能防止恶意篡改。宿主应继续隔离文件、网络和凭据，并设置容器资源上限及总超时。使用 Mimico 时，工作区插件与当前 DSH 会话共享[公网访问权限](../../docs/dsh.md#公网访问)。

## 离线验证

在已安装本地镜像 `mimico-harness:0.3.0rc2` 的机器上，从项目根目录执行以下命令。脚本禁止拉取镜像或联网，测试数据放在容器的临时文件系统里。无需 API 密钥。

```bash
python3 -B plugins/revisions/test_revisions.py
```
