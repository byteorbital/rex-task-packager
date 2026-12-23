---
name: rex-task-packager
description: Package an existing Harbor task or adapt a task directory into a ReX submission ZIP with README, task_package and SHA-256. Use when asked to package, check, or repackage a task for ReX delivery.
---

# ReX 任务包打包

以用户指定路径为源，交付一个 ZIP 和同名的 `.sha256`。默认采用项目已交付的 ReX 布局与 600,000,000 字节上限。以当次用户提供的提交要求为准。

1. 判断来源是已经整理的交付根目录、直接包含 `task.toml` 的 Harbor 目录，还是尚未整理的任务项目。有多个任务入口且意图不明确时，询问要交付哪个任务。
2. 已整理的任务直接打包。原始项目先读 [交付布局与整理方法](references/rex-layout.md)，在独立目录整理现有任务说明、可见输入、运行环境和评测。复用现有评测及预期结果。缺少关键材料时列明具体缺项。非核心的外部资源记录获取方式、版本和运行条件。
3. 用 Python 3.11+ 运行本 Skill 下的 `scripts/pack_task.py`。首次处理某个目录时加 `--dry-run`，检查纳入范围、默认排除和用户指定的排除项。依赖、模型权重和数据是否随包交付由任务需要及用户提供的条件决定。

   ```bash
   python <skill-dir>/scripts/pack_task.py "<source-dir>" --output "<delivery.zip>" --dry-run
   python <skill-dir>/scripts/pack_task.py "<source-dir>" --output "<delivery.zip>"
   ```

   直接传 Harbor 目录时，可用 `--readme` 指定交付说明。用 `--supplement` 指定随包补充材料，用 `--exclude` 或 `--exclude-file` 排除 ZIP 内相对路径。重打包使用新输出路径。

4. 返回 ZIP、校验文件、实际字节数和已完成的验证。脚本验证的是交付结构和归档完整性。需要证明任务可执行时，另跑项目现有评测、Harbor lint 或容器测试，并记录具体结果。
