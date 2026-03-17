const API_BASE_URL = 'http://localhost:8000/api/v1/sftp';
const WS_BASE_URL = 'ws://localhost:8000/api/v1/sftp/ws';

// let clientId = `client_${Math.random().toString(36).substr(2, 9)}`;
let clientId = 'miCliente';
let taskHistory = [];
let activeTransfers = {};
let lastBytesTransferred = {};
let lastTimeUpdate = {};
let ws = null;
let reconnectAttempts = 0;
const MAX_RECONNECT_ATTEMPTS = 5;

document.addEventListener('DOMContentLoaded', () => {
    initTabs();
    initUploadForm();
    initDownloadForm();
    initFileExplorer();
    initTaskChecker();
    initModal();
    initConnectionStatus();
});

function initConnectionStatus() {
    const connectBtn = document.getElementById('connect-ws-btn');
    connectBtn.addEventListener('click', () => {
        connectWebSocket();
    });
    connectWebSocket();
}

function initTabs() {
    const tabBtns = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');

    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const tabId = btn.dataset.tab;

            tabBtns.forEach(b => b.classList.remove('active'));
            tabContents.forEach(c => c.classList.remove('active'));

            btn.classList.add('active');
            document.getElementById(tabId).classList.add('active');
        });
    });
}

function connectWebSocket() {
    const indicator = document.getElementById('connection-indicator');
    const text = document.getElementById('connection-text');
    const wsStatus = document.getElementById('ws-status');
    const wsIndicator = wsStatus.querySelector('.ws-indicator');

    indicator.className = 'indicator connecting';
    text.textContent = 'Conectando...';
    wsIndicator.className = 'ws-indicator connecting';
    wsStatus.querySelector('span:last-child').textContent = 'WebSocket: Conectando...';

    try {
        ws = new WebSocket(`${WS_BASE_URL}/${clientId}`);

        ws.onopen = () => {
            indicator.className = 'indicator online';
            text.textContent = 'Conectado';
            wsIndicator.className = 'ws-indicator online';
            wsStatus.querySelector('span:last-child').textContent = 'WebSocket: Conectado';
            reconnectAttempts = 0;
            showNotification('Conexión establecida', 'success');
        };

        ws.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                handleWebSocketMessage(data);
            } catch (e) {
                console.log('Mensaje recibido:', event.data);
            }
        };

        ws.onclose = () => {
            indicator.className = 'indicator offline';
            text.textContent = 'Desconectado';
            wsIndicator.className = 'ws-indicator offline';
            wsStatus.querySelector('span:last-child').textContent = 'WebSocket: Desconectado';
            
            if (reconnectAttempts < MAX_RECONNECT_ATTEMPTS) {
                reconnectAttempts++;
                setTimeout(connectWebSocket, 3000 * reconnectAttempts);
            }
        };

        ws.onerror = (error) => {
            console.error('WebSocket error:', error);
            indicator.className = 'indicator offline';
            text.textContent = 'Error de conexión';
        };
    } catch (e) {
        console.error('Error al conectar WebSocket:', e);
        indicator.className = 'indicator offline';
        text.textContent = 'Error de conexión';
    }
}

function handleWebSocketMessage(data) {
    console.log('WebSocket message received:', data);

    const taskId = data.task_id || data.taskId;
    const operation = data.operation || data.operationType;
    
    if (!taskId) return;

    if (!activeTransfers[taskId]) {
        activeTransfers[taskId] = {
            taskId: taskId,
            operation: operation,
            status: 'pending',
            progress: 0,
            message: '',
            bytesTransferred: 0,
            totalBytes: 0,
            timestamp: data.timestamp || new Date().toISOString()
        };
    }

    const transfer = activeTransfers[taskId];
    
    if (data.progress !== undefined) {
        transfer.progress = data.progress;
    }
    if (data.status) {
        transfer.status = data.status;
    }
    if (data.message) {
        transfer.message = data.message;
    }
    if (data.bytes_transferred !== undefined) {
        transfer.bytesTransferred = data.bytes_transferred;
    }
    if (data.total_bytes !== undefined) {
        transfer.totalBytes = data.total_bytes;
    }
    if (data.timestamp) {
        transfer.timestamp = data.timestamp;
    }
    if (data.metadata) {
        transfer.metadata = data.metadata;
    }

    renderActiveTransfers();
    updateTaskHistory(transfer);

    if (data.operation === 'upload' || data.operation === 'download') {
        updateProgressUI(data.operation, transfer);
    }

    if (transfer.status === 'success') {
        showNotification(`Transferencia completada: ${operation}`, 'success');
        if (transfer.metadata) {
            showMetadata(transfer.operation, transfer.metadata);
        }
    } else if (transfer.status === 'failed') {
        showNotification(`Transferencia fallida: ${transfer.message}`, 'error');
    }
}

