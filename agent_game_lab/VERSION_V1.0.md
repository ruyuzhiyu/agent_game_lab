# GAIA Agent V1.0 - 核心技术文档

**版本**: V1.0
**日期**: 2026-01-18
**准确率**: 25.0% (10/40)
**状态**: 基线版本 - 所有后续版本必须保持此版本的成功案例不被破坏

---

## 版本说明

本文档记录了GAIA Agent V1.0的完整技术实现，用于在后续版本迭代时保护已有的成功解决方案。

**重要原则**: 在用一个系统解决了第一版简单任务后，进行第二版更新时务必要保留第一个版本，第二版针对特定问题优化时，不能让第一版原本作对的后面做错了。

---

## 成功案例 (10题)

V1.0成功解决的题目，后续版本必须保持这些题目的正确性：

| ID | 类别 | 题目简述 | 答案 | 迭代次数 | 成功关键 |
|----|------|----------|------|----------|----------|
| Q0 | Biology/USGS | 物种入侵zip code | 34689 | 2 | 搜索引擎直接找到 |
| Q9 | Math/Calculation | 客户保留模型类型 | beta geometric | 3 | 学术搜索找到论文 |
| Q11 | Other | 音乐专辑名称 | Harbinger, Tidal | - | 搜索+格式正确 |
| Q13 | Museum/Art | 博物馆藏品人名 | Alfonso Visconti | - | 网页抓取+推理 |
| Q17 | Wikipedia | Featured Article提名人 | FunkMonk | 3 | Wikipedia页面搜索 |
| Q19 | Geography/History | 核试验名称 | Bravo | 5 | Wayback Machine |
| Q24 | Academic/Chemistry | 兽医姓氏 | Louvrier | 8 | LibreText教材搜索 |
| Q25 | Geography/Location | 房价查询 | 900000 | - | 房产数据搜索 |
| Q28 | Geography/Location | NASA照片城市建筑师 | Holabird | - | 搜索+推理 |
| Q37 | Biology/Taxonomy | 物种数量 | 90 | 2 | 学术论文搜索 |

---

## 核心架构

### 1. ReAct Agent 循环

**文件**: `agent.py`

**核心设计**:
```python
class ReActAgent:
    def __init__(self, max_iterations: int = None, max_history_turns: int = 10):
        self.max_iterations = max_iterations or config.MAX_ITERATIONS  # 30
        self.max_history_turns = max_history_turns  # 保留最近10轮对话

    def run(self, question: str):
        # 1. 初始化对话
        # 2. 迭代循环 (最多30次)
        #    - 修剪对话历史 (防止token溢出)
        #    - 调用LLM生成响应
        #    - 解析action
        #    - 执行工具
        #    - 添加observation到对话
        # 3. 返回结果
```

**关键特性**:
- **对话历史修剪**: 保留系统消息和最近10轮对话，防止超过30720 token限制
- **迭代上限**: 30次迭代，防止无限循环
- **答案后处理**: 自动修正格式问题
- **格式验证**: 验证答案格式是否符合要求

### 2. 对话历史管理 (关键创新)

**问题**: Q6在12次迭代后触发token溢出错误

**解决方案**:
```python
def _trim_conversation_history(self):
    """修剪对话历史防止上下文溢出"""
    if len(self.conversation_history) <= self.max_history_turns:
        return

    # 保留系统消息(第一条)和最近的N轮对话
    system_msg = self.conversation_history[0] if self.conversation_history else None
    recent_msgs = self.conversation_history[-self.max_history_turns:]

    if system_msg and system_msg.get("role") == "system":
        self.conversation_history = [system_msg] + recent_msgs
    else:
        self.conversation_history = recent_msgs
```

**效果**: 成功防止所有后续测试的token溢出问题

---

## 工具系统

### 工具注册表

**文件**: `tools.py`

**设计原则**: 原子化、可复用、解耦

**可用工具**:
1. `web_search` - Tavily搜索API (最常用)
2. `fetch_url` - HTTP请求获取网页内容
3. `wayback_machine` - 历史网页存档
4. `wikipedia_search` - Wikipedia搜索
5. `wikipedia_history` - Wikipedia历史版本
6. `github_search_issues` - GitHub问题搜索
7. `github_issue_events` - GitHub问题事件时间线
8. `python_execute` - Python代码执行
9. `read_file` - 文件读取

### 工具使用统计

