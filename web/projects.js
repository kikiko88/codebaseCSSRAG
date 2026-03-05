/**
 * 프로젝트 관리 페이지 JavaScript
 */

let currentEditProjectId = null;
let currentDeleteProjectId = null;

// 탭 전환
// 탭 전환 (Not used anymore for main navigation, used for modal now)
function switchCreateTab(tabName) {
    document.querySelectorAll('.create-tab-content').forEach(tab => {
        tab.style.display = 'none';
    });
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });

    document.getElementById(`create-${tabName}`).style.display = 'block';
    document.getElementById(`tab-${tabName}`).classList.add('active');

    // Update hidden input or state if needed, but we check input visibility on submit
}

function openCreateModal() {
    document.getElementById('createModal').classList.add('show');
}

function closeCreateModal() {
    document.getElementById('createModal').classList.remove('show');
}

// 소스 타입에 따른 옵션 전환 (Not used)
function toggleSourceOptions() {
    // Legacy function, replaced by tab switching
}

// 파일 선택 (Backend Dialog)
async function openBackendFolderPicker() {
    try {
        const response = await fetch('/api/projects/system/select-folder');
        const data = await response.json();
        if (data.path) {
            document.getElementById('localPath').value = data.path;
        }
    } catch (e) {
        alert("폴더 선택 오류: " + e.message);
    }
}

// 알림 표시
function showAlert(message, type = 'info') {
    const alertBox = document.getElementById('alertBox');
    alertBox.className = `alert alert-${type}`;
    alertBox.textContent = message;
    alertBox.style.display = 'block';
    
    if (type === 'success') {
        setTimeout(() => {
            alertBox.style.display = 'none';
        }, 3000);
    }
}

// 프로젝트 등록 폼 제출
// 프로젝트 등록 폼 제출
document.getElementById('createProjectForm')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const projectName = document.getElementById('projectName').value;
    const description = document.getElementById('description').value;

    // Determine active tab
    const isGit = document.getElementById('create-git').style.display !== 'none';
    const sourceType = isGit ? 'git' : 'local';
    
    let request = {
        project_name: projectName,
        source: { type: sourceType },
        description: description || null
    };
    
    if (sourceType === 'git') {
        const gitUrl = document.getElementById('gitUrl').value;
        const gitBranch = document.getElementById('gitBranch').value;
        
        if (!gitUrl) {
            showAlert('Git URL을 입력하세요', 'error');
            return;
        }
        
        request.source.url = gitUrl;
        request.source.branch = gitBranch;
    } else {
        const localPath = document.getElementById('localPath').value;
        
        // 로컬 경로는 선택사항 (RAG는 외부에서 제공)
        if (localPath) {
            request.source.local_path = localPath;
        }
    }
    
    try {
        showAlert('프로젝트를 등록하는 중... (시간이 소요될 수 있습니다)', 'info');
        closeCreateModal();
        
        const response = await fetch('/api/projects/create', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(request)
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || '프로젝트 등록 실패');
        }
        
        const result = await response.json();
        showAlert('프로젝트가 성공적으로 등록되었습니다', 'success');
        
        // 폼 초기화
        document.getElementById('createProjectForm').reset();
        loadProjects();

    } catch (error) {
        showAlert(`오류: ${error.message}`, 'error');
        // Re-open modal if error occurred to let user fix it, unless it was a server error that took long
        // openCreateModal(); 
    }
});

// 프로젝트 목록 로드
let activeProjectId = null;

async function loadProjects() {
    try {
        // Load active project status first
        const statusRes = await fetch('/api/projects/status/active');
        const statusData = await statusRes.json();
        activeProjectId = (statusData.status === 'active') ? statusData.project.project_id : null;

        const response = await fetch('/api/projects');
        
        if (!response.ok) {
            throw new Error('프로젝트 목록 로드 실패');
        }
        
        const data = await response.json();
        renderProjects(data.projects);
    } catch (error) {
        document.getElementById('projectsContainer').innerHTML = 
            `<div class="alert alert-error">오류: ${error.message}</div>`;
    }
}

// 프로젝트 렌더링
function renderProjects(projects) {
    const container = document.getElementById('projectsContainer');
    
    if (!projects || projects.length === 0) {
        container.innerHTML = '<p style="text-align: center; color: #666;">등록된 프로젝트가 없습니다</p>';
        return;
    }
    
    let html = '<div class="projects-grid">';
    
    projects.forEach(project => {
        const isActive = (project.project_id === activeProjectId);
        const sourceTypeLabel = project.source_type === 'git' ? '🔗 Git' : '📁 로컬';
        
        // Active visual styles
        const cardStyle = isActive 
            ? 'border: 2px solid #2563eb; background-color: #f0f7ff; box-shadow: 0 0 10px rgba(37, 99, 235, 0.2); transform: translateY(-2px);' 
            : 'background-color: #f9fafb;';
        const badge = isActive ? '<span style="background:#2563eb; color:white; padding:2px 8px; border-radius:12px; font-size:0.8em; margin-left:8px;">Active</span>' : '';

        html += `
        <div class="project-card" style="${cardStyle}">
            <div style="display:flex; justify-content:space-between; align-items:start;">
                <h3 style="${isActive ? 'color:#1d4ed8; font-weight:bold;' : 'color:#555;'}">
                    ${project.project_name} ${badge}
                </h3>
                <span style="font-size:0.8em; background:#eee; padding:2px 6px; border-radius:4px;">${sourceTypeLabel}</span>
            </div>
            <div class="project-meta">
                <div><strong>소스:</strong> ${project.source_count || 0} 파일</div>
                <div><strong>문서:</strong> ${project.md_count || 0} 개</div>
                <div><strong>생성:</strong> ${new Date(project.created_at).toLocaleDateString('ko-KR')}</div>
            </div>
            ${project.description ? `<p style="font-size:0.9em; color:#555;">${project.description}</p>` : ''}
            <div class="project-actions">
                ${isActive
                    ? `<button class="btn-secondary" onclick="deactivateProject()" style="background-color: #f59e0b;">비활성화</button>`
                    : `<button class="btn-primary" onclick="activateProject('${project.project_id}')" style="background-color: #673AB7;">활성화</button>`
                }
                <button class="btn-secondary" onclick="editProject('${project.project_id}')">수정</button>
                <button class="btn-success" onclick="rebuildRAG('${project.project_id}')">DB갱신</button>
                <button class="btn-danger" onclick="openDeleteModal('${project.project_id}', '${project.project_name}')">삭제</button>
            </div>
        </div>
        `;
    });
    
    html += '</div>';
    container.innerHTML = html;
}

