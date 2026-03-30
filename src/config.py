"""
配置管理模块
负责加载、验证和管理应用程序配置
"""

import os
from pathlib import Path
from typing import Dict, Any, Optional, List
import yaml


class Config:
    """配置类"""

    DEFAULT_CONFIG_PATH = "config.yaml"

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化配置

        Args:
            config_path: 配置文件路径，默认使用 config.yaml
        """
        self.config_path = config_path or self.DEFAULT_CONFIG_PATH
        self._config: Dict[str, Any] = {}
        self._loaded = False

        # LLM 配置
        self.llm_api_base: str = "https://api.openai.com/v1"
        self.llm_model: str = "gpt-3.5-turbo"
        self.llm_api_key: str = ""
        self.llm_timeout: int = 30
        self.llm_max_retries: int = 3
        self.llm_temperature: float = 0.3

        # 规则引擎配置
        self.rule_engine_enabled: bool = True
        self.check_required_fields: bool = True
        self.check_diagnosis_surgery_match: bool = True
        self.check_restrictions: bool = True
        self.check_billing_rules: bool = True

        # LLM 预测配置
        self.llm_prediction_enabled: bool = True
        self.use_few_shot: bool = True
        self.max_labels: int = 10
        self.skip_hard_violations_from_llm: bool = False

        # 报告配置
        self.report_format: str = "html"
        self.report_output_dir: str = "reports"
        self.report_show_summary: bool = True
        self.report_file_prefix: str = "report"
        self.report_include_suggestions: bool = True

        # 日志配置
        self.log_level: str = "INFO"
        self.log_file_enabled: bool = False
        self.log_file_path: str = "logs/app.log"

        # 批处理配置
        self.batch_concurrency: int = 1
        self.batch_show_progress: bool = True
        self.batch_continue_on_error: bool = True

    def load(self, config_path: Optional[str] = None) -> 'Config':
        """
        加载配置文件

        Args:
            config_path: 配置文件路径

        Returns:
            self
        """
        if config_path:
            self.config_path = config_path

        config_file = Path(self.config_path)
        if not config_file.exists():
            # 如果配置文件不存在，使用默认配置
            self._loaded = True
            self._apply_defaults()
            return self

        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                self._config = yaml.safe_load(f) or {}
            self._loaded = True
            self._apply_config()
        except yaml.YAMLError as e:
            print(f"警告: 配置文件解析失败 ({e})，使用默认配置")
            self._apply_defaults()
        except Exception as e:
            print(f"警告: 配置文件加载失败 ({e})，使用默认配置")
            self._apply_defaults()

        return self

    def _apply_defaults(self) -> None:
        """应用默认配置值"""
        # 默认值已经在 __init__ 中设置
        pass

    def _apply_config(self) -> None:
        """应用从配置文件加载的值"""
        # LLM 配置
        llm = self._config.get('llm', {})
        self.llm_api_base = llm.get('api_base', self.llm_api_base)
        self.llm_model = llm.get('model', self.llm_model)
        self.llm_timeout = llm.get('timeout', self.llm_timeout)
        self.llm_max_retries = llm.get('max_retries', self.llm_max_retries)
        self.llm_temperature = llm.get('temperature', self.llm_temperature)

        # 从环境变量覆盖 API 密钥
        self.llm_api_key = os.environ.get('OPENAI_API_KEY', '')
        if 'api_key' in llm and llm['api_key']:
            self.llm_api_key = llm['api_key']

        # 规则引擎配置
        rule_engine = self._config.get('rule_engine', {})
        self.rule_engine_enabled = rule_engine.get('enabled', self.rule_engine_enabled)
        self.check_required_fields = rule_engine.get('check_required_fields', self.check_required_fields)
        self.check_diagnosis_surgery_match = rule_engine.get('check_diagnosis_surgery_match', self.check_diagnosis_surgery_match)
        self.check_restrictions = rule_engine.get('check_restrictions', self.check_restrictions)
        self.check_billing_rules = rule_engine.get('check_billing_rules', self.check_billing_rules)

        # LLM 预测配置
        llm_prediction = self._config.get('llm_prediction', {})
        self.llm_prediction_enabled = llm_prediction.get('enabled', self.llm_prediction_enabled)
        self.use_few_shot = llm_prediction.get('use_few_shot', self.use_few_shot)
        self.max_labels = llm_prediction.get('max_labels', self.max_labels)
        self.skip_hard_violations_from_llm = llm_prediction.get('skip_hard_violations_from_llm', self.skip_hard_violations_from_llm)

        # 报告配置
        report = self._config.get('report', {})
        self.report_format = report.get('format', self.report_format)
        self.report_output_dir = report.get('output_dir', self.report_output_dir)
        self.report_show_summary = report.get('show_summary', self.report_show_summary)
        self.report_file_prefix = report.get('file_prefix', self.report_file_prefix)
        self.report_include_suggestions = report.get('include_suggestions', self.report_include_suggestions)

        # 日志配置
        logging_cfg = self._config.get('logging', {})
        self.log_level = logging_cfg.get('level', self.log_level)
        self.log_file_enabled = logging_cfg.get('file_enabled', self.log_file_enabled)
        self.log_file_path = logging_cfg.get('file_path', self.log_file_path)

        # 批处理配置
        batch = self._config.get('batch', {})
        self.batch_concurrency = batch.get('concurrency', self.batch_concurrency)
        self.batch_show_progress = batch.get('show_progress', self.batch_show_progress)
        self.batch_continue_on_error = batch.get('continue_on_error', self.batch_continue_on_error)

    def validate(self) -> List[str]:
        """
        验证配置有效性

        Returns:
            错误列表，空列表表示配置有效
        """
        errors = []

        # 验证 LLM 配置
        if not self.llm_api_base:
            errors.append("LLM API Base URL 不能为空")

        if self.llm_timeout <= 0:
            errors.append("LLM 超时时间必须大于 0")

        if self.llm_max_retries < 0:
            errors.append("LLM 最大重试次数不能为负数")

        if self.llm_temperature < 0 or self.llm_temperature > 2:
            errors.append("LLM Temperature 必须在 0-2 之间")

        # 验证规则引擎配置
        if self.max_labels <= 0:
            errors.append("最大标签数必须大于 0")

        # 验证日志级别
        valid_log_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR']
        if self.log_level not in valid_log_levels:
            errors.append(f"日志级别必须是 {valid_log_levels} 之一")

        # 验证批处理配置
        if self.batch_concurrency <= 0:
            errors.append("批处理并发数必须大于 0")

        return errors

    def get_llm_config(self) -> Dict[str, Any]:
        """
        获取 LLM 配置字典

        Returns:
            LLM 配置字典
        """
        return {
            'api_base': self.llm_api_base,
            'api_key': self.llm_api_key,
            'model': self.llm_model,
            'timeout': self.llm_timeout,
            'max_retries': self.llm_max_retries,
            'temperature': self.llm_temperature
        }

    def get_rule_engine_config(self) -> Dict[str, bool]:
        """
        获取规则引擎配置字典

        Returns:
            规则引擎配置字典
        """
        return {
            'enabled': self.rule_engine_enabled,
            'check_required_fields': self.check_required_fields,
            'check_diagnosis_surgery_match': self.check_diagnosis_surgery_match,
            'check_restrictions': self.check_restrictions,
            'check_billing_rules': self.check_billing_rules
        }

    def get_report_config(self) -> Dict[str, Any]:
        """
        获取报告配置字典

        Returns:
            报告配置字典
        """
        return {
            'format': self.report_format,
            'output_dir': self.report_output_dir,
            'show_summary': self.report_show_summary,
            'file_prefix': self.report_file_prefix,
            'include_suggestions': self.report_include_suggestions
        }

    def to_dict(self) -> Dict[str, Any]:
        """
        将配置转换为字典

        Returns:
            配置字典
        """
        return {
            'llm': {
                'api_base': self.llm_api_base,
                'api_key': '***' if self.llm_api_key else '',
                'model': self.llm_model,
                'timeout': self.llm_timeout,
                'max_retries': self.llm_max_retries,
                'temperature': self.llm_temperature
            },
            'rule_engine': {
                'enabled': self.rule_engine_enabled,
                'check_required_fields': self.check_required_fields,
                'check_diagnosis_surgery_match': self.check_diagnosis_surgery_match,
                'check_restrictions': self.check_restrictions,
                'check_billing_rules': self.check_billing_rules
            },
            'llm_prediction': {
                'enabled': self.llm_prediction_enabled,
                'use_few_shot': self.use_few_shot,
                'max_labels': self.max_labels,
                'skip_hard_violations_from_llm': self.skip_hard_violations_from_llm
            },
            'report': {
                'format': self.report_format,
                'output_dir': self.report_output_dir,
                'show_summary': self.report_show_summary,
                'file_prefix': self.report_file_prefix,
                'include_suggestions': self.report_include_suggestions
            },
            'logging': {
                'level': self.log_level,
                'file_enabled': self.log_file_enabled,
                'file_path': self.log_file_path
            },
            'batch': {
                'concurrency': self.batch_concurrency,
                'show_progress': self.batch_show_progress,
                'continue_on_error': self.batch_continue_on_error
            }
        }

    def __repr__(self) -> str:
        return f"Config(path={self.config_path}, loaded={self._loaded})"


def load_config(config_path: Optional[str] = None) -> Config:
    """
    加载配置的便捷函数

    Args:
        config_path: 配置文件路径

    Returns:
        Config 实例
    """
    config = Config(config_path)
    config.load()
    return config