**成功率排序**:
1. **web_search**: 高成功率，所有题目都使用
2. **fetch_url**: 中等成功率，约70%题目使用
3. **wayback_machine**: 低成功率，经常超时，但Q19成功
4. **wikipedia_history**: 低成功率，API不稳定

### GitHub工具改进

**问题**: 原始Issues API不支持label搜索

**改进**:
```python
def github_search_issues(repo: str, query: str, state: str = "all",
                        sort: str = "created", order: str = "asc"):
    """使用GitHub Search API而非Issues API"""
    search_query = f"repo:{repo} is:issue {query}"
    if state != "all":
        search_query += f" is:{state}"

    api_url = "https://api.github.com/search/issues"
    # 使用Search API支持更复杂的查询
```

**效果**: 支持label搜索，但仍受API限制影响

---

## LLM接口

### Qwen-Max配置

**文件**: `llm.py`, `config.py`

**关键配置**:
```python
QWEN_MODEL = "qwen-max"
QWEN_TEMPERATURE = 0.1  # 低温度提高确定性
MAX_ITERATIONS = 30
TIMEOUT_SECONDS = 1800  # 30分钟
```

**为什么选择这些参数**:
- **qwen-max**: 最强推理能力
- **temperature=0.1**: 减少随机性，提高答案一致性
- **max_iterations=30**: 平衡探索深度和效率
- **timeout=1800s**: 给复杂问题足够时间

### JSON解析增强

**问题**: LLM输出的JSON可能不完整或格式错误

**解决方案**:
```python
def parse_action(self, response_text: str):
    # 1. 提取markdown代码块中的JSON
    if "```json" in response_text:
        start = response_text.find("```json") + 7
        end = response_text.find("```", start)
        response_text = response_text[start:end].strip()

    # 2. 查找JSON边界 { ... }
    if not response_text.startswith('{'):
        start = response_text.find('{')
        if start != -1:
            response_text = response_text[start:]

    # 3. 尝试修复常见错误(如尾随逗号)
    try:
        action = json.loads(response_text)
    except:
        fixed_text = response_text.replace(',}', '}').replace(',]', ']')
        action = json.loads(fixed_text)

    return action
```

---

## 答案后处理

### 自动格式修正

**文件**: `answer_processing.py`

**问题**: 答案格式不匹配导致失败(如"A,B"应为"A, B")

**解决方案**:
```python
def post_process_answer(answer: str, question: str = "") -> str:
    # 1. 移除常见前缀("The answer is: ", "Answer: "等)
    for prefix in prefixes_to_remove:
        if answer.startswith(prefix):
            answer = answer[len(prefix):]

    # 2. 修正分隔符间距
    answer = re.sub(r',(?=[^\s\d])', ', ', answer)  # 逗号后加空格
    answer = re.sub(r';(?=\S)', '; ', answer)  # 分号后加空格

    # 3. 根据问题要求调整格式
    if 'comma' in question_lower and 'separated' in question_lower:
        parts = [p.strip() for p in answer.split(',')]
        answer = ', '.join(parts)

    return answer
```

**效果**: 自动修正大部分格式问题，但仍有部分失败(Q3, Q16, Q21, Q31)

### 格式验证

```python
def validate_answer_format(answer: str, question: str):
    # 检查截断
    if answer.endswith('...'):
        return False, "Answer appears to be truncated"

    # 检查日期格式
    if 'format:' in question_lower and 'mm/dd/yy' in question_lower:
        if not re.match(r'^\d{2}/\d{2}/\d{2}$', answer):
            return False, f"Date format should be MM/DD/YY"

    # 检查分隔符格式
    if 'comma' in question_lower and 'separated' in question_lower:
        if ',' in answer and not re.search(r',\s', answer):
            return False, "Comma-separated list should have space after comma"

    return True, ""
```

---

## Prompt工程

### 增强系统提示词

**文件**: `prompts.py`

**关键改进**:

1. **明确格式要求**:
```
CRITICAL FORMATTING RULES:
1. Comma-separated lists: ALWAYS add space after comma ("A, B, C" not "A,B,C")
2. Semicolon-separated lists: ALWAYS add space after semicolon ("A; B; C" not "A;B;C")
3. Dates: Match EXACT format requested (MM/DD/YY vs MM/DD/YYYY)
4. Never truncate - always provide complete answer
```

2. **提供正反例**:
```
Question: "EC numbers separated by semicolons"
Good answer: "3.1.3.1; 1.11.1.7" (note the space after semicolon)
Bad answer: "3.1.3.1;1.11.1.7" (missing space)
```

3. **强调答案纯净性**:
```
ANSWER FORMAT:
- Provide ONLY the direct answer, no explanations
- Do NOT add phrases like "The answer is..." or "According to..."
- Match the exact format requested
```

**效果**: 显著减少格式错误，但仍有改进空间

---

## 配置管理

### 跨平台支持

**文件**: `config.py`

**关键设计**:
```python
from pathlib import Path

