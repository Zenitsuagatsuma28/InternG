// ----------------- TAB SWITCHING -----------------
document.addEventListener('DOMContentLoaded', function() {
    const navTabs = document.querySelectorAll('.nav-tab');
    const tabContents = document.querySelectorAll('.tab-content');
    navTabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const targetTab = tab.getAttribute('data-tab');
            navTabs.forEach(t => t.classList.remove('active'));
            tabContents.forEach(content => content.classList.remove('active'));
            tab.classList.add('active');
            document.getElementById(targetTab).classList.add('active');
        });
    });

    const methodTabs = document.querySelectorAll('.method-tab');
    const inputSections = document.querySelectorAll('.input-section');
    methodTabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const targetMethod = tab.getAttribute('data-method');
            methodTabs.forEach(t => t.classList.remove('active'));
            inputSections.forEach(section => section.classList.remove('active'));
            tab.classList.add('active');
            document.getElementById(targetMethod + '-input').classList.add('active');
        });
    });
});

function showLoading() { document.getElementById('loading').style.display = 'flex'; }
function hideLoading() { document.getElementById('loading').style.display = 'none'; }

function showError(message) {
    const resultsDiv = document.getElementById('results');
    const resultContent = document.getElementById('result-content');
    resultContent.innerHTML = `<div class="error-message"><i class="fas fa-exclamation-triangle"></i>${message}</div>`;
    resultsDiv.style.display = 'block';
}

// ----------------- ANALYZE TEXT -----------------
async function analyzeJob() {
    const jobText = document.getElementById('job-text').value.trim();
    if (!jobText) return showError('Please enter job posting text to analyze.');
    showLoading();
    try {
        const response = await fetch('/detect', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text: jobText })
        });
        const data = await response.json();
        if (response.ok) displayJobResults(data); else showError(data.error);
    } catch { showError('Network error.'); }
    finally { hideLoading(); }
}

// ----------------- ANALYZE URL -----------------
async function extractFromUrl() {
    const jobUrl = document.getElementById('job-url').value.trim();
    if (!jobUrl) return showError('Please enter a job posting URL.');
    showLoading();
    try {
        const extractResponse = await fetch('/extract_url', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url: jobUrl })
        });
        const extractData = await extractResponse.json();
        if (!extractResponse.ok) return showError(extractData.error);
        displayJobResults(extractData, extractData.text);
    } catch { showError('Network error.'); }
    finally { hideLoading(); }
}

// ----------------- IMAGE UPLOAD -----------------
async function analyzeImage() {
    const input = document.getElementById('job-image');
    if (!input.files.length) return showError('Please select an image file first.');
    const file = input.files[0];
    if (file.size > 6 * 1024 * 1024) return showError('File too large. Use files < 6 MB.');
    const formData = new FormData(); formData.append('image', file);
    showLoading();
    try {
        const response = await fetch('/upload_image', { method: 'POST', body: formData });
        const data = await response.json();
        if (response.ok) displayJobResults(data); else showError(data.error);
    } catch { showError('Network error.'); }
    finally { hideLoading(); }
}

// ----------------- DISPLAY RESULTS -----------------
function displayJobResults(data, extractedText = null) {
    const resultsDiv = document.getElementById('results');
    const resultContent = document.getElementById('result-content');
    const aiAnalysisDiv = document.getElementById('ai-analysis');
    const isFake = data.result && data.result.includes('FAKE');
    const resultClass = isFake ? 'fake' : 'real';
    const icon = isFake ? 'fas fa-times-circle' : 'fas fa-check-circle';

    let html = `<div class="result-card ${resultClass}">
        <div class="result-header">
            <i class="result-icon ${icon}"></i>
            <div>
                <div class="result-title">${data.result}</div>
                <div class="result-confidence">Confidence: ${data.confidence_score}%</div>
            </div>
        </div>
        <div class="detail-item"><div class="detail-label">Words Analyzed</div>
        <div class="detail-value">${data.word_count}</div></div>`;

    if (data.pattern_matches?.length)
        html += `<div class="pattern-matches"><h4><i class="fas fa-exclamation-triangle"></i> Suspicious Patterns</h4><ul>${data.pattern_matches.map(p => `<li>${p}</li>`).join('')}</ul></div>`;
    if (extractedText)
        html += `<div class="detail-item"><div class="detail-label">Extracted Text</div><div style="max-height:200px;overflow-y:auto;background:#1a1a1a;padding:1rem;">${extractedText.substring(0,500)}${extractedText.length>500?'...':''}</div></div>`;
    html += '</div>';

    resultContent.innerHTML = html;
    resultsDiv.style.display = 'block';
    if (data.salary_analysis || data.job_quality_score || data.interview_analysis) {
        displayAIAnalysis(data);
        aiAnalysisDiv.style.display = 'block';
    }
    window.currentAnalysisData = data;
}

function displayAIAnalysis(data) {
    document.querySelector('#salary-analysis .ai-content').textContent = data.salary_analysis;
    document.querySelector('#job-quality .ai-content').textContent = data.job_quality_score;
    document.querySelector('#interview-analysis .ai-content').textContent = data.interview_analysis;
}

// ----------------- EXPORT PDF -----------------
async function exportPDF() {
    if (!window.currentAnalysisData) return showError('No analysis data available.');
    showLoading();
    try {
        const response = await fetch('/export_pdf', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ analysis_data: window.currentAnalysisData })
        });
        if (!response.ok) {
            const err = await response.json(); return showError(err.error);
        }
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `InternGuard_Report_${new Date().toISOString().slice(0, 19).replace(/:/g, '-')}.pdf`;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);
    } catch { showError('Failed to export PDF.'); }
    finally { hideLoading(); }
}