function updateProgressUI(operation, transfer) {
    const container = document.getElementById(`${operation}-progress-container`);
    const bar = document.getElementById(`${operation}-progress`);
    const percentText = document.getElementById(`${operation}-percent`);
    const statusText = document.getElementById(`${operation}-status`);
    const bytesText = document.getElementById(`${operation}-bytes`);

    container.classList.remove('hidden');
    bar.style.width = `${transfer.progress}%`;
    percentText.textContent = `${transfer.progress.toFixed(1)}%`;
    statusText.textContent = transfer.message || `Procesando... ${transfer.progress.toFixed(1)}%`;
    bytesText.textContent = `${formatBytes(transfer.bytesTransferred)} / ${formatBytes(transfer.totalBytes)}`;

    const speed = calculateSpeed(operation, transfer.bytesTransferred);
    const speedEl = document.getElementById(`${operation}-speed`);
    if (speedEl) {
        speedEl.textContent = speed > 0 ? `${formatBytes(speed)}/s` : '0 KB/s';
    }

    const eta = calculateETA(operation, transfer.bytesTransferred, transfer.totalBytes);
    const etaEl = document.getElementById(`${operation}-eta`);
    if (etaEl) {
        etaEl.textContent = eta;
    }
}

function calculateSpeed(operation, bytes) {
    const now = Date.now();
    const taskId = Object.keys(activeTransfers).find(k => 
        activeTransfers[k].operation === operation && 
        activeTransfers[k].status === 'in_progress'
    );
    
    if (!lastTimeUpdate[taskId]) {
        lastTimeUpdate[taskId] = now;
        lastBytesTransferred[taskId] = bytes;
        return 0;
    }

    const timeDiff = (now - lastTimeUpdate[taskId]) / 1000;
    const bytesDiff = bytes - lastBytesTransferred[taskId];

    lastTimeUpdate[taskId] = now;
    lastBytesTransferred[taskId] = bytes;

    return timeDiff > 0 ? bytesDiff / timeDiff : 0;
}

function calculateETA(operation, transferred, total) {
    if (transferred === 0 || total === 0) return '--';
    
    const taskId = Object.keys(activeTransfers).find(k => 
        activeTransfers[k].operation === operation && 
        activeTransfers[k].status === 'in_progress'
    );
    
    if (!lastTimeUpdate[taskId]) return '--';

    const now = Date.now();
    const timeElapsed = (now - lastTimeUpdate[taskId]) / 1000;
    
    if (timeElapsed < 1) return '--';
    
    const speed = lastBytesTransferred[taskId] / timeElapsed;
    if (speed === 0) return '--';
    
    const remaining = total - transferred;
    const etaSeconds = remaining / speed;
    
    if (etaSeconds < 60) return `${Math.ceil(etaSeconds)}s`;
    if (etaSeconds < 3600) return `${Math.floor(etaSeconds / 60)}m ${Math.ceil(etaSeconds % 60)}s`;
    return `${Math.floor(etaSeconds / 3600)}h ${Math.floor((etaSeconds % 3600) / 60)}m`;
}

