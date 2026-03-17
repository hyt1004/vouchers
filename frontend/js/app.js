/**
 * 应用主逻辑
 * 处理页面交互和业务逻辑
 */

// 应用状态
const AppState = {
    currentTab: 'upload',
    uploadedFiles: [],
    vouchers: [],
    currentDocument: null,
    currentVoucherId: null
};

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', () => {
    initApp();
});

function initApp() {
    initTabs();
    initUpload();
    initFileInput();
    initModal();
    initRefreshButtons();
    console.log('应用初始化完成');
}

/* ==================== 标签页切换 ==================== */

function initTabs() {
    const navItems = document.querySelectorAll('.nav-item');
    const panels = document.querySelectorAll('.panel');

    navItems.forEach(item => {
        item.addEventListener('click', (e) => {
            e.preventDefault();
            const tab = item.dataset.tab;

            // 更新导航状态
            navItems.forEach(nav => nav.classList.remove('active'));
            item.classList.add('active');

            // 更新面板显示
            panels.forEach(panel => panel.classList.remove('active'));
            document.getElementById(`${tab}-panel`).classList.add('active');

            // 更新状态
            AppState.currentTab = tab;

            // 加载对应数据
            if (tab === 'files') {
                loadFileList();
            } else if (tab === 'vouchers') {
                loadVoucherList();
            }
        });
    });
}

/* ==================== 文件上传 ==================== */

function initUpload() {
    const uploadZone = document.getElementById('upload-zone');

    // 拖拽上传
    uploadZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadZone.classList.add('dragover');
    });

    uploadZone.addEventListener('dragleave', () => {
        uploadZone.classList.remove('dragover');
    });

    uploadZone.addEventListener('drop', async (e) => {
        e.preventDefault();
        uploadZone.classList.remove('dragover');

        const files = e.dataTransfer.files;
        if (files.length > 0) {
            await handleFilesUpload(files);
        }
    });
}

function initFileInput() {
    const selectBtn = document.getElementById('select-file-btn');
    const fileInput = document.getElementById('file-input');

    selectBtn.addEventListener('click', () => {
        fileInput.click();
    });

    fileInput.addEventListener('change', async (e) => {
        const files = e.target.files;
        if (files.length > 0) {
            await handleFilesUpload(files);
        }
        // 清空input以便重复选择同一文件
        fileInput.value = '';
    });
}

async function handleFilesUpload(files) {
    const validFiles = Array.from(files).filter(file => {
        if (!file.name.toLowerCase().endsWith('.pdf')) {
            Utils.showToast(`文件 ${file.name} 不是PDF格式，已跳过`, 'warning');
            return false;
        }
        if (file.size > 10 * 1024 * 1024) {
            Utils.showToast(`文件 ${file.name} 超过10MB限制，已跳过`, 'warning');
            return false;
        }
        return true;
    });

    if (validFiles.length === 0) return;

    for (const file of validFiles) {
        try {
            await uploadSingleFile(file);
        } catch (error) {
            Utils.showToast(`文件 ${file.name} 上传失败: ${error.message}`, 'error');
        }
    }
}

async function uploadSingleFile(file) {
    const uploadProgress = document.getElementById('upload-progress');
    const progressFill = uploadProgress.querySelector('.progress-fill');
    const progressPercent = uploadProgress.querySelector('.progress-percent');
    const progressFilename = uploadProgress.querySelector('.progress-filename');

    uploadProgress.style.display = 'block';
    progressFilename.textContent = file.name;
    progressPercent.textContent = '0%';
    progressFill.style.width = '0%';

    try {
        const result = await Api.uploadFile(file, (percent) => {
            progressPercent.textContent = `${percent}%`;
            progressFill.style.width = `${percent}%`;
        });

        // 保存到应用状态
        AppState.uploadedFiles.push({
            fileId: result.file_id,
            fileName: result.file_name,
            fileSize: result.file_size,
            filePath: result.file_path,
            uploadTime: new Date()
        });

        // 渲染上传列表
        renderUploadedFiles();

        Utils.showToast(`${file.name} 上传成功`, 'success');

        // 自动解析文件
        await parseUploadedFile(result.file_id);

    } catch (error) {
        Utils.showToast(`上传失败: ${error.message}`, 'error');
    } finally {
        uploadProgress.style.display = 'none';
    }
}

