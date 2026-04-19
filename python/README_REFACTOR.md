# 阅卷系统重构说明

## 重构概述

原系统直接使用大模型对试卷图片进行视觉识别和阅卷，存在以下问题：
- 图片识别准确率不高，可能导致阅卷错误
- 大模型处理图片成本较高
- 对复杂手写文字识别效果不佳

新系统采用OCR + LLM的组合方式：
1. 先使用阿里云OCR服务对试卷图片进行文本识别
2. 基于OCR提取的文本内容进行阅卷和分析
3. 提高准确率，降低成本

## 主要变更

### 1. 依赖更新
- 添加阿里云OCR SDK：`aliyun-python-sdk-core` 和 `aliyun-python-sdk-ocr`

### 2. 配置更新
在 `app/core/config.py` 中添加：
```python
# 阿里云OCR配置
aliyun_access_key_id: str = ""
aliyun_access_key_secret: str = ""
aliyun_ocr_region: str = "cn-hangzhou"  # OCR服务区域
```

### 3. 新增OCR服务
创建 `app/services/ocr_service.py`：
- `OCRService` 类：封装阿里云OCR API调用
- `recognize_edu_paper_structed()`: 调用阿里云RecognizeEduPaperStructed接口
- `extract_questions_and_answers()`: 从OCR结果中提取题目和答案信息

### 4. 阅卷流程重构
修改 `app/services/paper_grader.py`：

#### 数据结构变更
- `GradingState` 添加 `ocr_results` 和 `ocr_text` 字段

#### 流程变更
原流程：准备消息 -> LLM -> 验证
新流程：OCR处理 -> 准备消息 -> LLM -> 验证

#### 消息内容变更
- 不再发送图片给LLM
- 基于OCR识别的文本内容构建提示
- 提示词调整为基于文本的阅卷

#### 异步处理
- `run_paper_grading()` 改为异步函数
- 添加 `_process_ocr()` 异步函数处理图片下载和OCR识别

### 5. API接口更新
修改 `app/api/grading.py`：
- `analyze_papers()` 中的 `run_paper_grading` 调用改为 `await`

## 环境配置

需要设置以下环境变量：
```bash
# 阿里云OCR配置
ALIYUN_ACCESS_KEY_ID=your_access_key_id
ALIYUN_ACCESS_KEY_SECRET=your_access_key_secret
ALIYUN_OCR_REGION=cn-hangzhou

# 其他原有配置保持不变
GRADING_OPENAI_API_KEY=your_api_key
# 或
DASHSCOPE_API_KEY=your_dashscope_key
```

## 优势

1. **准确率提升**：OCR专门针对文字识别，准确率高于通用大模型的图片理解
2. **成本降低**：OCR处理文本成本低于大模型处理图片
3. **可维护性**：分离了OCR和LLM的责任，便于调试和优化
4. **扩展性**：可以根据需要调整OCR参数或切换OCR服务提供商

## 注意事项

1. 需要确保阿里云OCR服务的可用性和配额
2. OCR识别结果的质量直接影响后续阅卷准确性
3. 可能需要根据实际OCR输出格式调整 `extract_questions_and_answers()` 方法
4. 测试时需要真实的阿里云API密钥