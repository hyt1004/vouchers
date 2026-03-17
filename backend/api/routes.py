"""
API路由定义
包括文件上传、PDF解析、凭证生成等接口
"""

import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import List

from fastapi import APIRouter, UploadFile, File, HTTPException, Form
from fastapi.responses import FileResponse, JSONResponse

from models.models import (
    UploadResponse,
    ParseResponse,
    ValidationResult,
    VoucherResponse,
    ReimbursementData,
    PaymentData,
    DocumentType,
    VoucherData,
    VoucherLineItem,
)

router = APIRouter()

# 配置常量
ALLOWED_EXTENSIONS = {".pdf"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
UPLOAD_DIR = Path(__file__).parent.parent / "storage" / "uploads"
VOUCHER_DIR = Path(__file__).parent.parent / "storage" / "vouchers"

# 确保目录存在
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
VOUCHER_DIR.mkdir(parents=True, exist_ok=True)

# 上传文件元数据（file_id -> 报销单号/付款单号），用于列表显示
UPLOAD_META_PATH = UPLOAD_DIR.parent / "uploads_meta.json"


def _load_upload_meta() -> dict:
    """读取上传文件元数据（file_id -> document_id 等）"""
    if not UPLOAD_META_PATH.exists():
        return {}
    try:
        with open(UPLOAD_META_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _save_upload_meta(meta: dict) -> None:
    """保存上传文件元数据"""
    try:
        with open(UPLOAD_META_PATH, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def validate_file(file: UploadFile) -> tuple[bool, str]:
    """
    验证上传的文件

    Returns:
        (is_valid, error_message)
    """
    # 检查文件扩展名
    file_ext = os.path.splitext(file.filename)[1].lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        return False, f"不支持的文件格式: {file_ext}，仅支持PDF格式"

    return True, ""


@router.post("/files", response_model=UploadResponse)
async def upload_file(file: UploadFile = File(...)):
    """
    上传PDF文件接口

    - **file**: PDF文件（报销单或付款单）
    """
    # 验证文件
    is_valid, error_msg = validate_file(file)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error_msg)

    # 生成唯一文件ID
    file_id = str(uuid.uuid4())
    file_ext = os.path.splitext(file.filename)[1]

    # 保存文件
    file_name = f"{file_id}{file_ext}"
    file_path = UPLOAD_DIR / file_name

    # 读取文件内容并写入
    content = await file.read()

    # 检查文件大小
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail=f"文件大小超过限制({MAX_FILE_SIZE // 1024 // 1024}MB)")

    with open(file_path, "wb") as f:
        f.write(content)

    return UploadResponse(
        success=True,
        file_id=file_id,
        file_name=file.filename,
        file_size=len(content),
        file_path=str(file_path),
        message="文件上传成功"
    )


@router.post("/files/multiple", response_model=List[UploadResponse])
async def upload_multiple_files(files: List[UploadFile] = File(...)):
    """
    批量上传PDF文件接口

    - **files**: 多个PDF文件
    """
    responses = []

    for file in files:
        try:
            is_valid, error_msg = validate_file(file)
            if not is_valid:
                responses.append(UploadResponse(
                    success=False,
                    file_id="",
                    file_name=file.filename,
                    file_size=0,
                    file_path="",
                    message=error_msg
                ))
                continue

            # 生成唯一文件ID
            file_id = str(uuid.uuid4())
            file_ext = os.path.splitext(file.filename)[1]

            # 保存文件
            file_name = f"{file_id}{file_ext}"
            file_path = UPLOAD_DIR / file_name

            # 读取文件内容并写入
            content = await file.read()

            # 检查文件大小
            if len(content) > MAX_FILE_SIZE:
                responses.append(UploadResponse(
                    success=False,
                    file_id=file_id,
                    file_name=file.filename,
                    file_size=len(content),
                    file_path="",
                    message=f"文件大小超过限制({MAX_FILE_SIZE // 1024 // 1024}MB)"
                ))
                continue

            with open(file_path, "wb") as f:
                f.write(content)

            responses.append(UploadResponse(
                success=True,
                file_id=file_id,
                file_name=file.filename,
                file_size=len(content),
                file_path=str(file_path),
                message="文件上传成功"
            ))

        except Exception as e:
            responses.append(UploadResponse(
                success=False,
                file_id="",
                file_name=file.filename if file else "",
                file_size=0,
                file_path="",
                message=f"上传失败: {str(e)}"
            ))

    return responses


@router.post("/parse/{file_id}", response_model=ParseResponse)
async def parse_document(file_id: str):
    """
    解析PDF文件，提取单据信息

    - **file_id**: 上传文件的唯一标识
    """
    # 查找文件
    file_path = None
    for ext in ALLOWED_EXTENSIONS:
        potential_path = UPLOAD_DIR / f"{file_id}{ext}"
        if potential_path.exists():
            file_path = potential_path
            break

    if not file_path:
        raise HTTPException(status_code=404, detail="文件不存在，请先上传文件")

    # 调用PDF解析服务
    try:
        from services.pdf_parser import parse_pdf

        document_type, data = parse_pdf(str(file_path))

        # 解析成功后，按报销单号/付款单号记录到元数据，供文件列表显示
        doc_id = None
        if document_type == DocumentType.REIMBURSEMENT and data:
            doc_id = getattr(data, "reimbursement_id", None) or (data.get("reimbursement_id") if isinstance(data, dict) else None)
        elif document_type == DocumentType.PAYMENT and data:
            doc_id = getattr(data, "payment_id", None) or (data.get("payment_id") if isinstance(data, dict) else None)
        if doc_id:
            meta = _load_upload_meta()
            meta[file_id] = {"document_type": document_type.value, "document_id": doc_id}
            _save_upload_meta(meta)

        return ParseResponse(
            success=True,
            document_type=document_type,
            data=data,
            message="PDF解析成功"
        )

    except ValueError as e:
        return ParseResponse(
            success=False,
            document_type=DocumentType.UNKNOWN,
            data=None,
            message=f"解析失败: {str(e)}"
        )
    except Exception as e:
        return ParseResponse(
            success=False,
            document_type=DocumentType.UNKNOWN,
            data=None,
            message=f"解析出错: {str(e)}"
        )


@router.post("/validate", response_model=ValidationResult)
async def validate_document(
    document_type: str = Form(...),
    data: str = Form(...)
):
    """
    校验单据数据

    - **document_type**: 单据类型 (reimbursement/payment)
    - **data**: JSON字符串形式的单据数据
    """
    from services.validator import validate_document as do_validate
    return do_validate(document_type, data)


@router.post("/generate", response_model=VoucherResponse)
async def generate_voucher(
    document_type: str = Form(...),
    data: str = Form(...)
):
    """
    根据单据数据生成记账凭证

    - **document_type**: 单据类型 (reimbursement/payment)
    - **data**: JSON字符串形式的单据数据
    """
    from services.voucher_gen import generate_voucher as do_generate
    return do_generate(document_type, data)


@router.get("/voucher/{voucher_id}")
async def get_voucher(voucher_id: str):
    """
    获取凭证详情

    - **voucher_id**: 凭证编号
    """
    from services.voucher_gen import get_voucher as do_get_voucher
    voucher = do_get_voucher(voucher_id)
    if not voucher:
        raise HTTPException(status_code=404, detail="凭证不存在")
    return {"success": True, "voucher": voucher}


@router.get("/voucher/{voucher_id}/export")
async def export_voucher(voucher_id: str, format: str = "pdf"):
    """
    导出凭证

    - **voucher_id**: 凭证编号
    - **format**: 导出格式 (pdf/excel/json)
    """
    from services.voucher_gen import get_voucher as do_get_voucher
    from services.voucher_gen import VoucherData

    voucher = do_get_voucher(voucher_id)
    if not voucher:
        raise HTTPException(status_code=404, detail="凭证不存在")

    if format == "json":
        # 返回JSON格式
        import json
        return JSONResponse(
            content=json.loads(voucher.model_dump_json()),
            media_type="application/json"
        )

    elif format == "pdf":
        # 生成PDF
        from services.voucher_gen import generate_voucher_pdf
        try:
            pdf_path = generate_voucher_pdf(voucher)
            return FileResponse(
                pdf_path,
                media_type="application/pdf",
                filename=f"{voucher_id}.pdf"
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"PDF生成失败: {str(e)}")

    else:
        raise HTTPException(status_code=400, detail=f"不支持的导出格式: {format}")


@router.get("/files")
async def list_files():
    """
    获取已上传文件列表。
    若该文件已解析过，文件名显示为报销单号或付款单号（如 BX-2026-XXX.pdf / FK-2026-XXX.pdf），否则为上传时的 UUID 文件名。
    """
    meta = _load_upload_meta()
    files = []
    for f in UPLOAD_DIR.iterdir():
        if f.is_file():
            stat = f.stat()
            file_id = f.stem
            # 已解析过的文件按单号显示名称
            display_name = f.name
            if file_id in meta and meta[file_id].get("document_id"):
                display_name = meta[file_id]["document_id"] + ".pdf"
            files.append({
                "file_id": file_id,
                "file_name": display_name,
                "file_size": stat.st_size,
                "upload_time": datetime.fromtimestamp(stat.st_mtime).isoformat()
            })

    return {"files": files, "total": len(files)}


@router.delete("/files/{file_id}")
async def delete_file(file_id: str):
    """
    删除上传的文件

    - **file_id**: 文件唯一标识
    """
    for ext in ALLOWED_EXTENSIONS:
        file_path = UPLOAD_DIR / f"{file_id}{ext}"
        if file_path.exists():
            file_path.unlink()
            # 同步删除该文件的元数据（单号显示名）
            meta = _load_upload_meta()
            if file_id in meta:
                del meta[file_id]
                _save_upload_meta(meta)
            return {"success": True, "message": "文件删除成功"}

    raise HTTPException(status_code=404, detail="文件不存在")


@router.delete("/voucher/{voucher_id}")
async def delete_voucher(voucher_id: str):
    """
    删除凭证

    - **voucher_id**: 凭证编号
    """
    from services.voucher_gen import delete_voucher as do_delete_voucher
    success = do_delete_voucher(voucher_id)
    if not success:
        raise HTTPException(status_code=404, detail="凭证不存在")
    return {"success": True, "message": "凭证删除成功"}