async function parseUploadedFile(fileId) {
    try {
        const result = await Api.parseDocument(fileId);

        // 更新文件状态
        const file = AppState.uploadedFiles.find(f => f.fileId === fileId);
        if (file) {
            file.parsed = true;
            file.documentType = result.document_type;
            file.data = result.data;
        }

        // 重新渲染
        renderUploadedFiles();

        if (result.success) {
            Utils.showToast(`文件解析成功: ${Utils.getDocumentTypeName(result.document_type)}`, 'success');
        } else {
            Utils.showToast(`解析警告: ${result.message}`, 'warning');
        }

    } catch (error) {
        Utils.showToast(`解析失败: ${error.message}`, 'error');
    }
}

function renderUploadedFiles() {
    const container = document.getElementById('upload-file-list');

    if (AppState.uploadedFiles.length === 0) {
        container.innerHTML = '';
        return;
    }

    container.innerHTML = AppState.uploadedFiles.map(file => `
        <div class="file-item" data-file-id="${file.fileId}">
            <div class="file-info">
                <div class="file-icon">
                    <i class="ri-file-pdf-line"></i>
                </div>
                <div>
                    <div class="file-name">${file.fileName}</div>
                    <div class="file-meta">
                        ${Utils.formatFileSize(file.fileSize)}
                        ${file.parsed ? `<span class="tag tag-success" style="margin-left: 8px;">${Utils.getDocumentTypeName(file.documentType)}</span>` : ''}
                    </div>
                </div>
            </div>
            <div class="file-actions">
                <button class="btn btn-sm btn-secondary view-btn" data-file-id="${file.fileId}">
                    <i class="ri-eye-line"></i> 查看
                </button>
                <button class="btn btn-sm btn-danger delete-btn" data-file-id="${file.fileId}">
                    <i class="ri-delete-bin-line"></i>
                </button>
            </div>
        </div>
    `).join('');

    // 绑定事件
    container.querySelectorAll('.view-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const fileId = btn.dataset.fileId;
            showDocumentModal(fileId);
        });
    });

    container.querySelectorAll('.delete-btn').forEach(btn => {
        btn.addEventListener('click', async () => {
            const fileId = btn.dataset.fileId;
            await deleteUploadedFile(fileId);
        });
    });
}

async function deleteUploadedFile(fileId) {
    try {
        await Api.deleteFile(fileId);
        AppState.uploadedFiles = AppState.uploadedFiles.filter(f => f.fileId !== fileId);
        renderUploadedFiles();
        Utils.showToast('文件删除成功', 'success');
    } catch (error) {
        Utils.showToast(`删除失败: ${error.message}`, 'error');
    }
}

/* ==================== 文件管理 ==================== */

async function loadFileList() {
    try {
        const result = await Api.getFileList();
        renderFileTable(result.files || []);
    } catch (error) {
        Utils.showToast(`加载文件列表失败: ${error.message}`, 'error');
    }
}

