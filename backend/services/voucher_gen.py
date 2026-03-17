"""
凭证生成服务
负责将报销单/付款单数据转换为记账凭证
"""

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional
from xml.sax.saxutils import escape

from models.models import (
    ReimbursementData,
    PaymentData,
    VoucherData,
    VoucherLineItem,
    VoucherResponse,
)


class VoucherGenerator:
    """凭证生成器"""

    # 常用会计科目
    EXPENSE_ACCOUNTS = {
        "招待费": "管理费用-业务招待费",
        "差旅费": "管理费用-差旅费",
        "交通费": "管理费用-交通费",
        "办公费": "管理费用-办公费",
        "住宿费": "管理费用-差旅费",
        "餐饮费": "管理费用-业务招待费",
        "培训费": "管理费用-职工教育经费",
        "会议费": "管理费用-会议费",
        "咨询费": "管理费用-咨询费",
        "维修费": "管理费用-维修费",
        "水电费": "管理费用-水电费",
        "通信费": "管理费用-通信费",
        "采购": "原材料/库存商品",
        "货款": "应付账款",
    }

    # 默认费用科目
    DEFAULT_EXPENSE_ACCOUNT = "管理费用-其他"

    # 银行存款科目
    BANK_ACCOUNT = "银行存款"

    # 现金科目
    CASH_ACCOUNT = "库存现金"

    # 预付款科目
    PREPAID_ACCOUNT = "其他应收款-预付款"

    # 应付账款科目
    PAYABLE_ACCOUNT = "应付账款"

    @classmethod
    def generate(
        cls,
        document_type: str,
        data: dict | str
    ) -> VoucherResponse:
        """
        根据单据数据生成记账凭证

        Args:
            document_type: 单据类型 (reimbursement/payment)
            data: 单据数据（字典或JSON字符串）

        Returns:
            VoucherResponse: 凭证生成结果
        """
        # 解析数据
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except json.JSONDecodeError:
                return VoucherResponse(
                    success=False,
                    voucher=None,
                    message="JSON格式解析失败"
                )

        # 根据单据类型生成凭证
        if document_type == "reimbursement":
            return cls._generate_from_reimbursement(data)
        elif document_type == "payment":
            return cls._generate_from_payment(data)
        else:
            return VoucherResponse(
                success=False,
                voucher=None,
                message=f"未知的单据类型: {document_type}"
            )

    @classmethod
    def _generate_from_reimbursement(cls, data: dict) -> VoucherResponse:
        """从报销单生成凭证"""
        try:
            # 提取关键信息
            reimbursement_id = data.get("reimbursement_id", "")
            department = data.get("department", "")
            applicant = data.get("applicant", "")
            date = data.get("date", datetime.now().strftime("%Y-%m-%d"))
            total_amount = float(data.get("total_amount", 0))
            advance_paid = float(data.get("advance_paid", 0))
            actual_amount = float(data.get("actual_amount", total_amount - advance_paid))
            line_items = data.get("line_items", [])

            # 生成凭证编号
            voucher_id = f"PZ-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:4]}"

            voucher_line_items = []

            # 费用明细行
            if line_items:
                for idx, item in enumerate(line_items):
                    item_name = item.get("item_name", "")
                    amount = float(item.get("amount", 0))

                    if amount > 0:
                        # 确定费用科目
                        expense_account = cls._get_expense_account(item_name)

                        # 摘要
                        summary = f"{department}-{applicant}-{item_name}"

                        # 借方分录（费用）
                        voucher_line_items.append(VoucherLineItem(
                            line_number=len(voucher_line_items) + 1,
                            summary=summary,
                            debit_account=expense_account,
                            credit_account=None,
                            amount=round(amount, 2),
                            auxiliary_accounting={
                                "部门": department,
                                "个人": applicant
                            } if department or applicant else None
                        ))
            else:
                # 无明细时，直接生成一条
                summary = f"{department}-{applicant}-报销费用"
                expense_account = cls.DEFAULT_EXPENSE_ACCOUNT
                voucher_line_items.append(VoucherLineItem(
                    line_number=1,
                    summary=summary,
                    debit_account=expense_account,
                    credit_account=None,
                    amount=round(actual_amount, 2),
                    auxiliary_accounting={
                        "部门": department,
                        "个人": applicant
                    } if department or applicant else None
                ))

            # 处理预支款
            if advance_paid > 0:
                # 冲销预付款
                voucher_line_items.append(VoucherLineItem(
                    line_number=len(voucher_line_items) + 1,
                    summary=f"{department}-{applicant}-冲销预支款",
                    debit_account="其他应收款-预付款",
                    credit_account=None,
                    amount=round(advance_paid, 2),
                    auxiliary_accounting={"个人": applicant} if applicant else None
                ))

            # 贷方分录（银行/现金）
            credit_account = cls.BANK_ACCOUNT
            summary = f"{reimbursement_id}-{applicant}-付款"

            voucher_line_items.append(VoucherLineItem(
                line_number=len(voucher_line_items) + 1,
                summary=summary,
                debit_account=None,
                credit_account=credit_account,
                amount=round(actual_amount, 2),
                auxiliary_accounting={"户名": data.get("payee_account", {}).get("account_name", "")} if data.get("payee_account") else None
            ))

            # 计算合计
            total_debit = sum(item.amount for item in voucher_line_items if item.debit_account)
            total_credit = sum(item.amount for item in voucher_line_items if item.credit_account)

            # 构建凭证数据
            voucher = VoucherData(
                voucher_id=voucher_id,
                voucher_date=date,
                voucher_word="记",
                attachment_count=data.get("attachment_count", len(line_items)),
                maker="系统",
                line_items=voucher_line_items,
                total_debit=round(total_debit, 2),
                total_credit=round(total_credit, 2),
                source_document_type="reimbursement",
                source_document_id=reimbursement_id
            )

            return VoucherResponse(
                success=True,
                voucher=voucher,
                message="凭证生成成功"
            )

        except Exception as e:
            return VoucherResponse(
                success=False,
                voucher=None,
                message=f"凭证生成失败: {str(e)}"
            )

    @classmethod
    def _generate_from_payment(cls, data: dict) -> VoucherResponse:
        """从付款单生成凭证"""
        try:
            # 提取关键信息
            payment_id = data.get("payment_id", "")
            department = data.get("department", "")
            applicant = data.get("applicant", "")
            date = data.get("date", datetime.now().strftime("%Y-%m-%d"))
            payee_name = data.get("payee_name", "")
            amount = float(data.get("amount", 0))
            reason = data.get("reason", "")
            line_items = data.get("line_items", [])

            # 生成凭证编号
            voucher_id = f"PZ-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:4]}"

            voucher_line_items = []

            # 判断付款性质
            payment_for = reason or payee_name

            # 借方科目判断
            if any(keyword in payment_for for keyword in ["采购", "货款", "材料"]):
                # 采购付款 - 借原材料/库存商品
                debit_account = "库存商品"
            elif any(keyword in payment_for for keyword in ["预付", "定金"]):
                # 预付款 - 借预付款项
                debit_account = cls.PREPAID_ACCOUNT
            else:
                # 其他付款 - 借应付账款
                debit_account = cls.PAYABLE_ACCOUNT

            # 摘要
            summary = f"{department}-{payee_name}-{reason}"

            # 借方分录
            voucher_line_items.append(VoucherLineItem(
                line_number=1,
                summary=summary,
                debit_account=debit_account,
                credit_account=None,
                amount=round(amount, 2),
                auxiliary_accounting={"单位": payee_name} if payee_name else None
            ))

            # 贷方分录
            payment_method = data.get("payment_method", "bank_transfer")
            if payment_method == "cash":
                credit_account = cls.CASH_ACCOUNT
            else:
                credit_account = cls.BANK_ACCOUNT

            voucher_line_items.append(VoucherLineItem(
                line_number=2,
                summary=summary,
                debit_account=None,
                credit_account=credit_account,
                amount=round(amount, 2),
                auxiliary_accounting={"开户行": data.get("payee_bank", ""), "账号": data.get("payee_account", "")} if data.get("payee_bank") or data.get("payee_account") else None
            ))

            # 计算合计
            total_debit = sum(item.amount for item in voucher_line_items if item.debit_account)
            total_credit = sum(item.amount for item in voucher_line_items if item.credit_account)

            # 构建凭证数据
            voucher = VoucherData(
                voucher_id=voucher_id,
                voucher_date=date,
                voucher_word="记",
                attachment_count=1,
                maker="系统",
                line_items=voucher_line_items,
                total_debit=round(total_debit, 2),
                total_credit=round(total_credit, 2),
                source_document_type="payment",
                source_document_id=payment_id
            )

            return VoucherResponse(
                success=True,
                voucher=voucher,
                message="凭证生成成功"
            )

        except Exception as e:
            return VoucherResponse(
                success=False,
                voucher=None,
                message=f"凭证生成失败: {str(e)}"
            )

    @classmethod
    def _get_expense_account(cls, item_name: str) -> str:
        """根据项目名称获取对应的费用科目"""
        if not item_name:
            return cls.DEFAULT_EXPENSE_ACCOUNT

        # 精确匹配
        for key, account in cls.EXPENSE_ACCOUNTS.items():
            if key in item_name:
                return account

        # 模糊匹配
        item_lower = item_name.lower()
        if "差旅" in item_name or "旅" in item_name:
            return "管理费用-差旅费"
        if "招待" in item_name or "餐饮" in item_name:
            return "管理费用-业务招待费"
        if "交通" in item_name or "车" in item_name:
            return "管理费用-交通费"
        if "办公" in item_name:
            return "管理费用-办公费"
        if "培训" in item_name:
            return "管理费用-职工教育经费"
        if "会议" in item_name:
            return "管理费用-会议费"

        return cls.DEFAULT_EXPENSE_ACCOUNT


