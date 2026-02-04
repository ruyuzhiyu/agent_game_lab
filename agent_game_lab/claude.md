为了构建一个既符合比赛**硬性合规要求**（Source 1, 2），又具备解决GAIA级别复杂任务**核心能力**（Source 3-7）的高准确率Agent框架，你需要遵循以下五大开发原则。

这些原则旨在确保项目是通过**通用推理能力**而非“答案泄露”来提升分数，同时严格遵守不使用微调模型和不依赖第三方框架核心逻辑的规定。

### 原则一：通用化逻辑优先于特定解法 (Dynamic Generalization over Static Mapping)

**目标**：杜绝“答案泄露”和“硬编码”，确保Agent是通过理解题目逻辑而非记忆题目特征来解题。

*   **硬要求约束**：
    *   严禁在代码或提示词中硬编码答案（如哈希映射、关键词触发）。
    *   禁止模型微调，必须使用通用的Qwen系列模型服务。
*   **技术路线实现**：
    *   **Prompt工程策略**：提示词应聚焦于**“元认知策略”**（即如何拆解问题），而不是特定领域的知识注入。例如，不应在Prompt里写“如果问电影票房就去查Box Office Mojo”，而应写“如果涉及统计数据，先规划搜索权威数据库，再编写代码处理数据”。
    *   **盲测迭代**：在开发测试集（Dev Set）上迭代时，**禁止将Final Answer作为输入的一部分**。Agent必须能够处理变量变化。例如，如果题目是“计算2022年之前的某个数据”，你的框架必须能同样准确地处理“2020年之前”的变体，而无需修改代码逻辑。

### 原则二：原生工具编排与解耦 (Native Tool Orchestration & Decoupling)

**目标**：在不依赖LangChain/AutoGen核心逻辑的前提下，构建灵活的工具调用“手臂”。

*   **硬要求约束**：
    *   禁止调用第三方Agent框架（如LangChain）的核心推理逻辑，但允许参考其设计思想。
    *   允许使用标准Python库实现工具函数。
*   **技术路线实现**：
    *   **自研调度器**：你需要手写一个轻量级的`Tool Controller`。利用LLM输出结构化指令（如JSON），然后由Python代码解析并映射到具体函数。
    *   **工具原子化**：不要编写针对单一题目的“大工具”，而是构建**原子能力库**：
        *   `browser_nav(url, action)`: 基于Playwright实现点击、滚动、表单填写。
        *   `python_exec(code)`: 基于Jupyter Kernel的沙箱环境。
        *   `file_parser(path)`: 集成Pandas/PyPDF2/Whisper的多模态解析器。
    *   **案例验证**：例如处理Excel题 时，Agent不应调用一个名为`solve_excel_task`的黑盒函数，而应自主生成Python代码来读取Excel、筛选数据并打印结果。

### 原则三：全模态环境感知 (Full-Stack Environmental Perception)

**目标**：不仅处理文本，还要让Agent像人类一样“看见”和“听见”文件与网页。

*   **硬要求约束**：
    *   环境为标准window(ps:后面还会有关于开发环境的具体阐述)，Python 3.10+。这意味着你可以预装`ffmpeg`, `tesseract`, `chromium`等底层依赖。
*   **技术路线实现**：
    *   **文件即一等公民**：Agent必须具备下载、读取、分析本地文件的能力。GAIA数据集中大量线索隐藏在`.xlsx`, `.pdf`, `.mp3`甚至`.pdb`（蛋白质结构）文件中。
    *   **混合检索增强**：
        *   遇到图片题（如识别乐谱或图表），框架应自动调用Vision模型（如GPT-4V或Qwen-VL）生成文字描述，再进行推理。
        *   遇到音频题（如听写配方），自动调用Whisper类库转录为文本。
    *   **拒绝“摘要依赖”**：不能只依赖搜索引擎返回的Snippet。对于复杂问题（如查找特定法律条款的删除词），Agent必须能**打开网页/PDF全文**进行细粒度搜索。

### 原则四：时间维度的精确操控 (Temporal Precision & Archival Access)

**目标**：解决GAIA中大量的“时间敏感”问题，防止因搜索到当前时间点的信息而导致错误。

*   **硬要求约束**：
    *   许多问题的答案在当前网络上已失效或变更，必须回溯历史。
*   **技术路线实现**：
    *   **时间参数化搜索**：在Google/arXiv搜索工具中，强制支持`date_range`参数。
    *   **历史快照集成**：框架必须集成**Wayback Machine API**和**Wikipedia History API**。
        *   *案例*：当题目问“2021年3月某餐厅的菜单” 或 “2008年维基百科删除的笑话” 时，Agent必须能够识别出“过去的时间点”，并自动调用存档工具，而不是搜索当前的实时网页。
    *   **元数据校验**：训练Agent在读取网页时，主动提取页面上的“Last Updated”或“Published Date”元数据，与题目要求的时间窗口进行比对。

### 原则五：鲁棒的自我修正闭环 (Robust Self-Correction Loop)

**目标**：在单次请求30分钟的超时限制内，最大化成功率，处理工具报错和路径错误。

*   **硬要求约束**：
    *   单请求超时30分钟，非2xx响应视为错误。
    *   禁止人工干预，必须全自动。
