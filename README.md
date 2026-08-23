# Guiding Graduation Projects

一个面向 Codex 的毕业设计辅助 Skill，用可恢复的七阶段流程组织真实研究材料、信息管理系统开发、学校模板适配、正式 Word 文档生产和最终验收。

当前版本优先支持**信息管理与信息系统**专业。其他专业只能进入明确标注的通用辅助模式，不能宣称已经完成专业规则校验。

## 使用边界

本项目用于辅助学生完成自己的研究和系统开发。学生必须参与关键决策、提供真实材料、理解并确认产物。

本 Skill 不会：

- 代写、代做、代提交或冒用学生身份；
- 虚构问卷、访谈、实验、测试结果、参考文献或引用来源；
- 承诺通过、答辩结果或规避学校审查；
- 在缺少学校模板、真实数据或可核验证据时伪造正式交付物。

## 能力范围

- 建立可恢复的客户项目工作区；
- 检查学校、专业、题目、任务书、导师意见和截止时间等输入；
- 梳理客户独立的 Word 格式配置；
- 组织选题、可行性、研究方案和系统总体设计；
- 引导前端、后端、数据库和测试的迭代开发；
- 生成并校验套用学校模板的正式 `.docx`；
- 校验论文、系统功能、数据库、截图和测试证据的一致性；
- 形成最终交付包、验收记录和答辩准备材料。

本版本不包含获客、售前、报价、合同、CRM 或规模化经营管理流程，也不提供一套预制的通用业务系统。

## 安装

### 使用 Codex Skill Installer

在 Codex 中发送：

```text
请使用 $skill-installer 安装：
https://github.com/HOOYuYeah/guiding-graduation-projects/tree/main/skills/guiding-graduation-projects
```

安装完成后，该 Skill 会在下一轮任务中可用。

### 手动拉取

```bash
git clone https://github.com/HOOYuYeah/guiding-graduation-projects.git
mkdir -p ~/.codex/skills
ln -s "$(pwd)/guiding-graduation-projects/skills/guiding-graduation-projects" \
  ~/.codex/skills/guiding-graduation-projects
```

如果目标路径已经存在，请先确认它是否是仍在使用的安装，不要直接覆盖。

## 调用

显式调用：

```text
使用 $guiding-graduation-projects，根据我提供的学校模板、任务书、导师要求和项目资料创建毕业设计工作区。
```

也可以使用自然语言命令：

- `创建新项目`
- `检查缺失资料`
- `梳理论文格式`
- `显示当前进度`
- `继续当前阶段`
- `处理导师意见`
- `生成正式 Word`
- `验收系统和文档`
- `导出交付包`

## 七阶段流程

1. 客户资料建档与格式基线
2. 选题与可行性确认
3. 总体方案确认
4. 系统迭代开发
5. Word 正式文档生产
6. 系统与论文联合一致性检查
7. 最终交付验收

阶段状态保存在项目工作区的 `state.json` 中。缺少输入、来源无法核验、格式冲突、系统测试失败或 Word 全页渲染检查未通过时，对应阶段会保持 `blocked` 或 `unverified`，不会被标记为完成。

## 输入要求

正式项目至少需要根据实际情况提供：

- 学校、学院、专业和届别；
- 已选题目或选题方向；
- 学校论文 `.docx` 模板；
- 任务书和导师要求；
- 真实文献、引用来源和研究材料；
- 真实问卷、访谈、业务资料或可信数据；
- 指定技术栈、功能设想和参考案例；
- 开题、检查、定稿和答辩时间。

学校模板不能被其他客户的格式配置替代。每个项目都需要单独生成并确认 `planning/word-format-profile.yaml`。

## 运行辅助脚本

辅助脚本只依赖 Python 标准库，建议使用 Python 3.10 或更高版本。

创建工作区：

```bash
python3 skills/guiding-graduation-projects/scripts/create_project_workspace.py \
  --root ./client-workspaces \
  --client-id QDZ-001
```

检查输入：

```bash
python3 skills/guiding-graduation-projects/scripts/validate_intake.py \
  ./client-workspaces/QDZ-001
```

检查最终交付条件：

```bash
python3 skills/guiding-graduation-projects/scripts/validate_deliverables.py \
  ./client-workspaces/QDZ-001
```

正式 Word 的模板读取、生成和全页渲染检查依赖 Codex 环境中的 `documents` Skill。缺少该能力时，不应宣称正式 Word 已通过验收。

## 测试

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

测试覆盖工作区创建、路径和符号链接安全、客户格式确认、Word 模板完整性、证据绑定、阶段状态及最终交付门禁。

## 目录

```text
skills/guiding-graduation-projects/
├── SKILL.md
├── agents/openai.yaml
├── assets/intake-form-template.docx
├── references/
└── scripts/
```

## License

[MIT](LICENSE)