# 凭证存储（内存中，实际项目可使用数据库）
VOUCHER_STORAGE: dict[str, VoucherData] = {}


def generate_voucher(
    document_type: str,
    data: dict | str
) -> VoucherResponse:
    """
    生成凭证（便捷函数）

    Args:
        document_type: 单据类型
        data: 单据数据

    Returns:
        VoucherResponse: 凭证生成结果
    """
    result = VoucherGenerator.generate(document_type, data)

    # 保存到存储
    if result.success and result.voucher:
        VOUCHER_STORAGE[result.voucher.voucher_id] = result.voucher

    return result


def get_voucher(voucher_id: str) -> VoucherData | None:
    """
    获取凭证

    Args:
        voucher_id: 凭证编号

    Returns:
        VoucherData: 凭证数据，不存在返回None
    """
    return VOUCHER_STORAGE.get(voucher_id)


def delete_voucher(voucher_id: str) -> bool:
    """
    删除凭证

    Args:
        voucher_id: 凭证编号

    Returns:
        bool: 是否删除成功
    """
    if voucher_id not in VOUCHER_STORAGE:
        return False

    # 从内存存储中删除
    del VOUCHER_STORAGE[voucher_id]

    # 删除关联的 PDF 文件（如果存在）
    # from pathlib import Path
    # voucher_dir = Path(__file__).parent.parent / "storage" / "vouchers" / "pdfs"
    # pdf_file = voucher_dir / f"{voucher_id}.pdf"
    # if pdf_file.exists():
    #     pdf_file.unlink()

    return True


