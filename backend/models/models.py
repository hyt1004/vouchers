"""
数据模型定义
定义报销单、付款单、记账凭证等数据结构
"""

from typing import Optional, List
from datetime import date, datetime
from pydantic import BaseModel, Field, field_validator
from enum import Enum


class DocumentType(str, Enum):
    """单据类型枚举"""
    REIMBURSEMENT = "reimbursement"  # 报销单
    PAYMENT = "payment"             # 付款单
    UNKNOWN = "unknown"              # 未知类型


class PaymentMethod(str, Enum):
    """付款方式枚举"""
    BANK_TRANSFER = "bank_transfer"  # 银行转账
    TELEGRAPHIC_TRANSFER = "telegraphic_transfer"  # 电汇
    DRAFT = "draft"                 # 承兑汇票
    CASH = "cash"                   # 现金


class LineItem(BaseModel):
    """明细行项目"""
    serial_number: int = Field(..., description="序号")
    item_name: str = Field(..., description="项目名称")
    amount: float = Field(..., description="金额(元)")
    remark: Optional[str] = Field(None, description="备注")
    date: Optional[str] = Field(None, description="日期")


class BankAccount(BaseModel):
    """银行账户信息"""
    account_name: str = Field(..., description="户名")
    bank_name: str = Field(..., description="开户行")
    account_number: str = Field(..., description="账号")


class ReimbursementData(BaseModel):
    """报销单数据"""
    document_type: DocumentType = DocumentType.REIMBURSEMENT
    reimbursement_id: Optional[str] = Field(None, description="报销单编号")
    department: Optional[str] = Field(None, description="报销部门")
    applicant: Optional[str] = Field(None, description="报销人")
    phone: Optional[str] = Field(None, description="联系电话")
    date: Optional[str] = Field(None, description="报销日期")
    attachment_count: Optional[int] = Field(None, description="附件张数")
    line_items: List[LineItem] = Field(default_factory=list, description="费用明细")
    total_amount: Optional[float] = Field(None, description="合计（小写）")
    total_amount_cn: Optional[str] = Field(None, description="合计（大写）")
    advance_paid: Optional[float] = Field(None, description="已预支")
    actual_amount: Optional[float] = Field(None, description="实际应报")
    payee_account: Optional[BankAccount] = Field(None, description="收款账户")

    # 审批签字信息
    department_approver: Optional[str] = Field(None, description="部门负责人签字")
    finance_approver: Optional[str] = Field(None, description="财务审核签字")
    general_manager_approver: Optional[str] = Field(None, description="总经理审批签字")
    cashier: Optional[str] = Field(None, description="出纳付款签字")

    # 置信度
    confidence: float = Field(1.0, description="识别置信度")


class PaymentData(BaseModel):
    """付款单数据"""
    document_type: DocumentType = DocumentType.PAYMENT
    payment_id: Optional[str] = Field(None, description="付款单号")
    department: Optional[str] = Field(None, description="申请部门")
    applicant: Optional[str] = Field(None, description="申请人")
    date: Optional[str] = Field(None, description="申请日期")
    payee_name: Optional[str] = Field(None, description="收款单位/个人")
    payee_bank: Optional[str] = Field(None, description="开户行")
    payee_account: Optional[str] = Field(None, description="账号")
    amount: Optional[float] = Field(None, description="付款金额（小写）")
    amount_cn: Optional[str] = Field(None, description="付款金额（大写）")
    payment_method: Optional[PaymentMethod] = Field(None, description="付款方式")
    invoice_no: Optional[str] = Field(None, description="合同/发票号")
    reason: Optional[str] = Field(None, description="付款事由")
    line_items: List[LineItem] = Field(default_factory=list, description="付款明细")

    # 审批签字信息
    department_approver: Optional[str] = Field(None, description="部门负责人签字")
    finance_approver: Optional[str] = Field(None, description="财务审核签字")
    general_manager_approver: Optional[str] = Field(None, description="总经理审批签字")
    cashier: Optional[str] = Field(None, description="出纳付款签字")

    # 置信度
    confidence: float = Field(1.0, description="识别置信度")


class UploadResponse(BaseModel):
    """文件上传响应"""
    success: bool = Field(..., description="是否成功")
    file_id: str = Field(..., description="文件唯一标识")
    file_name: str = Field(..., description="文件名")
    file_size: int = Field(..., description="文件大小（字节）")
    file_path: str = Field(..., description="文件存储路径")
    message: str = Field(..., description="响应消息")


class ParseResponse(BaseModel):
    """PDF解析响应"""
    success: bool = Field(..., description="是否成功")
    document_type: DocumentType = Field(..., description="单据类型")
    data: Optional[ReimbursementData | PaymentData] = Field(None, description="解析结果数据")
    message: str = Field(..., description="响应消息")


class ValidationResult(BaseModel):
    """校验结果"""
    is_valid: bool = Field(..., description="是否有效")
    errors: List[str] = Field(default_factory=list, description="错误信息列表")
    warnings: List[str] = Field(default_factory=list, description="警告信息列表")


class VoucherLineItem(BaseModel):
    """凭证分录行"""
    line_number: int = Field(..., description="分录行号")
    summary: str = Field(..., description="摘要")
    debit_account: Optional[str] = Field(None, description="借方科目")
    credit_account: Optional[str] = Field(None, description="贷方科目")
    amount: float = Field(..., description="金额")
    auxiliary_accounting: Optional[dict] = Field(None, description="辅助核算")


class VoucherData(BaseModel):
    """记账凭证数据"""
    voucher_id: str = Field(..., description="凭证编号")
    voucher_date: str = Field(..., description="凭证日期")
    voucher_word: str = Field("记", description="凭证字")
    attachment_count: int = Field(0, description="附件数量")
    maker: str = Field("系统", description="制单人")
    line_items: List[VoucherLineItem] = Field(..., description="凭证分录")
    total_debit: float = Field(..., description="借方合计")
    total_credit: float = Field(..., description="贷方合计")
    source_document_type: str = Field(..., description="来源单据类型")
    source_document_id: str = Field(..., description="来源单据编号")

    @field_validator("total_debit", "total_credit")
    @classmethod
    def validate_balance(cls, v):
        if v < 0:
            raise ValueError("金额不能为负数")
        return round(v, 2)


class VoucherResponse(BaseModel):
    """凭证生成响应"""
    success: bool = Field(..., description="是否成功")
    voucher: Optional[VoucherData] = Field(None, description="凭证数据")
    voucher_file_path: Optional[str] = Field(None, description="凭证文件路径")
    message: str = Field(..., description="响应消息")
