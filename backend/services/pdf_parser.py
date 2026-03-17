"""
PDF解析服务
负责解析报销单和付款单PDF，提取结构化数据
"""

import re
from pathlib import Path
from typing import Optional

import pdfplumber

from models.models import (
    ReimbursementData,
    PaymentData,
    DocumentType,
    LineItem,
    BankAccount,
    PaymentMethod,
)


class PDFParser:
    """PDF文档解析器"""

    def __init__(self, file_path: str):
        self.file_path = Path(file_path)
        self.text = ""
        self.tables = []
        self.document_type: DocumentType = DocumentType.UNKNOWN

    def parse(self) -> tuple[DocumentType, ReimbursementData | PaymentData]:
        """
        解析PDF文件

        Returns:
            (document_type, parsed_data)
        """
        if not self.file_path.exists():
            raise FileNotFoundError(f"文件不存在: {self.file_path}")

        # 提取文本和表格
        self._extract_content()

        # 判断文档类型
        self._detect_document_type()

        # 根据类型解析数据
        if self.document_type == DocumentType.REIMBURSEMENT:
            data = self._parse_reimbursement()
        elif self.document_type == DocumentType.PAYMENT:
            data = self._parse_payment()
        else:
            raise ValueError("无法识别的文档类型")

        return self.document_type, data

    def _extract_content(self):
        """提取PDF文本和表格内容"""
        with pdfplumber.open(self.file_path) as pdf:
            # 合并所有页面的文本
            all_text = []
            all_tables = []

            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    all_text.append(text)

                tables = page.extract_tables()
                if tables:
                    all_tables.extend(tables)

            self.text = "\n".join(all_text)
            self.tables = all_tables

    def _detect_document_type(self):
        """检测文档类型"""
        text_lower = self.text.lower()

        # 报销单关键词
        reimbursement_keywords = ["费用报销单", "报销单", "报销部门", "报销人", "实际应报"]
        # 付款单关键词
        payment_keywords = ["付款申请单", "付款单", "付款金额", "收款单位", "付款事由"]

        reimbursement_score = sum(1 for kw in reimbursement_keywords if kw in text_lower)
        payment_score = sum(1 for kw in payment_keywords if kw in text_lower)

        if reimbursement_score > payment_score:
            self.document_type = DocumentType.REIMBURSEMENT
        elif payment_score > reimbursement_score:
            self.document_type = DocumentType.PAYMENT
        else:
            self.document_type = DocumentType.UNKNOWN

    def _extract_field(self, pattern: str, default: str = None) -> Optional[str]:
        """
        从文本中提取字段值

        Args:
            pattern: 正则表达式模式
            default: 默认值

        Returns:
            提取的字段值或默认值
        """
        match = re.search(pattern, self.text, re.IGNORECASE)
        if match:
            value = match.group(1).strip()
            # 清理空白字符
            value = re.sub(r'\s+', ' ', value)
            # 如果全是空白字符或下划线，返回默认值
            if not value or value.replace('_', '').replace(' ', '') == '':
                return default
            return value
        return default

    def _extract_simple_field(self, pattern: str, default: str = None) -> Optional[str]:
        """
        从文本中提取简单字段值（不包含后续的标签文本）

        Args:
            pattern: 正则表达式模式
            default: 默认值

        Returns:
            提取的字段值或默认值
        """
        # 使用更精确的模式，匹配到换行或特定分隔符
        match = re.search(pattern, self.text, re.IGNORECASE | re.DOTALL)
        if match:
            value = match.group(1).strip()
            # 移除末尾的连续空白和下划线
            value = re.sub(r'\s*_\s*$', '', value)
            value = re.sub(r'\s+', ' ', value)
            if not value or value.replace('_', '').replace(' ', '') == '':
                return default
            return value
        return default

    def _clean_amount(self, text: str) -> Optional[float]:
        """
        清理金额文本，转换为浮点数

        Args:
            text: 金额文本，如 "￥1,234.56" 或 "1234.56"

        Returns:
            金额数值
        """
        if not text:
            return None

        # 移除货币符号、逗号、空格
        text = re.sub(r'[￥¥$,\s]', '', text)

        # 处理"元整"等后缀
        text = re.sub(r'(元整|元)', '', text)

        try:
            return float(text)
        except ValueError:
            return None

    def _parse_reimbursement(self) -> ReimbursementData:
        """解析报销单"""
        data = ReimbursementData(
            document_type=DocumentType.REIMBURSEMENT,
            reimbursement_id=self._extract_field(r'报销单编号[：:]\s*([^\n]+)'),
            department=self._extract_field(r'报销部门[：:]\s*([^\n]+)'),
            applicant=self._extract_field(r'报销人[：:]\s*([^\n]+)'),
            phone=self._extract_field(r'联系电话[：:]\s*([^\n]+)'),
            date=self._extract_field(r'报销日期[：:]\s*([^\n]+)'),
            attachment_count=self._extract_field(r'附件张数[：:]\s*(\d+)'),
        )

        # 提取金额
        total_amount = self._extract_field(r'合计（小写）[：:]?\s*[￥¥]?\s*([\d,]+\.?\d*)')
        if total_amount:
            data.total_amount = self._clean_amount(total_amount)

        data.total_amount_cn = self._extract_field(r'合计（大写）[：:]\s*([^\n]+)')

        advance_paid = self._extract_field(r'已预支[：:]?\s*[￥¥]?\s*([\d,]+\.?\d*)')
        if advance_paid:
            data.advance_paid = self._clean_amount(advance_paid)

        actual_amount = self._extract_field(r'实际应报[：:]?\s*[￥¥]?\s*([\d,]+\.?\d*)')
        if actual_amount:
            data.actual_amount = self._clean_amount(actual_amount)

        # 提取收款账户信息
        account_name = self._extract_field(r'户名[：:]\s*([^\n]+)')
        bank_name = self._extract_field(r'开户行[：:]\s*([^\n]+)')
        account_number = self._extract_field(r'账号[：:]\s*([^\n]+)')

        if account_name or bank_name or account_number:
            data.payee_account = BankAccount(
                account_name=account_name or "",
                bank_name=bank_name or "",
                account_number=account_number or ""
            )

        # 提取审批签字
        data.department_approver = self._extract_field(r'部门负责人[：:]\s*([^\n]+)')
        data.finance_approver = self._extract_field(r'财务审核[：:]\s*([^\n]+)')
        data.general_manager_approver = self._extract_field(r'总经理审批[：:]\s*([^\n]+)')
        data.cashier = self._extract_field(r'出纳付款[：:]\s*([^\n]+)')

        # 提取费用明细表
        data.line_items = self._parse_line_items()

        # 计算置信度（基于提取到的字段数量）
        filled_fields = sum([
            data.reimbursement_id is not None,
            data.department is not None,
            data.applicant is not None,
            data.total_amount is not None,
            len(data.line_items) > 0,
        ])
        data.confidence = min(filled_fields / 5.0, 1.0)

        return data

    def _parse_payment(self) -> PaymentData:
        """解析付款单"""
        # 改进字段提取模式，更精确地提取单独字段
        data = PaymentData(
            document_type=DocumentType.PAYMENT,
            payment_id=self._extract_field(r'付款单号[：:]\s*([A-Z0-9\-]+)'),
            department=self._extract_simple_field(r'申请部门[：:]\s*([^\s]+)'),
            applicant=self._extract_simple_field(r'申请人[：:]\s*([^\s\d]+)'),
            date=self._extract_field(r'申请日期[：:]\s*(\d+\s*年\s*\d+\s*月\d*\s*日?)'),
            payee_name=self._extract_field(r'收款单位/个人[：:]\s*([^\n]+?)(?=\s*开户行|\s*付款金额|$)'),
            payee_bank=self._extract_field(r'开户行[：:]\s*([^\n]+?)(?=\s*账号|$)'),
            payee_account=self._extract_field(r'账号[：:]\s*([\d]+)'),
            invoice_no=self._extract_field(r'合同/发票号[：:]\s*([^\n]+)'),
            reason=self._extract_field(r'付款事由[：:]\s*([^\n]+)'),
        )

        # 提取付款金额
        amount = self._extract_field(r'付款金额（小写）[：:]?\s*[￥¥]?\s*([\d,]+\.?\d*)')
        if amount:
            data.amount = self._clean_amount(amount)

        data.amount_cn = self._extract_field(r'（大写）[：:]\s*([^\n]+)')

        # 提取付款方式 - 识别☑标记的选项
        payment_method_text = self._extract_field(r'付款方式[：:]\s*([^\n]+)')
        if payment_method_text:
            # 查找☑标记对应的付款方式
            if "☑银行转账" in payment_method_text:
                data.payment_method = PaymentMethod.BANK_TRANSFER
            elif "☑电汇" in payment_method_text:
                data.payment_method = PaymentMethod.TELEGRAPHIC_TRANSFER
            elif "☑承兑汇票" in payment_method_text or "☑汇票" in payment_method_text:
                data.payment_method = PaymentMethod.DRAFT
            elif "☑现金" in payment_method_text:
                data.payment_method = PaymentMethod.CASH
            # 如果没有☑标记，则按文本内容判断
            elif "电汇" in payment_method_text:
                data.payment_method = PaymentMethod.TELEGRAPHIC_TRANSFER
            elif "承兑汇票" in payment_method_text or "汇票" in payment_method_text:
                data.payment_method = PaymentMethod.DRAFT
            elif "现金" in payment_method_text:
                data.payment_method = PaymentMethod.CASH
            else:
                data.payment_method = PaymentMethod.BANK_TRANSFER

        # 提取审批签字
        data.department_approver = self._extract_field(r'部门负责人[：:]\s*([^\n]+)')
        data.finance_approver = self._extract_field(r'财务审核[：:]\s*([^\n]+)')
        data.general_manager_approver = self._extract_field(r'总经理审批[：:]\s*([^\n]+)')
        data.cashier = self._extract_field(r'出纳付款[：:]\s*([^\n]+)')

        # 提取付款明细表
        data.line_items = self._parse_line_items()

        # 计算置信度
        filled_fields = sum([
            data.payment_id is not None,
            data.payee_name is not None,
            data.amount is not None,
            len(data.line_items) > 0,
        ])
        data.confidence = min(filled_fields / 4.0, 1.0)

        return data

    def _parse_line_items(self) -> list[LineItem]:
        """解析明细行项目"""
        items = []

        # 从表格中提取明细
        for table in self.tables:
            if not table or len(table) < 2:
                continue

            # 检查是否是明细表（第一行包含"序号"）
            header = table[0]
            if not header:
                continue

            header_str = "".join(str(cell) for cell in header if cell)
            if "序号" not in header_str:
                continue

            # 判断表格类型：报销单有5列，付款单有4列
            is_reimbursement = "费用项目" in header_str or "差旅" in header_str
            is_payment = "付款项目" in header_str or "合同内容" in header_str

            # 解析数据行
            for i, row in enumerate(table[1:], start=1):
                if not row or len(row) < 2:
                    continue

                # 跳过空行
                row_text = "".join(str(cell) for cell in row if cell)
                if not row_text.strip() or row_text.strip() == '':
                    continue

                if is_reimbursement:
                    # 报销单格式：序号、项目名称、日期、金额、备注
                    item_name = str(row[1]).strip() if len(row) > 1 and row[1] else ""
                    date = str(row[2]).strip() if len(row) > 2 and row[2] else None
                    amount = self._clean_amount(str(row[3])) if len(row) > 3 and row[3] else None
                    remark = str(row[4]).strip() if len(row) > 4 and row[4] else None
                elif is_payment:
                    # 付款单格式：序号、项目内容、金额、备注
                    item_name = str(row[1]).strip() if len(row) > 1 and row[1] else ""
                    amount = self._clean_amount(str(row[2])) if len(row) > 2 and row[2] else None
                    remark = str(row[3]).strip() if len(row) > 3 and row[3] else None
                    date = None
                else:
                    continue

                # 只有当有项目名称或金额时才添加
                if item_name or amount:
                    items.append(LineItem(
                        serial_number=i,
                        item_name=item_name,
                        amount=amount or 0.0,
                        remark=remark,
                        date=date
                    ))

        return items


def parse_pdf(file_path: str) -> tuple[DocumentType, ReimbursementData | PaymentData]:
    """
    解析PDF文件的便捷函数

    Args:
        file_path: PDF文件路径

    Returns:
        (document_type, parsed_data)
    """
    parser = PDFParser(file_path)
    return parser.parse()
