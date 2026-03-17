import json
from services.validator import validate_document

# Test with payment data
data = {
    'payment_id': 'FK-2026-001',
    'department': '销售部',
    'applicant': '王哈哈',
    'date': '2026-10-01',
    'payee_name': '上海有限公司',
    'payee_bank': '中国银行杭州支行',
    'payee_account': '123456789101213',
    'amount': 1234.0,
    'amount_cn': '壹仟贰佰叁拾肆元整',
    'payment_method': 'bank_transfer',
    'reason': '招待费',
    'finance_approver': '张财务'
}

result = validate_document('payment', json.dumps(data))
print('Valid payment:', result.is_valid)
print('Errors:', result.errors)
print('Warnings:', result.warnings)