function renderFileTable(files) {
    const tbody = document.getElementById('files-table-body');

    if (!files || files.length === 0) {
        tbody.innerHTML = `
            <tr class="empty-row">
                <td colspan="4" class="empty-state">
                    <i class="ri-folder-open-line"></i>
                    <p>暂无上传文件</p>
                </td>
            </tr>
        `;
        return;
    }

    tbody.innerHTML = files.map(file => `
        <tr>
            <td>
                <div class="file-info">
                    <div class="file-icon">
                        <i class="ri-file-pdf-line"></i>
                    </div>
                    <span>${file.file_name}</span>
                </div>
            </td>
            <td>${Utils.formatFileSize(file.file_size)}</td>
            <td>${Utils.formatDateTime(file.upload_time)}</td>
            <td>
                <div class="file-actions">
                    <button class="btn btn-sm btn-secondary view-file-btn" data-file-id="${file.file_id}">
                        <i class="ri-eye-line"></i> 查看
                    </button>
                    <button class="btn btn-sm btn-danger delete-file-btn" data-file-id="${file.file_id}">
                        <i class="ri-delete-bin-line"></i>
                    </button>
                </div>
            </td>
        </tr>
    `).join('');

    // 绑定事件
    tbody.querySelectorAll('.view-file-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            showDocumentModal(btn.dataset.fileId);
        });
    });

    tbody.querySelectorAll('.delete-file-btn').forEach(btn => {
        btn.addEventListener('click', async () => {
            try {
                await Api.deleteFile(btn.dataset.fileId);
                await loadFileList();
                Utils.showToast('文件删除成功', 'success');
            } catch (error) {
                Utils.showToast(`删除失败: ${error.message}`, 'error');
            }
        });
    });
}

function initRefreshButtons() {
    document.getElementById('refresh-files-btn')?.addEventListener('click', loadFileList);
    document.getElementById('refresh-vouchers-btn')?.addEventListener('click', loadVoucherList);
}

/* ==================== 单据详情模态框 ==================== */

function initModal() {
    // 单据详情模态框
    const documentModal = document.getElementById('document-modal');
    const modalClose = document.getElementById('modal-close');
    const modalOverlay = documentModal.querySelector('.modal-overlay');

    modalClose.addEventListener('click', () => closeModal('document-modal'));
    modalOverlay.addEventListener('click', () => closeModal('document-modal'));

    // 凭证详情模态框
    const voucherModal = document.getElementById('voucher-modal');
    const voucherModalClose = document.getElementById('voucher-modal-close');
    const voucherModalOverlay = voucherModal.querySelector('.modal-overlay');

    voucherModalClose.addEventListener('click', () => closeModal('voucher-modal'));
    voucherModalOverlay.addEventListener('click', () => closeModal('voucher-modal'));

    // 校验按钮
    document.getElementById('validate-btn')?.addEventListener('click', validateCurrentDocument);

    // 生成凭证按钮
    document.getElementById('generate-btn')?.addEventListener('click', generateCurrentVoucher);

    // 导出凭证按钮
    document.getElementById('export-voucher-btn')?.addEventListener('click', exportCurrentVoucher);
}

function closeModal(modalId) {
    document.getElementById(modalId).classList.remove('active');
}

async function showDocumentModal(fileId) {
    const modal = document.getElementById('document-modal');
    const documentInfo = document.getElementById('document-info');
    const validationResult = document.getElementById('validation-result');

    // 查找文件数据
    let fileData = AppState.uploadedFiles.find(f => f.fileId === fileId);

    // 如果在上传列表中没找到，尝试解析
    if (!fileData || !fileData.data) {
        try {
            const parseResult = await Api.parseDocument(fileId);
            fileData = {
                fileId: fileId,
                documentType: parseResult.document_type,
                data: parseResult.data
            };
        } catch (error) {
            Utils.showToast(`获取单据详情失败: ${error.message}`, 'error');
            return;
        }
    }

    AppState.currentDocument = fileData;
    const docType = fileData.documentType;
    const data = fileData.data;

    // 渲染单据信息
    let infoHtml = '';

    if (docType === 'reimbursement') {
        infoHtml = renderReimbursementInfo(data);
    } else if (docType === 'payment') {
        infoHtml = renderPaymentInfo(data);
    } else {
        infoHtml = '<p>未知单据类型</p>';
    }

    documentInfo.innerHTML = infoHtml;
    validationResult.innerHTML = '';

    modal.classList.add('active');
}

