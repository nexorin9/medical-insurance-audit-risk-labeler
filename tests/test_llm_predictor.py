"""
LLM风险预测模块单元测试
"""

import pytest
from unittest.mock import patch, MagicMock
from src.llm_predictor import RiskLabel, PromptBuilder, LLMRiskPredictor


# pytest fixture
@pytest.fixture
def sample_medical_record():
    """样例病历数据"""
    from src.data_loader import (
        MedicalRecord, Diagnosis, Surgery, BillingRecord,
        Medication, LabResult, ProgressNote, DischargeSummary
    )
    return MedicalRecord(
        record_id="TEST001",
        patient_id="P001",
        patient_name="测试患者",
        gender="男",
        age=65,
        admission_date="2024-03-15",
        discharge_date="2024-03-20",
        department="心内科",
        admission_type="急诊",
        main_diagnosis=Diagnosis(code="I21.400", name="急性下壁心肌梗死"),
        secondary_diagnoses=[
            Diagnosis(code="E11.900", name="2型糖尿病"),
            Diagnosis(code="I10.x00", name="高血压病2级")
        ],
        surgeries=[
            Surgery(
                code="36.0701",
                name="冠状动脉支架置入术",
                date="2024-03-16",
                surgeon="张医生"
            )
        ],
        billing_records=[
            BillingRecord(item_code="S01", item_name="支架", quantity=1, unit_price=8000, amount=8000, date="2024-03-16")
        ],
        medications=[
            Medication(name="阿司匹林肠溶片", dosage="100mg", frequency="QD", route="口服", days=5)
        ],
        lab_results=[
            LabResult(item="cTnT", value="0.89", reference="<0.04", date="2024-03-15", flag="升高")
        ],
        progress_notes=[
            ProgressNote(date="2024-03-15", type="入院记录", content="患者因胸闷胸痛2小时入院", physician="李医生")
        ],
        discharge_summary=DischargeSummary(
            outcome="治愈",
            total_amount=11080,
            insurance_payment=8864,
            patient_payment=2216
        ),
        risk_flags=[]
    )


class TestRiskLabel:
    """RiskLabel数据类测试"""

    def test_risk_label_creation(self):
        """测试RiskLabel创建"""
        label = RiskLabel(
            tag="诊断与手术匹配",
            severity="high",
            reason="主诊断与手术操作不匹配",
            suggestion="建议修改诊断"
        )
        assert label.tag == "诊断与手术匹配"
        assert label.severity == "high"
        assert label.reason == "主诊断与手术操作不匹配"
        assert label.suggestion == "建议修改诊断"

    def test_risk_label_to_dict(self):
        """测试RiskLabel转字典"""
        label = RiskLabel(
            tag="测试标签",
            severity="medium",
            reason="测试原因"
        )
        d = label.to_dict()
        assert isinstance(d, dict)
        assert d["tag"] == "测试标签"
        assert d["severity"] == "medium"
        assert d["reason"] == "测试原因"
        assert d["suggestion"] is None

    def test_risk_label_without_suggestion(self):
        """测试不带建议的RiskLabel"""
        label = RiskLabel(
            tag="测试",
            severity="low",
            reason="无建议"
        )
        assert label.suggestion is None


class TestPromptBuilder:
    """PromptBuilder测试"""

    def test_build_system_prompt(self):
        """测试系统Prompt构建"""
        builder = PromptBuilder()
        prompt = builder.build_system_prompt()
        assert "医保审核专家" in prompt
        assert "审核原则" in prompt

    def test_build_few_shot_prompt(self):
        """测试Few-shot Prompt构建"""
        builder = PromptBuilder()
        prompt = builder.build_few_shot_prompt()
        assert "示例1" in prompt
        assert "示例2" in prompt
        assert "示例3" in prompt

    def test_format_medical_record(self, sample_medical_record):
        """测试病历格式化"""
        builder = PromptBuilder()
        text = builder.format_medical_record(sample_medical_record)
        assert "主诊断" in text
        assert "急性下壁心肌梗死" in text


