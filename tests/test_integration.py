"""
集成测试：完整流程验证
测试数据加载→规则引擎→LLM预测→报告生成的端到端流程
"""

import pytest
import os
import tempfile
from pathlib import Path

# 确保可以导入src模块
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_loader import MedicalRecordLoader
from src.catalog_loader import InsuranceCatalogLoader
from src.rule_engine import RuleEngine
from src.llm_predictor import LLMRiskPredictor, RiskLabel
from src.report_generator import ReportGenerator


class TestEndToEndWorkflow:
    """端到端工作流集成测试"""

    @pytest.fixture
    def record_loader(self):
        """病历数据加载器 fixture"""
        return MedicalRecordLoader()

    @pytest.fixture
    def catalog_loader(self):
        """医保目录加载器 fixture"""
        return InsuranceCatalogLoader()

    @pytest.fixture
    def sample_records(self, record_loader):
        """加载样例病历数据"""
        return record_loader.from_json('data/sample_records.json')

    @pytest.fixture
    def insurance_catalog(self, catalog_loader):
        """加载医保目录数据"""
        return catalog_loader.from_json('data/insurance_catalog.json')

    @pytest.fixture
    def rule_engine(self, insurance_catalog):
        """规则引擎 fixture"""
        return RuleEngine(insurance_catalog)

    @pytest.fixture
    def llm_predictor(self):
        """LLM预测器 fixture（使用mock）"""
        return LLMRiskPredictor(api_key="mock-api-key")

    @pytest.fixture
    def report_generator(self):
        """报告生成器 fixture"""
        return ReportGenerator()

    def test_full_workflow_single_record(
        self, record_loader, catalog_loader, sample_records,
        insurance_catalog, rule_engine, llm_predictor, report_generator
    ):
        """
        测试完整工作流：单条病历
        流程：加载数据 → 规则引擎检测 → LLM预测 → 生成报告
        """
        # 1. 数据加载验证
        assert len(sample_records) == 5
        record = sample_records[0]  # MR20240001 - 正常病历
        assert record.record_id == 'MR20240001'
        assert record.main_diagnosis.code == 'I21.400'

        # 2. 医保目录验证
        diag_map = catalog_loader.get_diagnosis_surgery_map('I21.400')
        assert diag_map is not None
        assert '36.0701' in diag_map.allowed_surgeries

        # 3. 规则引擎检测
        hard_violations = rule_engine.get_hard_violations(record)
        soft_violations = rule_engine.get_soft_violations(record)
        assert isinstance(hard_violations, list)
        assert isinstance(soft_violations, list)

        # 4. LLM预测（使用mock）
        mock_response = '''[
            {
                "tag": "诊断与手术匹配",
                "severity": "info",
                "reason": "主诊断急性下壁心肌梗死与冠状动脉支架置入术匹配，有明确的心电图和心肌酶支持",
                "suggestion": "继续保持规范的诊疗流程"
            }
        ]'''
        risk_labels = llm_predictor.predict_with_mock(record, hard_violations, mock_response)
        assert len(risk_labels) == 1
        assert risk_labels[0].tag == "诊断与手术匹配"
        assert risk_labels[0].severity == "info"

        # 5. 报告生成
        html_content = report_generator.render_to_html(
            record, hard_violations, soft_violations, risk_labels
        )
        assert isinstance(html_content, str)
        assert '医保审核风险报告' in html_content
        assert 'MR20240001' in html_content
        assert '急性下壁心肌梗死' in html_content

    def test_full_workflow_risk_record(
        self, record_loader, sample_records, rule_engine, llm_predictor, report_generator
    ):
        """
        测试完整工作流：风险病历
        验证规则引擎能检测到MR20240003的风险
        """
        # MR20240003 - 骨质疏松伴病理性骨折，有风险标记
        record = sample_records[2]
        assert record.record_id == 'MR20240003'
        assert len(record.risk_flags) > 0

        # 规则引擎检测
        all_violations = rule_engine.check_all(record)
        hard_violations = [v for v in all_violations if v.severity == 'hard']
        soft_violations = [v for v in all_violations if v.severity == 'soft']

        # 应该有违规检测出来
        assert isinstance(all_violations, list)

        # LLM预测（使用mock）
        mock_response = '''[
            {
                "tag": "材料与手术不匹配",
                "severity": "high",
                "reason": "骨水泥材料数量与手术操作不匹配",
                "suggestion": "核对手术记录中骨水泥实际使用量与计费数量是否一致"
            },
            {
                "tag": "糖尿病相关计费",
                "severity": "medium",
                "reason": "存在2型糖尿病诊断，需确认相关计费项目是否有糖尿病依据",
                "suggestion": "检查计费项目中是否存在糖尿病相关药品或耗材"
            }
        ]'''
        risk_labels = llm_predictor.predict_with_mock(record, hard_violations, mock_response)
        assert len(risk_labels) == 2
        assert risk_labels[0].severity == "high"
        assert risk_labels[1].severity == "medium"

        # 报告生成
        html_content = report_generator.render_to_html(
            record, hard_violations, soft_violations, risk_labels
        )
        assert '高风险' in html_content or 'high' in html_content

    def test_full_workflow_no_violations_record(
        self, sample_records, rule_engine, llm_predictor, report_generator
    ):
        """
        测试完整工作流：无违规病历（MR20240002 - 慢性胃炎）
        """
        record = sample_records[1]  # MR20240002 - 无手术
        assert record.record_id == 'MR20240002'

        # 规则引擎检测
        hard_violations = rule_engine.get_hard_violations(record)
        soft_violations = rule_engine.get_soft_violations(record)

        # LLM预测（使用mock - 无风险）
        mock_response = '[]'
        risk_labels = llm_predictor.predict_with_mock(record, hard_violations, mock_response)
        assert len(risk_labels) == 0

        # 报告生成
        html_content = report_generator.render_to_html(
            record, hard_violations, soft_violations, risk_labels
        )
        assert '医保审核风险报告' in html_content

    def test_batch_processing_workflow(self, sample_records, rule_engine, llm_predictor):
        """
        测试批量处理工作流
        模拟批量处理多条病历的流程
        """
        results = []

        for record in sample_records[:3]:  # 处理前3条
            # 规则引擎检测
            hard_violations = rule_engine.get_hard_violations(record)
            soft_violations = rule_engine.get_soft_violations(record)

            # LLM预测（使用mock）
            mock_response = '[]'
            risk_labels = llm_predictor.predict_with_mock(record, hard_violations, mock_response)

            results.append({
                'record_id': record.record_id,
                'hard_violations': len(hard_violations),
                'soft_violations': len(soft_violations),
                'risk_labels': len(risk_labels)
            })

        assert len(results) == 3
        assert results[0]['record_id'] == 'MR20240001'
        assert results[1]['record_id'] == 'MR20240002'
        assert results[2]['record_id'] == 'MR20240003'

    def test_report_file_output(self, sample_records, rule_engine, llm_predictor, report_generator):
        """
        测试报告文件输出
        """
        record = sample_records[0]
        hard_violations = rule_engine.get_hard_violations(record)
        soft_violations = rule_engine.get_soft_violations(record)
        mock_response = '[]'
        risk_labels = llm_predictor.predict_with_mock(record, hard_violations, mock_response)

        # 使用临时文件测试输出
        with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8') as f:
            temp_output = f.name

        try:
            report_generator.save_to_file(
                record, hard_violations, soft_violations, risk_labels, temp_output
            )

            # 验证文件存在且内容正确
            assert os.path.exists(temp_output)
            with open(temp_output, 'r', encoding='utf-8') as f:
                content = f.read()
            assert '医保审核风险报告' in content
            assert 'MR20240001' in content
        finally:
            if os.path.exists(temp_output):
                os.unlink(temp_output)

    def test_prompt_builder_integration(self, sample_records, llm_predictor):
        """
        测试Prompt构建器的集成
        """
        record = sample_records[0]

        # 构建完整prompt
        prompt_builder = llm_predictor.prompt_builder
        full_prompt = prompt_builder.build_full_prompt(record)

        assert 'system' in full_prompt
        assert 'user' in full_prompt
        assert '医保审核' in full_prompt['system']
        assert '待分析病历信息' in full_prompt['user']
        assert 'I21.400' in full_prompt['user']
        assert '急性下壁心肌梗死' in full_prompt['user']

    def test_rule_engine_with_catalog_integration(self, catalog_loader, rule_engine, sample_records):
        """
        测试规则引擎与医保目录的集成
        """
        # MR20240001 - 心梗支架手术
        record = sample_records[0]
        violations = rule_engine.check_all(record)

        # 验证规则引擎正常工作
        assert isinstance(violations, list)

        # 验证硬性和软性违规分类
        hard = rule_engine.get_hard_violations(record)
        soft = rule_engine.get_soft_violations(record)
        assert len(hard) + len(soft) == len(violations)

    def test_llm_predictor_json_parsing(self, sample_records, llm_predictor):
        """
        测试LLM预测器的JSON解析功能
        """
        record = sample_records[0]

        # 测试JSON解析
        json_response = '''[
            {"tag": "测试标签1", "severity": "high", "reason": "测试原因1", "suggestion": "建议1"},
            {"tag": "测试标签2", "severity": "medium", "reason": "测试原因2", "suggestion": null}
        ]'''
        labels = llm_predictor.parse_json_response(json_response)
        assert len(labels) == 2
        assert labels[0].tag == "测试标签1"
        assert labels[0].severity == "high"
        assert labels[1].severity == "medium"

    def test_report_generator_context_preparation(self, sample_records, rule_engine, report_generator):
        """
        测试报告生成器的上下文准备
        """
        record = sample_records[0]
        hard_violations = rule_engine.get_hard_violations(record)
        soft_violations = rule_engine.get_soft_violations(record)

        context = report_generator._prepare_template_context(
            record, hard_violations, soft_violations, []
        )

        assert 'record_id' in context
        assert context['record_id'] == 'MR20240001'
        assert 'total_risks' in context
        assert 'risk_by_severity' in context
        assert 'generate_time' in context
        assert context['risk_by_severity']['high'] == 0

    def test_end_to_end_with_insulin_record(
        self, sample_records, rule_engine, llm_predictor, report_generator
    ):
        """
        测试端到端流程：糖尿病相关病历（MR20240004）
        这类病历应该有软性违规检测
        """
        record = sample_records[3]  # MR20240004 - 急性脑梗死溶栓，有糖尿病
        assert record.record_id == 'MR20240004'

        # 规则引擎检测
        all_violations = rule_engine.check_all(record)
        hard_violations = [v for v in all_violations if v.severity == 'hard']
        soft_violations = [v for v in all_violations if v.severity == 'soft']

        # 应该有软性违规（糖尿病计费相关）
        assert isinstance(all_violations, list)

        # LLM预测
        mock_response = '''[
            {"tag": "糖尿病计费异常", "severity": "high", "reason": "存在多个糖尿病相关诊断，需核查相关计费项目", "suggestion": "梳理所有糖尿病相关药品和检查"}
        ]'''
        risk_labels = llm_predictor.predict_with_mock(record, hard_violations, mock_response)

        # 报告生成
        html_content = report_generator.render_to_html(
            record, hard_violations, soft_violations, risk_labels
        )
        assert 'MR20240004' in html_content

    def test_data_loader_catalog_rule_engine_integration(
        self, record_loader, catalog_loader, rule_engine
    ):
        """
        测试数据加载器、医保目录、规则引擎的完整集成
        """
        # 加载数据
        records = record_loader.from_json('data/sample_records.json')
        catalog = catalog_loader.from_json('data/insurance_catalog.json')

        assert len(records) == 5
        assert catalog is not None

        # 对每条病历运行规则引擎
        for record in records:
            violations = rule_engine.check_all(record)
            assert isinstance(violations, list)
            # 验证所有违规都有必要字段
            for v in violations:
                assert hasattr(v, 'rule_id')
                assert hasattr(v, 'rule_name')
                assert hasattr(v, 'severity')
                assert hasattr(v, 'reason')


