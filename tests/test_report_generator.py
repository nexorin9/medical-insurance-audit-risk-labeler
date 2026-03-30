"""
报告生成器单元测试
"""

import os
import sys
import tempfile
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.data_loader import (
    MedicalRecordLoader, MedicalRecord, Diagnosis,
    Surgery, ProgressNote, BillingRecord, LabResult,
    Medication, DischargeSummary
)
from src.rule_engine import Violation
from src.llm_predictor import RiskLabel
from src.report_generator import ReportGenerator


def create_sample_record():
    """创建示例病历数据"""
    return MedicalRecord(
        record_id="MR001",
        patient_id="P001",
        patient_name="张三",
        gender="男",
        age=65,
        admission_date="2024-03-01",
        discharge_date="2024-03-15",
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
                date="2024-03-03",
                surgeon="李医生"
            )
        ],
        progress_notes=[
            ProgressNote(
                date="2024-03-01",
                type="入院记录",
                content="患者因胸闷胸痛2小时入院...",
                physician="李医生"
            )
        ],
        billing_records=[
            BillingRecord(
                item_code="C0001",
                item_name="冠状动脉支架",
                quantity=1,
                unit_price=8000.0,
                amount=8000.0,
                date="2024-03-03"
            )
        ],
        lab_results=[
            LabResult(
                item="cTnT",
                value="0.89 ng/mL",
                reference="<0.04 ng/mL",
                date="2024-03-01",
                flag="升高"
            )
        ],
        medications=[
            Medication(
                name="阿司匹林肠溶片",
                dosage="100mg",
                frequency="qd",
                route="口服",
                days=14
            )
        ],
        discharge_summary=DischargeSummary(
            outcome="治愈",
            total_amount=12000.0,
            insurance_payment=9600.0,
            patient_payment=2400.0
        ),
        risk_flags=[]
    )


def create_sample_violations():
    """创建示例违规数据"""
    return [
        Violation(
            rule_id="R001",
            rule_name="诊断-手术匹配检验",
            severity="hard",
            penalty_type="拒付",
            reason="主诊断急性下壁心肌梗死与冠状动脉支架置入术匹配",
            details="诊断与手术匹配，无问题"
        ),
        Violation(
            rule_id="BR001",
            rule_name="计费限定检验",
            severity="soft",
            penalty_type="扣分",
            reason="糖尿病相关计费项目需核实",
            details="存在糖尿病相关计费项目"
        )
    ]


def create_sample_risk_labels():
    """创建示例风险标签"""
    return [
        RiskLabel(
            tag="诊断与手术匹配",
            severity="info",
            reason="主诊断与手术操作匹配，有明确的心电图和心肌酶支持",
            suggestion="继续保持规范的诊疗流程"
        ),
        RiskLabel(
            tag="材料与手术不匹配",
            severity="high",
            reason="骨水泥材料数量与手术操作不匹配",
            suggestion="核对手术记录中骨水泥实际使用量与计费数量"
        ),
        RiskLabel(
            tag="用药适应症",
            severity="medium",
            reason="部分用药需核实适应症",
            suggestion="检查药品与诊断的关联性"
        )
    ]


def test_report_generator_init():
    """测试报告生成器初始化"""
    generator = ReportGenerator()
    assert generator is not None
    assert generator.env is not None
    print("✓ 报告生成器初始化测试通过")


def test_render_to_html():
    """测试HTML渲染"""
    generator = ReportGenerator()

    record = create_sample_record()
    violations = create_sample_violations()
    risk_labels = create_sample_risk_labels()

    html = generator.render_to_html(
        record=record,
        hard_violations=[v for v in violations if v.severity == 'hard'],
        soft_violations=[v for v in violations if v.severity == 'soft'],
        risk_labels=risk_labels
    )

    assert html is not None
    assert len(html) > 0
    assert "医保审核风险报告" in html
    assert "MR001" in html  # 病历编号
    assert "急性下壁心肌梗死" in html  # 主诊断
    print("✓ HTML渲染测试通过")


def test_save_to_file():
    """测试文件保存"""
    generator = ReportGenerator()

    record = create_sample_record()
    violations = create_sample_violations()
    risk_labels = create_sample_risk_labels()

    with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8') as f:
        temp_path = f.name

    try:
        generator.save_to_file(
            record=record,
            hard_violations=[v for v in violations if v.severity == 'hard'],
            soft_violations=[v for v in violations if v.severity == 'soft'],
            risk_labels=risk_labels,
            output_path=temp_path
        )

        assert os.path.exists(temp_path)
        with open(temp_path, 'r', encoding='utf-8') as f:
            content = f.read()
            assert "医保审核风险报告" in content
        print("✓ 文件保存测试通过")
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)


def test_context_preparation():
    """测试模板上下文准备"""
    generator = ReportGenerator()

    record = create_sample_record()
    violations = create_sample_violations()
    risk_labels = create_sample_risk_labels()

    hard_violations = [v for v in violations if v.severity == 'hard']
    soft_violations = [v for v in violations if v.severity == 'soft']

    context = generator._prepare_template_context(
        record, hard_violations, soft_violations, risk_labels
    )

    assert context['record_id'] == "MR001"
    assert context['total_risks'] == len(hard_violations) + len(soft_violations) + len(risk_labels)
    assert context['risk_by_severity']['high'] == 1
    assert context['risk_by_severity']['info'] == 1
    print("✓ 上下文准备测试通过")


def test_severity_counting():
    """测试风险统计"""
    generator = ReportGenerator()

    risk_labels = create_sample_risk_labels()
    counts = generator._count_risks_by_severity(risk_labels)

    assert counts['high'] == 1
    assert counts['medium'] == 1
    assert counts['low'] == 0
    assert counts['info'] == 1
    print("✓ 风险统计测试通过")


def test_billing_calculation():
    """测试计费总额计算"""
    generator = ReportGenerator()

    record = create_sample_record()
    total = generator._calculate_total_billing(record)

    assert total == 8000.0
    print("✓ 计费总额计算测试通过")


def test_stay_days_calculation():
    """测试住院天数计算"""
    generator = ReportGenerator()

    record = create_sample_record()
    days = generator._calculate_stay_days(record)

    # 2024-03-01 到 2024-03-15 = 15天
    assert days == 15
    print("✓ 住院天数计算测试通过")


if __name__ == "__main__":
    print("=" * 50)
    print("报告生成器单元测试")
    print("=" * 50)

    test_report_generator_init()
    test_render_to_html()
    test_save_to_file()
    test_context_preparation()
    test_severity_counting()
    test_billing_calculation()
    test_stay_days_calculation()

    print("=" * 50)
    print("所有测试通过!")
    print("=" * 50)