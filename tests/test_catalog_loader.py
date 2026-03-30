"""
医保目录加载器单元测试
"""

import json
import pytest
from pathlib import Path
from src.catalog_loader import (
    InsuranceCatalogLoader,
    Rule,
    DiagnosisSurgeryMap,
    BillingRestriction,
    RequiredDocuments,
    NursingLevelCriteria,
    InsuranceCatalog
)


@pytest.fixture
def catalog_file(tmp_path):
    """创建临时医保目录文件"""
    data = {
        "catalog_version": "2024版全国医疗服务价格项目规范",
        "effective_date": "2024-01-01",
        "province": "全国通用",
        "rules": [
            {
                "rule_id": "R001",
                "rule_name": "冠状动脉支架置入术诊断限定",
                "description": "冠状动脉支架置入术必须满足主诊断条件",
                "primary_diagnosis_codes": ["I21.0", "I21.1"],
                "required_surgery_code": "36.0701",
                "severity": "hard",
                "penalty_type": "拒付",
                "reason": "支架置入术必须有急性冠脉综合征诊断依据"
            },
            {
                "rule_id": "R002",
                "rule_name": "糖尿病相关检查与诊断匹配",
                "description": "糖尿病计费项目需有糖尿病诊断",
                "primary_diagnosis_codes": ["E11.0", "E11.1"],
                "secondary_diagnosis_codes": ["E10.0"],
                "related_billing_codes": ["F01.01.01.01"],
                "related_billing_names": ["糖尿病周围神经病变检查"],
                "severity": "soft",
                "penalty_type": "扣分",
                "reason": "糖尿病计费项目但主诊断无糖尿病"
            }
        ],
        "diagnosis_surgery_map": {
            "I21.400": {
                "allowed_surgeries": ["36.0701", "00.6601"],
                "allowed_surgery_names": ["冠状动脉支架置入术", "PTCA"],
                "banned_surgeries": [],
                "required_examinations": ["冠状动脉造影术"],
                "required_labs": ["cTnT", "CK-MB"],
                "min_los_days": 5,
                "typical_amount_range": [8000, 15000]
            }
        },
        "billing_restrictions": {
            "C01.01.01.01": {
                "name": "冠状动脉造影术",
                "requires_surgery_within_days": 3,
                "surgery_codes": ["00.6601", "36.0701"],
                "standalone_reason": "造影后需行介入治疗方可计费"
            }
        },
        "required_documents_per_diagnosis": {
            "I21.400": ["入院记录", "病程记录", "手术记录"]
        },
        "nursing_level_criteria": {
            "1": {
                "name": "一级护理",
                "conditions": ["病危", "病重"],
                "max_days_consecutive": 3
            }
        }
    }
    file_path = tmp_path / "test_catalog.json"
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    return str(file_path)


