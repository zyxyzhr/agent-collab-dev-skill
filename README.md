# Agent Collab Dev

让下一位开发者只靠仓库，就能回答四个问题。谁在改什么？哪些结果已经验证？还有什么阻塞？下一步从哪里继续？

本项目实现 **Repository as Source of Truth**。每次开工先读真实文件、提交和最近交接，确认任务及禁改范围。每次收尾同步任务、进度和交接，即使本次工作被阻塞。适用于多人、多 Agent 并行和跨会话接力。

[Skill 入口](skills/agent-collab-dev/SKILL.md) · [十份模板](skills/agent-collab-dev/assets/templates/) · [交接示例](skills/agent-collab-dev/references/relay.md) · [MIT 许可](LICENSE)

## 快速开始

### 让 Agent 初始化 GitHub 仓库

将 [skills/agent-collab-dev](skills/agent-collab-dev/) 整个目录加入支持 `SKILL.md` 的客户端技能目录，保留其中的隐藏目录和模板。也可以让有文件访问能力的 Agent 直接读取克隆后的 `SKILL.md`。将下面的仓库名换成自己的目标。

> 使用 $agent-collab-dev 初始化 GitHub 仓库 OWNER/REPO，项目目标是离线整理阅读笔记。先核对现状，保留已有 README 和许可证，补齐协作文件，提交到目标仓库并回读验证。不要编写业务代码。

远端写入需要相应授权。空仓库、已有提交和受保护分支的处理步骤见 [GitHub 操作](skills/agent-collab-dev/references/github.md)。每次按需调用，无需常驻服务。

### 直接运行本地脚本

要求 Git 和 Python 3.9 或更高版本，无第三方依赖。以下示例从两个仓库的共同父目录运行，目标是已经克隆或执行过 `git init` 的 `my-project`。

```bash
git clone https://github.com/zyxyzhr/agent-collab-dev-skill.git
SCRIPT="agent-collab-dev-skill/skills/agent-collab-dev/scripts/init_repo.py"
python3 "$SCRIPT" ./my-project --dry-run
python3 "$SCRIPT" ./my-project --apply --name "阅读笔记" --goal "离线整理阅读笔记"
python3 "$SCRIPT" ./my-project --check
git -C ./my-project status --short --branch
```

| 操作 | 结果 |
| --- | --- |
| 不加模式参数或 `--dry-run` | 只列出准备新建和保留的路径 |
| `--apply` | 只写缺失项，已经存在的文件逐个显示 `KEEP` |
| `--check` | 只读检查结构、任务状态、负责人、依赖和交接引用 |
| `--agent`、`--date` | 指定交接署名和日期，默认使用“初始化工具”和 UTC 当天 |

脚本不会联网、暂存、提交或推送。已有 README 没有协作入口时，检查会提示手动补充指向 `AGENTS.md` 的链接。遇到旧版台账先核对并合并现有约定。脚本不会替你覆盖它们。退出码 0 表示操作成功，1 表示结构需修正，2 表示输入或环境错误。

## 新项目会得到什么

| 文件 | 谁在什么时候使用 |
| --- | --- |
| [README.md](README.md) · [AGENTS.md](AGENTS.md) | 每位参与者开工前重读，核验当前基线、任务、分工和禁改范围 |
| [docs/TASKS.md](docs/TASKS.md) | 负责人认领任务并维护当前状态、依赖、范围与验收证据 |
| [PROGRESS.md](PROGRESS.md) · [HANDOFF.md](HANDOFF.md) | 收尾时记录里程碑和恢复步骤，接班人从最近提交复核 |
| [docs/PRD.md](docs/PRD.md) · [docs/phase-01/PRD.md](docs/phase-01/PRD.md) | 项目与阶段需求关联可观察的验收条件和任务 |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · [docs/DECISIONS.md](docs/DECISIONS.md) | 分别记录已核实的实现、关键取舍及批准依据 |
| [.github/pull_request_template.md](.github/pull_request_template.md) | 评审人核对差异、测试、风险、回退方式和交接 |

表中链接打开本仓库的实际样例。新项目由 [模板](skills/agent-collab-dev/assets/templates/) 生成，从 T-001 核实目标开始。示例记录不会随模板复制到你的项目中。

## 如何避免交接失真

- 任务认领需要其他人看得见。并行使用独立分支与工作区，先确认接口所有权，再动手。遇到竞争时协调认领，整合者保留各方记录。
- 发现文档、代码和聊天说法不一致时，核对实际提交与测试，记录差异。用已批准的需求和决策确定目标。
- `--check` 只能确认部分记录存在，无法验证测试是否真的通过，也不会给并发任务加锁。由评审人复核命令、结果、时效和授权。

## 维护本仓库

先读 [AGENTS.md](AGENTS.md)。在仓库根目录运行以下命令。测试使用临时 Git 仓库，覆盖空库、重复执行、已有文件、边界错误和交接缺失。

```bash
python3 -m unittest discover -s tests -v
python3 skills/agent-collab-dev/scripts/init_repo.py . --check
```