function showMetadata(operation, metadata) {
    const container = document.getElementById(`${operation}-metadata`);
    if (!container) return;

    container.classList.remove('hidden');

    const prefix = operation === 'upload' ? 'meta' : 'dl-meta';
    
    document.getElementById(`${prefix}-name`).textContent = metadata.name || '-';
    document.getElementById(`${prefix}-path`).textContent = metadata.path || '-';
    document.getElementById(`${prefix}-size`).textContent = formatBytes(metadata.size);
    document.getElementById(`${prefix}-type`).textContent = metadata.type || 'file';
    document.getElementById(`${prefix}-permissions`).textContent = metadata.permissions || '-';
    document.getElementById(`${prefix}-modified`).textContent = metadata.modified ? new Date(metadata.modified).toLocaleString() : '-';
    document.getElementById(`${prefix}-owner`).textContent = metadata.owner || '-';
}

function renderActiveTransfers() {
    const container = document.getElementById('active-transfers');
    const transfers = Object.values(activeTransfers).filter(t => 
        t.status === 'in_progress' || t.status === 'pending'
    );

    if (transfers.length === 0) {
        container.innerHTML = '<p class="empty-message">No hay transferencias activas</p>';
        return;
    }

    container.innerHTML = transfers.map(transfer => `
        <div class="transfer-card" data-task-id="${transfer.taskId}">
            <div class="transfer-card-header">
                <div class="transfer-card-title">
                    ${transfer.operation.toUpperCase()} 
                    <span class="task-id">${transfer.taskId.substring(0, 8)}...</span>
                </div>
                <span class="transfer-status ${transfer.status}">${transfer.status}</span>
            </div>
            <div class="transfer-progress">
                <div class="progress-bar">
                    <div class="progress-fill" style="width: ${transfer.progress}%"></div>
                </div>
            </div>
            <div class="transfer-stats">
                <div class="transfer-stat">
                    <span class="transfer-stat-label">Progreso</span>
                    <span class="transfer-stat-value">${transfer.progress.toFixed(1)}%</span>
                </div>
                <div class="transfer-stat">
                    <span class="transfer-stat-label">Bytes</span>
                    <span class="transfer-stat-value">${formatBytes(transfer.bytesTransferred)} / ${formatBytes(transfer.totalBytes)}</span>
                </div>
                <div class="transfer-stat">
                    <span class="transfer-stat-label">Mensaje</span>
                    <span class="transfer-stat-value">${transfer.message || '-'}</span>
                </div>
            </div>
        </div>
    `).join('');
}

function updateTaskHistory(transfer) {
    const existingIndex = taskHistory.findIndex(t => t.taskId === transfer.taskId);
    
    if (existingIndex >= 0) {
        taskHistory[existingIndex] = { ...transfer };
    } else {
        taskHistory.unshift({ ...transfer });
    }

    if (taskHistory.length > 20) {
        taskHistory = taskHistory.slice(0, 20);
    }

    renderTaskHistory();
}

function renderTaskHistory() {
    const tbody = document.getElementById('task-history-body');

    if (taskHistory.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="empty-message">Sin transferencias</td></tr>';
        return;
    }

    tbody.innerHTML = taskHistory.map(task => `
        <tr>
            <td class="task-id-cell" title="${task.taskId}">${task.taskId.substring(0, 12)}...</td>
            <td>${task.operation || '-'}</td>
            <td class="status-cell ${task.status}">${task.status}</td>
            <td>${task.progress ? task.progress.toFixed(1) + '%' : '-'}</td>
            <td>${task.message || '-'}</td>
            <td>${task.timestamp ? new Date(task.timestamp).toLocaleTimeString() : '-'}</td>
        </tr>
    `).join('');
}

