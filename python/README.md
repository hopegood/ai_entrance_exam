# 试卷生成后端（FastAPI + LangChain + LangGraph）

## 环境

- Python **3.13**
- MySQL（生产环境）
- OpenAI 兼容 API（`OPENAI_API_KEY`）

## 安装

```bash
cd python
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

复制 [`.env.example`](.env.example) 为 `.env` 并填写数据库与密钥。

> 请勿将 `.env` 提交到版本控制。项目已通过 `python/.gitignore` 忽略本地环境文件和运行日志，所有大模型 API Key 应从环境变量加载。

## 运行

```bash
cd python
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

OpenAPI：`http://127.0.0.1:8000/docs`

## API

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/exams/generate` | 按年级/科目/知识点/难度生成试卷并入库 |
| GET | `/api/exams/{exam_id}` | 查询试卷详情（题目、四选项、答案、解析） |
| GET | `/api/exams/{exam_id}/pdf?mode=student|teacher` | 导出 PDF（学生卷/教师卷） |

### 生成请求示例

```json
{
  "grade": "七年级",
  "subject": "数学",
  "knowledge_points": ["一元一次方程"],
  "difficulty": "中等",
  "question_type_requirements": { "单选题": 5, "填空题": 3 }
}
```

## 数据库

启动时会执行 `create_all` 创建表：`question_types`、`exams`、`questions`、`question_options`。

请先在 MySQL 中创建空库，例如：

```sql
CREATE DATABASE exam_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

`DATABASE_URL` 示例：`mysql+pymysql://user:pass@127.0.0.1:3306/exam_db`

## PDF（WeasyPrint）

导出 PDF 依赖 **WeasyPrint**。Linux/macOS 通常可直接 `pip install weasyprint`。

**Windows** 需安装 GTK3 等系统依赖，详见 [WeasyPrint 安装文档](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html#installation)。若暂时无法安装，接口会返回 503，可先使用「仅返回 JSON + 前端打印」流程。

## 测试

```bash
cd python
pytest
```

测试使用内存 SQLite（`StaticPool`），无需 MySQL。

## 依赖版本说明

- `langchain==1.2.13`
- `langgraph==1.1.3`
