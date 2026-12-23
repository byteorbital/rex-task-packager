# ReX 任务包打包 Skill

`rex-task-packager` 把指定目录中的任务整理成 ReX 交付 ZIP，并生成对应的 SHA-256 校验文件。可处理已整理的 ReX 交付目录、Harbor 任务目录或已有任务材料的普通项目。脚本使用 Python 3.11+ 标准库。

## 完整使用提示词

首次安装需要 GitHub 仓库读取权限。替换下面的源目录和输出路径，把整段复制到 Codex，即可从安装开始完成打包。

```text
请从 https://github.com/byteorbital/rex-task-packager 下载并安装这个 Codex Skill。若已安装，直接复用。读取安装目录中的 SKILL.md，按其中的流程继续完成以下任务。

将 D:\projects\my-task 打包成 ReX 任务包。
输出 ZIP 到 D:\releases\my-task-0.1.0.zip，压缩包上限为 600 MB（600,000,000 字节）。

先检查源目录。已有 ReX 或 Harbor 任务结构时保留原有任务配置、输入和评测。普通项目则使用暂存目录，根据现有材料整理任务说明、运行环境、可见输入、评测入口和交付 README。若缺少影响交付的关键信息，请列出具体缺项。

先执行打包预检，核对纳入范围。凭据和可重建的本地运行文件留在包外。需要另行获取的数据、权重或服务，请在 README 中写明获取方式和运行条件。预检通过后生成 ZIP 和同名 .sha256，核对归档完整性与大小。

最后给出 ZIP 和校验文件路径、实际大小、主要内容，以及已完成的校验和任务验证结果。
```

## 手动安装（可选）

也可以在项目根目录运行以下命令，将 Skill 安装到当前项目。

```bash
git clone https://github.com/byteorbital/rex-task-packager.git .agents/skills/rex-task-packager
```

在 Codex 中打开项目后即可使用上面的提示词。如果新装的 Skill 未显示，重启 Codex。 [Codex Skill 文档](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)

## 输入与交付布局

- **ReX 交付目录**包含根目录 `README.md` 和 `task_package/`，可附带 `补充材料/`。
- **Harbor 任务目录**直接包含 `task.toml`、`instruction.md`、`environment/Dockerfile` 和 `tests/test.sh`。源目录的 `README.md` 会作为交付说明，也可以单独指定。
- **普通项目**提供任务目标、运行入口、输入及评测材料。Codex 依据这些材料暂存交付结构，再运行打包脚本。 [交付布局说明](references/rex-layout.md)

```text
my-task-0.1.0.zip
├── README.md
├── task_package/
│   ├── instruction.md
│   ├── task.toml
│   ├── environment/
│   └── tests/
└── 补充材料/                可选

my-task-0.1.0.zip.sha256
```

## 直接运行脚本

源目录已整理时，可从安装 Skill 的项目根目录运行。先用 `--dry-run` 预检，然后去掉该参数生成 ZIP。

```powershell
python .agents/skills/rex-task-packager/scripts/pack_task.py "D:\projects\my-task" --output "D:\releases\my-task-0.1.0.zip" --dry-run
python .agents/skills/rex-task-packager/scripts/pack_task.py "D:\projects\my-task" --output "D:\releases\my-task-0.1.0.zip"
```

| 参数 | 用途 |
| --- | --- |
| `--readme 路径` | 指定单独准备的交付 README |
| `--supplement 目录` | 把该目录作为 ZIP 内的 `补充材料/` |
| `--exclude 路径或通配表达式` | 按 ZIP 内相对路径排除文件或目录，可重复传入 |
| `--exclude-file 路径` | 从 UTF-8 文件读取排除项，每行一条 |
| `--max-bytes 字节数` | 设置 ZIP 大小上限，默认为 600,000,000 字节 |

脚本检查目录结构、TOML 语法、ZIP 完整性和字节上限。Harbor lint、容器构建及任务实跑可使用项目的验证环境单独执行。