function initUploadForm() {
    const form = document.getElementById('upload-form');

    form.addEventListener('submit', async (e) => {
        e.preventDefault();

        const fileInput = document.getElementById('file-input');
        const remotePath = document.getElementById('remote-path').value;
        const clientIdUpload = document.getElementById('client-id-upload').value || clientId;

        if (!fileInput.files.length) {
            showNotification('Selecciona un archivo', 'warning');
            return;
        }

        const file = fileInput.files[0];
        const formData = new FormData();
        formData.append('file', file);
        if (remotePath) formData.append('remote_path', remotePath);
        formData.append('client_id', clientIdUpload);

        document.getElementById('upload-filename').textContent = file.name;
        document.getElementById('upload-progress-container').classList.remove('hidden');
        document.getElementById('upload-metadata').classList.add('hidden');
        document.getElementById('upload-progress').style.width = '0%';
        document.getElementById('upload-percent').textContent = '0%';
        document.getElementById('upload-status').textContent = 'Iniciando upload...';

        try {
            const xhr = new XMLHttpRequest();

            xhr.upload.addEventListener('progress', (e) => {
                if (e.lengthComputable) {
                    const percent = Math.round((e.loaded / e.total) * 100);
                    document.getElementById('upload-progress').style.width = `${percent}%`;
                    document.getElementById('upload-percent').textContent = `${percent}%`;
                    document.getElementById('upload-status').textContent = `Subiendo... ${percent}%`;
                    document.getElementById('upload-bytes').textContent = `${formatBytes(e.loaded)} / ${formatBytes(e.total)}`;
                }
            });

            xhr.addEventListener('load', () => {
                if (xhr.status >= 200 && xhr.status < 300) {
                    const response = JSON.parse(xhr.responseText);
                    document.getElementById('upload-status').textContent = 'Archivo subido, esperando procesamiento...';
                    showNotification(`Upload iniciado: ${response.additional_data?.task_id}`, 'success');
                    
                    if (response.additional_data?.task_id) {
                        const taskId = response.additional_data.task_id;
                        
                        activeTransfers[taskId] = {
                            taskId: taskId,
                            operation: 'upload',
                            status: 'pending',
                            progress: 0,
                            message: 'Tarea en cola',
                            bytesTransferred: 0,
                            totalBytes: file.size,
                            timestamp: new Date().toISOString()
                        };
                        
                        renderActiveTransfers();
                        pollTaskStatus(taskId, 'upload');
                    }
                } else {
                    showNotification('Error al subir archivo', 'error');
                }
            });

            xhr.addEventListener('error', () => {
                showNotification('Error de conexión', 'error');
            });

            xhr.open('POST', `${API_BASE_URL}/upload`);
            xhr.send(formData);

        } catch (error) {
            showNotification('Error: ' + error.message, 'error');
        }
    });
}

function initDownloadForm() {
    const form = document.getElementById('download-form');

    form.addEventListener('submit', async (e) => {
        e.preventDefault();

        const remotePath = document.getElementById('download-remote-path').value;
        const localPath = document.getElementById('download-local-path').value;
        const clientIdDownload = document.getElementById('client-id-download').value || clientId;

        if (!remotePath) {
            showNotification('Ingresa la ruta remota', 'warning');
            return;
        }

        document.getElementById('download-filename').textContent = remotePath.split('/').pop();
        document.getElementById('download-progress-container').classList.remove('hidden');
        document.getElementById('download-metadata').classList.add('hidden');
        document.getElementById('download-progress').style.width = '0%';
        document.getElementById('download-percent').textContent = '0%';
        document.getElementById('download-status').textContent = 'Iniciando descarga...';

        try {
            const response = await fetch(`${API_BASE_URL}/download`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    remote_path: remotePath,
                    local_path: localPath,
                    client_id: clientIdDownload
                })
            });

            const data = await response.json();

            if (data.success) {
                document.getElementById('download-status').textContent = 'Descargando...';
                showNotification(`Descarga iniciada: ${data.additional_data?.task_id}`, 'info');
                
                if (data.additional_data?.task_id) {
                    const taskId = data.additional_data.task_id;
                    
                    activeTransfers[taskId] = {
                        taskId: taskId,
                        operation: 'download',
                        status: 'pending',
                        progress: 0,
                        message: 'Tarea en cola',
                        bytesTransferred: 0,
                        totalBytes: 0,
                        timestamp: new Date().toISOString()
                    };
                    
                    renderActiveTransfers();
                    pollTaskStatus(taskId, 'download');
                }
            } else {
                showNotification('Error al iniciar descarga', 'error');
            }
        } catch (error) {
            showNotification('Error: ' + error.message, 'error');
        }
    });
}