function renderReimbursementInfo(data) {
    return `
        <h4><i class="ri-file-paper-2-line"></i> 报销单信息</h4>
        <div class="info-grid">
            <div class="info-item">
                <span class="info-label">报销单编号</span>
                <span class="info-value">${data.reimbursement_id || '-'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">报销部门</span>
                <span class="info-value">${data.department || '-'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">报销人</span>
                <span class="info-value">${data.applicant || '-'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">报销日期</span>
                <span class="info-value">${data.date || '-'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">报销金额</span>
                <span class="info-value">${Utils.formatAmount(data.total_amount)}</span>
            </div>
            <div class="info-item">
                <span class="info-label">大写金额</span>
                <span class="info-value">${data.total_amount_cn || '-'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">已预支</span>
                <span class="info-value">${Utils.formatAmount(data.advance_paid)}</span>
            </div>
            <div class="info-item">
                <span class="info-label">实际应报</span>
                <span class="info-value">${Utils.formatAmount(data.actual_amount)}</span>
            </div>
            <div class="info-item">
                <span class="info-label">附件张数</span>
                <span class="info-value">${data.attachment_count || 0}</span>
            </div>
        </div>
        ${renderLineItems(data.line_items)}
    `;
}

function renderPaymentInfo(data) {
    return `
        <h4><i class="ri-file-shield-2-line"></i> 付款单信息</h4>
        <div class="info-grid">
            <div class="info-item">
                <span class="info-label">付款单号</span>
                <span class="info-value">${data.payment_id || '-'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">申请部门</span>
                <span class="info-value">${data.department || '-'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">申请人</span>
                <span class="info-value">${data.applicant || '-'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">申请日期</span>
                <span class="info-value">${data.date || '-'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">收款单位</span>
                <span class="info-value">${data.payee_name || '-'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">付款金额</span>
                <span class="info-value">${Utils.formatAmount(data.amount)}</span>
            </div>
            <div class="info-item">
                <span class="info-label">大写金额</span>
                <span class="info-value">${data.amount_cn || '-'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">付款方式</span>
                <span class="info-value">${data.payment_method || '-'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">付款事由</span>
                <span class="info-value">${data.reason || '-'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">收款方开户行</span>
                <span class="info-value">${data.payee_bank || '-'}</span>
            </div>
            <div class="info-item">
                <span class="info-label">收款方账号</span>
                <span class="info-value">${data.payee_account || '-'}</span>
            </div>
        </div>
        ${renderLineItems(data.line_items)}
    `;
}

function renderLineItems(lineItems) {
    if (!lineItems || lineItems.length === 0) return '';

    const rows = lineItems.map((item, index) => `
        <tr>
            <td>${index + 1}</td>
            <td>${item.item_name || '-'}</td>
            <td>${item.remark || '-'}</td>
            <td class="amount">${Utils.formatAmount(item.amount)}</td>
        </tr>
    `).join('');

    return `
        <div class="divider"></div>
        <h4><i class="ri-list-check"></i> 明细信息</h4>
        <table class="data-table" style="margin-top: 12px;">
            <thead>
                <tr>
                    <th>序号</th>
                    <th>项目名称</th>
                    <th>备注</th>
                    <th style="text-align: right;">金额</th>
                </tr>
            </thead>
            <tbody>
                ${rows}
            </tbody>
        </table>
    `;
}