# 使用Path对象实现跨平台路径
PROJECT_ROOT = Path(__file__).parent
DATA_DIR = PROJECT_ROOT / "data"
CACHE_DIR = PROJECT_ROOT / "cache"
LOGS_DIR = PROJECT_ROOT / "logs"

# 自动创建目录
CACHE_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)
```

**Windows编码修复**:
- 问题: Windows控制台不支持Unicode符号(✓, ✗)
- 解决: 使用ASCII替代([OK], [FAIL])

---

## 评估系统

### 测试流程

**文件**: `evaluate.py`

**流程**:
1. 加载问题和答案
2. 对每个问题运行agent
3. 比较预测答案和标准答案
4. 保存trace到JSON文件
5. 生成统计报告

**答案比较**:
```python
def normalize_answer(answer: str) -> str:
    """标准化答案用于比较"""
    answer = answer.lower().strip()
    answer = re.sub(r'\s+', ' ', answer)  # 统一空格
    answer = re.sub(r'[^\w\s,;./-]', '', answer)  # 移除特殊字符
    return answer

def compare_answers(predicted: str, ground_truth: str) -> bool:
    """比较答案是否匹配"""
    pred_norm = normalize_answer(predicted)
    truth_norm = normalize_answer(ground_truth)
    return pred_norm == truth_norm
```

---

## 成功模式分析

### 高成功率特征

1. **答案格式简单**:
   - 数字: Q0(34689), Q25(900000), Q37(90)
   - 单个名字: Q13, Q17, Q19, Q24, Q28
   - 两个单词: Q9(beta geometric), Q11(Harbinger, Tidal)

2. **信息源明确且免费**:
   - 搜索引擎直接可得
   - Wikipedia公开页面
   - 免费学术资源
   - Wayback Machine历史数据

3. **推理步骤少**:
   - 平均迭代次数: 2-8次
   - 不需要复杂的多步推理
   - 不需要对比多个来源

4. **不需要特殊工具**:
   - 基本的web_search即可
   - 不需要专用数据库API
   - 不需要付费订阅

### 最佳类别

- **Geography/Location**: 100%成功率 (2/2)
- **Museum/Art**: 100%成功率 (1/1)
- **Geography/History**: 100%成功率 (1/1)
- **Biology/Taxonomy**: 100%成功率 (1/1)
- **Academic/Chemistry**: 100%成功率 (1/1)

---

## 失败模式分析

### 主要失败原因

1. **推理错误** (10题, 33%):
   - 混淆概念、理解偏差、计算错误
   - 例: Q14混淆研究对象(钻石)和测试材料(硅纳米晶体)

2. **超时/最大迭代** (7题, 23%):
   - 查询策略不当
   - 信息源难以访问
   - 例: Q29尝试30次仍无法找到2011年法律文档历史

3. **格式问题** (4题, 13%):
   - 给出解释而非答案
   - 格式不匹配
   - 例: Q3, Q16, Q21, Q31

4. **API限制** (3题, 10%):
   - GitHub API限制(Q2)
   - 内容审查(Q8)

5. **付费资源** (2题, 7%):
   - 无法访问学术付费资源(Q7, Q20)

6. **网络错误** (2题, 7%):
   - 代理连接失败(Q18)
   - 答案数据问题(Q22)

---

## 关键技术决策

### 为什么这些设计有效

1. **对话历史修剪 (max_history_turns=10)**:
   - 防止token溢出
   - 保持最相关的上下文
   - 允许长时间推理而不崩溃

2. **低温度 (temperature=0.1)**:
   - 提高答案一致性
   - 减少随机性
   - 更适合事实性问题

3. **答案后处理**:
   - 自动修正常见格式错误
   - 减少因格式问题导致的失败
   - 不影响答案内容

4. **增强Prompt**:
   - 明确格式要求
   - 提供正反例
   - 强调答案纯净性

5. **工具解耦**:
   - 每个工具独立实现
   - 易于添加新工具
   - 易于调试和维护

---

## 依赖项

### Python包

```
dashscope>=1.14.0
tavily-python>=0.3.0
requests>=2.31.0
beautifulsoup4>=4.12.0
pandas>=2.0.0
wikipedia>=1.4.0
python-dotenv>=1.0.0
```

### API密钥

```
DASHSCOPE_API_KEY=<Aliyun DashScope API Key>
TAVILY_API_KEY=<Tavily Search API Key>
```

---

## 文件结构

```
agent_game_lab/
├── config.py              # 配置管理
├── llm.py                 # LLM接口
├── tools.py               # 工具实现
├── agent.py               # ReAct Agent
├── prompts.py             # Prompt模板
├── answer_processing.py   # 答案后处理
├── evaluate.py            # 评估系统
├── data/
│   ├── questions.json     # 测试问题
│   └── answers.json       # 标准答案
├── results/               # 测试结果
│   └── run_*/
│       ├── results.json   # 结果统计
│       └── trace_*.json   # 执行轨迹
├── logs/                  # 日志文件
└── cache/                 # 缓存文件
```

---

## 使用方法

### 单题测试

```bash
python evaluate.py --start 0 --end 0
```

### 批量测试

```bash
python evaluate.py --start 0 --end 39
```

### 查看结果

```bash
# 查看最新结果
cat results/run_*/results.json