*   **技术路线实现**：
    *   **Code-as-Reasoning (代码即推理)**：对于计算类、逻辑类题目，强制要求Agent**写代码验证**，而不是依靠LLM的幻觉进行口算。例如计算日期、统计单词数或求解数学方程，必须在Python沙箱中运行并获取`stdout`作为观测结果。
    *   **错误捕获与重试机制**：
        *   如果Playwright加载页面超时，框架应自动重试或切换到纯文本HTTP请求。
        *   如果Python代码报错（如Pandas读取格式错误），将Traceback回传给Agent，让其根据错误信息修正代码并重新执行。
    *   **多源验证**：对于置信度低的答案（如搜索结果不一致），Agent应被设计为主动寻找第二个独立来源进行交叉验证（Cross-Verification）。

### 总结：从Demo到实战的迭代路径

不依赖作弊（答案泄露），要达到高准确率，你的开发迭代应遵循：

1.  **基建期**：先打通 **Qwen模型 + Python沙箱 + 浏览器自动化** 的链路，确保Agent能写代码并上网。
2.  **能力期**：针对GAIA的特定文件类型（Excel, PDF, Audio），逐一编写专门的**Loader/Parser**，确保没有任何文件是Agent“读不懂”的。
3.  **策略期**：重点优化Prompt中的**ReAct/CoT逻辑**，教会Agent识别“时间陷阱”并主动查阅历史档案。
4.  **测试期**：使用提供的Validation集进行盲测，**重点监控Agent在遇到工具报错时的自我恢复能力**，而不是只看最终答案对不对。

开发环境的约束：
由于我们目前的开发环境是windows,而评测环境是Linux,为了保证项目一致性，需要完成以下几点：
1. 文件路径必须跨平台 (Path Compatibility)
• 问题：Windows 使用反斜杠 \（如 C:\data\file.pdf），而 Linux 使用正斜杠 /。
• 改动：
    ◦ 严禁硬编码路径：绝对不要写死像 D:\\projects\\agent\\data 这样的路径。
    ◦ 使用标准库：必须使用 Python 的 os.path.join 或 pathlib 库来处理所有文件路径。
    ◦ 代码示例：
    ◦ 依据：资料、、 显示 Agent 需要频繁读取本地的 PDF、Excel 和 CSV 文件，路径错误会导致文件读取失败。
2. 外部工具的二进制依赖 (Binary Dependencies)
资料显示 Agent 需要处理音频、OCR 和视频，这通常依赖外部工具。
• 问题：Windows 安装的是 .exe 文件（如 ffmpeg.exe），而 Linux 使用系统二进制文件。
• 改动：
    ◦ FFmpeg/Tesseract：如果你的 Agent 调用了 ffmpeg（处理音频/视频）或 tesseract（OCR），不要在代码中指定 .exe 的绝对路径。应假设这些工具已在 Linux 的系统环境变量 PATH 中。
    ◦ 检测机制：可以在代码初始化阶段加入环境检测：
3. 浏览器自动化配置 (Browser Automation)
• 问题：核心能力“深度网页交互”需要使用 Selenium 或 Playwright。Windows 有图形界面（GUI），但评测服务器通常是无头（Headless）环境。
• 改动：
    ◦ 强制 Headless 模式：在配置浏览器驱动时，必须显式设置为 --headless 模式，否则在没有显示器的 Linux 服务器上会启动失败。
    ◦ 沙箱设置：在 Linux Docker/服务器环境中运行 Chrome 通常需要添加 --no-sandbox 和 --disable-dev-shm-usage 参数。
    ◦ Playwright 依赖：如果使用 Playwright，记得在 requirements.txt 中包含安装浏览器的命令（或确保评测环境已预装），因为 Linux 依赖库与 Windows 不同。


架构演进方法：

  🎯 关于Agent架构的核心答案

  如何在修复新问题的基础上不破坏旧问题?

  我总结了4个关键原则:

  1️⃣ 渐进式改进 (Incremental Improvement)

  ❌ 错误: V2.1初始 - 完全重写提示词
  ✅ 正确: V2.1修复 - 在V1.0基础上只加11行

  原则: 永远不要一次性大改,要像打补丁一样小步迭代

  2️⃣ 版本控制和基线保护

  # 标记经过验证的基线
  git tag v1.0-baseline-25pct

  # 新改动在新分支
  git checkout -b v2.1-improvements

  # 保留基线代码不可修改
  SYSTEM_PROMPT_V1_0 = "..."  # 冻结
  SYSTEM_PROMPT_V2_1 = SYSTEM_PROMPT_V1_0 + "新增内容"

  3️⃣ A/B测试每个改动

  不要同时改多个东西:
  - V2.1a: 只改迭代次数(15→30) → 测试准确率
  - V2.1b: V2.1a + PDF指导 → 测试
  - V2.1c: V2.1b + 排序规则 → 测试

  这样出问题时,你知道是哪个改动导致的

  4️⃣ 黄金测试集 (Golden Test Set)

  # 记录V1.0成功的题目
  GOLDEN_QUESTIONS = [0, 5, 12, 18, ...]  # V1.0正确的题目

  # 每次改动后必须通过这些题
  def test_no_regression():
      for q_id in GOLDEN_QUESTIONS:
          result = agent.run(questions[q_id])
          assert result["correct"], f"回归! 题{q_id}在V1.0成功但现在失败"

  🚀 未来架构演进建议

  关于你提到的Plan-and-Solve框架:

  当前(V2.1): ReAct框架
    ↓
  V2.2: ReAct + Planning提示 (在现有提示词中加入"make a plan first"指导)
    ↓
  V2.3: 两阶段ReAct (第1次迭代专门做planning,后续执行)
    ↓
  V3.0: 完整Plan-and-Solve (独立的planning和solving阶段)

  关键: 每一步都要:
  1. 保持V1.0黄金测试集通过
  2. 记录准确率变化
  3. 如果下降>5%,立即回滚
