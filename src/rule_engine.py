"""
医保规则引擎模块
基于医保目录硬性规则，检测病历中的硬性违规
"""

from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict

from .data_loader import MedicalRecord, MedicalRecordLoader
from .catalog_loader import (
    InsuranceCatalog, InsuranceCatalogLoader, Rule, BillingRestriction
)


@dataclass
class Violation:
    """违规记录"""
    rule_id: str
    rule_name: str
    severity: str
    penalty_type: str
    reason: str
    details: str
    field_name: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class RuleEngine:
    """医保规则引擎"""

    def __init__(self, catalog: InsuranceCatalog):
        """
        初始化规则引擎

        Args:
            catalog: 医保目录数据
        """
        self.catalog = catalog

    def check_all(self, record: MedicalRecord) -> List[Violation]:
        """
        执行全部规则检查

        Args:
            record: 病历记录

        Returns:
            违规列表
        """
        violations = []

        # 1. 检查必填字段
        violations.extend(self._check_required_fields(record))

        # 2. 检查诊断-手术匹配
        violations.extend(self._check_diagnosis_surgery_match(record))

        # 3. 检查手术-材料匹配
        violations.extend(self._check_surgery_material_match(record))

        # 4. 检查限定条件
        violations.extend(self._check_lab_requirements(record))
        violations.extend(self._check_billing_restrictions(record))
        violations.extend(self._check_nursing_level_requirements(record))
        violations.extend(self._check_anesthesia_matching(record))
        violations.extend(self._check_medication_requirements(record))

        return violations

    def _check_required_fields(self, record: MedicalRecord) -> List[Violation]:
        """检查必填字段是否完整"""
        violations = []
        required_field_rules = [
            ('main_diagnosis', '主诊断'),
            ('admission_date', '入院日期'),
            ('discharge_date', '出院日期'),
            ('department', '科室'),
        ]

        for field_name, field_display in required_field_rules:
            if not getattr(record, field_name, None):
                violations.append(Violation(
                    rule_id='RF001',
                    rule_name='必填字段检验',
                    severity='hard',
                    penalty_type='拒付',
                    reason=f'缺少{field_display}信息',
                    details=f'病历中缺少{field_display}',
                    field_name=field_name
                ))

        # 检查主诊断是否为空
        if record.main_diagnosis and not record.main_diagnosis.code:
            violations.append(Violation(
                rule_id='RF002',
                rule_name='主诊断代码检验',
                severity='hard',
                penalty_type='拒付',
                reason='主诊断代码为空',
                details='病历中主诊断代码为空',
                field_name='main_diagnosis.code'
            ))

        return violations

    def _check_diagnosis_surgery_match(self, record: MedicalRecord) -> List[Violation]:
        """检查诊断-手术匹配规则"""
        violations = []

        if not record.surgeries:
            return violations

        main_diag_code = record.main_diagnosis.code if record.main_diagnosis else ''
        if not main_diag_code:
            return violations

        # 获取该诊断的映射规则
        diag_map = self.catalog.diagnosis_surgery_map.get(main_diag_code)
        if not diag_map:
            return violations

        for surgery in record.surgeries:
            surgery_code = surgery.code

            # 检查是否在禁止列表中
            if diag_map.banned_surgeries and surgery_code in diag_map.banned_surgeries:
                violations.append(Violation(
                    rule_id='R001',
                    rule_name='诊断-手术匹配检验',
                    severity='hard',
                    penalty_type='拒付',
                    reason=f'诊断{main_diag_code}不允许进行手术{surgery_code}',
                    details=f'主诊断{main_diag_code}不允许进行{surgery.name}({surgery_code})',
                    field_name='surgeries'
                ))

            # 检查是否在允许列表中（如果有允许列表且不为空）
            if diag_map.allowed_surgeries and len(diag_map.allowed_surgeries) > 0:
                if surgery_code not in diag_map.allowed_surgeries:
                    violations.append(Violation(
                        rule_id='R002',
                        rule_name='诊断-手术匹配检验',
                        severity='soft',
                        penalty_type='扣分',
                        reason=f'诊断{main_diag_code}与手术{surgery_code}可能不匹配',
                        details=f'主诊断{main_diag_code}与{surgery.name}({surgery_code})可能不匹配',
                        field_name='surgeries'
                    ))

        return violations

    def _check_surgery_material_match(self, record: MedicalRecord) -> List[Violation]:
        """检查手术-材料匹配规则"""
        violations = []

        if not record.surgeries:
            return violations

        surgery_codes = [s.code for s in record.surgeries]
        billing_codes = [b.item_code for b in record.billing_records]

        # 检查每条规则中的材料限制
        for rule in self.catalog.rules:
            if rule.surgery_code and rule.material_code:
                if rule.surgery_code in surgery_codes:
                    # 查找对应的计费项目
                    material_count = 0
                    for billing in record.billing_records:
                        if billing.item_code == rule.material_code:
                            material_count += int(billing.quantity) if isinstance(billing.quantity, (int, float)) else 0

                    # 检查是否超出限制
                    if rule.max_quantity_per_surgery and material_count > rule.max_quantity_per_surgery:
                        violations.append(Violation(
                            rule_id=rule.rule_id,
                            rule_name=rule.rule_name,
                            severity=rule.severity or 'hard',
                            penalty_type=rule.penalty_type or '拒付',
                            reason=rule.reason or f'材料{rule.material_name}超出限制',
                            details=f'手术{rule.surgery_code}使用{rule.material_name}数量{material_count}，超过限制{rule.max_quantity_per_surgery}{rule.unit}',
                            field_name='billing_records'
                        ))

        # 检查计费限制表
        for billing in record.billing_records:
            restriction = self.catalog.billing_restrictions.get(billing.item_code)
            if restriction:
                # 检查是否需要配套手术
                if restriction.requires_surgery_code:
                    if restriction.requires_surgery_code not in surgery_codes:
                        violations.append(Violation(
                            rule_id='BR001',
                            rule_name='计费限定检验',
                            severity='hard',
                            penalty_type='拒付',
                            reason=restriction.standalone_reason or f'计费项目{billing.item_name}须配套手术方可计费',
                            details=f'{billing.item_name}({billing.item_code})须与特定手术配套使用',
                            field_name='billing_records'
                        ))

                # 检查是否需要诊断
                if restriction.requires_diagnosis_codes:
                    main_diag_code = record.main_diagnosis.code if record.main_diagnosis else ''
                    if main_diag_code not in restriction.requires_diagnosis_codes:
                        violations.append(Violation(
                            rule_id='BR002',
                            rule_name='计费限定检验',
                            severity='hard',
                            penalty_type='拒付',
                            reason=restriction.standalone_reason or f'计费项目{billing.item_name}须特定诊断方可计费',
                            details=f'{billing.item_name}({billing.item_code})须有特定诊断',
                            field_name='billing_records'
                        ))

        return violations

    def _check_lab_requirements(self, record: MedicalRecord) -> List[Violation]:
        """检查检验结果要求"""
        violations = []

        main_diag_code = record.main_diagnosis.code if record.main_diagnosis else ''
        if not main_diag_code:
            return violations

        lab_items = {lab.item: lab for lab in record.lab_results}

        for rule in self.catalog.rules:
            if rule.primary_diagnosis_codes and main_diag_code not in rule.primary_diagnosis_codes:
                continue

            # 检查必需的检验结果
            if rule.required_lab_results:
                for req_lab in rule.required_lab_results:
                    lab = lab_items.get(req_lab.item)
                    if not lab:
                        violations.append(Violation(
                            rule_id=rule.rule_id,
                            rule_name=rule.rule_name,
                            severity=rule.severity or 'hard',
                            penalty_type=rule.penalty_type or '拒付',
                            reason=rule.reason or f'缺少必需检验项目{req_lab.item}',
                            details=f'诊断{main_diag_code}需要进行{req_lab.item}检验（{req_lab.description}）',
                            field_name='lab_results'
                        ))
                    elif req_lab.condition and req_lab.condition not in lab.value:
                        # 检查条件是否满足
                        if '阳性' in req_lab.condition and '阳性' not in lab.flag:
                            violations.append(Violation(
                                rule_id=rule.rule_id,
                                rule_name=rule.rule_name,
                                severity=rule.severity or 'hard',
                                penalty_type=rule.penalty_type or '拒付',
                                reason=rule.reason or f'检验项目{req_lab.item}条件不满足',
                                details=f'{req_lab.item}结果为{lab.value}，不符合{req_lab.condition}的要求',
                                field_name='lab_results'
                            ))

        return violations

    def _check_billing_restrictions(self, record: MedicalRecord) -> List[Violation]:
        """检查计费限定规则"""
        violations = []

        main_diag_code = record.main_diagnosis.code if record.main_diagnosis else ''
        surgery_codes = [s.code for s in record.surgeries]

        for rule in self.catalog.rules:
            # 检查主诊断是否匹配
            if rule.primary_diagnosis_codes and main_diag_code not in rule.primary_diagnosis_codes:
                continue

            # 检查相关计费项目
            if rule.related_billing_codes:
                billing_codes = [b.item_code for b in record.billing_records]
                has_related_billing = any(bc in billing_codes for bc in rule.related_billing_codes)

                if has_related_billing:
                    # 检查主诊断是否包含糖尿病
                    has_diabetes = False
                    if main_diag_code and (main_diag_code.startswith('E10') or main_diag_code.startswith('E11') or main_diag_code.startswith('E14')):
                        has_diabetes = True

                    # 检查次要诊断是否包含糖尿病
                    if not has_diabetes:
                        for sec_diag in record.secondary_diagnoses:
                            if sec_diag.code and (sec_diag.code.startswith('E10') or sec_diag.code.startswith('E11') or sec_diag.code.startswith('E14')):
                                has_diabetes = True
                                break

                    if not has_diabetes:
                        violations.append(Violation(
                            rule_id=rule.rule_id,
                            rule_name=rule.rule_name,
                            severity=rule.severity or 'soft',
                            penalty_type=rule.penalty_type or '扣分',
                            reason=rule.reason or '糖尿病计费项目但主诊断无糖尿病',
                            details=f'存在糖尿病相关计费项目，但主次诊断中均无糖尿病诊断',
                            field_name='billing_records'
                        ))

        return violations

    def _check_nursing_level_requirements(self, record: MedicalRecord) -> List[Violation]:
        """检查护理级别要求"""
        violations = []

        for rule in self.catalog.rules:
            if rule.nursing_level and rule.nursing_level == '1':
                # 一级护理需要病情危重依据
                billing_codes = [b.item_code for b in record.billing_records]
                if rule.billing_code and rule.billing_code in billing_codes:
                    # 检查病程记录是否包含关键词
                    has_critical_note = False
                    if rule.required_note_keywords:
                        for note in record.progress_notes:
                            for keyword in rule.required_note_keywords:
                                if keyword in note.content:
                                    has_critical_note = True
                                    break
                            if has_critical_note:
                                break

                    if not has_critical_note:
                        violations.append(Violation(
                            rule_id=rule.rule_id,
                            rule_name=rule.rule_name,
                            severity=rule.severity or 'soft',
                            penalty_type=rule.penalty_type or '扣分',
                            reason=rule.reason or '一级护理缺乏病情危重依据',
                            details=f'计费一级护理但病程记录中未找到{rule.required_note_keywords}等关键词',
                            field_name='progress_notes'
                        ))

                    # 检查每日病程记录长度
                    if rule.min_daily_note_length:
                        for note in record.progress_notes:
                            if note.type in ['病程记录', '日常病程'] and len(note.content) < rule.min_daily_note_length:
                                violations.append(Violation(
                                    rule_id=rule.rule_id,
                                    rule_name=rule.rule_name,
                                    severity=rule.severity or 'soft',
                                    penalty_type=rule.penalty_type or '扣分',
                                    reason=rule.reason or '病程记录内容过短',
                                    details=f'病程记录内容仅{len(note.content)}字，少于要求的{rule.min_daily_note_length}字',
                                    field_name='progress_notes'
                                ))

        return violations

    def _check_anesthesia_matching(self, record: MedicalRecord) -> List[Violation]:
        """检查麻醉方式匹配"""
        violations = []

        surgery_codes = [s.code for s in record.surgeries]

        for rule in self.catalog.rules:
            if rule.allowed_surgery_codes:
                # 检查是否对应该规则
                applicable = False
                for surgery_code in surgery_codes:
                    if surgery_code in rule.allowed_surgery_codes:
                        applicable = True
                        break

                if not applicable:
                    continue

                # 查找对应的麻醉监测计费
                for billing in record.billing_records:
                    if billing.item_code == rule.billing_code:
                        # 需要全麻，但病程记录中没有全麻相关记录
                        has_general_anesthesia = False
                        for note in record.progress_notes:
                            if '全麻' in note.content or '全身麻醉' in note.content:
                                has_general_anesthesia = True
                                break

                        if not has_general_anesthesia:
                            violations.append(Violation(
                                rule_id=rule.rule_id,
                                rule_name=rule.rule_name,
                                severity=rule.severity or 'hard',
                                penalty_type=rule.penalty_type or '拒付',
                                reason=rule.reason or '全麻监测计费但手术麻醉方式不符',
                                details=f'计费{rule.billing_name}但未在病程记录中找到全麻相关记录',
                                field_name='billing_records'
                            ))

        return violations

    def _check_medication_requirements(self, record: MedicalRecord) -> List[Violation]:
        """检查用药要求"""
        violations = []

        for rule in self.catalog.rules:
            if rule.medication_category == '抗菌药物':
                # 查找抗菌药物使用
                has_antibiotic = False
                for med in record.medications:
                    if '抗菌' in med.name or '霉素' in med.name or '头孢' in med.name or '青霉素' in med.name:
                        has_antibiotic = True

                        # 检查是否有感染相关记录
                        has_infection_note = False
                        if rule.required_note_keywords:
                            for note in record.progress_notes:
                                for keyword in rule.required_note_keywords:
                                    if keyword in note.content:
                                        has_infection_note = True
                                        break
                                if has_infection_note:
                                    break

                        if not has_infection_note:
                            violations.append(Violation(
                                rule_id=rule.rule_id,
                                rule_name=rule.rule_name,
                                severity=rule.severity or 'soft',
                                penalty_type=rule.penalty_type or '扣分',
                                reason=rule.reason or '抗菌药物使用缺乏感染依据',
                                details=f'使用{med.name}但病程记录中未找到感染相关描述',
                                field_name='medications'
                            ))

        return violations

    def get_hard_violations(self, record: MedicalRecord) -> List[Violation]:
        """
        获取硬性违规（severity='hard'）

        Args:
            record: 病历记录

        Returns:
            硬性违规列表
        """
        all_violations = self.check_all(record)
        return [v for v in all_violations if v.severity == 'hard']

    def get_soft_violations(self, record: MedicalRecord) -> List[Violation]:
        """
        获取软性违规（severity='soft'）

        Args:
            record: 病历记录

        Returns:
            软性违规列表
        """
        all_violations = self.check_all(record)
        return [v for v in all_violations if v.severity == 'soft']

    def summarize_violations(self, violations: List[Violation]) -> Dict[str, Any]:
        """
        生成违规摘要

        Args:
            violations: 违规列表

        Returns:
            摘要字典
        """
        hard_count = len([v for v in violations if v.severity == 'hard'])
        soft_count = len([v for v in violations if v.severity == 'soft'])

        by_penalty = {}
        for v in violations:
            penalty = v.penalty_type
            if penalty not in by_penalty:
                by_penalty[penalty] = 0
            by_penalty[penalty] += 1

        return {
            'total': len(violations),
            'hard': hard_count,
            'soft': soft_count,
            'by_penalty': by_penalty
        }
