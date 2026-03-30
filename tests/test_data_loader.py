"""
医疗记录和医保目录数据加载器单元测试
测试 MedicalRecordLoader 和 InsuranceCatalogLoader 的功能
"""

import pytest
import json
import tempfile
import os
from pathlib import Path

from src.data_loader import (
    MedicalRecordLoader,
    MedicalRecord,
    Diagnosis,
    Surgery,
    BillingRecord,
    DischargeSummary
)
from src.catalog_loader import (
    InsuranceCatalogLoader,
    InsuranceCatalog,
    Rule
)


# ==================== MedicalRecordLoader 测试 ====================

class TestMedicalRecordLoader:
    """MedicalRecordLoader 单元测试"""

    def test_from_json_normal_loading(self):
        """测试 from_json 正常加载"""
        loader = MedicalRecordLoader()
        records = loader.from_json('data/sample_records.json')

        assert len(records) == 5
        assert records[0].record_id == 'MR20240001'
        assert records[0].patient_name == '张某某'
        assert records[0].gender == '男'
        assert records[0].age == 58

    def test_from_json_file_not_found(self):
        """测试 from_json 文件不存在时抛出 FileNotFoundError"""
        loader = MedicalRecordLoader()
        with pytest.raises(FileNotFoundError):
            loader.from_json('data/nonexistent_file.json')

    def test_from_json_invalid_json(self):
        """测试 from_json 无效 JSON 格式时抛出异常"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            f.write('{ invalid json content }')
            temp_path = f.name

        try:
            loader = MedicalRecordLoader()
            with pytest.raises(json.JSONDecodeError):
                loader.from_json(temp_path)
        finally:
            os.unlink(temp_path)

    def test_get_records(self):
        """测试 get_records 方法"""
        loader = MedicalRecordLoader()
        records = loader.from_json('data/sample_records.json')

        retrieved = loader.get_records()
        assert len(retrieved) == 5
        assert retrieved[0].record_id == 'MR20240001'

    def test_get_record_by_id(self):
        """测试 get_record_by_id 方法"""
        loader = MedicalRecordLoader()
        loader.from_json('data/sample_records.json')

        record = loader.get_record_by_id('MR20240001')
        assert record is not None
        assert record.patient_name == '张某某'

        not_found = loader.get_record_by_id('NONEXISTENT')
        assert not_found is None

    def test_extract_main_diagnosis(self):
        """测试 extract_main_diagnosis 方法"""
        loader = MedicalRecordLoader()
        records = loader.from_json('data/sample_records.json')
        record = records[0]

        diagnosis = loader.extract_main_diagnosis(record)
        assert diagnosis['code'] == 'I21.400'
        assert diagnosis['name'] == '急性下壁心肌梗死'

    def test_extract_surgeries(self):
        """测试 extract_surgeries 方法"""
        loader = MedicalRecordLoader()
        records = loader.from_json('data/sample_records.json')
        record = records[0]  # MR20240001 - 有手术

        surgeries = loader.extract_surgeries(record)
        assert len(surgeries) == 1
        assert surgeries[0]['code'] == '36.0701'
        assert surgeries[0]['name'] == '冠状动脉支架置入术'

    def test_extract_surgeries_empty(self):
        """测试 extract_surgeries 方法 - 无手术记录"""
        loader = MedicalRecordLoader()
        records = loader.from_json('data/sample_records.json')
        record = records[1]  # MR20240002 - 无手术

        surgeries = loader.extract_surgeries(record)
        assert len(surgeries) == 0

    def test_extract_billing_summary(self):
        """测试 extract_billing_summary 方法"""
        loader = MedicalRecordLoader()
        records = loader.from_json('data/sample_records.json')
        record = records[0]

        summary = loader.extract_billing_summary(record)
        assert summary['item_count'] == 6
        # 总金额 = 3200 + 2800 + 4500 + 280 + 180 + 120 = 11080
        assert summary['total_amount'] == 11080.0
        assert summary['insurance_payment'] == 8864.0
        assert summary['patient_payment'] == 2216.0

    def test_extract_hospital_stay_days(self):
        """测试 extract_hospital_stay_days 方法"""
        loader = MedicalRecordLoader()
        records = loader.from_json('data/sample_records.json')

        # MR20240001: 2024-03-15 到 2024-03-22 = 8天
        record = records[0]
        days = loader.extract_hospital_stay_days(record)
        assert days == 8

    def test_extract_hospital_stay_days_invalid_date(self):
        """测试 extract_hospital_stay_days 无效日期格式"""
        loader = MedicalRecordLoader()
        records = loader.from_json('data/sample_records.json')
        record = records[0]

        # 临时修改日期为无效格式
        original_admission = record.admission_date
        record.admission_date = 'invalid-date'
        days = loader.extract_hospital_stay_days(record)
        assert days == 0
        record.admission_date = original_admission

    def test_extract_all_medications(self):
        """测试 extract_all_medications 方法"""
        loader = MedicalRecordLoader()
        records = loader.from_json('data/sample_records.json')
        record = records[0]

        meds = loader.extract_all_medications(record)
        assert len(meds) == 4
        assert meds[0]['name'] == '阿司匹林肠溶片'
        assert meds[0]['dosage'] == '100mg'

    def test_extract_clinical_text(self):
        """测试 extract_clinical_text 方法"""
        loader = MedicalRecordLoader()
        records = loader.from_json('data/sample_records.json')
        record = records[0]

        text = loader.extract_clinical_text(record)
        assert '急性下壁心肌梗死' in text
        assert 'I21.400' in text
        assert '冠状动脉支架置入术' in text

    def test_record_to_dict(self):
        """测试 MedicalRecord.to_dict 方法"""
        loader = MedicalRecordLoader()
        records = loader.from_json('data/sample_records.json')
        record = records[0]

        record_dict = record.to_dict()
        assert record_dict['record_id'] == 'MR20240001'
        assert record_dict['main_diagnosis']['code'] == 'I21.400'

    def test_multiple_records_loading(self):
        """测试加载多条病历记录"""
        loader = MedicalRecordLoader()
        records = loader.from_json('data/sample_records.json')

        record_ids = [r.record_id for r in records]
        assert 'MR20240001' in record_ids
        assert 'MR20240002' in record_ids
        assert 'MR20240003' in record_ids
        assert 'MR20240004' in record_ids
        assert 'MR20240005' in record_ids

    def test_secondary_diagnoses_parsing(self):
        """测试次要诊断解析"""
        loader = MedicalRecordLoader()
        records = loader.from_json('data/sample_records.json')
        record = records[0]

        assert len(record.secondary_diagnoses) == 2
        assert record.secondary_diagnoses[0].code == 'E11.900'
        assert record.secondary_diagnoses[0].name == '2型糖尿病'

    def test_billing_records_parsing(self):
        """测试计费记录解析"""
        loader = MedicalRecordLoader()
        records = loader.from_json('data/sample_records.json')
        record = records[0]

        assert len(record.billing_records) == 6
        billing = record.billing_records[0]
        assert billing.item_code == 'C01.01.01.01'
        assert billing.item_name == '冠状动脉造影术'
        assert billing.amount == 3200.00

    def test_risk_flags_parsing(self):
        """测试风险标记解析"""
        loader = MedicalRecordLoader()
        records = loader.from_json('data/sample_records.json')

        # MR20240003 有风险标记
        record = records[2]
        assert len(record.risk_flags) == 1
        assert '骨水泥材料数量与手术操作不匹配' in record.risk_flags[0]

        # MR20240001 无风险标记
        record = records[0]
        assert len(record.risk_flags) == 0


# ==================== InsuranceCatalogLoader 测试 ====================

class TestInsuranceCatalogLoader:
    """InsuranceCatalogLoader 单元测试"""

    def test_from_json_normal_loading(self):
        """测试 from_json 正常加载"""
        loader = InsuranceCatalogLoader()
        catalog = loader.from_json('data/insurance_catalog.json')

        assert catalog.catalog_version == '2024版全国医疗服务价格项目规范'
        assert catalog.effective_date == '2024-01-01'
        assert catalog.province == '全国通用'

    def test_from_json_file_not_found(self):
        """测试 from_json 文件不存在时抛出 FileNotFoundError"""
        loader = InsuranceCatalogLoader()
        with pytest.raises(FileNotFoundError):
            loader.from_json('data/nonexistent_catalog.json')

    def test_from_json_invalid_json(self):
        """测试 from_json 无效 JSON 格式时抛出异常"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            f.write('{ invalid json content }')
            temp_path = f.name

        try:
            loader = InsuranceCatalogLoader()
            with pytest.raises(json.JSONDecodeError):
                loader.from_json(temp_path)
        finally:
            os.unlink(temp_path)

    def test_get_catalog(self):
        """测试 get_catalog 方法"""
        loader = InsuranceCatalogLoader()
        catalog = loader.from_json('data/insurance_catalog.json')

        retrieved = loader.get_catalog()
        assert retrieved is not None
        assert retrieved.catalog_version == '2024版全国医疗服务价格项目规范'

    def test_get_rules(self):
        """测试 get_rules 方法"""
        loader = InsuranceCatalogLoader()
        loader.from_json('data/insurance_catalog.json')

        rules = loader.get_rules()
        assert len(rules) == 10

    def test_get_rule_by_id(self):
        """测试 get_rule_by_id 方法"""
        loader = InsuranceCatalogLoader()
        loader.from_json('data/insurance_catalog.json')

        rule = loader.get_rule_by_id('R001')
        assert rule is not None
        assert rule.rule_name == '冠状动脉支架置入术诊断限定'

        not_found = loader.get_rule_by_id('NONEXISTENT')
        assert not_found is None

    def test_get_rules_by_severity_hard(self):
        """测试 get_rules_by_severity 方法 - hard 规则"""
        loader = InsuranceCatalogLoader()
        loader.from_json('data/insurance_catalog.json')

        hard_rules = loader.get_rules_by_severity('hard')
        assert len(hard_rules) > 0
        for rule in hard_rules:
            assert rule.severity == 'hard'

    def test_get_rules_by_severity_soft(self):
        """测试 get_rules_by_severity 方法 - soft 规则"""
        loader = InsuranceCatalogLoader()
        loader.from_json('data/insurance_catalog.json')

        soft_rules = loader.get_rules_by_severity('soft')
        assert len(soft_rules) > 0
        for rule in soft_rules:
            assert rule.severity == 'soft'

    def test_get_diagnosis_surgery_map(self):
        """测试 get_diagnosis_surgery_map 方法"""
        loader = InsuranceCatalogLoader()
        loader.from_json('data/insurance_catalog.json')

        diag_map = loader.get_diagnosis_surgery_map('I21.400')
        assert diag_map is not None
        assert '36.0701' in diag_map.allowed_surgeries
        assert diag_map.min_los_days == 5

        not_found = loader.get_diagnosis_surgery_map('NONEXISTENT')
        assert not_found is None

    def test_get_billing_restriction(self):
        """测试 get_billing_restriction 方法"""
        loader = InsuranceCatalogLoader()
        loader.from_json('data/insurance_catalog.json')

        restriction = loader.get_billing_restriction('C01.01.01.01')
        assert restriction is not None
        assert restriction.name == '冠状动脉造影术'
        assert restriction.requires_surgery_within_days == 3

        not_found = loader.get_billing_restriction('NONEXISTENT')
        assert not_found is None

    def test_get_required_documents(self):
        """测试 get_required_documents 方法"""
        loader = InsuranceCatalogLoader()
        loader.from_json('data/insurance_catalog.json')

        docs = loader.get_required_documents('I21.400')
        assert docs is not None
        assert '入院记录' in docs.documents
        assert '手术记录' in docs.documents

        not_found = loader.get_required_documents('NONEXISTENT')
        assert not_found is None

    def test_get_nursing_criteria(self):
        """测试 get_nursing_criteria 方法"""
        loader = InsuranceCatalogLoader()
        loader.from_json('data/insurance_catalog.json')

        criteria = loader.get_nursing_criteria('1')
        assert criteria is not None
        assert criteria.name == '一级护理'
        assert '病危' in criteria.conditions

        not_found = loader.get_nursing_criteria('NONEXISTENT')
        assert not_found is None

    def test_get_all_diagnosis_codes(self):
        """测试 get_all_diagnosis_codes 方法"""
        loader = InsuranceCatalogLoader()
        loader.from_json('data/insurance_catalog.json')

        codes = loader.get_all_diagnosis_codes()
        assert 'I21.400' in codes
        assert 'K29.501' in codes
        assert 'M80.991' in codes

    def test_catalog_to_dict(self):
        """测试 InsuranceCatalog.to_dict 方法"""
        loader = InsuranceCatalogLoader()
        catalog = loader.from_json('data/insurance_catalog.json')

        catalog_dict = catalog.to_dict()
        assert catalog_dict['catalog_version'] == '2024版全国医疗服务价格项目规范'
        assert len(catalog_dict['rules']) == 10

    def test_rule_to_dict(self):
        """测试 Rule.to_dict 方法"""
        loader = InsuranceCatalogLoader()
        loader.from_json('data/insurance_catalog.json')

        rule = loader.get_rule_by_id('R001')
        assert rule is not None
        rule_dict = rule.to_dict()
        assert rule_dict['rule_id'] == 'R001'
        assert rule_dict['severity'] == 'hard'

    def test_rule_with_lab_conditions(self):
        """测试包含检验条件的规则"""
        loader = InsuranceCatalogLoader()
        loader.from_json('data/insurance_catalog.json')

        rule = loader.get_rule_by_id('R001')
        assert rule.required_lab_results is not None
        assert len(rule.required_lab_results) == 1
        assert rule.required_lab_results[0].item == 'cTnT'

    def test_rule_with_billing_match(self):
        """测试包含计费匹配规则的规则"""
        loader = InsuranceCatalogLoader()
        loader.from_json('data/insurance_catalog.json')

        rule = loader.get_rule_by_id('R002')
        assert rule.required_billing_match is not None
        assert rule.required_billing_match.PTCA == '00.6601'
        assert rule.required_billing_match.stent == '36.0701'
        assert rule.required_billing_match.ratio == '1:1'

    def test_diagnosis_surgery_map_material_limitation(self):
        """测试诊断-手术映射的材料限定"""
        loader = InsuranceCatalogLoader()
        loader.from_json('data/insurance_catalog.json')

        diag_map = loader.get_diagnosis_surgery_map('M80.991')
        assert diag_map.material_limitation is not None
        assert diag_map.material_limitation['E01.02.02.01'] == 2

    def test_rule_medication_info(self):
        """测试规则的药品信息"""
        loader = InsuranceCatalogLoader()
        loader.from_json('data/insurance_catalog.json')

        rule = loader.get_rule_by_id('R004')
        assert rule.medication_code == 'C02.01.02.01'
        assert rule.medication_name == '阿替普酶'
        assert rule.max_dosing == '0.9mg/kg'


