#!/usr/bin/env python3
"""
简单的验证脚本，检查重构后的代码结构
"""

import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(__file__))

def test_imports():
    """测试导入是否正常"""
    try:
        from app.services.paper_grader import run_paper_grading, build_grading_graph
        from app.services.ocr_service import OCRService, create_ocr_service
        from app.core.config import Settings
        print("✓ 所有导入成功")
        return True
    except ImportError as e:
        print(f"✗ 导入失败: {e}")
        return False

def test_config():
    """测试配置类"""
    try:
        settings = Settings()
        assert hasattr(settings, 'aliyun_access_key_id')
        assert hasattr(settings, 'aliyun_access_key_secret')
        assert hasattr(settings, 'aliyun_ocr_region')
        print("✓ 配置类更新成功")
        return True
    except Exception as e:
        print(f"✗ 配置测试失败: {e}")
        return False

def test_ocr_service():
    """测试OCR服务类"""
    try:
        from app.services.ocr_service import OCRService
        from app.core.config import Settings

        settings = Settings(
            aliyun_access_key_id="test",
            aliyun_access_key_secret="test",
            aliyun_ocr_region="cn-hangzhou"
        )

        ocr_service = OCRService(settings)
        assert hasattr(ocr_service, 'recognize_edu_paper_structured')
        assert hasattr(ocr_service, 'extract_questions_and_answers')
        print("✓ OCR服务类创建成功")
        return True
    except Exception as e:
        print(f"✗ OCR服务测试失败: {e}")
        return False

def test_paper_grader():
    """测试阅卷服务"""
    try:
        from app.services.paper_grader import GradingState

        # 检查GradingState是否有新字段
        state = GradingState()
        assert 'ocr_results' in GradingState.__annotations__
        assert 'ocr_text' in GradingState.__annotations__
        print("✓ GradingState更新成功")
        return True
    except Exception as e:
        print(f"✗ GradingState测试失败: {e}")
        return False

def main():
    """主测试函数"""
    print("开始验证重构后的代码结构...\n")

    tests = [
        test_imports,
        test_config,
        test_ocr_service,
        test_paper_grader,
    ]

    passed = 0
    total = len(tests)

    for test in tests:
        if test():
            passed += 1
        print()

    print(f"测试结果: {passed}/{total} 通过")

    if passed == total:
        print("🎉 所有测试通过！重构成功。")
        return 0
    else:
        print("❌ 部分测试失败，请检查代码。")
        return 1

if __name__ == "__main__":
    sys.exit(main())