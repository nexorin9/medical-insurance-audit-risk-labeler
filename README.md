# 医保审核视角病历风险标签生成器

用 LLM 模拟医保审核人员视角，自动识别病历中的疑似违规点，输出风险标签与可解释理由，帮助医院在医保飞检前自查整改。

## 项目背景

随着医保监管力度的加强，医院面临越来越大的合规压力。医保飞行检查（飞检）已成为常态化监管手段，检查内容涵盖诊疗合理性、收费规范性、诊断与操作匹配度等多个维度。

本工具旨在帮助医院**自查整改**，在正式飞检前发现并修正潜在的违规问题：

- **信息科**：快速定位疑似违规病历，减少人工审核工作量
- **医保办**：生成结构化风险报告，便于向科室反馈整改要求
- **科室主任**：了解本科室病历的典型风险点，推动针对性培训

> ⚠️ 本工具仅作为辅助自查手段，风险标签仅供参考，最终合规判断需以医保政策文件和官方解释为准。

## 核心功能

- **数据加载**：支持 HIS 导出的病历 JSON 和医保目录限定条件 JSON
- **规则引擎**：基于医保目录硬性规则，检测诊断-手术不匹配、限定条件不满足、必填字段缺失等硬性违规
- **LLM 风险预测**：模拟医保审核视角，识别软性风险（如用药合理性、住院天数异常等）
- **可视化报告**：生成 HTML 报告，包含风险统计和逐条详情

## 技术架构

```
数据加载（病历 JSON + 医保目录 JSON）
    ↓
规则引擎（硬性违规检测）
    ↓
LLM 风险预测（软性风险标签）
    ↓
HTML 可视化报告
```

## 目录结构

```
medical-insurance-audit-risk-labeler/
├── src/
│   ├── data_loader.py       # 病历数据加载器
│   ├── catalog_loader.py    # 医保目录加载器
│   ├── rule_engine.py        # 规则引擎
│   ├── llm_predictor.py     # LLM 风险预测
│   ├── report_generator.py  # 报告生成器
│   ├── config.py             # 配置管理
│   └── cli.py                # 命令行入口
├── templates/
│   └── report.html.j2        # 报告模板
├── data/
│   ├── sample_records.json   # 病历样例
│   └── insurance_catalog.json # 医保目录
├── tests/                     # 测试文件
├── config.yaml               # 配置文件
├── .env.example              # 环境变量示例
├── requirements.txt          # Python 依赖
└── Makefile                  # 便捷命令
```

## 安装

### 环境要求

- Python 3.10+
- OpenAI API Key（或兼容的 OpenAI-style API）

### 步骤

```bash
# 1. 克隆仓库
git clone <repo-url>
cd medical-insurance-audit-risk-labeler

# 2. 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置环境变量
cp .env.example .env
# 编辑 .env，填入您的 API Key：
# OPENAI_API_BASE=https://api.openai.com/v1
# OPENAI_API_KEY=sk-your-key-here
```

### 依赖说明

| 依赖 | 用途 |
|------|------|
| `pyyaml` | 读取配置文件 config.yaml |
| `jinja2` | 渲染 HTML 报告模板 |
| `requests` | 调用 LLM API |
| `pytest` | 运行单元测试 |

## 使用

### 快速开始

```bash
# 使用样例数据快速体验
python -m src.cli \
  --records data/sample_records.json \
  --catalog data/insurance_catalog.json \
  --output ./output
```

### 单文件模式

对单份病历文件进行风险检测：

```bash
python -m src.cli \
  --records data/sample_records.json \
  --catalog data/insurance_catalog.json \
  --output ./output
```

参数说明：
- `--records`：病历 JSON 文件路径（支持 HIS 导出格式）
- `--catalog`：医保目录限定条件 JSON 文件路径
- `--output`：输出报告目录路径

### 批量模式

对目录下所有病历文件进行批量检测：

```bash
python -m src.cli \
  --input-dir ./input \
  --catalog data/insurance_catalog.json \
  --output-dir ./output
```

参数说明：
- `--input-dir`：输入目录，目录下所有 `.json` 文件都会被处理
- `--catalog`：医保目录限定条件 JSON 文件路径
- `--output-dir`：输出目录，每个病历生成一份 HTML 报告

### 使用 Makefile（更便捷）

```bash
# 安装依赖
make install

# 运行测试
make test

# 使用样例数据运行
make run

# 批量处理
make batch DIR=./input
```

### 输出示例

运行成功后，会在输出目录生成 HTML 报告，包含：

- **风险统计概览**：高/中/低风险标签数量分布
- **逐条风险详情**：每个风险标签的名称、严重程度、理由说明、整改建议

## 配置

### 配置文件 (config.yaml)

编辑 `config.yaml` 修改各项配置：

```yaml
# LLM API 配置
llm:
  base_url: "https://api.openai.com/v1"  # API 地址
  model: "gpt-4o-mini"                    # 模型名称
  timeout: 60                             # 超时时间（秒）

# 规则引擎配置
rule_engine:
  enabled: true                           # 是否启用规则引擎
  strict_mode: false                      # 严格模式（遇错即停）

# 报告配置
report:
  output_format: "html"                   # 输出格式
  include_raw_data: false                 # 是否在报告中包含原始数据
```

### 环境变量 (.env)

| 变量名 | 说明 | 示例 |
|--------|------|------|
| `OPENAI_API_BASE` | LLM API 地址 | `https://api.openai.com/v1` |
| `OPENAI_API_KEY` | API Key | `sk-xxxxx` |

> 💡 提示：API Key 不会被提交到 GitHub，请确保 `.env` 文件已在 `.gitignore` 中排除。

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
