# 报销单/付款单转凭证系统

## 项目简介

本系统实现将报销单和付款单PDF文件自动转换为记账凭证的功能，支持文件上传、信息提取、凭证生成和导出。

## 技术栈

- **后端**: FastAPI (Python)
- **前端**: Vue 3 + HTML/CSS/JavaScript
- **PDF解析**: pdfplumber
- **凭证生成**: ReportLab

## 目录结构

```
demo/
├── SPEC.md                      # 需求规格说明书
├── README.md                    # 项目说明文件
│
├── frontend/                    # 前端代码
│   ├── index.html               # 主页面入口
│   ├── css/
│   │   └── style.css            # 样式文件
│   ├── js/
│   │   ├── app.js               # 主应用逻辑
│   │   ├── api.js               # API调用封装
│   │   └── utils.js             # 工具函数
│   └── assets/                  # 静态资源（图标、图片等）
│
└── backend/                     # 后端代码
    ├── main.py                  # FastAPI主入口
    ├── requirements.txt          # Python依赖
    ├── api/
    │   └── routes.py             # API路由定义
    ├── services/
    │   ├── pdf_parser.py        # PDF解析服务
    │   ├── ocr_service.py       # OCR识别服务
    │   ├── validator.py          # 文件校验服务
    │   └── voucher_gen.py        # 凭证生成服务
    ├── models/
    │   └── models.py            # 数据模型定义
    ├── utils/
    │   └── helpers.py           # 工具函数
    └── storage/                  # 存储目录
        ├── uploads/             # 上传的PDF文件
        └── vouchers/            # 生成的凭证文件
```

## 模块说明

### 前端模块 (frontend/)

| 模块 | 说明 |
|-----|------|
| index.html | 单页应用入口 |
| css/style.css | 全局样式 |
| js/app.js | 核心业务逻辑（文件上传、界面交互） |
| js/api.js | 后端API调用封装 |
| js/utils.js | 前端工具函数 |

### 后端模块 (backend/)

| 模块 | 说明 |
|-----|------|
| main.py | FastAPI应用入口，配置中间件和路由 |
| api/routes.py | API接口定义（上传、解析、生成凭证等） |
| services/pdf_parser.py | PDF文件解析，提取文本和表格数据 |
| services/ocr_service.py | OCR文字识别（处理扫描件） |
| services/validator.py | 文件格式和内容校验 |
| services/voucher_gen.py | 记账凭证生成逻辑 |
| models/models.py | Pydantic数据模型 |
| utils/helpers.py | 辅助函数（日期处理、金额转换等） |

## 快速开始

### 1. 安装依赖

```bash
cd backend
pip install -r requirements.txt
```

### 2. 启动后端服务

```bash
cd backend
uvicorn main:app --reload --port 8000
```

### 3. 启动前端

使用浏览器打开 `frontend/index.html` 即可。

---

## API接口设计

### Base URL
```
http://localhost:8000/api
```

### 接口列表

| 接口 | 方法 | 路径 | 说明 |
|-----|------|------|------|
| 上传文件 | POST | `/files` | 上传单个PDF文件 |
| 批量上传 | POST | `/files/multiple` | 批量上传多个PDF文件 |
| 获取文件列表 | GET | `/files` | 获取已上传文件列表 |
| 删除文件 | DELETE | `/files/{file_id}` | 删除指定文件 |
| 解析PDF | POST | `/parse/{file_id}` | 解析PDF并提取单据信息 |
| 校验单据 | POST | `/validate` | 校验单据数据完整性 |
| 生成凭证 | POST | `/generate` | 根据单据生成记账凭证 |
| 获取凭证 | GET | `/voucher/{voucher_id}` | 获取凭证详情 |
| 导出凭证 | GET | `/voucher/{voucher_id}/export` | 导出凭证文件 |

---

### 1. 文件上传

#### 上传单个文件
```
POST /api/files
Content-Type: multipart/form-data
```

**请求参数：**
| 参数 | 类型 | 必填 | 说明 |
|-----|------|------|------|
| file | File | 是 | PDF文件（最大10MB） |

**响应示例：**
```json
{
    "success": true,
    "file_id": "13a8fd3a-b75d-44ca-b606-f1ceec8d360f",
    "file_name": "报销单.pdf",
    "file_size": 63112,
    "file_path": "/path/to/storage/uploads/13a8fd3a-b75d-44ca-b606-f1ceec8d360f.pdf",
    "message": "文件上传成功"
}
```

#### 批量上传文件
```
POST /api/files/multiple
Content-Type: multipart/form-data
```

**请求参数：**
| 参数 | 类型 | 必填 | 说明 |
|-----|------|------|------|
| files | File[] | 是 | 多个PDF文件（每个最大10MB） |

**响应示例：**
```json
[
    {
        "success": true,
        "file_id": "13a8fd3a-b75d-44ca-b606-f1ceec8d360f",
        "file_name": "报销单.pdf",
        "file_size": 63112,
        "message": "文件上传成功"
    }
]
```

---

### 2. 文件管理

#### 获取文件列表
```
GET /api/files
```

**响应示例：**
```json
{
    "files": [
        {
            "file_id": "13a8fd3a-b75d-44ca-b606-f1ceec8d360f",
            "file_name": "报销单.pdf",
            "file_size": 63112,
            "upload_time": "2026-03-05T14:54:00"
        }
    ],
    "total": 1
}
```

