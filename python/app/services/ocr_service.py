from __future__ import annotations

import base64
import json
from typing import Any, Dict, List, Optional

from alibabacloud_ocr_api20210707.client import Client
from alibabacloud_ocr_api20210707.models import RecognizeEduPaperStructedRequest
from alibabacloud_tea_openapi import models as open_api_models

from app.core.config import Settings


class OCRService:
    """阿里云OCR服务，用于识别教育试卷结构化内容"""

    def __init__(self, settings: Settings):
        self.settings = settings
        # 创建新的 SDK Config
        config = open_api_models.Config(
            access_key_id=settings.aliyun_access_key_id,
            access_key_secret=settings.aliyun_access_key_secret,
            region_id=settings.aliyun_ocr_region,
            endpoint=f"ocr-api.{settings.aliyun_ocr_region}.aliyuncs.com"
        )
        self.client = Client(config)

    def recognize_edu_paper_structured(self, image_data: bytes) -> Dict[str, Any]:
        """
        使用阿里云RecognizeEduPaperStructed接口识别试卷图片

        Args:
            image_data: 图片的二进制数据

        Returns:
            识别结果的字典
        """
        try:
            # 创建请求对象
            request = RecognizeEduPaperStructedRequest(
                body=image_data
            )
            # 设置图片类型为扫描件，并启用更多输出选项
            request.ImageType = 'scan'
            request.OutputFigure = True  # 输出图片中的图表
            request.OutputTable = True   # 输出表格内容

            # 调用 OCR API
            response = self.client.recognize_edu_paper_structed(request)

            # 将 Response 对象转换为字典
            result = {}
            if response.body:
                if hasattr(response.body, 'data') and response.body.data:
                    # data 是 JSON 字符串，需要解析
                    try:
                        parsed_data = json.loads(response.body.data)
                        result['Data'] = parsed_data
                    except json.JSONDecodeError:
                        # 如果解析失败，保留原始字符串
                        result['Data'] = response.body.data
                if hasattr(response.body, 'request_id'):
                    result['RequestId'] = response.body.request_id

            # 调试输出
            if 'Data' in result and isinstance(result['Data'], dict):
                data = result['Data']
                print(f"OCR Result - doc_sptext: {len(data.get('doc_sptext', []))} items")
                print(f"OCR Result - doc_layout: {len(data.get('doc_layout', []))} items")
                print(f"OCR Result - doc_subfield: {len(data.get('doc_subfield', []))} items")

            return result
        except Exception as e:
            raise Exception(f"OCR识别失败: {str(e)}")

    def extract_questions_and_answers(self, ocr_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        从OCR结果中提取题目和答案信息

        Args:
            ocr_result: OCR识别结果

        Returns:
            提取的结构化数据，包含：
            - student_name: 学生姓名
            - questions: 题目列表
            - total_questions: 总题数
            - raw_text: 原始识别文本
        """
        extracted_data = {
            "student_name": None,
            "questions": [],
            "total_questions": 0,
            "raw_text": ""
        }

        try:
            # 阿里云OCR的典型返回结构
            if "Data" in ocr_result:
                data = ocr_result["Data"]

                # 调试：打印实际的数据结构
                print(f"OCR Data keys: {list(data.keys()) if isinstance(data, dict) else type(data)}")
                print(f"doc_sptext length: {len(data.get('doc_sptext', [])) if isinstance(data.get('doc_sptext'), list) else 'N/A'}")
                print(f"doc_layout length: {len(data.get('doc_layout', [])) if isinstance(data.get('doc_layout'), list) else 'N/A'}")

                # 提取原始文本
                if isinstance(data, dict):
                    # 优先使用doc_sptext（特殊文本内容）
                    if "doc_sptext" in data and data["doc_sptext"]:
                        print("Using doc_sptext for text extraction")
                        # doc_sptext通常包含结构化的文本内容
                        sptext_content = []
                        for item in data["doc_sptext"]:
                            if isinstance(item, dict) and "text" in item:
                                sptext_content.append(item["text"])
                            elif isinstance(item, str):
                                sptext_content.append(item)
                        extracted_data["raw_text"] = "\n".join(sptext_content)

                    # 如果doc_sptext为空，尝试从doc_layout提取
                    if not extracted_data["raw_text"] and "doc_layout" in data:
                        print("doc_sptext is empty, falling back to doc_layout")
                        layout_texts = []
                        for item in data["doc_layout"]:
                            if isinstance(item, dict):
                                content = item.get("content", item.get("text", ""))
                                if content:
                                    layout_texts.append(content)
                        extracted_data["raw_text"] = "\n".join(layout_texts)

                    # 如果doc_sptext为空，尝试从doc_subfield提取
                    if not extracted_data["raw_text"] and "doc_subfield" in data:
                        print("doc_sptext and doc_layout are empty, trying doc_subfield")
                        subfield_texts = []
                        for item in data["doc_subfield"]:
                            if isinstance(item, dict):
                                content = item.get("content", item.get("text", ""))
                                if content:
                                    subfield_texts.append(content)
                        extracted_data["raw_text"] = "\n".join(subfield_texts)

                    # 如果所有结构化字段都为空，尝试从part_info提取
                    if not extracted_data["raw_text"] and "part_info" in data:
                        print("All structured fields are empty, trying part_info")
                        part_texts = []
                        for item in data["part_info"]:
                            if isinstance(item, dict):
                                content = item.get("content", item.get("text", ""))
                                if content:
                                    part_texts.append(content)
                        extracted_data["raw_text"] = "\n".join(part_texts)
                    
                    # 处理doc_layout（文档布局信息）- 改进的逻辑
                    if "doc_layout" in data and data["doc_layout"]:
                        doc_layout = data["doc_layout"]
                        print(f"Found doc_layout with {len(doc_layout)} items")

                        for item in doc_layout:
                            if isinstance(item, dict):
                                item_type = item.get("type", "").lower()
                                content = item.get("content", item.get("text", ""))

                                if content:  # 确保内容不为空
                                    if "question" in item_type or self._is_question_content(content):
                                        # 题目信息
                                        question = {
                                            "question_no": len(extracted_data["questions"]) + 1,
                                            "question_type": self._determine_question_type_from_text(content),
                                            "question_content": content,
                                            "student_answer": "",
                                            "standard_answer": None,
                                            "options": []
                                        }
                                        extracted_data["questions"].append(question)
                                    elif "answer" in item_type or self._is_answer_content(content):
                                        # 答案信息 - 关联到最近的题目
                                        if extracted_data["questions"]:
                                            extracted_data["questions"][-1]["student_answer"] = content
                                    else:
                                        # 如果无法确定类型，也添加到原始文本中
                                        if not extracted_data["raw_text"]:
                                            extracted_data["raw_text"] += content + "\n"
                            elif isinstance(item, str):
                                # 如果是字符串，直接添加到原始文本
                                extracted_data["raw_text"] += item + "\n"
                    
                    # 如果没有doc_layout，尝试其他可能的结构
                    elif "results" in data:
                        results = data["results"]
                        for result in results:
                            result_type = result.get("type", "").lower()
                            content = result.get("content", result.get("text", ""))
                            
                            if "question" in result_type:
                                question = {
                                    "question_no": len(extracted_data["questions"]) + 1,
                                    "question_type": self._determine_question_type_from_text(content),
                                    "question_content": content,
                                    "student_answer": "",
                                    "standard_answer": None,
                                    "options": []
                                }
                                extracted_data["questions"].append(question)
                    
                    # 如果还是没有结构化数据，使用原始文本解析
                    if not extracted_data["questions"] and extracted_data["raw_text"]:
                        extracted_data["questions"] = self._parse_questions_from_text(extracted_data["raw_text"])
                else:
                    # 如果data不是字典，直接作为文本处理
                    extracted_data["raw_text"] = str(data)
                    extracted_data["questions"] = self._parse_questions_from_text(extracted_data["raw_text"])

            extracted_data["total_questions"] = len(extracted_data["questions"])

        except Exception as e:
            # 解析失败时，至少保留原始文本
            extracted_data["raw_text"] = f"OCR解析失败: {str(e)}"
            print(f"OCR解析错误: {e}")

        return extracted_data

    def _parse_questions_from_text(self, text: str) -> List[Dict[str, Any]]:
        """
        从纯文本中解析题目信息（当OCR没有返回结构化数据时的备选方案）
        """
        questions = []
        lines = text.split('\n')

        current_question = None
        for line in lines:
            line = line.strip()
            if not line:
                continue

            # 检测题号（简单的正则匹配）
            import re
            question_match = re.match(r'^(\d+)[\.\s]*(.*)', line)
            if question_match:
                # 保存之前的题目
                if current_question:
                    questions.append(current_question)

                # 开始新题目
                question_no = int(question_match.group(1))
                content = question_match.group(2)

                current_question = {
                    "question_no": question_no,
                    "question_type": self._determine_question_type_from_text(content),
                    "question_content": content,
                    "student_answer": "",
                    "standard_answer": None,
                    "options": []
                }
            elif current_question:
                # 可能是答案或选项
                if line.startswith(('A.', 'B.', 'C.', 'D.')):
                    current_question["options"].append(line)
                elif line and not current_question["student_answer"]:
                    # 假设第一个非空的行是答案
                    current_question["student_answer"] = line

        # 保存最后一个题目
        if current_question:
            questions.append(current_question)

        return questions

    def _determine_question_type_from_text(self, text: str) -> str:
        """从文本内容判断题型"""
        text_lower = text.lower()
        if any(opt in text_lower for opt in ['a.', 'b.', 'c.', 'd.', 'a、', 'b、', 'c、', 'd、']):
            return "单选题"
        else:
            return "填空题"

    def _is_question_content(self, text: str) -> bool:
        """判断文本是否为题目内容"""
        text = text.strip()
        if not text:
            return False

        # 检查是否以数字开头（题号）
        import re
        if re.match(r'^\d+[\.\s]', text):
            return True

        # 检查是否包含选项
        if any(opt in text.lower() for opt in ['a.', 'b.', 'c.', 'd.', 'a、', 'b、', 'c、', 'd、']):
            return True

        # 检查是否包含疑问词
        question_words = ['什么', '多少', '哪', '如何', '为什么', '怎样', '几']
        if any(word in text for word in question_words):
            return True

        return False

    def _is_answer_content(self, text: str) -> bool:
        """判断文本是否为答案内容"""
        text = text.strip()
        if not text:
            return False

        # 检查是否只包含选项字母
        if text.upper() in ['A', 'B', 'C', 'D']:
            return True

        # 检查是否看起来像答案格式
        if len(text) <= 10 and not any(char.isdigit() for char in text[:5]):  # 前5个字符不含数字
            return True

        return False

    def _determine_question_type(self, question_result: Dict[str, Any]) -> str:
        """根据OCR结果判断题型"""
        text = question_result.get("Text", "").lower()

        # 简单的判断逻辑，可以根据实际需求优化
        if "选择" in text or any(opt in text for opt in ["a.", "b.", "c.", "d."]):
            return "单选题"
        else:
            return "填空题"

    def _extract_student_answer(self, question_result: Dict[str, Any]) -> str:
        """从OCR结果中提取学生答案"""
        # 这里需要根据OCR的实际输出格式来提取答案
        # 示例实现
        if "StudentAnswer" in question_result:
            return question_result["StudentAnswer"]
        return ""


def create_ocr_service(settings: Settings) -> OCRService:
    """创建OCR服务实例"""
    return OCRService(settings)