// 프로젝트 활성화
async function activateProject(projectId) {
    try {
        showAlert('프로젝트를 활성화하는 중...', 'info');
        const response = await fetch(`/api/projects/${projectId}/activate`, { method: 'POST' });
        if (!response.ok) throw new Error('Activation failed');
        const result = await response.json();
        showAlert(`'${result.project.project_name}' 프로젝트가 활성화되었습니다.`, 'success');
        loadProjects();
    } catch (e) {
        showAlert(`활성화 실패: ${e.message}`, 'error');
    }
}

// 프로젝트 비활성화
async function deactivateProject() {
    try {
        showAlert('프로젝트를 비활성화하는 중...', 'info');
        const response = await fetch('/api/projects/status/deactivate', { method: 'POST' });
        if (!response.ok) throw new Error('Deactivation failed');
        const result = await response.json();
        showAlert('프로젝트가 비활성화되었습니다.', 'success');
        loadProjects();
    } catch (e) {
        showAlert(`비활성화 실패: ${e.message}`, 'error');
    }
}

// 프로젝트 수정
function editProject(projectId) {
    currentEditProjectId = projectId;
    
    // 현재 프로젝트 정보 로드
    fetch(`/api/projects/${projectId}`)
        .then(res => res.json())
        .then(project => {
            document.getElementById('editDescription').value = project.description || '';
            document.getElementById('editModal').classList.add('show');
        })
        .catch(error => showAlert(`오류: ${error.message}`, 'error'));
}

// 수정 모달 닫기
function closeEditModal() {
    document.getElementById('editModal').classList.remove('show');
}

// 수정 폼 제출
document.getElementById('editForm')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const description = document.getElementById('editDescription').value;
    
    try {
        const response = await fetch(`/api/projects/${currentEditProjectId}`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ description })
        });
        
        if (!response.ok) {
            throw new Error('프로젝트 수정 실패');
        }
        
        showAlert('프로젝트 정보가 수정되었습니다', 'success');
        closeEditModal();
        loadProjects();
    } catch (error) {
        showAlert(`오류: ${error.message}`, 'error');
    }
});

// MD 재생성
async function rebuildMD(projectId) {
    if (!confirm('MD 파일을 재생성하시겠습니까?')) return;
    
    try {
        showAlert('MD를 재생성하는 중...', 'info');
        
        const response = await fetch(`/api/projects/${projectId}/rebuild-md`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ regenerate_all: true })
        });
        
        if (!response.ok) {
            throw new Error('MD 재생성 실패');
        }
        
        const result = await response.json();
        showAlert(`${result.generated_md_count}개의 MD 파일이 생성되었습니다`, 'success');
        loadProjects();
    } catch (error) {
        showAlert(`오류: ${error.message}`, 'error');
    }
}

// RAG 재구축
async function rebuildRAG(projectId) {
    if (!confirm('RAG를 재구축하시겠습니까? (시간이 소요될 수 있습니다)')) return;
    
    try {
        showAlert('RAG를 재구축하는 중...', 'info');
        
        const response = await fetch(`/api/projects/${projectId}/rebuild-rag`, {
            method: 'POST'
        });
        
        if (!response.ok) {
            throw new Error('RAG 재구축 실패');
        }
        
        const result = await response.json();
        showAlert(result.message, 'success');
        loadProjects();
    } catch (error) {
        showAlert(`오류: ${error.message}`, 'error');
    }
}

// 삭제 모달 열기
function openDeleteModal(projectId, projectName) {
    currentDeleteProjectId = projectId;
    document.getElementById('deleteModal').classList.add('show');
    document.querySelector('#deleteModal p').textContent = 
        `정말로 "${projectName}" 프로젝트를 삭제하시겠습니까? 이 작업은 되돌릴 수 없습니다.`;
}

// 삭제 모달 닫기
function closeDeleteModal() {
    document.getElementById('deleteModal').classList.remove('show');
}

// 삭제 확인
async function confirmDelete() {
    try {
        const response = await fetch(`/api/projects/${currentDeleteProjectId}`, {
            method: 'DELETE'
        });
        
        if (!response.ok) {
            throw new Error('프로젝트 삭제 실패');
        }
        
        showAlert('프로젝트가 삭제되었습니다', 'success');
        closeDeleteModal();
        loadProjects();
    } catch (error) {
        showAlert(`오류: ${error.message}`, 'error');
    }
}

// 페이지 로드 시 프로젝트 목록 불러오기
document.addEventListener('DOMContentLoaded', () => {
    loadProjects();
    
    // 주기적으로 새로고침 (60초)
    setInterval(loadProjects, 60000);
});
