"""
报告生成器模块
使用Jinja2渲染HTML报告
"""

import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .data_loader import MedicalRecord, MedicalRecordLoader
from .rule_engine import Violation
from .llm_predictor import RiskLabel


class ReportGenerator:
    """HTML报告生成器"""

    def __init__(self, template_dir: Optional[str] = None):
        """
        初始化报告生成器

        Args:
            template_dir: 模板目录路径，默认为项目根目录下的 templates/
        """
        if template_dir is None:
            # 默认使用项目目录下的 templates
            current_dir = Path(__file__).parent.parent
            template_dir = current_dir / "templates"
        else:
            template_dir = Path(template_dir)

        self.template_dir = template_dir

        # 初始化Jinja2环境
        self.env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=select_autoescape(['html', 'xml'])
        )

    def _calculate_total_billing(self, record: MedicalRecord) -> float:
        """计算计费总额"""
        if not record.billing_records:
            return 0.0
        return sum(b.amount for b in record.billing_records)

    def _calculate_stay_days(self, record: MedicalRecord) -> int:
        """计算住院天数"""
        try:
            from datetime import datetime
            if record.admission_date and record.discharge_date:
                admission = datetime.strptime(record.admission_date, '%Y-%m-%d')
                discharge = datetime.strptime(record.discharge_date, '%Y-%m-%d')
                return (discharge - admission).days + 1
        except Exception:
            pass
        return 0

    def _count_risks_by_severity(self, risk_labels: List[RiskLabel]) -> Dict[str, int]:
        """统计风险标签按严重程度分布"""
        counts = {
            'high': 0,
            'medium': 0,
            'low': 0,
            'info': 0
        }
        for label in risk_labels:
            severity = label.severity.lower() if label.severity else 'info'
            if severity in counts:
                counts[severity] += 1
            else:
                counts['info'] += 1
        return counts

    def _prepare_template_context(
        self,
        record: MedicalRecord,
        hard_violations: List[Violation],
        soft_violations: List[Violation],
        risk_labels: List[RiskLabel]
    ) -> Dict[str, Any]:
        """
        准备模板渲染上下文

        Args:
            record: 病历记录
            hard_violations: 硬性违规列表
            soft_violations: 软性违规列表
            risk_labels: LLM风险标签列表

        Returns:
            模板上下文字典
        """
        # 计算总风险数
        total_risks = len(hard_violations) + len(soft_violations) + len(risk_labels)

        # 统计各严重程度风险
        risk_by_severity = self._count_risks_by_severity(risk_labels)

        # 计算住院天数
        stay_days = self._calculate_stay_days(record)

        # 构建上下文
        context = {
            'record_id': record.record_id if record else 'Unknown',
            'generate_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'medical_record': record,
            'total_billing': self._calculate_total_billing(record),
            'total_risks': total_risks,
            'risk_by_severity': risk_by_severity,
            'hard_violations': hard_violations,
            'soft_violations': soft_violations,
            'risk_labels': risk_labels
        }

        # 如果有record且没有stay_days属性，手动添加
        if record and hasattr(record, 'admission_date') and hasattr(record, 'discharge_date'):
            if stay_days > 0:
                # 创建一个包装对象以添加stay_days属性
                class RecordWithStayDays:
                    def __init__(self, original_record, stay_days):
                        self._record = original_record
                        self._stay_days = stay_days

                    def __getattr__(self, name):
                        if name == 'stay_days':
                            return self._stay_days
                        return getattr(self._record, name)

                context['medical_record'] = RecordWithStayDays(record, stay_days)

        return context

    def render_to_html(
        self,
        record: MedicalRecord,
        hard_violations: List[Violation],
        soft_violations: List[Violation],
        risk_labels: List[RiskLabel],
        template_name: str = "report.html.j2"
    ) -> str:
        """
        渲染HTML报告

        Args:
            record: 病历记录
            hard_violations: 硬性违规列表
            soft_violations: 软性违规列表
            risk_labels: LLM风险标签列表
            template_name: 模板文件名

        Returns:
            渲染后的HTML字符串
        """
        # 获取模板
        template = self.env.get_template(template_name)

        # 准备上下文
        context = self._prepare_template_context(
            record, hard_violations, soft_violations, risk_labels
        )

        # 渲染
        return template.render(**context)

    def save_to_file(
        self,
        record: MedicalRecord,
        hard_violations: List[Violation],
        soft_violations: List[Violation],
        risk_labels: List[RiskLabel],
        output_path: str,
        template_name: str = "report.html.j2"
    ) -> None:
        """
        渲染并保存HTML报告到文件

        Args:
            record: 病历记录
            hard_violations: 硬性违规列表
            soft_violations: 软性违规列表
            risk_labels: LLM风险标签列表
            output_path: 输出文件路径
            template_name: 模板文件名
        """
        # 渲染HTML
        html_content = self.render_to_html(
            record, hard_violations, soft_violations, risk_labels, template_name
        )

        # 确保输出目录存在
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        # 写入文件
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html_content)

    def render_summary_html(
        self,
        records: List[MedicalRecord],
        all_violations: Dict[str, List[Violation]],
        all_risk_labels: Dict[str, List[RiskLabel]]
    ) -> str:
        """
        渲染汇总报告（可选功能）

        Args:
            records: 病历记录列表
            all_violations: 每条记录的违规字典 {record_id: [violations]}
            all_risk_labels: 每条记录的风险标签字典 {record_id: [risk_labels]}

        Returns:
            渲染后的HTML字符串
        """
        # 统计汇总信息
        total_records = len(records)
        total_hard_violations = sum(
            len([v for v in violations if v.severity == 'hard'])
            for violations in all_violations.values()
        )
        total_soft_violations = sum(
            len([v for v in violations if v.severity == 'soft'])
            for violations in all_violations.values()
        )
        total_llm_risks = sum(len(labels) for labels in all_risk_labels.values())

        summary_context = {
            'total_records': total_records,
            'total_hard_violations': total_hard_violations,
            'total_soft_violations': total_soft_violations,
            'total_llm_risks': total_llm_risks,
            'generate_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }

        # 简单的汇总模板
        template_str = """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>医保审核汇总报告</title>
            <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        </head>
        <body>
            <div class="container mt-5">
                <h1>医保审核汇总报告</h1>
                <p>生成时间: {{ generate_time }}</p>
                <div class="row mt-4">
                    <div class="col-md-3">
                        <div class="card">
                            <div class="card-body">
                                <h5 class="card-title">{{ total_records }}</h5>
                                <p class="card-text">病历总数</p>
                            </div>
                        </div>
                    </div>
                    <div class="col-md-3">
                        <div class="card text-white bg-danger">
                            <div class="card-body">
                                <h5 class="card-title">{{ total_hard_violations }}</h5>
                                <p class="card-text">硬性违规</p>
                            </div>
                        </div>
                    </div>
                    <div class="col-md-3">
                        <div class="card text-white bg-warning">
                            <div class="card-body">
                                <h5 class="card-title">{{ total_soft_violations }}</h5>
                                <p class="card-text">软性违规</p>
                            </div>
                        </div>
                    </div>
                    <div class="col-md-3">
                        <div class="card text-white bg-info">
                            <div class="card-body">
                                <h5 class="card-title">{{ total_llm_risks }}</h5>
                                <p class="card-text">LLM风险标签</p>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </body>
        </html>
        """

        from jinja2 import Template
        template = Template(template_str)
        return template.render(**summary_context)