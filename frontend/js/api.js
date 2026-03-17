/**
 * API 封装
 * 封装与后端服务交互的所有接口
 */

const API_BASE_URL = '/api';

const Api = {
    /**
     * 文件上传
     * @param {File} file - PDF文件
     * @param {Function} onProgress - 上传进度回调
     * @returns {Promise}
     */
    async uploadFile(file, onProgress) {
        const formData = new FormData();
        formData.append('file', file);

        const xhr = new XMLHttpRequest();

        return new Promise((resolve, reject) => {
            xhr.upload.addEventListener('progress', (e) => {
                if (e.lengthComputable && onProgress) {
                    const percent = Math.round((e.loaded / e.total) * 100);
                    onProgress(percent);
                }
            });

            xhr.addEventListener('load', () => {
                if (xhr.status >= 200 && xhr.status < 300) {
                    resolve(JSON.parse(xhr.responseText));
                } else {
                    reject(new Error(xhr.responseText ? JSON.parse(xhr.responseText).detail : '上传失败'));
                }
            });

            xhr.addEventListener('error', () => {
                reject(new Error('网络错误，请检查后端服务是否启动'));
            });

            xhr.open('POST', `${API_BASE_URL}/files`);
            xhr.send(formData);
        });
    },

    /**
     * 批量上传文件
     * @param {FileList} files - 文件列表
     * @returns {Promise}
     */
    async uploadMultipleFiles(files) {
        const formData = new FormData();
        for (const file of files) {
            formData.append('files', file);
        }

        const response = await fetch(`${API_BASE_URL}/files/multiple`, {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || '批量上传失败');
        }

        return response.json();
    },

    /**
     * 获取文件列表
     * @returns {Promise}
     */
    async getFileList() {
        const response = await fetch(`${API_BASE_URL}/files`);
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || '获取文件列表失败');
        }
        return response.json();
    },

    /**
     * 删除文件
     * @param {string} fileId - 文件ID
     * @returns {Promise}
     */
    async deleteFile(fileId) {
        const response = await fetch(`${API_BASE_URL}/files/${fileId}`, {
            method: 'DELETE'
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || '删除文件失败');
        }

        return response.json();
    },

    /**
     * 解析PDF文件
     * @param {string} fileId - 文件ID
     * @returns {Promise}
     */
    async parseDocument(fileId) {
        const response = await fetch(`${API_BASE_URL}/parse/${fileId}`, {
            method: 'POST'
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.message || result.detail || '解析失败');
        }

        return result;
    },

    /**
     * 校验单据数据
     * @param {string} documentType - 单据类型 (reimbursement/payment)
     * @param {Object} data - 单据数据
     * @returns {Promise}
     */
    async validateDocument(documentType, data) {
        const formData = new FormData();
        formData.append('document_type', documentType);
        formData.append('data', JSON.stringify(data));

        const response = await fetch(`${API_BASE_URL}/validate`, {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || '校验失败');
        }

        return response.json();
    },

    /**
     * 生成凭证
     * @param {string} documentType - 单据类型 (reimbursement/payment)
     * @param {Object} data - 单据数据
     * @returns {Promise}
     */
    async generateVoucher(documentType, data) {
        const formData = new FormData();
        formData.append('document_type', documentType);
        formData.append('data', JSON.stringify(data));

        const response = await fetch(`${API_BASE_URL}/generate`, {
            method: 'POST',
            body: formData
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.message || result.detail || '生成凭证失败');
        }

        return result;
    },

    /**
     * 获取凭证详情
     * @param {string} voucherId - 凭证ID
     * @returns {Promise}
     */
    async getVoucher(voucherId) {
        const response = await fetch(`${API_BASE_URL}/voucher/${voucherId}`);

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || '获取凭证失败');
        }

        const result = await response.json();
        return result.voucher;
    },

    /**
     * 导出凭证
     * @param {string} voucherId - 凭证ID
     * @param {string} format - 导出格式 (pdf/json)
     */
    async exportVoucher(voucherId, format = 'pdf') {
        const url = `${API_BASE_URL}/voucher/${voucherId}/export?format=${format}`;

        if (format === 'pdf') {
            // 下载PDF文件
            const response = await fetch(url);
            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || '导出失败');
            }

            const blob = await response.blob();
            const downloadUrl = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = downloadUrl;
            a.download = `${voucherId}.pdf`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            window.URL.revokeObjectURL(downloadUrl);
        } else {
            // 返回JSON数据
            const response = await fetch(url);
            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || '导出失败');
            }
            return response.json();
        }
    },

    /**
     * 删除凭证
     * @param {string} voucherId - 凭证ID
     * @returns {Promise}
     */
    async deleteVoucher(voucherId) {
        const response = await fetch(`${API_BASE_URL}/voucher/${voucherId}`, {
            method: 'DELETE'
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || '删除凭证失败');
        }

        // 处理空响应体
        const text = await response.text();
        if (!text) {
            return { success: true, message: '凭证删除成功' };
        }
        return JSON.parse(text);
    }
};

// 导出为全局变量
window.Api = Api;
