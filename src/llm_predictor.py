"""
LLM风险预测模块
使用LLM模拟医保审核人员视角，识别病历中的疑似违规点
"""

import json
import re
import os
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict

from .data_loader import MedicalRecord, MedicalRecordLoader
from .rule_engine import Violation


@dataclass
class RiskLabel:
    """风险标签"""
    tag: str
    severity: str
    reason: str
    suggestion: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class PromptBuilder:
    """Prompt构建器"""

    # 系统Prompt - 医保审核视角
    SYSTEM_PROMPT = """你是一名资深的医保审核专家，具有丰富的临床知识和医保政策经验。你的职责是协助医院在医保飞检前进行自查整改。

审核原则：
1. 以医保政策为依据，客观公正地分析病历中的潜在风险
2. 关注诊断与治疗的一致性、收费与操作的匹配性
3. 识别可能的过度医疗、分解计费、串换项目等问题
4. 对于疑似问题，提供可操作的整改建议

输出要求：
- 严格遵循输出格式
- 理由说明需引用具体病历内容
- 建议需具有可操作性，便于整改落地

注意：本分析仅供参考，最终认定以医保主管部门为准。"""

    # Few-shot 示例 - 正常病历
    NORMAL_EXAMPLE = {
        "record_text": """主诊断: 急性下壁心肌梗死(I21.400)
次要诊断: 2型糖尿病(E11.900), 高血压病2级(I10.x00)
手术操作: 冠状动脉支架置入术(36.0701, 2024-03-16)
病程记录: [2024-03-15]入院记录-患者因'胸闷、胸痛2小时'入院。入院后完善心电图示II、III、aVF导联ST段弓背向上抬高，心肌酶谱CK-MB、cTnT明显升高。诊断：急性下壁心肌梗死。给予抗血小板聚集、抗凝、扩冠等治疗。| [2024-03-16]病程记录-今日行冠状动脉造影示右冠近段完全闭塞，成功置入支架1枚。术后患者胸痛缓解，生命体征平稳。继续抗血小板聚集治疗。| [2024-03-18]病程记录-患者一般状态可，无胸闷胸痛等不适。心电图示抬高的ST段基本回落。拟近期出院。
计费总金额: 11080元, 项目数: 6
用药: 阿司匹林肠溶片、硫酸氢氯吡格雷片、低分子肝素钠注射液、硝酸甘油注射液
检验: cTnT升高(0.89 ng/mL), CK-MB升高(68 U/L), BNP升高(450 pg/mL)
出院: 治愈, 医保支付8864元, 个人支付2216元""",
        "output": json.dumps([
            {
                "tag": "诊断与手术匹配",
                "severity": "info",
                "reason": "主诊断急性下壁心肌梗死与冠状动脉支架置入术匹配，有明确的心电图和心肌酶支持",
                "suggestion": "继续保持规范的诊疗流程"
            }
        ], ensure_ascii=False)
    }

    # Few-shot 示例 - 风险病历(糖尿病计费问题)
    RISK_EXAMPLE_1 = {
        "record_text": """主诊断: 骨质疏松伴病理性骨折(M80.991)
次要诊断: 低钙血症(E83.301), 2型糖尿病(E11.900)
手术操作: 椎体成形术(78.5901, 2024-03-07)
病程记录: [2024-03-05]入院记录-患者因'腰背部疼痛活动受限3天'入院。MRI示胸12椎体压缩性骨折，骨密度检查示重度骨质疏松。诊断：骨质疏松伴病理性骨折。| [2024-03-07]病程记录-今日在局麻下行胸12椎体成形术，手术顺利，术后患者腰背部疼痛明显缓解。
计费总金额: 14990元, 项目数: 5
用药: 骨肽注射液、碳酸钙D3片、阿法骨化醇软胶囊
检验: 血钙降低(1.85 mmol/L), 骨密度T值-3.8
风险标记: 骨水泥材料数量与手术操作不匹配""",
        "output": json.dumps([
            {
                "tag": "材料与手术不匹配",
                "severity": "high",
                "reason": "病历标注'骨水泥材料数量与手术操作不匹配'，椎体成形术使用2个骨水泥填充材料，可能存在材料计费异常",
                "suggestion": "核对手术记录中骨水泥实际使用量与计费数量是否一致，如有错误须更正"
            },
            {
                "tag": "糖尿病相关计费",
                "severity": "medium",
                "reason": "存在2型糖尿病诊断，需确认相关计费项目是否有糖尿病依据",
                "suggestion": "检查计费项目中是否存在糖尿病相关药品或耗材，确认收费合理性"
            }
        ], ensure_ascii=False)
    }

    # Few-shot 示例 - 风险病历(护理级别问题)
    RISK_EXAMPLE_2 = {
        "record_text": """主诊断: 急性脑梗死(I63.901)
次要诊断: 高血压病3级(I10.x00), 2型糖尿病(E11.900), 糖尿病性周围神经病变(E14.900)
手术操作: 无
病程记录: [2024-03-08]入院记录-患者因'右侧肢体无力伴言语不清2小时'入院。头颅CT示左侧基底节区脑梗死。诊断：急性脑梗死。给予溶栓、抗血小板聚集、改善循环等治疗。| [2024-03-08]溶栓记录-发病2.5小时，符合溶栓时间窗，给予阿替普酶0.9mg/kg溶栓治疗。| [2024-03-15]病程记录-患者右侧肢体肌力恢复至4级，言语较前清晰。继续康复治疗。
计费总金额: 8790元, 项目数: 6
用药: 阿替普酶、阿司匹林肠溶片、硫酸氢氯吡格雷片、丁苯酞软胶囊
护理: 一级护理5天, 二级护理7天
风险标记: 糖尿病诊断数量与计费项目不符""",
        "output": json.dumps([
            {
                "tag": "糖尿病计费异常",
                "severity": "high",
                "reason": "病历标注'糖尿病诊断数量与计费项目不符'，存在多个糖尿病相关诊断，需核查相关计费项目是否有对应适应症",
                "suggestion": "梳理所有糖尿病相关药品和检查，确认与糖尿病及其并发症的关联性，必要时提供说明"
            },
            {
                "tag": "护理级别记录",
                "severity": "low",
                "reason": "急性脑梗死溶栓治疗后早期可给予一级护理，但需确认病程记录是否体现护理级别变更依据",
                "suggestion": "检查一级护理计费期间是否有'病情危重'或'需严密监测'等护理记录"
            }
        ], ensure_ascii=False)
    }

    def __init__(self):
        """初始化Prompt构建器"""
        self.few_shot_examples = [self.NORMAL_EXAMPLE, self.RISK_EXAMPLE_1, self.RISK_EXAMPLE_2]

    def build_system_prompt(self) -> str:
        """获取系统Prompt"""
        return self.SYSTEM_PROMPT

    def build_few_shot_prompt(self) -> str:
        """构建Few-shot示例Prompt"""
        prompt_parts = []

        for i, example in enumerate(self.few_shot_examples, 1):
            prompt_parts.append(f"\n\n### 示例{i}")
            prompt_parts.append(f"【病历信息】\n{example['record_text']}")
            prompt_parts.append(f"\n【风险标签输出】\n{example['output']}")

        return "".join(prompt_parts)

    def format_medical_record(self, record: MedicalRecord) -> str:
        """
        将病历记录格式化为文本

        Args:
            record: 病历记录

        Returns:
            格式化的病历文本
        """
        parts = []

        # 主诊断
        if record.main_diagnosis:
            parts.append(f"主诊断: {record.main_diagnosis.name}({record.main_diagnosis.code})")

        # 次要诊断
        if record.secondary_diagnoses:
            sec_diags = []
            for d in record.secondary_diagnoses:
                if d.code and d.name:
                    sec_diags.append(f"{d.name}({d.code})")
            if sec_diags:
                parts.append(f"次要诊断: {', '.join(sec_diags)}")

        # 手术操作
        if record.surgeries:
            surgeries = []
            for s in record.surgeries:
                surgeries.append(f"{s.name}({s.code}, {s.date})")
            parts.append(f"手术操作: {', '.join(surgeries)}")
        else:
            parts.append("手术操作: 无")

        # 病程记录
        if record.progress_notes:
            notes = []
            for n in record.progress_notes[:5]:  # 限制最多5条
                notes.append(f"[{n.date}]{n.content[:100]}...")
            parts.append(f"病程记录: {'| '.join(notes)}")

        # 计费汇总
        total = sum(b.amount for b in record.billing_records)
        parts.append(f"计费总金额: {total}元, 项目数: {len(record.billing_records)}")

        # 用药
        if record.medications:
            meds = [m.name for m in record.medications]
            parts.append(f"用药: {', '.join(meds)}")

        # 检验
        if record.lab_results:
            abnormal_labs = []
            for lab in record.lab_results:
                if lab.flag and lab.flag != '正常':
                    abnormal_labs.append(f"{lab.item}{lab.flag}({lab.value})")
                else:
                    abnormal_labs.append(f"{lab.item}({lab.value})")
            parts.append(f"检验: {', '.join(abnormal_labs[:5])}")  # 限制最多5条

        # 出院信息
        if record.discharge_summary:
            parts.append(f"出院: {record.discharge_summary.outcome}, "
                        f"医保支付{record.discharge_summary.insurance_payment}元, "
                        f"个人支付{record.discharge_summary.patient_payment}元")

        # 风险标记
        if record.risk_flags:
            parts.append(f"风险标记: {', '.join(record.risk_flags)}")

        return '\n'.join(parts)

    def build_user_prompt(self, record: MedicalRecord, hard_violations: List[Violation] = None) -> str:
        """
        构建用户Prompt

        Args:
            record: 病历记录
            hard_violations: 硬性违规列表（来自规则引擎）

        Returns:
            用户Prompt
        """
        record_text = self.format_medical_record(record)

        prompt_parts = []

        # 任务说明
        prompt_parts.append("请分析以下病历，从医保审核视角识别潜在的违规风险点。")

        # 硬性违规提示（如有）
        if hard_violations and len(hard_violations) > 0:
            prompt_parts.append("\n【规则引擎已检测到的硬性违规】")
            for v in hard_violations[:5]:  # 限制最多5条
                prompt_parts.append(f"- {v.rule_name}: {v.reason}")

        # 病历信息
        prompt_parts.append("\n【待分析病历信息】")
        prompt_parts.append(record_text)

        # 输出格式说明
        prompt_parts.append("""
【输出要求】
请以JSON数组格式输出风险标签，数组中每个元素包含：
- tag: 风险标签名称（简洁明了）
- severity: 严重程度（high/medium/low/info）
- reason: 风险理由（说明依据和具体问题）
- suggestion: 整改建议（如有）

如果未发现问题，请输出空数组[]。

风险标签类型参考：
- 诊断与手术/操作不匹配
- 收费与操作不符
- 分解计费
- 串换项目
- 过度医疗
- 限定条件不满足
- 护理级别异常
- 用药适应症不符
- 检验/检查不合理
- 病历记录不规范""")

        return '\n'.join(prompt_parts)

    def build_full_prompt(self, record: MedicalRecord, hard_violations: List[Violation] = None) -> Dict[str, str]:
        """
        构建完整的对话Prompt

        Args:
            record: 病历记录
            hard_violations: 硬性违规列表

        Returns:
            包含system和user消息的字典
        """
        return {
            "system": self.build_system_prompt() + self.build_few_shot_prompt(),
            "user": self.build_user_prompt(record, hard_violations)
        }