async function validateCurrentDocument() {
    if (!AppState.currentDocument) return;

    const validationResultEl = document.getElementById('validation-result');
    validationResultEl.innerHTML = '<div class="loading"><div class="spinner"></div></div>';

    try {
        const result = await Api.validateDocument(
            AppState.currentDocument.documentType,
            AppState.currentDocument.data
        );

        // 渲染校验结果
        let html = '';

        if (result.is_valid) {
            html = `
                <div class="validation-result success">
                    <div class="validation-title">
                        <i class="ri-check-circle-line"></i>
                        校验通过
                    </div>
            `;
        } else {
            html = `
                <div class="validation-result error">
                    <div class="validation-title">
                        <i class="ri-error-warning-line"></i>
                        校验失败
                    </div>
            `;
        }

        // 错误信息
        if (result.errors && result.errors.length > 0) {
            html += `
                <ul class="validation-list">
                    ${result.errors.map(err => `
                        <li><i class="ri-error-warning-fill"></i> ${err}</li>
                    `).join('')}
                </ul>
            `;
        }

        // 警告信息
        if (result.warnings && result.warnings.length > 0) {
            html += `
                <ul class="validation-list" style="margin-top: 12px;">
                    ${result.warnings.map(warn => `
                        <li><i class="ri-alert-fill"></i> ${warn}</li>
                    `).join('')}
                </ul>
            `;
        }

        html += '</div>';
        validationResultEl.innerHTML = html;

    } catch (error) {
        validationResultEl.innerHTML = `
            <div class="validation-result error">
                <div class="validation-title">
                    <i class="ri-error-line"></i>
                    校验请求失败
                </div>
                <p>${error.message}</p>
            </div>
        `;
    }
}

async function generateCurrentVoucher() {
    if (!AppState.currentDocument) return;

    const generateBtn = document.getElementById('generate-btn');
    const originalText = generateBtn.innerHTML;
    generateBtn.disabled = true;
    generateBtn.innerHTML = '<i class="ri-loader-4-line ri-spin"></i> 生成中...';

    try {
        const result = await Api.generateVoucher(
            AppState.currentDocument.documentType,
            AppState.currentDocument.data
        );

        if (result.success && result.voucher) {
            // 保存凭证
            AppState.vouchers.push(result.voucher);

            // 显示凭证详情
            showVoucherModal(result.voucher.voucher_id);

            Utils.showToast('凭证生成成功', 'success');
        } else {
            Utils.showToast(result.message || '生成失败', 'error');
        }

    } catch (error) {
        Utils.showToast(`生成失败: ${error.message}`, 'error');
    } finally {
        generateBtn.disabled = false;
        generateBtn.innerHTML = originalText;
    }
}

/* ==================== 凭证管理 ==================== */

async function loadVoucherList() {
    // 由于凭证存储在内存中，这里暂时显示空列表
    // 实际项目中应从后端数据库获取
    renderVoucherTable(AppState.vouchers);
}

function renderVoucherTable(vouchers) {
    const tbody = document.getElementById('vouchers-table-body');

    if (!vouchers || vouchers.length === 0) {
        tbody.innerHTML = `
            <tr class="empty-row">
                <td colspan="6" class="empty-state">
                    <i class="ri-book-2-line"></i>
                    <p>暂无凭证记录</p>
                </td>
            </tr>
        `;
        return;
    }

    tbody.innerHTML = vouchers.map(voucher => `
        <tr>
            <td>${voucher.voucher_id}</td>
            <td>${voucher.voucher_date}</td>
            <td>
                <span class="tag ${Utils.getDocumentTypeClass(voucher.source_document_type)}">
                    ${Utils.getDocumentTypeName(voucher.source_document_type)}
                </span>
            </td>
            <td class="amount">${Utils.formatAmount(voucher.total_debit)}</td>
            <td class="amount">${Utils.formatAmount(voucher.total_credit)}</td>
            <td>
                <div class="file-actions">
                    <button class="btn btn-sm btn-secondary view-voucher-btn" data-voucher-id="${voucher.voucher_id}">
                        <i class="ri-eye-line"></i> 查看
                    </button>
                    <button class="btn btn-sm btn-primary export-voucher-btn" data-voucher-id="${voucher.voucher_id}">
                        <i class="ri-download-line"></i> 导出
                    </button>
                    <button class="btn btn-sm btn-danger delete-voucher-btn" data-voucher-id="${voucher.voucher_id}">
                        <i class="ri-delete-bin-line"></i> 删除
                    </button>
                </div>
            </td>
        </tr>
    `).join('');

    // 绑定事件
    tbody.querySelectorAll('.view-voucher-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            showVoucherModal(btn.dataset.voucherId);
        });
    });

    tbody.querySelectorAll('.export-voucher-btn').forEach(btn => {
        btn.addEventListener('click', async () => {
            await exportVoucher(btn.dataset.voucherId);
        });
    });

    tbody.querySelectorAll('.delete-voucher-btn').forEach(btn => {
        btn.addEventListener('click', async () => {
            if (confirm('确定要删除该凭证吗？')) {
                await deleteVoucher(btn.dataset.voucherId);
            }
        });
    });
}

