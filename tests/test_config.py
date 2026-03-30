"""
配置模块单元测试
"""

import os
import tempfile
from pathlib import Path
import pytest
import yaml

from src.config import Config, load_config


class TestConfigInit:
    """测试配置初始化"""

    def test_config_default_values(self):
        """测试默认配置值"""
        config = Config()
        assert config.llm_model == "gpt-3.5-turbo"
        assert config.llm_timeout == 30
        assert config.llm_max_retries == 3
        assert config.rule_engine_enabled is True
        assert config.report_output_dir == "reports"

    def test_config_with_custom_path(self):
        """测试自定义配置路径"""
        config = Config("custom_config.yaml")
        assert config.config_path == "custom_config.yaml"


class TestConfigLoad:
    """测试配置加载"""

    def test_load_nonexistent_file(self):
        """测试加载不存在的配置文件时使用默认值"""
        config = Config("nonexistent.yaml")
        config.load()
        # 应该使用默认值
        assert config.llm_model == "gpt-3.5-turbo"

    def test_load_valid_config(self):
        """测试加载有效配置文件"""
        config_data = {
            'llm': {
                'api_base': 'https://custom.api.com/v1',
                'model': 'gpt-4',
                'timeout': 60
            },
            'rule_engine': {
                'enabled': False
            },
            'report': {
                'output_dir': 'custom_reports'
            }
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as f:
            yaml.dump(config_data, f)
            temp_path = f.name

        try:
            config = Config(temp_path)
            config.load()
            assert config.llm_api_base == 'https://custom.api.com/v1'
            assert config.llm_model == 'gpt-4'
            assert config.llm_timeout == 60
            assert config.rule_engine_enabled is False
            assert config.report_output_dir == 'custom_reports'
        finally:
            os.unlink(temp_path)

    def test_load_partial_config(self):
        """测试加载部分配置文件（使用默认值填充）"""
        config_data = {
            'llm': {
                'model': 'gpt-4'
            }
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as f:
            yaml.dump(config_data, f)
            temp_path = f.name

        try:
            config = Config(temp_path)
            config.load()
            # 部分配置应该使用默认值
            assert config.llm_model == 'gpt-4'
            assert config.llm_timeout == 30  # 默认值
            assert config.report_output_dir == 'reports'  # 默认值
        finally:
            os.unlink(temp_path)


class TestConfigValidation:
    """测试配置验证"""

    def test_validate_valid_config(self):
        """测试有效配置"""
        config = Config()
        config.load()
        errors = config.validate()
        assert len(errors) == 0

    def test_validate_invalid_timeout(self):
        """测试无效超时值"""
        config = Config()
        config.load()
        config.llm_timeout = -1
        errors = config.validate()
        assert any('超时' in err for err in errors)

    def test_validate_invalid_temperature(self):
        """测试无效temperature值"""
        config = Config()
        config.load()
        config.llm_temperature = 5.0
        errors = config.validate()
        assert any('Temperature' in err for err in errors)

    def test_validate_invalid_log_level(self):
        """测试无效日志级别"""
        config = Config()
        config.load()
        config.log_level = "INVALID"
        errors = config.validate()
        assert any('日志级别' in err for err in errors)

    def test_validate_invalid_max_labels(self):
        """测试无效最大标签数"""
        config = Config()
        config.load()
        config.max_labels = 0
        errors = config.validate()
        assert any('标签数' in err for err in errors)


class TestConfigGetters:
    """测试配置获取方法"""

    def test_get_llm_config(self):
        """测试获取LLM配置"""
        config = Config()
        config.load()
        llm_config = config.get_llm_config()
        assert 'api_base' in llm_config
        assert 'model' in llm_config
        assert 'timeout' in llm_config

    def test_get_rule_engine_config(self):
        """测试获取规则引擎配置"""
        config = Config()
        config.load()
        re_config = config.get_rule_engine_config()
        assert 'enabled' in re_config
        assert 'check_required_fields' in re_config

    def test_get_report_config(self):
        """测试获取报告配置"""
        config = Config()
        config.load()
        report_config = config.get_report_config()
        assert 'output_dir' in report_config
        assert 'format' in report_config


class TestConfigToDict:
    """测试配置转字典"""

    def test_to_dict(self):
        """测试配置转字典"""
        config = Config()
        config.load()
        config_dict = config.to_dict()
        assert 'llm' in config_dict
        assert 'rule_engine' in config_dict
        assert 'report' in config_dict
        # API密钥应该被遮蔽
        assert config_dict['llm']['api_key'] == ''


class TestLoadConfigFunction:
    """测试load_config便捷函数"""

    def test_load_config_default(self):
        """测试默认加载"""
        config = load_config()
        assert config is not None
        assert config.llm_model == "gpt-3.5-turbo"

    def test_load_config_with_path(self):
        """测试指定路径加载"""
        config_data = {
            'llm': {
                'model': 'test-model'
            }
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as f:
            yaml.dump(config_data, f)
            temp_path = f.name

        try:
            config = load_config(temp_path)
            assert config.llm_model == 'test-model'
        finally:
            os.unlink(temp_path)


class TestConfigRepr:
    """测试配置字符串表示"""

    def test_repr(self):
        """测试repr方法"""
        config = Config("test.yaml")
        assert "test.yaml" in repr(config)
