# 在 Claude Code 中用一份文档讨论需求

在这个目录启动 Claude Code。首次复制到其他环境时先运行 `npm ci`。本项目只注册一个项目级技能 `/sdd`，使用本地 OpenSpec CLI。无需全局安装。

## 从头试一次

逐条输入下面三轮话。每轮先看 Claude 的回答。第二轮只改提案，第三轮才生成执行材料。

1. `/sdd 新建 score-trial 审查员填写两类问题数量，100 分起，一般每项扣 2 分、严重每项扣 10 分，各自最多扣 20 分。实时预览，提交锁定，列表显示得分。管理员看全部，其余沿用原权限。历史项目不补算，显示未评分。帮我讨论留空怎么处理。`
2. `/sdd 讨论 score-trial 两项必须填非负整数，零也得填。严重问题的上限改成 30 分。更新原文，给我看算例。`
3. 核对最低分 50，3 个一般和 3 个严重得 64。还有疑问就继续讨论。认可后输入 `/sdd 确认 score-trial`。

只看 openspec/changes/score-trial/proposal.md。确认后 Claude 生成 specs、design.md 和 tasks.md，执行结构校验，不启动开发。已存在的编号不会另开目录。这里没有实际业务代码，设计中的实现位置需在真实项目核定。

## 继续现有样例

输入 `/sdd 讨论 add-review-scoring 只解释第三个严重问题为什么会扣分，不修改文件`。要改变规则时明确给出修改内容。已确认的提案一旦修改，旧任务失效，须重新确认。新会话明确传 ID，不依赖项目全局当前值。

手动检查只需运行 `node_modules/.bin/openspec status --change add-review-scoring` 和 `node_modules/.bin/openspec validate add-review-scoring --strict`。4/4 代表规划齐全，和业务功能交付是两回事。
