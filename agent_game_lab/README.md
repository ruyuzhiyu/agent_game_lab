# GAIA Agent

基于 **ReAct**（Reasoning + Acting）架构的 [GAIA Benchmark](https://huggingface.co/datasets/gaia-benchmark/GAIA) 测试 Agent：使用大模型进行推理与工具调用，自动完成多步检索、计算与验证并给出最终答案。

---

## 特性

- **ReAct 循环**：Thought → Action → Observation，迭代推理与工具调用
- **多工具支持**：网页搜索、URL 抓取、Python 执行、Wikipedia、Wayback、GitHub 等
- **上下文控制**：对话历史裁剪，避免超出模型上下文长度
- **答案后处理**：去除前缀、统一标点与空格等格式
- **回归测试**：对历史正确题目做回归，防止改动引入退化

---

## 项目结构

```
agent_game_lab/
├── config.py           # 配置（路径、API、模型参数）
├── llm.py              # 大模型接口（DashScope / Qwen）
├── tools.py            # 工具注册与实现（搜索、抓取、执行等）
├── prompts.py          # 系统与格式类 Prompt 模板
├── agent.py            # ReAct Agent 主逻辑
├── answer_processing.py # 答案后处理与格式校验
├── evaluate.py         # 评估入口（按题目/区间运行）
├── regression_test.py  # 回归测试（保护已通过题目）
├── backup_version.py   # 版本备份与恢复（可选）
├── data/
│   ├── question.jsonl  # 题目（GAIA 格式）
│   └── answer.jsonl    # 标准答案（评估用）
├── requirements.txt
└── README.md
```

### 核心模块说明

| 模块 | 作用 |
|------|------|
| `config.py` | 环境变量、路径、模型名、超参、开关 |
| `llm.py` | 封装 DashScope，调用 Qwen，构造/解析对话 |
| `tools.py` | 工具注册表与实现：`web_search`、`fetch_url`、`python_execute`、`read_file`、Wikipedia、Wayback、GitHub 等 |
| `prompts.py` | 系统提示词与 JSON 格式说明（Thought / Action / Observation） |
| `agent.py` | ReAct 循环、历史管理、工具分发、trace 记录 |
| `answer_processing.py` | 答案清洗、格式校验、与题目要求对齐 |
| `evaluate.py` | 加载题目/答案、调用 Agent、计分、写 results/trace |

---

## 环境要求

- Python 3.9+
- 阿里云 DashScope API Key（Qwen）
- Tavily API Key（网页搜索）

---

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

（若使用 Playwright 抓取，需执行 `playwright install`。）

### 2. 配置环境变量

在项目根目录创建 `.env` 文件（不要提交到 Git）：

```env
DASHSCOPE_API_KEY=your_dashscope_key
TAVILY_API_KEY=your_tavily_key
```

### 3. 准备数据

将 GAIA 的题目与答案放入 `data/`：

- `data/question.jsonl`：每行一个 JSON，包含 `id`、`Question` 等字段
- `data/answer.jsonl`：每行一个 JSON，包含 `id`、`answer` 字段

仓库内可附带示例或子集，完整数据请按 GAIA 官方说明获取。

### 4. 运行评估

```bash
# 按题目索引区间运行（例如第 0～9 题）
python evaluate.py --start 0 --end 10

# 仅运行指定题目 ID（逗号分隔）
python evaluate.py --question-ids 0,9,11,13

# 使用自定义题目/答案文件
python evaluate.py --questions path/to/question.jsonl --answers path/to/answer.jsonl --output results
```

结果与 trace 会写入 `results/run_<时间戳>/`。

### 5. 回归测试

在修改代码后，可用回归测试检查“历史正确题目”是否仍正确：

```bash
python regression_test.py
```

脚本会调用 `evaluate.py --question-ids <V1 成功题目 ID>`，并对比预期答案；若通过则说明当前改动未破坏这些题目。

---

## 配置说明

主要配置在 `config.py` 中（部分从环境变量读取）：

- **模型**：`QWEN_MODEL`、`QWEN_TEMPERATURE`
- **Agent**：`MAX_ITERATIONS`、`TIMEOUT_SECONDS`
- **上下文**：Agent 内通过 `max_history_turns` 控制保留最近几轮对话
- **工具开关**：`ENABLE_CODE_EXECUTION`、`ENABLE_WEB_SEARCH` 等

按需修改即可，无需改多处。

---

## 许可证

MIT License
