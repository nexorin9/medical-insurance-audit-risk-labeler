.PHONY: install test run batch clean help

# 默认目标
help:
	@echo "医保审核视角病历风险标签生成器 - Makefile"
	@echo ""
	@echo "可用目标:"
	@echo "  make install        安装依赖 (pip install -r requirements.txt)"
	@echo "  make test           运行所有测试 (pytest)"
	@echo "  make run SAMPLE=xxx 运行单文件模式"
	@echo "    示例: make run SAMPLE=data/sample_records.json"
	@echo "  make batch DIR=xxx  运行批量处理模式"
	@echo "    示例: make batch DIR=data/batch_input"
	@echo "  make clean          清理缓存和临时文件"
	@echo ""

# 安装依赖
install:
	pip install -r requirements.txt

# 运行测试
test:
	pytest tests/ -v

# 单文件模式
# 使用方式: make run SAMPLE=xxx
# 默认使用 data/sample_records.json
run:
ifndef SAMPLE
	$(error SAMPLE is undefined. 用法: make run SAMPLE=data/sample_records.json)
endif
	python -m src.cli --records $(SAMPLE) --catalog data/insurance_catalog.json --output reports/

# 批量处理模式
# 使用方式: make batch DIR=xxx
batch:
ifndef DIR
	$(error DIR is undefined. 用法: make batch DIR=data/batch_input)
endif
	python -m src.cli --input-dir $(DIR) --catalog data/insurance_catalog.json --output reports/

# 仅规则引擎模式（不调用LLM，快速测试）
run-rule-only:
ifndef SAMPLE
	$(error SAMPLE is undefined. 用法: make run-rule-only SAMPLE=data/sample_records.json)
endif
	python -m src.cli --records $(SAMPLE) --catalog data/insurance_catalog.json --output reports/ --skip-llm

# 仅LLM模式（跳过规则引擎）
run-llm-only:
ifndef SAMPLE
	$(error SAMPLE is undefined. 用法: make run-llm-only SAMPLE=data/sample_records.json)
endif
	python -m src.cli --records $(SAMPLE) --catalog data/insurance_catalog.json --output reports/ --skip-rule-engine

# 清理缓存和临时文件
clean:
	rm -rf __pycache__
	rm -rf src/__pycache__
	rm -rf tests/__pycache__
	rm -rf .pytest_cache
	rm -rf .ruff_cache
	rm -rf *.pyc
	rm -rf reports/*.html
	rm -rf data/examples/*.html
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