def save_voucher(voucher: VoucherData) -> bool:
    """
    保存凭证

    Args:
        voucher: 凭证数据

    Returns:
        bool: 是否保存成功
    """
    try:
        VOUCHER_STORAGE[voucher.voucher_id] = voucher
        return True
    except Exception:
        return False


def list_vouchers() -> list[VoucherData]:
    """
    获取所有凭证列表

    Returns:
        list[VoucherData]: 凭证列表
    """
    return list(VOUCHER_STORAGE.values())


def generate_voucher_pdf(voucher: VoucherData) -> str:
    """
    生成凭证PDF文件

    Args:
        voucher: 凭证数据

    Returns:
        str: PDF文件路径
    """
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
    except ImportError:
        raise ImportError("请安装 reportlab: pip install reportlab")

    # 注册中文字体 (macOS)
    font_paths = [
        '/System/Library/Fonts/Supplemental/Songti.ttc',
        '/System/Library/Fonts/STHeiti Medium.ttc',
        '/Library/Fonts/Arial Unicode.ttf',
    ]
    chinese_font_name = None
    for font_path in font_paths:
        if Path(font_path).exists():
            try:
                pdfmetrics.registerFont(TTFont('ChineseFont', font_path))
                chinese_font_name = 'ChineseFont'
                break
            except Exception:
                continue

    # 如果没有中文字体，使用默认字体
    if chinese_font_name is None:
        chinese_font_name = 'Helvetica'

    # 创建PDF保存目录
    voucher_dir = Path(__file__).parent.parent / "storage" / "vouchers"
    voucher_dir.mkdir(parents=True, exist_ok=True)

    # PDF文件路径
    pdf_path = voucher_dir / f"{voucher.voucher_id}.pdf"

    # 创建PDF文档
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=20*mm,
        rightMargin=20*mm,
        topMargin=15*mm,
        bottomMargin=15*mm
    )

    # 样式
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontName=chinese_font_name,
        fontSize=16,
        alignment=1,
        spaceAfter=10
    )
    # 表格内可换行段落样式（摘要列）
    body_style = ParagraphStyle(
        'VoucherBody',
        fontName=chinese_font_name,
        fontSize=8,
        leading=10,
    )
    normal_style = styles['Normal']

    # 构建内容
    elements = []

    # 标题
    title = Paragraph(f"记账凭证", title_style)
    elements.append(title)

    # 凭证基本信息
    basic_info = [
        ["凭证编号:", voucher.voucher_id, "凭证日期:", voucher.voucher_date],
        ["凭证字:", voucher.voucher_word, "附件数量:", str(voucher.attachment_count)],
        ["制单人:", voucher.maker, "来源单据:", f"{voucher.source_document_type} / {voucher.source_document_id}"],
    ]

    for row in basic_info:
        table = Table([row], colWidths=[30*mm, 50*mm, 30*mm, 50*mm])
        table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, 0), chinese_font_name),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOX', (0, 0), (-1, -1), 0.25, colors.lightgrey),
            ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.lightgrey),
        ]))
        elements.append(table)
        elements.append(Spacer(1, 5))

    # 分录表格：表头 + 数据行 + 合计行 合并为一张表，便于边框对齐、摘要列自动换行
    elements.append(Spacer(1, 10))
    # 总宽不超过页面可用宽度 170mm（A4 210mm - 左右边距各 20mm）
    col_widths = [12*mm, 56*mm, 34*mm, 34*mm, 34*mm]
    table_data = [["行号", "摘要", "借方科目", "贷方科目", "金额"]]
    for item in voucher.line_items:
        amount_str = f"{float(item.amount):,.2f}"
        table_data.append([
            str(item.line_number),
            Paragraph(escape(item.summary or ""), body_style),
            item.debit_account or "",
            item.credit_account or "",
            amount_str,
        ])
    table_data.append([
        "",
        "合计",
        "",
        "",
        f"{float(voucher.total_debit):,.2f}",
    ])
    main_table = Table(table_data, colWidths=col_widths, repeatRows=1)
    main_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), chinese_font_name),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('FONTSIZE', (0, 1), (-1, -2), 8),
        ('FONTSIZE', (0, -1), (-1, -1), 9),
        ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
        ('ALIGN', (0, 0), (0, -1), 'CENTER'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('ALIGN', (2, 0), (3, -1), 'CENTER'),
        ('ALIGN', (4, 0), (4, -1), 'RIGHT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -2), 6),
        ('TOPPADDING', (0, -1), (-1, -1), 8),
        ('BOTTOMPADDING', (0, -1), (-1, -1), 6),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.black),
        ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.black),
        ('LINEABOVE', (0, -1), (-1, -1), 0.5, colors.black),
    ]))
    elements.append(main_table)

    # 签名行
    elements.append(Spacer(1, 20))
    signature_info = [
        ["审核:", "", "出纳:", "", "记账:", "", "制单:", voucher.maker]
    ]
    sig_table = Table(signature_info, colWidths=[20*mm, 25*mm, 20*mm, 25*mm, 20*mm, 25*mm, 20*mm, 25*mm])
    sig_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), chinese_font_name),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOX', (0, 0), (-1, -1), 0.25, colors.lightgrey),
        ('INNERGRID', (0, 0), (-1, -1), 0.25, colors.lightgrey),
    ]))
    elements.append(sig_table)

    # 生成PDF
    doc.build(elements)

    return str(pdf_path)
