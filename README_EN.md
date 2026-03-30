# Medical Insurance Audit Risk Label Generator

An LLM-powered tool that simulates the perspective of medical insurance auditors to automatically identify potential compliance violations in medical records, outputting risk labels with explainable reasoning to help hospitals conduct self-inspection and corrections before official insurance audits.

## Project Background

As medical insurance regulatory enforcement intensifies, hospitals face mounting compliance pressures. Insurance飞行检查 (on-site audits) have become a常态化 regulatory practice, covering multiple dimensions including diagnosis/treatment rationality, billing compliance, and diagnostic-operation matching.

This tool is designed to help hospitals conduct **self-inspection and correction**, identifying and addressing potential compliance violations before official audits:

- **Information科 (IT Department)**: Quickly locate medical records with suspected violations, reducing manual review workload
- **Insurance Office**: Generate structured risk reports to facilitate feedback and correction requirements to departments
- **Department Directors**: Understand typical risk points in their department's medical records to drive targeted training

> ⚠️ This tool is intended solely as an auxiliary self-inspection aid. Risk labels are for reference only. Final compliance determinations must be based on official medical insurance policy documents and interpretations.

## Core Features

- **Data Loading**: Supports medical record JSON exported from HIS and medical insurance catalog constraint JSON
- **Rule Engine**: Based on medical insurance catalog hard rules, detecting hard violations such as diagnosis-surgery mismatches, unmet constraints, and missing required fields
- **LLM Risk Prediction**: Simulates medical insurance audit perspective to identify soft risks (e.g., medication rationality, abnormal hospitalization days)
- **Visual Report**: Generates HTML reports with risk statistics and detailed item-by-item information

## Technical Architecture

```
Data Loading (Medical Record JSON + Insurance Catalog JSON)
    ↓
Rule Engine (Hard Violation Detection)
    ↓
LLM Risk Prediction (Soft Risk Labels)
    ↓
HTML Visual Report
```

## Directory Structure

```
medical-insurance-audit-risk-labeler/
├── src/
│   ├── data_loader.py       # Medical record data loader
│   ├── catalog_loader.py    # Insurance catalog loader
│   ├── rule_engine.py        # Rule engine
│   ├── llm_predictor.py     # LLM risk prediction
│   ├── report_generator.py  # Report generator
│   ├── config.py             # Configuration management
│   └── cli.py                # CLI entry point
├── templates/
│   └── report.html.j2        # Report template
├── data/
│   ├── sample_records.json   # Sample medical records
│   └── insurance_catalog.json # Insurance catalog
├── tests/                     # Test files
├── config.yaml               # Configuration file
├── .env.example              # Environment variable template
├── requirements.txt          # Python dependencies
└── Makefile                  # Convenient commands
```

## Installation

### Requirements

- Python 3.10+
- OpenAI API Key (or compatible OpenAI-style API)

### Steps

```bash
# 1. Clone the repository
git clone <repo-url>
cd medical-insurance-audit-risk-labeler

# 2. Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment variables
cp .env.example .env
# Edit .env and add your API Key:
# OPENAI_API_BASE=https://api.openai.com/v1
# OPENAI_API_KEY=sk-your-key-here
```

### Dependencies

| Dependency | Purpose |
|------------|---------|
| `pyyaml` | Read config.yaml |
| `jinja2` | Render HTML report templates |
| `requests` | Call LLM API |
| `pytest` | Run unit tests |

## Usage

### Quick Start

```bash
# Quick experience with sample data
python -m src.cli \
  --records data/sample_records.json \
  --catalog data/insurance_catalog.json \
  --output ./output
```

### Single File Mode

Perform risk detection on a single medical record file:

```bash
python -m src.cli \
  --records data/sample_records.json \
  --catalog data/insurance_catalog.json \
  --output ./output
```

Parameters:
- `--records`: Medical record JSON file path (supports HIS export format)
- `--catalog`: Medical insurance catalog constraint JSON file path
- `--output`: Output report directory path

### Batch Mode

Batch detect all medical record files in a directory:

```bash
python -m src.cli \
  --input-dir ./input \
  --catalog data/insurance_catalog.json \
  --output-dir ./output
```

Parameters:
- `--input-dir`: Input directory, all `.json` files under this directory will be processed
- `--catalog`: Medical insurance catalog constraint JSON file path
- `--output-dir`: Output directory, each medical record generates one HTML report

### Using Makefile (More Convenient)

```bash
# Install dependencies
make install

# Run tests
make test

# Run with sample data
make run

# Batch processing
make batch DIR=./input
```

### Output Example

After successful execution, HTML reports will be generated in the output directory containing:

- **Risk Statistics Overview**: High/Medium/Low risk label distribution
- **Item-by-item Risk Details**: Each risk label's name, severity level, reasoning explanation, and correction suggestions

## Configuration

### Configuration File (config.yaml)

Edit `config.yaml` to modify settings:

```yaml
# LLM API Configuration
llm:
  base_url: "https://api.openai.com/v1"  # API address
  model: "gpt-4o-mini"                    # Model name
  timeout: 60                             # Timeout (seconds)

# Rule Engine Configuration
rule_engine:
  enabled: true                           # Enable rule engine
  strict_mode: false                      # Strict mode (stop on error)

# Report Configuration
report:
  output_format: "html"                   # Output format
  include_raw_data: false                 # Include raw data in report
```

### Environment Variables (.env)

| Variable | Description | Example |
|----------|-------------|---------|
| `OPENAI_API_BASE` | LLM API address | `https://api.openai.com/v1` |
| `OPENAI_API_KEY` | API Key | `sk-xxxxx` |

> 💡 Tip: API keys are not committed to GitHub. Ensure `.env` is already excluded in `.gitignore`.

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