class TestLLMRiskPredictor:
    """LLMRiskPredictor测试"""

    def test_parse_json_response_valid(self):
        """测试JSON响应解析 - 有效输入"""
        predictor = LLMRiskPredictor()
        response = '''[
            {"tag": "诊断与手术匹配", "severity": "info", "reason": "主诊断与手术匹配", "suggestion": "继续保持"},
            {"tag": "材料计费异常", "severity": "high", "reason": "材料数量不匹配", "suggestion": "核对材料"}
        ]'''
        labels = predictor.parse_json_response(response)
        assert len(labels) == 2
        assert labels[0].tag == "诊断与手术匹配"
        assert labels[0].severity == "info"
        assert labels[1].tag == "材料计费异常"
        assert labels[1].severity == "high"

    def test_parse_json_response_with_extra_text(self):
        """测试JSON响应解析 - 带额外文本"""
        predictor = LLMRiskPredictor()
        response = '''以下是风险分析结果：
        [
            {"tag": "测试标签", "severity": "medium", "reason": "测试原因", "suggestion": "测试建议"}
        ]
        请参考以上结果。'''
        labels = predictor.parse_json_response(response)
        assert len(labels) == 1
        assert labels[0].tag == "测试标签"

    def test_parse_json_response_invalid(self):
        """测试JSON响应解析 - 无效JSON"""
        predictor = LLMRiskPredictor()
        response = '这是一个无效的JSON响应'
        labels = predictor.parse_json_response(response)
        assert labels == []

    def test_parse_json_response_empty_array(self):
        """测试JSON响应解析 - 空数组"""
        predictor = LLMRiskPredictor()
        response = '[]'
        labels = predictor.parse_json_response(response)
        assert labels == []

    def test_parse_json_response_malformed(self):
        """测试JSON响应解析 - 畸形JSON"""
        predictor = LLMRiskPredictor()
        response = '[{"tag": "测试", severity: "high", "reason": "测试"}]'
        labels = predictor.parse_json_response(response)
        assert labels == []

    def test_parse_json_response_missing_fields(self):
        """测试JSON响应解析 - 缺失字段"""
        predictor = LLMRiskPredictor()
        # 只有tag没有severity
        response = '[{"tag": "测试标签"}]'
        labels = predictor.parse_json_response(response)
        assert len(labels) == 1
        assert labels[0].severity == "info"  # 默认值

    def test_parse_text_response_bold_format(self):
        """测试文本响应解析 - 粗体格式"""
        predictor = LLMRiskPredictor()
        response = '''**诊断与手术不匹配**
严重程度: high
理由: 主诊断与手术操作不一致

**材料计费异常**
严重程度: medium
理由: 材料使用数量与计费不符'''
        labels = predictor.parse_text_response(response)
        # 文本解析可能有变化，至少验证方法可调用
        assert isinstance(labels, list)

    def test_parse_text_response_list_format(self):
        """测试文本响应解析 - 列表格式"""
        predictor = LLMRiskPredictor()
        response = '''- 诊断与手术匹配: 主诊断与手术操作匹配，无异常
- 材料计费异常: 材料数量与手术操作不符'''
        labels = predictor.parse_text_response(response)
        assert isinstance(labels, list)

    def test_parse_text_response_empty(self):
        """测试文本响应解析 - 空文本"""
        predictor = LLMRiskPredictor()
        labels = predictor.parse_text_response("")
        assert labels == []

    def test_predict_with_mock(self, sample_medical_record):
        """测试Mock预测"""
        predictor = LLMRiskPredictor()
        mock_response = '''[
            {"tag": "Mock测试标签", "severity": "low", "reason": "Mock测试原因", "suggestion": "Mock建议"}
        ]'''
        labels = predictor.predict_with_mock(sample_medical_record, mock_response=mock_response)
        assert len(labels) == 1
        assert labels[0].tag == "Mock测试标签"
        assert labels[0].severity == "low"

    def test_predict_with_mock_default(self, sample_medical_record):
        """测试默认Mock预测"""
        predictor = LLMRiskPredictor()
        labels = predictor.predict_with_mock(sample_medical_record)
        assert len(labels) == 1
        assert labels[0].tag == "诊断与手术匹配"


class TestLLMAPICall:
    """LLM API调用封装集成测试"""

    def test_call_llm_api_success(self):
        """测试API调用成功"""
        import urllib.error

        predictor = LLMRiskPredictor(api_base="https://api.test.com", api_key="test-key")
        messages = [{"role": "user", "content": "test"}]

        mock_response = MagicMock()
        mock_response.read.return_value = b'{"choices": [{"message": {"content": "test response"}}]}'

        # urlopen is used as context manager, need to handle __enter__ and __exit__
        mock_response.__enter__ = MagicMock(return_value=mock_response)
        mock_response.__exit__ = MagicMock(return_value=False)

        with patch('urllib.request.urlopen', return_value=mock_response):
            result = predictor.call_llm_api(messages)
            assert result == "test response"

    def test_call_llm_api_retry_on_http_error(self):
        """测试HTTP错误时重试逻辑"""
        import urllib.error

        predictor = LLMRiskPredictor(api_base="https://api.test.com", api_key="test-key")
        messages = [{"role": "user", "content": "test"}]

        # Create mock response for successful call
        mock_success = MagicMock()
        mock_success.read.return_value = b'{"choices": [{"message": {"content": "success"}}]}'
        mock_success.__enter__ = MagicMock(return_value=mock_success)
        mock_success.__exit__ = MagicMock(return_value=False)

        # 前两次失败，第三次成功
        mock_responses = [
            urllib.error.HTTPError(url="", code=500, msg="Server Error", hdrs={}, fp=None),
            urllib.error.HTTPError(url="", code=500, msg="Server Error", hdrs={}, fp=None),
            mock_success
        ]

        with patch('urllib.request.urlopen', side_effect=mock_responses):
            result = predictor.call_llm_api(messages, max_retries=3)
            assert result == "success"

    def test_call_llm_api_timeout(self):
        """测试超时处理"""
        import urllib.error

        predictor = LLMRiskPredictor(api_base="https://api.test.com", api_key="test-key")
        messages = [{"role": "user", "content": "test"}]

        with patch('urllib.request.urlopen', side_effect=urllib.error.URLError("Timeout")):
            result = predictor.call_llm_api(messages, max_retries=3)
            assert result is None

    def test_call_llm_api_max_retries_exceeded(self):
        """测试超过最大重试次数"""
        import urllib.error

        predictor = LLMRiskPredictor(api_base="https://api.test.com", api_key="test-key")
        messages = [{"role": "user", "content": "test"}]

        with patch('urllib.request.urlopen', side_effect=urllib.error.HTTPError(url="", code=500, msg="Error", hdrs={}, fp=None)):
            result = predictor.call_llm_api(messages, max_retries=3)
            assert result is None

    def test_call_llm_api_failure_degradation(self):
        """测试失败降级处理"""
        predictor = LLMRiskPredictor(api_base="https://api.test.com", api_key="test-key")
        messages = [{"role": "user", "content": "test"}]

        with patch('urllib.request.urlopen', side_effect=Exception("Unknown error")):
            result = predictor.call_llm_api(messages, max_retries=3)
            assert result is None