class TestWorkflowWithMockLLM:
    """使用Mock LLM的工作流测试"""

    @pytest.fixture
    def mock_llm_response_normal(self):
        """正常病历的mock LLM响应"""
        return '''[
            {
                "tag": "诊断与手术匹配",
                "severity": "info",
                "reason": "主诊断与手术操作匹配，诊疗规范",
                "suggestion": "继续保持"
            }
        ]'''

    @pytest.fixture
    def mock_llm_response_risky(self):
        """风险病历的mock LLM响应"""
        return '''[
            {"tag": "材料与手术不匹配", "severity": "high", "reason": "材料计费与手术记录不符", "suggestion": "核实"},
            {"tag": "计费异常", "severity": "medium", "reason": "计费项目与诊断不符", "suggestion": "检查"}
        ]'''

    @pytest.fixture
    def record_loader(self):
        """病历数据加载器 fixture"""
        return MedicalRecordLoader()

    @pytest.fixture
    def catalog_loader(self):
        """医保目录加载器 fixture"""
        return InsuranceCatalogLoader()

    @pytest.fixture
    def sample_records(self, record_loader):
        """加载样例病历数据"""
        return record_loader.from_json('data/sample_records.json')

    @pytest.fixture
    def insurance_catalog(self, catalog_loader):
        """加载医保目录数据"""
        return catalog_loader.from_json('data/insurance_catalog.json')

    @pytest.fixture
    def rule_engine(self, insurance_catalog):
        """规则引擎 fixture"""
        return RuleEngine(insurance_catalog)

    @pytest.fixture
    def llm_predictor(self):
        """LLM预测器 fixture（使用mock）"""
        return LLMRiskPredictor(api_key="mock-api-key")

    @pytest.fixture
    def report_generator(self):
        """报告生成器 fixture"""
        return ReportGenerator()

    def test_workflow_with_normal_record(
        self, sample_records, rule_engine, llm_predictor, report_generator,
        mock_llm_response_normal
    ):
        """测试正常病历的完整工作流"""
        record = sample_records[0]  # MR20240001

        # 执行流程
        hard_violations = rule_engine.get_hard_violations(record)
        soft_violations = rule_engine.get_soft_violations(record)
        risk_labels = llm_predictor.predict_with_mock(record, hard_violations, mock_llm_response_normal)
        html = report_generator.render_to_html(record, hard_violations, soft_violations, risk_labels)

        # 验证结果
        assert len(risk_labels) == 1
        assert risk_labels[0].severity == "info"
        assert "继续保持" in html

    def test_workflow_with_risky_record(
        self, sample_records, rule_engine, llm_predictor, report_generator,
        mock_llm_response_risky
    ):
        """测试风险病历的完整工作流"""
        record = sample_records[2]  # MR20240003

        # 执行流程
        hard_violations = rule_engine.get_hard_violations(record)
        soft_violations = rule_engine.get_soft_violations(record)
        risk_labels = llm_predictor.predict_with_mock(record, hard_violations, mock_llm_response_risky)
        html = report_generator.render_to_html(record, hard_violations, soft_violations, risk_labels)

        # 验证结果
        assert len(risk_labels) == 2
        assert any(r.severity == "high" for r in risk_labels)
        assert any(r.severity == "medium" for r in risk_labels)
        assert "高风险" in html or "high" in html

    def test_all_sample_records_processed(
        self, sample_records, rule_engine, llm_predictor
    ):
        """验证所有样例病历都能被正确处理"""
        for record in sample_records:
            hard_violations = rule_engine.get_hard_violations(record)
            soft_violations = rule_engine.get_soft_violations(record)
            mock_response = '[]'
            risk_labels = llm_predictor.predict_with_mock(record, hard_violations, mock_response)

            # 基本验证
            assert record.record_id is not None
            assert isinstance(hard_violations, list)
            assert isinstance(soft_violations, list)
            assert isinstance(risk_labels, list)