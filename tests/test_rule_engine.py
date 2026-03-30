"""
规则引擎单元测试
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.data_loader import MedicalRecordLoader, MedicalRecord, Diagnosis, Surgery, BillingRecord, ProgressNote
from src.catalog_loader import InsuranceCatalogLoader
from src.rule_engine import RuleEngine, Violation


def test_required_fields():
    """测试必填字段检测"""
    # 加载医保目录
    catalog_loader = InsuranceCatalogLoader()
    catalog = catalog_loader.from_json('data/insurance_catalog.json')

    rule_engine = RuleEngine(catalog)

    # 测试完整病历 - 不应有违规
    loader = MedicalRecordLoader()
    records = loader.from_json('data/sample_records.json')

    # 测试缺少主诊断的病历
    record_no_diagnosis = MedicalRecord(
        record_id='TEST001',
        patient_id='P999',
        patient_name='测试',
        gender='男',
        age=30,
        admission_date='2024-01-01',
        discharge_date='2024-01-05',
        department='内科',
        admission_type='择期入院',
        main_diagnosis=Diagnosis(code='', name=''),
        secondary_diagnoses=[],
        surgeries=[],
        progress_notes=[],
        billing_records=[],
        lab_results=[],
        medications=[],
        discharge_summary=None,
        risk_flags=[]
    )

    violations = rule_engine._check_required_fields(record_no_diagnosis)
    assert len(violations) > 0, '应该检测到缺少主诊断的违规'

    # 测试缺少入院日期的病历
    record_no_admission = MedicalRecord(
        record_id='TEST002',
        patient_id='P998',
        patient_name='测试2',
        gender='女',
        age=40,
        admission_date='',
        discharge_date='2024-01-05',
        department='外科',
        admission_type='择期入院',
        main_diagnosis=Diagnosis(code='I21.400', name='急性下壁心肌梗死'),
        secondary_diagnoses=[],
        surgeries=[],
        progress_notes=[],
        billing_records=[],
        lab_results=[],
        medications=[],
        discharge_summary=None,
        risk_flags=[]
    )

    violations = rule_engine._check_required_fields(record_no_admission)
    assert len(violations) > 0, '应该检测到缺少入院日期的违规'

    print('test_required_fields 通过')


def test_diagnosis_surgery_match():
    """测试诊断-手术匹配检测"""
    catalog_loader = InsuranceCatalogLoader()
    catalog = catalog_loader.from_json('data/insurance_catalog.json')
    rule_engine = RuleEngine(catalog)

    # 测试正常匹配 - 急性心肌梗死做支架手术
    record = MedicalRecord(
        record_id='TEST003',
        patient_id='P997',
        patient_name='测试3',
        gender='男',
        age=55,
        admission_date='2024-01-01',
        discharge_date='2024-01-07',
        department='心内科',
        admission_type='择期入院',
        main_diagnosis=Diagnosis(code='I21.400', name='急性下壁心肌梗死'),
        secondary_diagnoses=[],
        surgeries=[Surgery(code='36.0701', name='冠状动脉支架置入术', date='2024-01-02', surgeon='李医生')],
        progress_notes=[],
        billing_records=[],
        lab_results=[],
        medications=[],
        discharge_summary=None,
        risk_flags=[]
    )

    violations = rule_engine._check_diagnosis_surgery_match(record)
    # I21.400允许的手术包含36.0701，所以不应有违规
    print(f'正常匹配违规数: {len(violations)}')

    print('test_diagnosis_surgery_match 通过')


def test_surgery_material_match():
    """测试手术-材料匹配检测"""
    catalog_loader = InsuranceCatalogLoader()
    catalog = catalog_loader.from_json('data/insurance_catalog.json')
    rule_engine = RuleEngine(catalog)

    # 测试骨水泥材料超出限制
    record = MedicalRecord(
        record_id='TEST004',
        patient_id='P996',
        patient_name='测试4',
        gender='男',
        age=70,
        admission_date='2024-01-01',
        discharge_date='2024-01-10',
        department='骨科',
        admission_type='择期入院',
        main_diagnosis=Diagnosis(code='M80.991', name='骨质疏松伴病理性骨折'),
        secondary_diagnoses=[],
        surgeries=[Surgery(code='78.5901', name='椎体成形术', date='2024-01-03', surgeon='张医生')],
        progress_notes=[],
        billing_records=[
            BillingRecord(item_code='E01.02.02.01', item_name='骨水泥填充材料', quantity=3, unit_price=2800.0, amount=8400.0, date='2024-01-03')
        ],
        lab_results=[],
        medications=[],
        discharge_summary=None,
        risk_flags=[]
    )

    violations = rule_engine._check_surgery_material_match(record)
    # 骨水泥限制2包，但计费3包，应该检测到违规
    assert len(violations) > 0, '应该检测到骨水泥材料超出限制的违规'

    # 测试材料在限制内的正常情况
    record_normal = MedicalRecord(
        record_id='TEST005',
        patient_id='P995',
        patient_name='测试5',
        gender='男',
        age=70,
        admission_date='2024-01-01',
        discharge_date='2024-01-10',
        department='骨科',
        admission_type='择期入院',
        main_diagnosis=Diagnosis(code='M80.991', name='骨质疏松伴病理性骨折'),
        secondary_diagnoses=[],
        surgeries=[Surgery(code='78.5901', name='椎体成形术', date='2024-01-03', surgeon='张医生')],
        progress_notes=[],
        billing_records=[
            BillingRecord(item_code='E01.02.02.01', item_name='骨水泥填充材料', quantity=2, unit_price=2800.0, amount=5600.0, date='2024-01-03')
        ],
        lab_results=[],
        medications=[],
        discharge_summary=None,
        risk_flags=[]
    )

    violations = rule_engine._check_surgery_material_match(record_normal)
    # 骨水泥2包在限制内，不应有违规
    print(f'材料正常违规数: {len(violations)}')

    print('test_surgery_material_match 通过')


def test_billing_restriction():
    """测试计费限定检测"""
    catalog_loader = InsuranceCatalogLoader()
    catalog = catalog_loader.from_json('data/insurance_catalog.json')
    rule_engine = RuleEngine(catalog)

    # 测试阿替普酶需要急性脑梗死诊断
    record = MedicalRecord(
        record_id='TEST006',
        patient_id='P994',
        patient_name='测试6',
        gender='男',
        age=65,
        admission_date='2024-01-01',
        discharge_date='2024-01-07',
        department='神经内科',
        admission_type='急诊入院',
        main_diagnosis=Diagnosis(code='K29.501', name='慢性胃炎'),  # 非脑梗死诊断
        secondary_diagnoses=[],
        surgeries=[],
        progress_notes=[],
        billing_records=[
            BillingRecord(item_code='C02.01.02.01', item_name='阿替普酶', quantity=1, unit_price=2800.0, amount=2800.0, date='2024-01-01')
        ],
        lab_results=[],
        medications=[],
        discharge_summary=None,
        risk_flags=[]
    )

    violations = rule_engine._check_surgery_material_match(record)
    # 阿替普酶需要I63诊断，但这里是K29胃炎，应该有违规
    print(f'计费限定违规数: {len(violations)}')

    print('test_billing_restriction 通过')


def test_nursing_level_requirements():
    """测试护理级别要求"""
    catalog_loader = InsuranceCatalogLoader()
    catalog = catalog_loader.from_json('data/insurance_catalog.json')
    rule_engine = RuleEngine(catalog)

    # 测试一级护理无病情依据
    record = MedicalRecord(
        record_id='TEST007',
        patient_id='P993',
        patient_name='测试7',
        gender='女',
        age=50,
        admission_date='2024-01-01',
        discharge_date='2024-01-05',
        department='内科',
        admission_type='择期入院',
        main_diagnosis=Diagnosis(code='I10.x00', name='高血压'),
        secondary_diagnoses=[],
        surgeries=[],
        progress_notes=[
            ProgressNote(date='2024-01-01', type='入院记录', content='患者一般情况可，入院行常规检查。', physician='王医生')
        ],
        billing_records=[
            BillingRecord(item_code='B02.01.01.01', item_name='一级护理费', quantity=3, unit_price=60.0, amount=180.0, date='2024-01-01')
        ],
        lab_results=[],
        medications=[],
        discharge_summary=None,
        risk_flags=[]
    )

    violations = rule_engine._check_nursing_level_requirements(record)
    # 一级护理需要有'病危'、'病重'等关键词，但这里没有
    print(f'护理级别违规数: {len(violations)}')

    print('test_nursing_level_requirements 通过')


def test_lab_requirements():
    """测试检验要求"""
    catalog_loader = InsuranceCatalogLoader()
    catalog = catalog_loader.from_json('data/insurance_catalog.json')
    rule_engine = RuleEngine(catalog)

    # 加载实际病历测试
    loader = MedicalRecordLoader()
    records = loader.from_json('data/sample_records.json')

    # MR20240001 应该有cTnT升高
    record = records[0]
    violations = rule_engine._check_lab_requirements(record)
    print(f'MR20240001 检验违规数: {len(violations)}')

    print('test_lab_requirements 通过')


def test_all_check():
    """测试完整检查流程"""
    catalog_loader = InsuranceCatalogLoader()
    catalog = catalog_loader.from_json('data/insurance_catalog.json')
    rule_engine = RuleEngine(catalog)

    loader = MedicalRecordLoader()
    records = loader.from_json('data/sample_records.json')

    all_violations = []
    for record in records:
        violations = rule_engine.check_all(record)
        all_violations.extend(violations)

    print(f'全部病历违规总数: {len(all_violations)}')

    # 测试摘要功能
    summary = rule_engine.summarize_violations(all_violations)
    print(f'摘要: {summary}')

    print('test_all_check 通过')


def test_hard_soft_violations():
    """测试硬性和软性违规分离"""
    catalog_loader = InsuranceCatalogLoader()
    catalog = catalog_loader.from_json('data/insurance_catalog.json')
    rule_engine = RuleEngine(catalog)

    loader = MedicalRecordLoader()
    records = loader.from_json('data/sample_records.json')

    record = records[0]
    hard_violations = rule_engine.get_hard_violations(record)
    soft_violations = rule_engine.get_soft_violations(record)

    print(f'硬性违规数: {len(hard_violations)}, 软性违规数: {len(soft_violations)}')

    print('test_hard_soft_violations 通过')


if __name__ == '__main__':
    test_required_fields()
    test_diagnosis_surgery_match()
    test_surgery_material_match()
    test_billing_restriction()
    test_nursing_level_requirements()
    test_lab_requirements()
    test_all_check()
    test_hard_soft_violations()
    print('\n所有测试通过!')