# ==================== 集成测试 ====================

class TestDataLoaderIntegration:
    """数据加载器集成测试"""

    def test_both_loaders_work_together(self):
        """测试两个加载器可以同时使用"""
        record_loader = MedicalRecordLoader()
        catalog_loader = InsuranceCatalogLoader()

        records = record_loader.from_json('data/sample_records.json')
        catalog = catalog_loader.from_json('data/insurance_catalog.json')

        assert len(records) == 5
        assert catalog.catalog_version == '2024版全国医疗服务价格项目规范'

        # 验证第一条病历的主诊断在医保目录中
        record = records[0]
        diag_map = catalog_loader.get_diagnosis_surgery_map(record.main_diagnosis.code)
        assert diag_map is not None

    def test_record_and_catalog_data_consistency(self):
        """测试病历与医保目录数据一致性"""
        record_loader = MedicalRecordLoader()
        catalog_loader = InsuranceCatalogLoader()

        records = record_loader.from_json('data/sample_records.json')
        catalog_loader.from_json('data/insurance_catalog.json')

        # 验证 MR20240003 的骨水泥风险标记
        record = records[2]
        assert record.record_id == 'MR20240003'
        # 查找骨水泥规则
        rule = catalog_loader.get_rule_by_id('R003')
        assert rule is not None
        assert rule.material_code == 'E01.02.02.01'
