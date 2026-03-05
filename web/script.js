// CBLA - CodeBase Log Analyzer Frontend

const API_BASE = '/api/v1';
let currentAnalysisId = null;

// 분석 실행
async function analyzeLog() {
    const logInput = document.getElementById('logInput');
    const logText = logInput.value.trim();

    if (!logText) {
        showError('로그를 입력해주세요.');
        return;
    }

    // UI 상태 변경
    showLoading(true);
    hideError();
    hideResult();

    try {
        const response = await fetch(`${API_BASE}/analyze`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ log_text: logText })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail?.message || data.message || '분석 중 오류가 발생했습니다.');
        }

        currentAnalysisId = data.analysis_id;
        showResult(data);

    } catch (error) {
        showError(error.message);
    } finally {
        showLoading(false);
    }
}

// 결과 표시
function showResult(data) {
    const resultSection = document.getElementById('resultSection');
    const resultMeta = document.getElementById('resultMeta');
    const analysisContent = document.getElementById('analysisContent');
    const similarCases = document.getElementById('similarCases');
    const similarCasesList = document.getElementById('similarCasesList');

    // 메타데이터
    const meta = data.metadata;
    resultMeta.innerHTML = `
        <span>분석 ID: ${data.analysis_id}</span>
        <span>처리 시간: ${meta.processing_time_ms}ms</span>
        <span>참조 문서: ${meta.code_rag_docs_used}개</span>
        <span>유사 케이스: ${meta.history_rag_docs_used}개</span>
    `;

    // 유사 과거 케이스
    if (data.analysis.similar_cases && data.analysis.similar_cases.length > 0) {
        similarCasesList.innerHTML = data.analysis.similar_cases.map(c => `
            <div class="similar-case-item">
                <span class="similarity">${(c.similarity * 100).toFixed(0)}% 유사</span>
                <span class="date">${formatDate(c.created_at)}</span>
                ${c.is_resolved !== null ? (c.is_resolved ? ' ✅ 해결됨' : ' ❌ 미해결') : ''}
                <div class="summary">${escapeHtml(c.summary)}</div>
            </div>
        `).join('');
        similarCases.style.display = 'block';
    } else {
        similarCases.style.display = 'none';
    }

    // 분석 결과 (마크다운 렌더링)
    analysisContent.innerHTML = renderMarkdown(data.analysis.raw_response);

    resultSection.style.display = 'block';
    resultSection.scrollIntoView({ behavior: 'smooth' });
}