function pollTaskStatus(taskId, operation) {
    let pollCount = 0;
    const maxPolls = 120;

    const interval = setInterval(async () => {
        pollCount++;

        try {
            const response = await fetch(`${API_BASE_URL}/task/${taskId}`);
            const data = await response.json();

            if (activeTransfers[taskId]) {
                activeTransfers[taskId].status = data.status;
                activeTransfers[taskId].message = data.message;
                
                if (data.status === 'success' && data.result) {
                    activeTransfers[taskId].progress = 100;
                    if (data.result.metadata) {
                        activeTransfers[taskId].metadata = data.result.metadata;
                    }
                }
                
                renderActiveTransfers();
                updateTaskHistory(activeTransfers[taskId]);
                
                updateProgressUI(operation, activeTransfers[taskId]);
            }

            if (data.status === 'success' || data.status === 'failed' || pollCount >= maxPolls) {
                clearInterval(interval);
                
                if (activeTransfers[taskId]) {
                    activeTransfers[taskId].status = data.status;
                    
                    if (data.status === 'success') {
                        showNotification('Transferencia completada', 'success');
                        if (data.result?.metadata) {
                            showMetadata(operation, data.result.metadata);
                        }
                    } else if (data.status === 'failed') {
                        showNotification('Transferencia fallida', 'error');
                    }
                    
                    renderActiveTransfers();
                    updateTaskHistory(activeTransfers[taskId]);
                }
            }
        } catch (error) {
            console.error('Error polling task:', error);
        }
    }, 2000);
}

function initFileExplorer() {
    const listBtn = document.getElementById('list-btn');
    const refreshBtn = document.getElementById('refresh-btn');
    const mkdirBtn = document.getElementById('mkdir-btn');

    listBtn.addEventListener('click', () => listDirectory());
    refreshBtn.addEventListener('click', () => listDirectory());

    document.getElementById('list-path').addEventListener('keypress', (e) => {
        if (e.key === 'Enter') listDirectory();
    });

    mkdirBtn.addEventListener('click', () => {
        document.getElementById('mkdir-modal').classList.remove('hidden');
        document.getElementById('mkdir-path').value = document.getElementById('list-path').value || '/';
    });
}

async function listDirectory() {
    const path = document.getElementById('list-path').value || '/';
    const fileList = document.getElementById('file-list');

    fileList.innerHTML = '<p class="empty-message">Cargando...</p>';

    try {
        const response = await fetch(`${API_BASE_URL}/list/${encodeURIComponent(path)}`);
        const data = await response.json();

        if (data.success && data.additional_data?.files) {
            renderFileList(data.additional_data.files);
        } else {
            fileList.innerHTML = `<p class="empty-message">Error: ${data.message}</p>`;
        }
    } catch (error) {
        fileList.innerHTML = `<p class="empty-message">Error: ${error.message}</p>`;
    }
}

function renderFileList(files) {
    const fileList = document.getElementById('file-list');

    if (!files.length) {
        fileList.innerHTML = '<p class="empty-message">Directorio vacío</p>';
        return;
    }

    fileList.innerHTML = files.map(file => `
        <div class="file-item" data-path="${file.path}" data-type="${file.type}">
            <div class="file-name">
                <span class="file-icon ${file.type === 'directory' ? 'folder' : 'file'}">
                    ${file.type === 'directory' ? '📁' : '📄'}
                </span>
                <span>${file.name}</span>
            </div>
            <div class="file-actions-btns">
                ${file.type === 'file' ? `
                    <button class="btn-secondary info-btn" data-path="${file.path}">Info</button>
                ` : ''}
                <button class="btn-secondary delete-btn" data-path="${file.path}">Eliminar</button>
            </div>
        </div>
    `).join('');

    document.querySelectorAll('.file-item').forEach(item => {
        item.addEventListener('dblclick', () => {
            if (item.dataset.type === 'directory') {
                document.getElementById('list-path').value = item.dataset.path;
                listDirectory();
            }
        });
    });

    document.querySelectorAll('.info-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.stopPropagation();
            getFileInfo(btn.dataset.path);
        });
    });

    document.querySelectorAll('.delete-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.stopPropagation();
            deleteFile(btn.dataset.path);
        });
    });
}

