# 架构与运行边界

| 路径 | 职责 |
| --- | --- |
| [SKILL.md](../skills/agent-collab-dev/SKILL.md) | 识别初始化、接手或审计任务，选择工作流程 |
| [agents/openai.yaml](../skills/agent-collab-dev/agents/openai.yaml) | 展示名称、简介与调用示例 |
| [assets/templates](../skills/agent-collab-dev/assets/templates/) | 维护通用 Markdown 模板，保留输出目录层级 |
| [scripts/init_repo.py](../skills/agent-collab-dev/scripts/init_repo.py) | 通过 Git 读取基准，检查路径，渲染缺失文件，按需只读校验 |
| [references](../skills/agent-collab-dev/references/) | 说明 GitHub 发布和跨人交接流程 |
| [tests](../tests/) | 使用隔离的临时工作区验证工具行为 |

## 边界与恢复

初始化器用固定清单限定文件路径。写入前检查所有目标，拒绝符号链接和非预期的路径类型。新文件以排他创建模式打开，已存在的文档留给维护者核对。整个批次没有跨文件事务，遇到中断先检查差异，保留并行工作，再运行预览和补缺。执行时应使用独立、可信的本地工作区。

`--check` 读取目标项目，依据约定的任务表格式检查关键字段与交接引用。它不执行目标项目的构建或测试。网络操作由获得授权的 Agent 或维护者完成，脚本不持有访问令牌。

根目录的协作文件记录本项目的实际工作。通用规则变更要同时核对样例和模板。修改模板路径或表格字段时同步检查器、测试和 [使用说明](../README.md)。