async function showVoucherModal(voucherId) {
    const modal = document.getElementById('voucher-modal');
    const voucherInfo = document.getElementById('voucher-info');
    const voucherEntries = document.getElementById('voucher-entries');

    AppState.currentVoucherId = voucherId;

    try {
        const voucher = await Api.getVoucher(voucherId);

        // 渲染凭证基本信息
        voucherInfo.innerHTML = `
            <div class="info-item">
                <span class="info-label">凭证编号</span>
                <span class="info-value">${voucher.voucher_id}</span>
            </div>
            <div class="info-item">
                <span class="info-label">凭证日期</span>
                <span class="info-value">${voucher.voucher_date}</span>
            </div>
            <div class="info-item">
                <span class="info-label">凭证字</span>
                <span class="info-value">${voucher.voucher_word}</span>
            </div>
            <div class="info-item">
                <span class="info-label">附件数量</span>
                <span class="info-value">${voucher.attachment_count}</span>
            </div>
            <div class="info-item">
                <span class="info-label">制单人</span>
                <span class="info-value">${voucher.maker}</span>
            </div>
            <div class="info-item">
                <span class="info-label">来源单据</span>
                <span class="info-value">${voucher.source_document_type} / ${voucher.source_document_id}</span>
            </div>
            <div class="info-item">
                <span class="info-label">借方合计</span>
                <span class="info-value">${Utils.formatAmount(voucher.total_debit)}</span>
            </div>
            <div class="info-item">
                <span class="info-label">贷方合计</span>
                <span class="info-value">${Utils.formatAmount(voucher.total_credit)}</span>
            </div>
        `;

        // 渲染凭证分录
        const rows = voucher.line_items.map(item => `
            <tr>
                <td>${item.line_number}</td>
                <td>${item.summary}</td>
                <td>${item.debit_account || '-'}</td>
                <td>${item.credit_account || '-'}</td>
                <td class="amount">${Utils.formatAmount(item.amount)}</td>
            </tr>
        `).join('');

        voucherEntries.innerHTML = `
            <table class="data-table">
                <thead>
                    <tr>
                        <th>行号</th>
                        <th>摘要</th>
                        <th>借方科目</th>
                        <th>贷方科目</th>
                        <th style="text-align: right;">金额</th>
                    </tr>
                </thead>
                <tbody>
                    ${rows}
                </tbody>
            </table>
        `;

        modal.classList.add('active');

    } catch (error) {
        Utils.showToast(`获取凭证详情失败: ${error.message}`, 'error');
    }
}

async function exportCurrentVoucher() {
    if (!AppState.currentVoucherId) return;
    await exportVoucher(AppState.currentVoucherId);
}

async function exportVoucher(voucherId) {
    try {
        await Api.exportVoucher(voucherId, 'pdf');
        Utils.showToast('凭证导出成功', 'success');
    } catch (error) {
        Utils.showToast(`导出失败: ${error.message}`, 'error');
    }
}

async function deleteVoucher(voucherId) {
    try {
        await Api.deleteVoucher(voucherId);
        Utils.showToast('凭证删除成功', 'success');
        // 从列表中移除
        AppState.vouchers = AppState.vouchers.filter(v => v.voucher_id !== voucherId);
        renderVoucherTable(AppState.vouchers);
    } catch (error) {
        Utils.showToast(`删除失败: ${error.message}`, 'error');
    }
}

// 导出应用状态（供调试）
window.AppState = AppState;