async function getFileInfo(path) {
    try {
        const response = await fetch(`${API_BASE_URL}/info/${encodeURIComponent(path)}`);
        const data = await response.json();

        const fileInfoDiv = document.getElementById('file-info');

        if (data.success && data.additional_data) {
            const info = data.additional_data;
            document.getElementById('file-info-name').textContent = info.name || '-';
            document.getElementById('file-info-type').textContent = info.type || '-';
            document.getElementById('file-info-size').textContent = formatBytes(info.size);
            document.getElementById('file-info-modified').textContent = info.modified ? new Date(info.modified).toLocaleString() : '-';
            document.getElementById('file-info-permissions').textContent = info.permissions || '-';
            document.getElementById('file-info-path').textContent = info.path || '-';
            fileInfoDiv.classList.remove('hidden');
        } else {
            showNotification('Error al obtener información', 'error');
        }
    } catch (error) {
        showNotification('Error: ' + error.message, 'error');
    }
}

async function deleteFile(path) {
    if (!confirm(`¿Eliminar ${path}?`)) return;

    try {
        const response = await fetch(`${API_BASE_URL}/delete`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ remote_path: path })
        });

        const data = await response.json();

        if (data.success) {
            showNotification('Archivo eliminado', 'success');
            listDirectory();
        } else {
            showNotification('Error: ' + data.message, 'error');
        }
    } catch (error) {
        showNotification('Error: ' + error.message, 'error');
    }
}

function initModal() {
    const modal = document.getElementById('mkdir-modal');
    const confirmBtn = document.getElementById('mkdir-confirm');
    const cancelBtn = document.getElementById('mkdir-cancel');

    cancelBtn.addEventListener('click', () => {
        modal.classList.add('hidden');
    });

    confirmBtn.addEventListener('click', async () => {
        const path = document.getElementById('mkdir-path').value;

        if (!path) {
            showNotification('Ingresa una ruta', 'warning');
            return;
        }

        try {
            const response = await fetch(`${API_BASE_URL}/mkdir`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ remote_path: path })
            });

            const data = await response.json();

            if (data.success) {
                showNotification('Directorio creado', 'success');
                modal.classList.add('hidden');
                listDirectory();
            } else {
                showNotification('Error: ' + data.message, 'error');
            }
        } catch (error) {
            showNotification('Error: ' + error.message, 'error');
        }
    });

    modal.addEventListener('click', (e) => {
        if (e.target === modal) {
            modal.classList.add('hidden');
        }
    });
}

function initTaskChecker() {
    const checkBtn = document.getElementById('check-task-btn');

    checkBtn.addEventListener('click', () => {
        const taskId = document.getElementById('task-id-input').value;
        if (taskId) {
            checkTaskStatus(taskId);
        } else {
            showNotification('Ingresa un ID de tarea', 'warning');
        }
    });

    document.getElementById('task-id-input').addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            const taskId = document.getElementById('task-id-input').value;
            if (taskId) checkTaskStatus(taskId);
        }
    });
}

async function checkTaskStatus(taskId) {
    try {
        const response = await fetch(`${API_BASE_URL}/task/${taskId}`);
        const data = await response.json();

        if (!activeTransfers[taskId]) {
            activeTransfers[taskId] = {
                taskId: taskId,
                operation: 'unknown',
                status: data.status,
                message: data.message,
                progress: data.status === 'success' ? 100 : 0,
                timestamp: new Date().toISOString()
            };
        } else {
            activeTransfers[taskId].status = data.status;
            activeTransfers[taskId].message = data.message;
        }

        renderActiveTransfers();
        updateTaskHistory(activeTransfers[taskId]);

        showNotification(`Estado: ${data.status}`, 'info');
    } catch (error) {
        showNotification('Error: ' + error.message, 'error');
    }
}

function showNotification(message, type = 'info') {
    const container = document.getElementById('notifications');
    const notification = document.createElement('div');
    notification.className = `notification ${type}`;
    notification.textContent = message;

    container.appendChild(notification);

    setTimeout(() => {
        notification.style.opacity = '0';
        setTimeout(() => notification.remove(), 300);
    }, 4000);
}

function formatBytes(bytes) {
    if (!bytes || bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}
