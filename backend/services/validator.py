"""
单据校验服务
负责校验报销单和付款单数据的完整性和一致性
"""

import json
import re
from typing import Optional

from models.models import (
    ReimbursementData,
    PaymentData,
    ValidationResult,
    DocumentType,
)


class DocumentValidator:
    """单据数据校验器"""

    # 阿拉伯数字转中文大写数字映射
    DIGIT_TO_CN = {
        '0': '零', '1': '壹', '2': '贰', '3': '叁', '4': '肆',
        '5': '伍', '6': '陆', '7': '柒', '8': '捌', '9': '玖'
    }

    @classmethod
    def validate(
        cls,
        document_type: str,
        data: str | dict
    ) -> ValidationResult:
        """
        校验单据数据

        Args:
            document_type: 单据类型 (reimbursement/payment)
            data: JSON字符串或字典形式的单据数据

        Returns:
            ValidationResult: 校验结果
        """
        errors = []
        warnings = []

        # 解析数据
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except json.JSONDecodeError:
                return ValidationResult(
                    is_valid=False,
                    errors=["JSON格式解析失败"],
                    warnings=[]
                )

        # 根据类型校验
        if document_type == "reimbursement":
            return cls._validate_reimbursement(data)
        elif document_type == "payment":
            return cls._validate_payment(data)
        else:
            return ValidationResult(
                is_valid=False,
                errors=[f"未知的单据类型: {document_type}"],
                warnings=[]
            )

    @classmethod
    def _validate_reimbursement(cls, data: dict) -> ValidationResult:
        """校验报销单"""
        errors = []
        warnings = []

        # 1. 必填字段校验
        required_fields = {
            "reimbursement_id": "报销单编号",
            "department": "报销部门",
            "applicant": "报销人",
            "date": "报销日期",
            "total_amount": "报销金额"
        }

        for field, name in required_fields.items():
            if not data.get(field):
                errors.append(f"缺少必填字段: {name}")

        # 2. 金额校验
        total_amount = data.get("total_amount")
        total_amount_cn = data.get("total_amount_cn")

        if total_amount is not None and total_amount_cn:
            # 验证大写金额是否正确
            expected_cn = cls._convert_to_cn_amount(total_amount)
            if expected_cn != total_amount_cn:
                warnings.append(
                    f"金额大写不正确: 实际应为 '{expected_cn}'，当前为 '{total_amount_cn}'"
                )

        # 3. 实际应报金额校验
        actual_amount = data.get("actual_amount")
        advance_paid = data.get("advance_paid", 0)
        if total_amount is not None and advance_paid is not None:
            expected_actual = total_amount - advance_paid
            if actual_amount is None:
                warnings.append("缺少实际应报金额，将自动计算")
            elif abs(actual_amount - expected_actual) > 0.01:
                errors.append(
                    f"实际应报金额计算错误: {total_amount} - {advance_paid} = {expected_actual}，实际为 {actual_amount}"
                )

        # 4. 明细行校验
        line_items = data.get("line_items", [])
        if not line_items:
            errors.append("缺少费用明细行")
        else:
            # 计算明细金额合计
            calculated_total = sum(
                item.get("amount", 0) for item in line_items
            )
            if total_amount is not None and abs(calculated_total - total_amount) > 0.01:
                errors.append(
                    f"明细金额合计 ({calculated_total}) 与报销金额 ({total_amount}) 不一致"
                )

            # 检查明细行必填字段
            for i, item in enumerate(line_items, 1):
                if not item.get("item_name"):
                    errors.append(f"明细行 {i}: 缺少项目名称")
                if item.get("amount") is None:
                    errors.append(f"明细行 {i}: 缺少金额")

        # 5. 审批签字校验（缺失则校验不通过）
        approval_fields = {
            "department_approver": "部门负责人",
            "finance_approver": "财务审核",
            "general_manager_approver": "总经理",
            "cashier": "出纳"
        }

        missing_approvals = []
        for field, name in approval_fields.items():
            if not data.get(field):
                missing_approvals.append(name)

        if missing_approvals:
            errors.append(f"缺少审批签字: {', '.join(missing_approvals)}")

        # 6. 收款账户校验
        payee_account = data.get("payee_account")
        if not payee_account:
            warnings.append("缺少收款账户信息")
        else:
            required_account_fields = {
                "account_name": "户名",
                "bank_name": "开户行",
                "account_number": "账号"
            }
            for field, name in required_account_fields.items():
                if not payee_account.get(field):
                    warnings.append(f"收款账户缺少{name}")

        # 7. 附件张数校验
        attachment_count = data.get("attachment_count")
        if attachment_count is not None and attachment_count < 0:
            errors.append("附件张数不能为负数")

        is_valid = len(errors) == 0
        return ValidationResult(
            is_valid=is_valid,
            errors=errors,
            warnings=warnings
        )

    @classmethod
    def _validate_payment(cls, data: dict) -> ValidationResult:
        """校验付款单"""
        errors = []
        warnings = []

        # 1. 必填字段校验
        required_fields = {
            "payment_id": "付款单号",
            "department": "申请部门",
            "applicant": "申请人",
            "date": "申请日期",
            "payee_name": "收款单位",
            "amount": "付款金额"
        }

        for field, name in required_fields.items():
            if not data.get(field):
                errors.append(f"缺少必填字段: {name}")

        # 2. 金额校验
        amount = data.get("amount")
        amount_cn = data.get("amount_cn")

        if amount is not None and amount_cn:
            expected_cn = cls._convert_to_cn_amount(amount)
            if expected_cn != amount_cn:
                warnings.append(
                    f"金额大写不正确: 实际应为 '{expected_cn}'，当前为 '{amount_cn}'"
                )

        # 3. 收款方信息校验
        if not data.get("payee_bank"):
            warnings.append("缺少收款方开户行")
        if not data.get("payee_account"):
            warnings.append("缺少收款方账号")

        # 4. 明细行校验
        line_items = data.get("line_items", [])
        if line_items:
            calculated_total = sum(
                item.get("amount", 0) for item in line_items
            )
            if amount is not None and abs(calculated_total - amount) > 0.01:
                warnings.append(
                    f"明细金额合计 ({calculated_total}) 与付款金额 ({amount}) 不一致"
                )

        # 5. 审批签字校验（缺失则校验不通过）
        approval_fields = {
            "department_approver": "部门负责人",
            "finance_approver": "财务审核",
            "general_manager_approver": "总经理",
            "cashier": "出纳"
        }

        missing_approvals = []
        for field, name in approval_fields.items():
            if not data.get(field):
                missing_approvals.append(name)

        if missing_approvals:
            errors.append(f"缺少审批签字: {', '.join(missing_approvals)}")

        # 6. 付款方式校验
        payment_method = data.get("payment_method")
        if payment_method and payment_method not in [
            "bank_transfer", "telegraphic_transfer", "draft", "cash"
        ]:
            warnings.append(f"未知的付款方式: {payment_method}")

        is_valid = len(errors) == 0
        return ValidationResult(
            is_valid=is_valid,
            errors=errors,
            warnings=warnings
        )

    @classmethod
    def _convert_to_cn_amount(cls, amount: float) -> str:
        """
        将数字金额转换为中文大写

        Args:
            amount: 数字金额

        Returns:
            中文大写金额字符串
        """
        if amount is None:
            return ""

        # 转换为两位小数
        amount = round(float(amount), 2)
        amount_str = f"{amount:.2f}"

        # 分离整数和小数部分
        parts = amount_str.split(".")
        integer_part = parts[0]
        decimal_part = parts[1]

        # 中文大写单位
        units = ["", "拾", "佰", "仟", "万", "拾", "佰", "仟", "亿"]
        cn_digits = ["零", "壹", "贰", "叁", "肆", "伍", "陆", "柒", "捌", "玖"]

        result = ""
        integer_len = len(integer_part)

        # 处理整数部分
        has_zero = False  # 标记是否需要加"零"
        for i, digit in enumerate(integer_part):
            pos = integer_len - i - 1
            if digit != '0':
                if has_zero:
                    result += "零"
                    has_zero = False
                result += cn_digits[int(digit)] + units[pos]
            else:
                has_zero = True

        # 处理特殊情况：只有零或者全是零
        if result == "":
            result = "零"

        # 添加"元"
        result += "元"

        # 处理小数部分
        if decimal_part == "00":
            result += "整"
        else:
            # 角
            if decimal_part[0] != '0':
                result += cn_digits[int(decimal_part[0])] + "角"
            # 分
            if decimal_part[1] != '0':
                result += cn_digits[int(decimal_part[1])] + "分"

        return result


def validate_document(
    document_type: str,
    data: str | dict
) -> ValidationResult:
    """
    校验单据数据（便捷函数）

    Args:
        document_type: 单据类型
        data: 单据数据

    Returns:
        校验结果
    """
    return DocumentValidator.validate(document_type, data)