class TestInsuranceCatalogLoader:
    """InsuranceCatalogLoader测试类"""

    def test_from_json_normal_load(self, catalog_file):
        """测试正常加载"""
        loader = InsuranceCatalogLoader()
        catalog = loader.from_json(catalog_file)

        assert catalog is not None
        assert catalog.catalog_version == "2024版全国医疗服务价格项目规范"
        assert catalog.effective_date == "2024-01-01"
        assert catalog.province == "全国通用"

    def test_from_json_file_not_found(self):
        """测试文件不存在"""
        loader = InsuranceCatalogLoader()
        with pytest.raises(FileNotFoundError):
            loader.from_json("nonexistent.json")

    def test_get_rules(self, catalog_file):
        """测试获取规则列表"""
        loader = InsuranceCatalogLoader()
        catalog = loader.from_json(catalog_file)

        rules = loader.get_rules()
        assert len(rules) == 2
        assert rules[0].rule_id == "R001"
        assert rules[1].rule_id == "R002"

    def test_get_rule_by_id(self, catalog_file):
        """测试根据规则ID获取规则"""
        loader = InsuranceCatalogLoader()
        loader.from_json(catalog_file)

        rule = loader.get_rule_by_id("R001")
        assert rule is not None
        assert rule.rule_name == "冠状动脉支架置入术诊断限定"
        assert "I21.0" in rule.primary_diagnosis_codes
        assert rule.severity == "hard"

    def test_get_rule_by_id_not_found(self, catalog_file):
        """测试规则不存在"""
        loader = InsuranceCatalogLoader()
        loader.from_json(catalog_file)

        rule = loader.get_rule_by_id("R999")
        assert rule is None

    def test_get_rules_by_severity(self, catalog_file):
        """测试按严重程度获取规则"""
        loader = InsuranceCatalogLoader()
        loader.from_json(catalog_file)

        hard_rules = loader.get_rules_by_severity("hard")
        assert len(hard_rules) == 1
        assert hard_rules[0].rule_id == "R001"

        soft_rules = loader.get_rules_by_severity("soft")
        assert len(soft_rules) == 1
        assert soft_rules[0].rule_id == "R002"

    def test_get_diagnosis_surgery_map(self, catalog_file):
        """测试获取诊断-手术映射"""
        loader = InsuranceCatalogLoader()
        loader.from_json(catalog_file)

        mapping = loader.get_diagnosis_surgery_map("I21.400")
        assert mapping is not None
        assert "36.0701" in mapping.allowed_surgeries
        assert mapping.min_los_days == 5
        assert mapping.typical_amount_range == [8000, 15000]

    def test_get_diagnosis_surgery_map_not_found(self, catalog_file):
        """测试诊断映射不存在"""
        loader = InsuranceCatalogLoader()
        loader.from_json(catalog_file)

        mapping = loader.get_diagnosis_surgery_map("X99.999")
        assert mapping is None

    def test_get_billing_restriction(self, catalog_file):
        """测试获取计费限定"""
        loader = InsuranceCatalogLoader()
        loader.from_json(catalog_file)

        restriction = loader.get_billing_restriction("C01.01.01.01")
        assert restriction is not None
        assert restriction.name == "冠状动脉造影术"
        assert restriction.requires_surgery_within_days == 3

    def test_get_required_documents(self, catalog_file):
        """测试获取必填文档"""
        loader = InsuranceCatalogLoader()
        loader.from_json(catalog_file)

        docs = loader.get_required_documents("I21.400")
        assert docs is not None
        assert "入院记录" in docs.documents
        assert "病程记录" in docs.documents

    def test_get_nursing_criteria(self, catalog_file):
        """测试获取护理级别标准"""
        loader = InsuranceCatalogLoader()
        loader.from_json(catalog_file)

        criteria = loader.get_nursing_criteria("1")
        assert criteria is not None
        assert criteria.name == "一级护理"
        assert "病危" in criteria.conditions
        assert criteria.max_days_consecutive == 3

    def test_get_all_diagnosis_codes(self, catalog_file):
        """测试获取所有诊断代码"""
        loader = InsuranceCatalogLoader()
        loader.from_json(catalog_file)

        codes = loader.get_all_diagnosis_codes()
        assert "I21.400" in codes

    def test_get_catalog(self, catalog_file):
        """测试获取完整目录"""
        loader = InsuranceCatalogLoader()
        catalog = loader.from_json(catalog_file)

        result = loader.get_catalog()
        assert result is catalog
        assert isinstance(result, InsuranceCatalog)

    def test_rule_to_dict(self, catalog_file):
        """测试规则转换为字典"""
        loader = InsuranceCatalogLoader()
        loader.from_json(catalog_file)

        rule = loader.get_rule_by_id("R001")
        assert rule is not None
        rule_dict = rule.to_dict()
        assert isinstance(rule_dict, dict)
        assert rule_dict['rule_id'] == "R001"
        assert "I21.0" in rule_dict['primary_diagnosis_codes']