// 간단한 마크다운 렌더링
function renderMarkdown(text) {
    if (!text) return '';

    // 코드 블록
    text = text.replace(/```(\w*)\n([\s\S]*?)```/g, '<pre><code class="language-$1">$2</code></pre>');

    // 인라인 코드
    text = text.replace(/`([^`]+)`/g, '<code>$1</code>');

    // 헤더
    text = text.replace(/^### (.+)$/gm, '<h3>$1</h3>');
    text = text.replace(/^## (.+)$/gm, '<h2>$1</h2>');
    text = text.replace(/^# (.+)$/gm, '<h1>$1</h1>');

    // 굵은 글씨
    text = text.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');

    // 체크리스트
    text = text.replace(/^- \[ \] (.+)$/gm, '<li>☐ $1</li>');
    text = text.replace(/^- \[x\] (.+)$/gm, '<li>☑ $1</li>');

    // 일반 목록
    text = text.replace(/^- (.+)$/gm, '<li>$1</li>');

    // 테이블 (간단한 처리)
    const tableRegex = /\|(.+)\|\n\|[-:| ]+\|\n((?:\|.+\|\n?)+)/g;
    text = text.replace(tableRegex, (match, header, body) => {
        const headers = header.split('|').filter(h => h.trim());
        const rows = body.trim().split('\n').map(row =>
            row.split('|').filter(c => c.trim())
        );

        let table = '<table><thead><tr>';
        headers.forEach(h => table += `<th>${h.trim()}</th>`);
        table += '</tr></thead><tbody>';
        rows.forEach(row => {
            table += '<tr>';
            row.forEach(cell => table += `<td>${cell.trim()}</td>`);
            table += '</tr>';
        });
        table += '</tbody></table>';
        return table;
    });

    // 줄바꿈
    text = text.replace(/\n/g, '<br>');

    // 연속된 li를 ul로 감싸기
    text = text.replace(/(<li>.*?<\/li>)(<br>)?/g, '$1');
    text = text.replace(/(<li>(?:.*?<\/li>)+)/g, '<ul>$1</ul>');

    return text;
}

// 피드백 제출
async function submitFeedback(isResolved, score) {
    if (!currentAnalysisId) return;

    try {
        const response = await fetch(`${API_BASE}/admin/history-rag/records/${currentAnalysisId}`, {
            method: 'PATCH',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                is_resolved: isResolved,
                usefulness_score: score
            })
        });

        if (response.ok) {
            alert('피드백이 저장되었습니다. 감사합니다!');
        } else {
            throw new Error('피드백 저장 실패');
        }
    } catch (error) {
        alert('피드백 저장 중 오류가 발생했습니다.');
    }
}

// 입력 지우기
function clearInput() {
    document.getElementById('logInput').value = '';
    hideResult();
    hideError();
    currentAnalysisId = null;
}

// UI 헬퍼 함수들
function showLoading(show) {
    document.getElementById('loadingSection').style.display = show ? 'block' : 'none';
    document.getElementById('analyzeBtn').disabled = show;
}

function showError(message) {
    const errorSection = document.getElementById('errorSection');
    document.getElementById('errorMessage').textContent = message;
    errorSection.style.display = 'block';
}

function hideError() {
    document.getElementById('errorSection').style.display = 'none';
}

function hideResult() {
    document.getElementById('resultSection').style.display = 'none';
}

function formatDate(dateStr) {
    if (!dateStr) return 'N/A';
    const date = new Date(dateStr);
    return date.toLocaleString('ko-KR');
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// LLM 큐 상태 폴링
let llmStatusPollingInterval = null;

async function updateLLMQueueStatus() {
    try {
        const response = await fetch(`${API_BASE}/admin/llm-queue-status`);
        if (!response.ok) {
            throw new Error('Status check failed');
        }
        
        const data = await response.json();
        const statusDiv = document.getElementById('llmQueueStatus');
        const statusIcon = document.getElementById('statusIcon');
        const statusText = document.getElementById('statusText');
        
        // 상태에 따라 UI 업데이트
        if (data.status === 'available') {
            statusDiv.className = 'llm-status available';
            statusIcon.textContent = '🟢';
            statusText.textContent = 'LLM 사용 가능';
        } else if (data.status === 'busy') {
            statusDiv.className = 'llm-status busy';
            statusIcon.textContent = '🟡';
            const waitMsg = data.queue_count > 0 
                ? ` (${data.queue_count}명 대기 중, 예상 대기시간: ${data.estimated_wait_seconds}초)`
                : '';
            statusText.textContent = `LLM 처리 중${waitMsg}`;
        } else {
            statusDiv.className = 'llm-status error';
            statusIcon.textContent = '🔴';
            statusText.textContent = 'LLM 상태 확인 실패';
        }
    } catch (error) {
        // 에러 발생 시 UI 업데이트
        const statusDiv = document.getElementById('llmQueueStatus');
        const statusIcon = document.getElementById('statusIcon');
        const statusText = document.getElementById('statusText');
        
        statusDiv.className = 'llm-status error';
        statusIcon.textContent = '🔴';
        statusText.textContent = 'LLM 서버 연결 실패';
        console.error('LLM status check error:', error);
    }
}

function startLLMStatusPolling() {
    // 즉시 한 번 실행
    updateLLMQueueStatus();
    
    // 3초마다 폴링
    if (llmStatusPollingInterval) {
        clearInterval(llmStatusPollingInterval);
    }
    llmStatusPollingInterval = setInterval(updateLLMQueueStatus, 3000);
}

function stopLLMStatusPolling() {
    if (llmStatusPollingInterval) {
        clearInterval(llmStatusPollingInterval);
        llmStatusPollingInterval = null;
    }
}

// 키보드 단축키
// 페이지 로드 시 상태 확인 및 프로젝트 로드
document.addEventListener('DOMContentLoaded', async () => {
    try {
        const response = await fetch('/health');
        if (!response.ok) {
            showError('서버 연결에 실패했습니다.');
        } else {
            await loadProjectsAndStatus();
            // LLM 상태 폴링 시작
            startLLMStatusPolling();
        }
    } catch (error) {
        showError('서버에 연결할 수 없습니다. 서버가 실행 중인지 확인해주세요.');
    }
});

// 페이지 언로드 시 폴링 중지
window.addEventListener('beforeunload', () => {
    stopLLMStatusPolling();
});

// 프로젝트 목록 및 상태 로드
async function loadProjectsAndStatus() {
    try {
        // 프로젝트 목록 조회
        const projRes = await fetch('/api/projects');
        const projData = await projRes.json();
        
        // 활성 프로젝트 조회
        const statusRes = await fetch('/api/projects/status/active');
        const statusData = await statusRes.json();
        
        const select = document.getElementById('projectSelect');
        select.innerHTML = '<option value="" disabled selected>프로젝트 선택...</option>';
        
        if (projData.projects) {
            projData.projects.forEach(p => {
                const option = document.createElement('option');
                option.value = p.project_id;
                option.textContent = p.project_name;
                select.appendChild(option);
            });
        }
        
        if (statusData.status === 'active' && statusData.project) {
            select.value = statusData.project.project_id;
        } else {
            select.value = ""; // Defaut to "All" (placeholder)
        }

    } catch (e) {
        console.error("Failed to load projects:", e);
    }
}

// 비밀번호 검사
function checkPassword() {
    document.getElementById('passwordModal').classList.add('show');
    document.getElementById('adminPassword').focus();
}

function closePasswordModal() {
    document.getElementById('passwordModal').classList.remove('show');
    document.getElementById('adminPassword').value = '';
}

async function verifyPassword() {
    const pw = document.getElementById('adminPassword').value;
    if (!pw) return;

    try {
        const response = await fetch('/api/projects/verify-password', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ password: pw })
        });
        
        if (response.ok) {
            window.location.href = '/projects.html';
        } else {
            alert('비밀번호가 일치하지 않습니다.');
            document.getElementById('adminPassword').value = '';
            document.getElementById('adminPassword').focus();
        }
    } catch (e) {
        alert('오류 발생: ' + e.message);
    }
}

// 프로젝트 변경
async function changeProject() {
    const select = document.getElementById('projectSelect');
    const projectId = select.value;
    if (!projectId) return;

    try {
        const response = await fetch(`/api/projects/${projectId}/activate`, { method: 'POST' });
        if (!response.ok) throw new Error("Activation failed");
        
        const data = await response.json();
        alert(`프로젝트 '${data.project.project_name}' 활성화됨`);
    } catch (e) {
        alert("프로젝트 활성화 실패: " + e.message);
    }
}

// 결과 다운로드
function downloadResult() {
    if (!currentAnalysisId) {
        alert("다운로드할 분석 결과가 없습니다.");
        return;
    }
    window.location.href = `${API_BASE}/analyze/${currentAnalysisId}/download`;
}