# 查看特定题目轨迹
cat results/run_*/trace_0.json
```

---

## 性能指标

### 整体表现

- **总题数**: 40题
- **成功数**: 10题
- **准确率**: 25.0%
- **平均迭代次数**: 约5-10次(成功案例)
- **平均耗时**: 约2-5分钟/题(成功案例)

### 按类别表现

| 类别 | 成功 | 失败 | 总数 | 成功率 |
|------|------|------|------|--------|
| Geography/Location | 2 | 0 | 2 | 100% |
| Museum/Art | 1 | 0 | 1 | 100% |
| Geography/History | 1 | 0 | 1 | 100% |
| Biology/Taxonomy | 1 | 0 | 1 | 100% |
| Academic/Chemistry | 1 | 0 | 1 | 100% |
| Biology/USGS | 1 | 1 | 2 | 50% |
| Wikipedia | 1 | 2 | 3 | 33% |
| Math/Calculation | 1 | 2 | 3 | 33% |
| Other | 1 | 3 | 4 | 25% |
| Academic/Papers | 0 | 5 | 5 | 0% |

---

## 后续版本注意事项

### 必须保持的功能

1. **对话历史修剪机制**: 防止token溢出
2. **答案后处理**: 自动格式修正
3. **工具注册系统**: 动态工具调用
4. **JSON解析增强**: 容错处理
5. **跨平台支持**: Path对象和编码处理

### 可以改进的方向

1. **推理能力**: 添加答案验证步骤
2. **格式控制**: 更强的Prompt约束
3. **超时策略**: 提前识别不可解题目
4. **专用工具**: PubChem、学术论文API
5. **上下文管理**: 更智能的历史修剪策略

### 测试回归要求

**每次修改后必须运行回归测试**:
```bash
# 测试V1.0成功的10题
python evaluate.py --questions 0,9,11,13,17,19,24,25,28,37
```

**回归测试通过标准**: 10题全部正确

---

## 版本历史

### V1.0 (2026-01-18)

**初始版本**:
- 实现基础ReAct架构
- 7个核心工具
- 对话历史管理
- 答案后处理
- 准确率: 25.0% (10/40)

**成功案例**:
- Q0, Q9, Q11, Q13, Q17, Q19, Q24, Q25, Q28, Q37

**已知问题**:
- 推理能力不足(33%失败)
- 超时问题严重(23%失败)
- 格式问题(13%失败)
- API限制(10%失败)

---

## 总结

V1.0版本建立了稳定的基础架构，在简单题目上表现良好。核心优势是架构清晰、易于扩展、对话历史管理有效。主要劣势是推理能力不足、缺少专用工具、超时问题严重。

**下一步目标**: 在保持V1.0成功案例的基础上，针对失败原因进行优化，目标准确率40-45%。

---

*文档生成时间: 2026-01-18*
*版本: V1.0*
*状态: 基线版本 - 受保护*