#### 删除文件
```
DELETE /api/files/{file_id}
```

**路径参数：**
| 参数 | 类型 | 说明 |
|-----|------|------|
| file_id | string | 文件唯一标识（UUID） |

**响应示例：**
```json
{
    "success": true,
    "message": "文件删除成功"
}
```

---

### 3. PDF解析

#### 解析PDF文件
```
POST /api/parse/{file_id}
```

**路径参数：**
| 参数 | 类型 | 说明 |
|-----|------|------|
| file_id | string | 上传后返回的文件唯一标识 |

**响应示例（报销单）：**
```json
{
    "success": true,
    "document_type": "reimbursement",
    "data": {
        "document_type": "reimbursement",
        "reimbursement_id": "BX-2026-XXX",
        "department": "行政部",
        "applicant": "李嘻嘻",
        "phone": "15812345678",
        "date": "2026年1月2日",
        "attachment_count": 2,
        "line_items": [
            {
                "serial_number": 1,
                "item_name": "办公费",
                "amount": 102.0,
                "remark": "办公耗材",
                "date": "2026.01.02"
            },
            {
                "serial_number": 2,
                "item_name": "办公费",
                "amount": 1456.0,
                "remark": "办公耗材",
                "date": "2026.01.02"
            }
        ],
        "total_amount": 1558.0,
        "total_amount_cn": "壹仟伍佰伍拾捌元整",
        "advance_paid": 0.0,
        "actual_amount": 1558.0,
        "payee_account": {
            "account_name": "李嘻嘻",
            "bank_name": "中国农业银行杭州支行",
            "account_number": "622848123456789"
        },
        "department_approver": null,
        "finance_approver": null,
        "general_manager_approver": null,
        "cashier": null,
        "confidence": 1.0
    },
    "message": "PDF解析成功"
}
```

**响应示例（付款单）：**
```json
{
    "success": true,
    "document_type": "payment",
    "data": {
        "document_type": "payment",
        "payment_id": "FK-2026-XXX",
        "department": "销售部",
        "applicant": "王哈哈",
        "date": "2026年10月1日",
        "payee_name": "上海有限公司",
        "payee_bank": "中国银行杭州支行",
        "payee_account": "123456789101213",
        "amount": 1234.0,
        "amount_cn": "壹仟贰佰叁拾肆元整",
        "payment_method": "bank_transfer",
        "invoice_no": "FP123456",
        "reason": "招待费",
        "line_items": [
            {
                "serial_number": 1,
                "item_name": "招待费",
                "amount": 1234.0,
                "remark": null,
                "date": null
            }
        ],
        "confidence": 1.0
    },
    "message": "PDF解析成功"
}
```

---

### 4. 数据校验

#### 校验单据数据
```
POST /api/validate
Content-Type: application/x-www-form-urlencoded
```

**请求参数：**
| 参数 | 类型 | 必填 | 说明 |
|-----|------|------|------|
| document_type | string | 是 | 单据类型：`reimbursement` 或 `payment` |
| data | string | 是 | 单据数据的JSON字符串 |

**响应示例：**
```json
{
    "is_valid": true,
    "errors": [],
    "warnings": ["审批签字信息缺失"]
}
```

---

### 5. 凭证生成

#### 生成记账凭证
```
POST /api/generate
Content-Type: application/x-www-form-urlencoded
```

**请求参数：**
| 参数 | 类型 | 必填 | 说明 |
|-----|------|------|------|
| document_type | string | 是 | 单据类型：`reimbursement` 或 `payment` |
| data | string | 是 | 单据数据的JSON字符串 |

**响应示例：**
```json
{
    "success": true,
    "voucher": {
        "voucher_id": "PZ-20260305-001",
        "voucher_date": "2026-03-05",
        "voucher_word": "记",
        "attachment_count": 1,
        "line_items": [
            {
                "line_number": 1,
                "summary": "行政部-李嘻嘻-办公费",
                "debit_account": "管理费用-办公费",
                "credit_account": "银行存款",
                "amount": 1558.0,
                "auxiliary_accounting": {
                    "department": "行政部",
                    "person": "李嘻嘻"
                }
            }
        ],
        "total_debit": 1558.0,
        "total_credit": 1558.0,
        "source_document_type": "reimbursement",
        "source_document_id": "BX-2026-XXX"
    },
    "voucher_file_path": "/path/to/vouchers/PZ-20260305-001.pdf",
    "message": "凭证生成成功"
}
```

---

### 6. 凭证查询

#### 获取凭证详情
```
GET /api/voucher/{voucher_id}
```

**路径参数：**
| 参数 | 类型 | 说明 |
|-----|------|------|
| voucher_id | string | 凭证编号 |

#### 导出凭证
```
GET /api/voucher/{voucher_id}/export?format=pdf
```

**查询参数：**
| 参数 | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| format | string | pdf | 导出格式：`pdf`、`excel`、`json` |

---

### 错误响应格式

所有接口的错误响应统一使用以下格式：

```json
{
    "detail": "错误详细信息"
}
```

**HTTP状态码：**
| 状态码 | 说明 |
|--------|------|
| 200 | 成功 |
| 400 | 请求参数错误 |
| 404 | 资源不存在 |
| 413 | 文件过大 |
| 500 | 服务器内部错误 |

---

## 版本信息

- **版本**: 1.0.0
- **创建日期**: 2026-03-05
