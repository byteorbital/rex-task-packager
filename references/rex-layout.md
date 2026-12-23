# ReX 交付布局

本 Skill 复用 `ReX-drug-target-screening-with-services-0.1.0.zip` 的外层目录约定。ZIP 直接打开即见交付说明与任务目录。

```text
README.md
task_package/
  instruction.md
  task.toml
  environment/
    Dockerfile
    ...                         Agent 可见输入及运行依赖
  tests/
    test.sh
    ...                         独立评测所需材料
  solution/                     可选参考实现
  harness/                      可选接入材料
补充材料/                        可选
```

## 从现有项目整理

- 已有上述结构时，把包含 `README.md` 和 `task_package/` 的目录交给脚本。若直接传入含 `task.toml` 的 Harbor 目录，脚本会将其放进 ZIP 的 `task_package/`。交付说明可放在源目录的 `README.md`，也可显式传入 `--readme`。
- 已有输入、运行入口及评测的普通项目，在独立暂存目录补齐交付结构。把任务目标、允许输入、输出文件与判定方式写入 `instruction.md`，将已有可测行为接到 `tests/test.sh`。沿用项目的输出路径、验收标准和依赖版本。
- 区分 Agent 可见输入和评测侧材料。评测真值、参考解法及隐藏用例按任务已有边界分别放在 `tests/` 或 `solution/`。检查 Dockerfile 的构建上下文和 COPY 规则，确认评测侧资料未进入 Agent 镜像。
- 根目录 README 至少写明任务目标、目录、运行方式、记录或评分的产物。涉及外部数据、服务或大权重时，写明有无随包、获取方式、版本、校验和凭据配置方式。实际运行记录可放入 `补充材料/`。
- 来自真实项目的资源限制、联网约束、框架版本和评分方式按任务配置填写。`harbor lint task_package` 与样例实跑使用目标环境指定的 Harbor 版本。

## 文件范围

默认清理版本库、语言缓存、虚拟环境和 `.runtime` 等可重建目录。使用 `--exclude-file` 时，一行一个 ZIP 内路径或通配表达式，空行和以 `#` 开头的行忽略。路径使用斜杠，例如 `task_package/environment/tools/.runtime`，匹配目录即排除整棵子树。`*` 可以跨越路径层级。

以下为可重复使用的排除配置写法。适用范围由任务实际依赖决定。

```text
# 交付时由接收方重新创建的本地环境
task_package/environment/tools/local-venv
# 通过包内指南单独提供的大文件
task_package/environment/tools/weights/model.safetensors
```

压缩上限用 `--max-bytes` 指定，默认是十进制 600 MB。ZIP 超限时先检查哪些文件占用空间，根据任务条件调整随包材料，并更新 README 的获取说明。