class LLMRiskPredictor:
    """LLM风险预测器"""

    def __init__(self, api_base: str = None, api_key: str = None, model: str = "gpt-3.5-turbo"):
        """
        初始化LLM风险预测器

        Args:
            api_base: API基础URL
            api_key: API密钥
            model: 模型名称
        """
        self.api_base = api_base or os.environ.get("OPENAI_API_BASE", "https://api.openai.com/v1")
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.model = model
        self.prompt_builder = PromptBuilder()

    def call_llm_api(self, messages: List[Dict[str, str]], max_retries: int = 3) -> Optional[str]:
        """
        调用LLM API

        Args:
            messages: 消息列表
            max_retries: 最大重试次数

        Returns:
            API响应文本或None
        """
        import urllib.request
        import urllib.error

        url = f"{self.api_base.rstrip('/')}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.3
        }

        for attempt in range(max_retries):
            try:
                data = json.dumps(payload).encode('utf-8')
                req = urllib.request.Request(url, data=data, headers=headers, method='POST')
                req.add_header('Content-Type', 'application/json')

                with urllib.request.urlopen(req, timeout=30) as response:
                    result = json.loads(response.read().decode('utf-8'))
                    if 'choices' in result and len(result['choices']) > 0:
                        return result['choices'][0]['message']['content']
            except urllib.error.HTTPError as e:
                print(f"API调用HTTP错误 (尝试 {attempt + 1}/{max_retries}): {e.code} - {e.reason}")
                if attempt == max_retries - 1:
                    print(f"API调用失败，已达到最大重试次数")
                    return None
            except urllib.error.URLError as e:
                print(f"API调用网络错误 (尝试 {attempt + 1}/{max_retries}): {e.reason}")
                if attempt == max_retries - 1:
                    print(f"API调用失败，已达到最大重试次数")
                    return None
            except Exception as e:
                print(f"API调用未知错误 (尝试 {attempt + 1}/{max_retries}): {e}")
                if attempt == max_retries - 1:
                    print(f"API调用失败，已达到最大重试次数")
                    return None

        return None

    def parse_json_response(self, response: str) -> List[RiskLabel]:
        """
        解析JSON格式的响应

        Args:
            response: API响应文本

        Returns:
            风险标签列表
        """
        try:
            # 尝试提取JSON数组
            json_match = re.search(r'\[.*\]', response, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
                if isinstance(data, list):
                    labels = []
                    for item in data:
                        if isinstance(item, dict) and 'tag' in item:
                            labels.append(RiskLabel(
                                tag=item.get('tag', ''),
                                severity=item.get('severity', 'info'),
                                reason=item.get('reason', ''),
                                suggestion=item.get('suggestion')
                            ))
                    return labels
        except json.JSONDecodeError as e:
            print(f"JSON解析错误: {e}")
        return []

    def parse_text_response(self, response: str) -> List[RiskLabel]:
        """
        解析自然语言格式的响应（使用正则提取）

        Args:
            response: API响应文本

        Returns:
            风险标签列表
        """
        labels = []

        # 匹配常见的标签格式
        patterns = [
            # 格式: **标签名** 或 ## 标签名
            r'\*\*(.+?)\*\*.*?(?:严重程度|severity)[:：]\s*(high|medium|low|info)',
            # 格式: - 标签名: 说明
            r'[-*]\s*(.+?风险[-\s].+?)[:：]\s*(.+?)(?=\n[-*]|\n\n|$)',
        ]

        for pattern in patterns:
            matches = re.finditer(pattern, response, re.IGNORECASE | re.DOTALL)
            for match in matches:
                if len(match.groups()) >= 2:
                    tag = match.group(1).strip()
                    reason = match.group(2).strip()

                    # 推断严重程度
                    severity = 'info'
                    if any(kw in reason for kw in ['严重', '重大', '违规', '错误']):
                        severity = 'high'
                    elif any(kw in reason for kw in ['可疑', '可能', '异常']):
                        severity = 'medium'
                    elif any(kw in reason for kw in ['注意', '建议', '优化']):
                        severity = 'low'

                    labels.append(RiskLabel(
                        tag=tag,
                        severity=severity,
                        reason=reason,
                        suggestion=None
                    ))

        # 去重
        seen = set()
        unique_labels = []
        for label in labels:
            key = (label.tag, label.severity)
            if key not in seen:
                seen.add(key)
                unique_labels.append(label)

        return unique_labels

    def predict(self, record: MedicalRecord, hard_violations: List[Violation] = None) -> List[RiskLabel]:
        """
        预测风险标签

        Args:
            record: 病历记录
            hard_violations: 硬性违规列表

        Returns:
            风险标签列表
        """
        # 构建Prompt
        prompt = self.prompt_builder.build_full_prompt(record, hard_violations)

        messages = [
            {"role": "system", "content": prompt["system"]},
            {"role": "user", "content": prompt["user"]}
        ]

        # 调用API
        response = self.call_llm_api(messages)

        if response is None:
            print("警告: LLM API调用失败，返回空风险列表")
            return []

        # 解析响应
        labels = self.parse_json_response(response)

        # 如果JSON解析失败，尝试文本解析
        if not labels:
            labels = self.parse_text_response(response)

        return labels

    def predict_with_mock(self, record: MedicalRecord, hard_violations: List[Violation] = None, mock_response: str = None) -> List[RiskLabel]:
        """
        使用Mock响应预测（用于测试）

        Args:
            record: 病历记录
            hard_violations: 硬性违规列表
            mock_response: Mock响应文本

        Returns:
            风险标签列表
        """
        if mock_response is None:
            # 生成默认mock响应
            mock_response = json.dumps([
                {
                    "tag": "诊断与手术匹配",
                    "severity": "info",
                    "reason": "Mock测试：主诊断与手术操作匹配",
                    "suggestion": "无需整改"
                }
            ], ensure_ascii=False)

        return self.parse_json_response(mock_response)
