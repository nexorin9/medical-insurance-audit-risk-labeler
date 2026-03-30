"""
医疗记录数据加载模块
从JSON文件读取病历数据，支持字段提取
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict


@dataclass
class Diagnosis:
    """诊断信息"""
    code: str
    name: str


@dataclass
class Surgery:
    """手术信息"""
    code: str
    name: str
    date: str
    surgeon: str


@dataclass
class ProgressNote:
    """病程记录"""
    date: str
    type: str
    content: str
    physician: str


@dataclass
class BillingRecord:
    """计费记录"""
    item_code: str
    item_name: str
    quantity: Any
    unit_price: float
    amount: float
    date: str


@dataclass
class LabResult:
    """检验结果"""
    item: str
    value: str
    reference: str
    date: str
    flag: str


@dataclass
class Medication:
    """用药记录"""
    name: str
    dosage: str
    frequency: str
    route: str
    days: int


@dataclass
class DischargeSummary:
    """出院小结"""
    outcome: str
    total_amount: float
    insurance_payment: float
    patient_payment: float


@dataclass
class MedicalRecord:
    """结构化病历数据"""
    record_id: str
    patient_id: str
    patient_name: str
    gender: str
    age: int
    admission_date: str
    discharge_date: str
    department: str
    admission_type: str
    main_diagnosis: Diagnosis
    secondary_diagnoses: List[Diagnosis]
    surgeries: List[Surgery]
    progress_notes: List[ProgressNote]
    billing_records: List[BillingRecord]
    lab_results: List[LabResult]
    medications: List[Medication]
    discharge_summary: DischargeSummary
    risk_flags: List[str]

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)


class MedicalRecordLoader:
    """病历数据加载器"""

    def __init__(self, file_path: Optional[str] = None):
        """
        初始化加载器

        Args:
            file_path: JSON文件路径
        """
        self.file_path = file_path
        self._records: List[MedicalRecord] = []

    def from_json(self, file_path: str) -> List[MedicalRecord]:
        """
        从JSON文件加载病历数据

        Args:
            file_path: JSON文件路径

        Returns:
            病历记录列表

        Raises:
            FileNotFoundError: 文件不存在
            json.JSONDecodeError: JSON格式错误
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"病历数据文件不存在: {file_path}")

        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        if not isinstance(data, list):
            data = [data]

        self._records = []
        for item in data:
            record = self._parse_record(item)
            if record:
                self._records.append(record)

        return self._records

    def _parse_record(self, item: Dict[str, Any]) -> Optional[MedicalRecord]:
        """解析单条病历记录"""
        try:
            # 解析主诊断
            main_diag_data = item.get('main_diagnosis', {})
            main_diagnosis = Diagnosis(
                code=main_diag_data.get('code', ''),
                name=main_diag_data.get('name', '')
            )

            # 解析次要诊断
            secondary_diagnoses = [
                Diagnosis(
                    code=d.get('code', ''),
                    name=d.get('name', '')
                )
                for d in item.get('secondary_diagnoses', [])
            ]

            # 解析手术记录
            surgeries = [
                Surgery(
                    code=s.get('code', ''),
                    name=s.get('name', ''),
                    date=s.get('date', ''),
                    surgeon=s.get('surgeon', '')
                )
                for s in item.get('surgeries', [])
            ]

            # 解析病程记录
            progress_notes = [
                ProgressNote(
                    date=n.get('date', ''),
                    type=n.get('type', ''),
                    content=n.get('content', ''),
                    physician=n.get('physician', '')
                )
                for n in item.get('progress_notes', [])
            ]

            # 解析计费记录
            billing_records = [
                BillingRecord(
                    item_code=b.get('item_code', ''),
                    item_name=b.get('item_name', ''),
                    quantity=b.get('quantity', 0),
                    unit_price=float(b.get('unit_price', 0)),
                    amount=float(b.get('amount', 0)),
                    date=b.get('date', '')
                )
                for b in item.get('billing_records', [])
            ]

            # 解析检验结果
            lab_results = [
                LabResult(
                    item=l.get('item', ''),
                    value=l.get('value', ''),
                    reference=l.get('reference', ''),
                    date=l.get('date', ''),
                    flag=l.get('flag', '')
                )
                for l in item.get('lab_results', [])
            ]

            # 解析用药记录
            medications = [
                Medication(
                    name=m.get('name', ''),
                    dosage=m.get('dosage', ''),
                    frequency=m.get('frequency', ''),
                    route=m.get('route', ''),
                    days=int(m.get('days', 0))
                )
                for m in item.get('medications', [])
            ]

            # 解析出院小结
            discharge_data = item.get('discharge_summary', {})
            discharge_summary = DischargeSummary(
                outcome=discharge_data.get('outcome', ''),
                total_amount=float(discharge_data.get('total_amount', 0)),
                insurance_payment=float(discharge_data.get('insurance_payment', 0)),
                patient_payment=float(discharge_data.get('patient_payment', 0))
            )

            # 解析风险标记
            risk_flags = item.get('risk_flags', [])
            if isinstance(risk_flags, str):
                risk_flags = [risk_flags]

            return MedicalRecord(
                record_id=item.get('record_id', ''),
                patient_id=item.get('patient_id', ''),
                patient_name=item.get('patient_name', ''),
                gender=item.get('gender', ''),
                age=int(item.get('age', 0)),
                admission_date=item.get('admission_date', ''),
                discharge_date=item.get('discharge_date', ''),
                department=item.get('department', ''),
                admission_type=item.get('admission_type', ''),
                main_diagnosis=main_diagnosis,
                secondary_diagnoses=secondary_diagnoses,
                surgeries=surgeries,
                progress_notes=progress_notes,
                billing_records=billing_records,
                lab_results=lab_results,
                medications=medications,
                discharge_summary=discharge_summary,
                risk_flags=risk_flags
            )
        except Exception as e:
            print(f"解析病历记录失败: {e}")
            return None

    def get_records(self) -> List[MedicalRecord]:
        """获取加载的病历记录"""
        return self._records

    def get_record_by_id(self, record_id: str) -> Optional[MedicalRecord]:
        """
        根据记录ID获取病历

        Args:
            record_id: 病历记录ID

        Returns:
            病历记录或None
        """
        for record in self._records:
            if record.record_id == record_id:
                return record
        return None

    def extract_main_diagnosis(self, record: MedicalRecord) -> Dict[str, str]:
        """
        提取主诊断信息

        Args:
            record: 病历记录

        Returns:
            包含code和name的字典
        """
        return {
            'code': record.main_diagnosis.code,
            'name': record.main_diagnosis.name
        }

    def extract_surgeries(self, record: MedicalRecord) -> List[Dict[str, str]]:
        """
        提取手术操作信息

        Args:
            record: 病历记录

        Returns:
            手术信息列表
        """
        return [
            {
                'code': s.code,
                'name': s.name,
                'date': s.date,
                'surgeon': s.surgeon
            }
            for s in record.surgeries
        ]

    def extract_billing_summary(self, record: MedicalRecord) -> Dict[str, Any]:
        """
        提取计费汇总信息

        Args:
            record: 病历记录

        Returns:
            计费汇总字典
        """
        total = sum(b.amount for b in record.billing_records)
        item_count = len(record.billing_records)
        return {
            'total_amount': total,
            'item_count': item_count,
            'insurance_payment': record.discharge_summary.insurance_payment,
            'patient_payment': record.discharge_summary.patient_payment
        }

    def extract_hospital_stay_days(self, record: MedicalRecord) -> int:
        """
        计算住院天数

        Args:
            record: 病历记录

        Returns:
            住院天数
        """
        try:
            from datetime import datetime
            admission = datetime.strptime(record.admission_date, '%Y-%m-%d')
            discharge = datetime.strptime(record.discharge_date, '%Y-%m-%d')
            return (discharge - admission).days + 1
        except Exception:
            return 0

    def extract_all_medications(self, record: MedicalRecord) -> List[Dict[str, Any]]:
        """
        提取所有用药信息

        Args:
            record: 病历记录

        Returns:
            用药信息列表
        """
        return [
            {
                'name': m.name,
                'dosage': m.dosage,
                'frequency': m.frequency,
                'route': m.route,
                'days': m.days
            }
            for m in record.medications
        ]

    def extract_clinical_text(self, record: MedicalRecord) -> str:
        """
        提取临床文本（用于LLM分析）

        Args:
            record: 病历记录

        Returns:
            临床文本
        """
        parts = []

        # 主诊断
        parts.append(f"主诊断: {record.main_diagnosis.name}({record.main_diagnosis.code})")

        # 次要诊断
        if record.secondary_diagnoses:
            sec_diag = ', '.join([f"{d.name}({d.code})" for d in record.secondary_diagnoses])
            parts.append(f"次要诊断: {sec_diag}")

        # 手术操作
        if record.surgeries:
            surgeries_text = ', '.join([f"{s.name}({s.date})" for s in record.surgeries])
            parts.append(f"手术操作: {surgeries_text}")

        # 病程记录摘要
        if record.progress_notes:
            notes_text = ' '.join([f"[{n.date}]{n.content}" for n in record.progress_notes[:3]])
            parts.append(f"病程记录: {notes_text}")

        # 计费项目摘要
        if record.billing_records:
            total = sum(b.amount for b in record.billing_records)
            billing_text = f"计费总金额: {total}元, 项目数: {len(record.billing_records)}"
            parts.append(billing_text)

        return ' | '.join(parts)
