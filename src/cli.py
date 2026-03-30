"""
医保审核风险标签生成器 - CLI入口
命令行工具：串联数据加载→规则引擎→LLM预测→报告生成的完整流程
"""

import argparse
import os
import sys
from pathlib import Path
from typing import Optional

# 添加src目录到路径，以便导入模块
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_loader import MedicalRecordLoader
from src.catalog_loader import InsuranceCatalogLoader
from src.rule_engine import RuleEngine
from src.llm_predictor import LLMRiskPredictor
from src.report_generator import ReportGenerator
from src.config import load_config, Config


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description='医保审核视角病历风险标签生成器',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 单文件模式（使用默认配置）
  python -m src.cli --records data/sample_records.json --catalog data/insurance_catalog.json --output reports/

  # 指定API密钥
  python -m src.cli --records data/sample_records.json --catalog data/insurance_catalog.json --output reports/ --api-key YOUR_API_KEY

  # 使用自定义配置文件
  python -m src.cli --records data/sample_records.json --catalog data/insurance_catalog.json --config custom_config.yaml

  # 批量处理模式
  python -m src.cli --input-dir data/batch_input/ --catalog data/insurance_catalog.json --output reports/
        """
    )

    # 配置文件
    parser.add_argument(
        '--config',
        type=str,
        default='config.yaml',
        help='配置文件路径 (默认: config.yaml)'
    )

    # 病历文件
    parser.add_argument(
        '--records',
        type=str,
        help='病历JSON文件路径'
    )

    # 医保目录文件
    parser.add_argument(
        '--catalog',
        type=str,
        required=True,
        help='医保目录JSON文件路径'
    )

    # 输出目录
    parser.add_argument(
        '--output',
        type=str,
        help='报告输出目录 (默认: 使用配置文件中的 report.output_dir)'
    )

    # API密钥
    parser.add_argument(
        '--api-key',
        type=str,
        help='OpenAI API密钥 (也可通过环境变量 OPENAI_API_KEY 设置，或配置文件)'
    )

    # 批量处理输入目录
    parser.add_argument(
        '--input-dir',
        type=str,
        help='批量处理模式：输入目录路径 (处理目录下所有JSON文件)'
    )

    # 模型名称
    parser.add_argument(
        '--model',
        type=str,
        help='LLM模型名称 (默认: 使用配置文件中的设置)'
    )

    # API Base URL
    parser.add_argument(
        '--api-base',
        type=str,
        help='API Base URL (默认: 使用配置文件中的设置)'
    )

    # 跳过LLM预测（仅规则引擎）
    parser.add_argument(
        '--skip-llm',
        action='store_true',
        help='跳过LLM预测，仅使用规则引擎检测'
    )

    # 跳过规则引擎
    parser.add_argument(
        '--skip-rule-engine',
        action='store_true',
        help='跳过规则引擎，仅使用LLM预测'
    )

    return parser.parse_args()


def process_single_record(
    record_path: str,
    catalog_path: str,
    output_dir: str,
    api_key: Optional[str] = None,
    api_base: Optional[str] = None,
    model: str = 'gpt-3.5-turbo',
    skip_llm: bool = False,
    skip_rule_engine: bool = False,
    config: Optional[Config] = None
) -> bool:
    """
    处理单条病历记录

    Args:
        record_path: 病历文件路径
        catalog_path: 医保目录文件路径
        output_dir: 输出目录
        api_key: API密钥
        api_base: API Base URL
        model: 模型名称
        skip_llm: 是否跳过LLM预测
        skip_rule_engine: 是否跳过规则引擎
        config: 配置对象

    Returns:
        是否成功
    """
    print(f"\n{'='*60}")
    print(f"处理病历: {record_path}")
    print(f"{'='*60}")

    # 确定使用的配置
    if config is None:
        config = load_config()

    try:
        # 1. 加载病历数据
        print("[1/5] 加载病历数据...")
        record_loader = MedicalRecordLoader()
        records = record_loader.from_json(record_path)
        if not records:
            print(f"错误: 未能从 {record_path} 加载到病历数据")
            return False
        record = records[0]
        print(f"  病历ID: {record.record_id}")
        print(f"  患者: {record.patient_name} ({record.gender}, {record.age}岁)")
        print(f"  主诊断: {record.main_diagnosis.name} ({record.main_diagnosis.code})")

        # 2. 加载医保目录
        print("[2/5] 加载医保目录...")
        catalog_loader = InsuranceCatalogLoader()
        catalog = catalog_loader.from_json(catalog_path)
        print(f"  医保目录版本: {catalog.catalog_version}")
        print(f"  规则数量: {len(catalog.rules)}")

        # 3. 规则引擎检测
        hard_violations = []
        soft_violations = []
        if not skip_rule_engine and config.rule_engine_enabled:
            print("[3/5] 执行规则引擎检测...")
            rule_engine = RuleEngine(catalog)
            violations = rule_engine.check_all(record)
            hard_violations = [v for v in violations if v.severity == 'hard']
            soft_violations = [v for v in violations if v.severity == 'soft']
            print(f"  硬性违规: {len(hard_violations)}")
            print(f"  软性违规: {len(soft_violations)}")
        else:
            print("[3/5] 跳过规则引擎检测")

        # 4. LLM风险预测
        risk_labels = []
        if not skip_llm and config.llm_prediction_enabled:
            print("[4/5] 执行LLM风险预测...")
            # 使用配置中的 API 设置，命令行参数优先
            llm_api_base = api_base or config.llm_api_base
            llm_api_key = api_key or config.llm_api_key
            llm_model = model or config.llm_model

            predictor = LLMRiskPredictor(
                api_base=llm_api_base,
                api_key=llm_api_key,
                model=llm_model
            )
            risk_labels = predictor.predict(record, hard_violations)
            print(f"  LLM风险标签: {len(risk_labels)}")
        else:
            print("[4/5] 跳过LLM预测")

        # 5. 生成报告
        print("[5/5] 生成HTML报告...")
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # 生成输出文件名
        record_id = record.record_id or 'unknown'
        output_file = output_path / f"report_{record_id}.html"

        report_gen = ReportGenerator()
        report_gen.save_to_file(
            record=record,
            hard_violations=hard_violations,
            soft_violations=soft_violations,
            risk_labels=risk_labels,
            output_path=str(output_file)
        )
        print(f"  报告已保存: {output_file}")

        # 打印汇总
        total_risks = len(hard_violations) + len(soft_violations) + len(risk_labels)
        print(f"\n{'='*60}")
        print(f"汇总: 总风险数={total_risks} (硬性={len(hard_violations)}, 软性={len(soft_violations)}, LLM={len(risk_labels)})")
        print(f"{'='*60}\n")

        return True

    except FileNotFoundError as e:
        print(f"错误: 文件不存在 - {e}")
        return False
    except Exception as e:
        print(f"错误: 处理失败 - {e}")
        import traceback
        traceback.print_exc()
        return False


def process_batch(
    input_dir: str,
    catalog_path: str,
    output_dir: str,
    api_key: Optional[str] = None,
    api_base: Optional[str] = None,
    model: str = 'gpt-3.5-turbo',
    skip_llm: bool = False,
    skip_rule_engine: bool = False,
    config: Optional[Config] = None
) -> bool:
    """
    批量处理目录下的所有病历文件

    Args:
        input_dir: 输入目录
        catalog_path: 医保目录文件路径
        output_dir: 输出目录
        api_key: API密钥
        api_base: API Base URL
        model: 模型名称
        skip_llm: 是否跳过LLM预测
        skip_rule_engine: 是否跳过规则引擎
        config: 配置对象

    Returns:
        是否成功
    """
    print(f"\n{'='*60}")
    print(f"批量处理模式")
    print(f"输入目录: {input_dir}")
    print(f"输出目录: {output_dir}")
    print(f"{'='*60}")

    input_path = Path(input_dir)
    if not input_path.exists():
        print(f"错误: 输入目录不存在 - {input_dir}")
        return False

    # 获取所有JSON文件
    json_files = list(input_path.glob("*.json"))
    if not json_files:
        print(f"警告: 目录 {input_dir} 中没有找到JSON文件")
        return False

    print(f"找到 {len(json_files)} 个病历文件\n")

    success_count = 0
    fail_count = 0

    for i, json_file in enumerate(json_files, 1):
        print(f"\n[{i}/{len(json_files)}] 处理 {json_file.name}...")
        success = process_single_record(
            record_path=str(json_file),
            catalog_path=catalog_path,
            output_dir=output_dir,
            api_key=api_key,
            api_base=api_base,
            model=model,
            skip_llm=skip_llm,
            skip_rule_engine=skip_rule_engine,
            config=config
        )
        if success:
            success_count += 1
        else:
            fail_count += 1

    print(f"\n{'='*60}")
    print(f"批量处理完成: 成功={success_count}, 失败={fail_count}")
    print(f"{'='*60}\n")

    return fail_count == 0


def main():
    """主入口"""
    args = parse_args()

    # 检查必要参数
    if not args.records and not args.input_dir:
        print("错误: 必须指定 --records 单文件模式或 --input-dir 批量处理模式")
        sys.exit(1)

    if not args.catalog:
        print("错误: 必须指定 --catalog 医保目录文件")
        sys.exit(1)

    # 加载配置文件
    config_path = args.config if args.config and args.config != 'config.yaml' else 'config.yaml'
    config = load_config(config_path)

    # 验证配置
    config_errors = config.validate()
    if config_errors:
        print(f"警告: 配置存在问题:")
        for err in config_errors:
            print(f"  - {err}")

    # 从环境变量或命令行获取API密钥
    api_key = args.api_key or os.environ.get('OPENAI_API_KEY', '') or config.llm_api_key
    api_base = args.api_base or os.environ.get('OPENAI_API_BASE', '') or config.llm_api_base

    # 确定输出目录（命令行参数优先于配置文件）
    output_dir = args.output or config.report_output_dir

    # 确定模型（命令行参数优先于配置文件）
    model = args.model or config.llm_model

    # 确定处理模式
    if args.input_dir:
        # 批量处理模式
        success = process_batch(
            input_dir=args.input_dir,
            catalog_path=args.catalog,
            output_dir=output_dir,
            api_key=api_key,
            api_base=api_base,
            model=model,
            skip_llm=args.skip_llm,
            skip_rule_engine=args.skip_rule_engine,
            config=config
        )
    else:
        # 单文件模式
        success = process_single_record(
            record_path=args.records,
            catalog_path=args.catalog,
            output_dir=output_dir,
            api_key=api_key,
            api_base=api_base,
            model=model,
            skip_llm=args.skip_llm,
            skip_rule_engine=args.skip_rule_engine,
            config=config
        )

    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()