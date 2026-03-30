"""
医保目录限定条件数据加载模块
从JSON文件读取医保目录规则，支持规则数据结构化
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict


@dataclass
class LabCondition:
    """检验条件"""
    item: str
    condition: str
    description: str


@dataclass
class BillingMatchRule:
    """计费匹配规则"""
    PTCA: str
    stent: str
    ratio: str
    description: str


@dataclass
class Rule:
    """医保规则"""
    rule_id: str
    rule_name: str
    description: str
    primary_diagnosis_codes: List[str]
    surgery_code: Optional[str] = None
    related_surgery_code: Optional[str] = None
    required_lab_results: Optional[List[LabCondition]] = None
    required_billing_match: Optional[BillingMatchRule] = None
    severity: Optional[str] = None
    penalty_type: Optional[str] = None
    reason: Optional[str] = None
    medication_code: Optional[str] = None
    medication_name: Optional[str] = None
    max_dosing: Optional[str] = None
    required_note_content: Optional[List[str]] = None
    required_document_type: Optional[str] = None
    secondary_diagnosis_codes: Optional[List[str]] = None
    related_billing_codes: Optional[List[str]] = None
    related_billing_names: Optional[List[str]] = None
    max_secondary_count_without_main: Optional[int] = None
    required_examination_code: Optional[str] = None
    required_examination_name: Optional[str] = None
    required_lab_code: Optional[str] = None
    required_lab_name: Optional[str] = None
    required_lab_flag: Optional[str] = None
    sequence_required: Optional[bool] = None
    material_code: Optional[str] = None
    material_name: Optional[str] = None
    max_quantity_per_surgery: Optional[int] = None
    unit: Optional[str] = None
    exception_condition: Optional[str] = None
    surgery_name: Optional[str] = None
    required_imaging_codes: Optional[List[str]] = None
    required_imaging_names: Optional[List[str]] = None
    min_stone_size_cm: Optional[float] = None
    with_condition: Optional[str] = None
    nursing_level: Optional[str] = None
    billing_code: Optional[str] = None
    billing_name: Optional[str] = None
    required_note_keywords: Optional[List[str]] = None
    min_daily_note_length: Optional[int] = None
    anesthesia_code: Optional[str] = None
    anesthesia_name: Optional[str] = None
    allowed_surgery_codes: Optional[List[str]] = None
    required_anesthesia_type: Optional[str] = None
    medication_category: Optional[str] = None
    max_days_without_indication: Optional[int] = None
    required_lab_for_prolonged: Optional[List[str]] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)


@dataclass
class DiagnosisSurgeryMap:
    """诊断-手术映射"""
    diagnosis_code: str
    allowed_surgeries: List[str]
    allowed_surgery_names: List[str]
    banned_surgeries: List[str]
    required_examinations: List[str]
    required_labs: List[str]
    min_los_days: int
    typical_amount_range: List[float]
    material_limitation: Optional[Dict[str, int]] = None
    time_window_hours: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class BillingRestriction:
    """计费限定"""
    billing_code: str
    name: str
    requires_surgery_within_days: Optional[int] = None
    surgery_codes: Optional[List[str]] = None
    standalone_reason: Optional[str] = None
    max_per_surgery: Optional[int] = None
    requires_surgery_code: Optional[str] = None
    requires_diagnosis_codes: Optional[List[str]] = None
    requires_document_type: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RequiredDocuments:
    """必填文档"""
    diagnosis_code: str
    documents: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class NursingLevelCriteria:
    """护理级别标准"""
    level: str
    name: str
    conditions: List[str]
    max_days_consecutive: int

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class InsuranceCatalog:
    """医保目录数据"""
    catalog_version: str
    effective_date: str
    province: str
    rules: List[Rule]
    diagnosis_surgery_map: Dict[str, DiagnosisSurgeryMap]
    billing_restrictions: Dict[str, BillingRestriction]
    required_documents_per_diagnosis: Dict[str, RequiredDocuments]
    nursing_level_criteria: Dict[str, NursingLevelCriteria]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class InsuranceCatalogLoader:
    """医保目录数据加载器"""

    def __init__(self, file_path: Optional[str] = None):
        """
        初始化加载器

        Args:
            file_path: JSON文件路径
        """
        self.file_path = file_path
        self._catalog: Optional[InsuranceCatalog] = None

    def from_json(self, file_path: str) -> InsuranceCatalog:
        """
        从JSON文件加载医保目录数据

        Args:
            file_path: JSON文件路径

        Returns:
            医保目录数据

        Raises:
            FileNotFoundError: 文件不存在
            json.JSONDecodeError: JSON格式错误
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"医保目录文件不存在: {file_path}")

        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        self._catalog = self._parse_catalog(data)
        return self._catalog

    def _parse_catalog(self, data: Dict[str, Any]) -> InsuranceCatalog:
        """解析医保目录数据"""
        # 解析规则列表
        rules = []
        for rule_data in data.get('rules', []):
            rule = self._parse_rule(rule_data)
            if rule:
                rules.append(rule)

        # 解析诊断-手术映射
        diagnosis_surgery_map = {}
        for diag_code, map_data in data.get('diagnosis_surgery_map', {}).items():
            diagnosis_surgery_map[diag_code] = self._parse_diagnosis_surgery_map(diag_code, map_data)

        # 解析计费限定
        billing_restrictions = {}
        for bill_code, rest_data in data.get('billing_restrictions', {}).items():
            rest_data['billing_code'] = bill_code
            billing_restrictions[bill_code] = self._parse_billing_restriction(rest_data)

        # 解析必填文档
        required_docs = {}
        for diag_code, docs in data.get('required_documents_per_diagnosis', {}).items():
            required_docs[diag_code] = RequiredDocuments(diagnosis_code=diag_code, documents=docs)

        # 解析护理级别标准
        nursing_criteria = {}
        for level, crit_data in data.get('nursing_level_criteria', {}).items():
            nursing_criteria[level] = NursingLevelCriteria(
                level=level,
                name=crit_data.get('name', ''),
                conditions=crit_data.get('conditions', []),
                max_days_consecutive=crit_data.get('max_days_consecutive', 999)
            )

        return InsuranceCatalog(
            catalog_version=data.get('catalog_version', ''),
            effective_date=data.get('effective_date', ''),
            province=data.get('province', ''),
            rules=rules,
            diagnosis_surgery_map=diagnosis_surgery_map,
            billing_restrictions=billing_restrictions,
            required_documents_per_diagnosis=required_docs,
            nursing_level_criteria=nursing_criteria
        )

    def _parse_rule(self, rule_data: Dict[str, Any]) -> Optional[Rule]:
        """解析单条规则"""
        try:
            # 解析检验条件列表
            required_lab_results = None
            if 'required_lab_results' in rule_data and rule_data['required_lab_results']:
                required_lab_results = [
                    LabCondition(
                        item=lab.get('item', ''),
                        condition=lab.get('condition', ''),
                        description=lab.get('description', '')
                    )
                    for lab in rule_data['required_lab_results']
                ]

            # 解析计费匹配规则
            required_billing_match = None
            if 'required_billing_match' in rule_data and rule_data['required_billing_match']:
                bm = rule_data['required_billing_match']
                required_billing_match = BillingMatchRule(
                    PTCA=bm.get('PTCA', ''),
                    stent=bm.get('stent', ''),
                    ratio=bm.get('ratio', ''),
                    description=bm.get('description', '')
                )

            return Rule(
                rule_id=rule_data.get('rule_id', ''),
                rule_name=rule_data.get('rule_name', ''),
                description=rule_data.get('description', ''),
                primary_diagnosis_codes=rule_data.get('primary_diagnosis_codes', []),
                surgery_code=rule_data.get('surgery_code'),
                related_surgery_code=rule_data.get('related_surgery_code'),
                required_lab_results=required_lab_results,
                required_billing_match=required_billing_match,
                severity=rule_data.get('severity'),
                penalty_type=rule_data.get('penalty_type'),
                reason=rule_data.get('reason'),
                medication_code=rule_data.get('medication_code'),
                medication_name=rule_data.get('medication_name'),
                max_dosing=rule_data.get('max_dosing'),
                required_note_content=rule_data.get('required_note_content'),
                required_document_type=rule_data.get('required_document_type'),
                secondary_diagnosis_codes=rule_data.get('secondary_diagnosis_codes'),
                related_billing_codes=rule_data.get('related_billing_codes'),
                related_billing_names=rule_data.get('related_billing_names'),
                max_secondary_count_without_main=rule_data.get('max_secondary_count_without_main'),
                required_examination_code=rule_data.get('required_examination_code'),
                required_examination_name=rule_data.get('required_examination_name'),
                required_lab_code=rule_data.get('required_lab_code'),
                required_lab_name=rule_data.get('required_lab_name'),
                required_lab_flag=rule_data.get('required_lab_flag'),
                sequence_required=rule_data.get('sequence_required'),
                material_code=rule_data.get('material_code'),
                material_name=rule_data.get('material_name'),
                max_quantity_per_surgery=rule_data.get('max_quantity_per_surgery'),
                unit=rule_data.get('unit'),
                exception_condition=rule_data.get('exception_condition'),
                surgery_name=rule_data.get('surgery_name'),
                required_imaging_codes=rule_data.get('required_imaging_codes'),
                required_imaging_names=rule_data.get('required_imaging_names'),
                min_stone_size_cm=rule_data.get('min_stone_size_cm'),
                with_condition=rule_data.get('with_condition'),
                nursing_level=rule_data.get('nursing_level'),
                billing_code=rule_data.get('billing_code'),
                billing_name=rule_data.get('billing_name'),
                required_note_keywords=rule_data.get('required_note_keywords'),
                min_daily_note_length=rule_data.get('min_daily_note_length'),
                anesthesia_code=rule_data.get('anesthesia_code'),
                anesthesia_name=rule_data.get('anesthesia_name'),
                allowed_surgery_codes=rule_data.get('allowed_surgery_codes'),
                required_anesthesia_type=rule_data.get('required_anesthesia_type'),
                medication_category=rule_data.get('medication_category'),
                max_days_without_indication=rule_data.get('max_days_without_indication'),
                required_lab_for_prolonged=rule_data.get('required_lab_for_prolonged')
            )
        except Exception as e:
            print(f"解析医保规则失败: {e}")
            return None

    def _parse_diagnosis_surgery_map(self, diag_code: str, map_data: Dict[str, Any]) -> DiagnosisSurgeryMap:
        """解析诊断-手术映射"""
        return DiagnosisSurgeryMap(
            diagnosis_code=diag_code,
            allowed_surgeries=map_data.get('allowed_surgeries', []),
            allowed_surgery_names=map_data.get('allowed_surgery_names', []),
            banned_surgeries=map_data.get('banned_surgeries', []),
            required_examinations=map_data.get('required_examinations', []),
            required_labs=map_data.get('required_labs', []),
            min_los_days=map_data.get('min_los_days', 0),
            typical_amount_range=map_data.get('typical_amount_range', [0, 0]),
            material_limitation=map_data.get('material_limitation')
        )

    def _parse_billing_restriction(self, rest_data: Dict[str, Any]) -> BillingRestriction:
        """解析计费限定"""
        return BillingRestriction(
            billing_code=rest_data.get('billing_code', ''),
            name=rest_data.get('name', ''),
            requires_surgery_within_days=rest_data.get('requires_surgery_within_days'),
            surgery_codes=rest_data.get('surgery_codes'),
            standalone_reason=rest_data.get('standalone_reason'),
            max_per_surgery=rest_data.get('max_per_surgery'),
            requires_surgery_code=rest_data.get('requires_surgery_code'),
            requires_diagnosis_codes=rest_data.get('requires_diagnosis_codes'),
            requires_document_type=rest_data.get('requires_document_type')
        )

    def get_catalog(self) -> Optional[InsuranceCatalog]:
        """获取加载的医保目录"""
        return self._catalog

    def get_rules(self) -> List[Rule]:
        """获取所有规则"""
        if self._catalog:
            return self._catalog.rules
        return []

    def get_rule_by_id(self, rule_id: str) -> Optional[Rule]:
        """
        根据规则ID获取规则

        Args:
            rule_id: 规则ID

        Returns:
            规则或None
        """
        for rule in self.get_rules():
            if rule.rule_id == rule_id:
                return rule
        return None

    def get_rules_by_severity(self, severity: str) -> List[Rule]:
        """
        根据严重程度获取规则

        Args:
            severity: hard 或 soft

        Returns:
            规则列表
        """
        return [r for r in self.get_rules() if r.severity == severity]

    def get_diagnosis_surgery_map(self, diagnosis_code: str) -> Optional[DiagnosisSurgeryMap]:
        """
        获取诊断-手术映射

        Args:
            diagnosis_code: 诊断代码

        Returns:
            映射数据或None
        """
        if self._catalog:
            return self._catalog.diagnosis_surgery_map.get(diagnosis_code)
        return None

    def get_billing_restriction(self, billing_code: str) -> Optional[BillingRestriction]:
        """
        获取计费限定

        Args:
            billing_code: 计费项目代码

        Returns:
            计费限定或None
        """
        if self._catalog:
            return self._catalog.billing_restrictions.get(billing_code)
        return None

    def get_required_documents(self, diagnosis_code: str) -> Optional[RequiredDocuments]:
        """
        获取诊断必填文档

        Args:
            diagnosis_code: 诊断代码

        Returns:
            必填文档或None
        """
        if self._catalog:
            return self._catalog.required_documents_per_diagnosis.get(diagnosis_code)
        return None

    def get_nursing_criteria(self, level: str) -> Optional[NursingLevelCriteria]:
        """
        获取护理级别标准

        Args:
            level: 护理级别

        Returns:
            护理级别标准或None
        """
        if self._catalog:
            return self._catalog.nursing_level_criteria.get(level)
        return None

    def get_all_diagnosis_codes(self) -> List[str]:
        """
        获取所有涉及的诊断代码

        Returns:
            诊断代码列表
        """
        if self._catalog:
            return list(self._catalog.diagnosis_surgery_map.keys())
        return []
