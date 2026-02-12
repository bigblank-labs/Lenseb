/**
 * Lenseb Music Analysis — Frontend Application
 */

const API_BASE = '/api';

// ---- DOM Elements ----

const urlInput = document.getElementById('url-input');
const analyzeUrlBtn = document.getElementById('analyze-url-btn');
const dropZone = document.getElementById('drop-zone');
const fileInput = document.getElementById('file-input');

const progressSection = document.getElementById('progress-section');
const progressStep = document.getElementById('progress-step');
const progressPercent = document.getElementById('progress-percent');
const progressFill = document.getElementById('progress-fill');

const errorSection = document.getElementById('error-section');
const errorMessage = document.getElementById('error-message');
const dismissError = document.getElementById('dismiss-error');

const resultsSection = document.getElementById('results-section');
const copySunoBtn = document.getElementById('copy-suno-btn');
const downloadPdfBtn = document.getElementById('download-pdf-btn');
const copyTextBtn = document.getElementById('copy-text-btn');

const toast = document.getElementById('toast');
const toastMessage = document.getElementById('toast-message');

let currentTaskId = null;
let currentResult = null;
let pollInterval = null;

// ---- Event Listeners ----

analyzeUrlBtn.addEventListener('click', handleUrlAnalysis);
urlInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') handleUrlAnalysis();
});

dropZone.addEventListener('click', () => fileInput.click());
dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.classList.add('dragover');
});
dropZone.addEventListener('dragleave', () => {
    dropZone.classList.remove('dragover');
});
dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('dragover');
    const files = e.dataTransfer.files;
    if (files.length > 0) handleFileUpload(files[0]);
});
fileInput.addEventListener('change', () => {
    if (fileInput.files.length > 0) handleFileUpload(fileInput.files[0]);
});

dismissError.addEventListener('click', () => {
    errorSection.classList.add('hidden');
});

copySunoBtn.addEventListener('click', () => {
    if (currentResult && currentResult.suno_prompt) {
        copyToClipboard(currentResult.suno_prompt, 'Suno prompt copied!');
    }
});

downloadPdfBtn.addEventListener('click', handlePdfDownload);
copyTextBtn.addEventListener('click', handleTextCopy);

// ---- Handlers ----

async function handleUrlAnalysis() {
    const url = urlInput.value.trim();
    if (!url) {
        showError('Please enter a URL');
        return;
    }

    resetUI();
    showProgress();

    try {
        const formData = new FormData();
        formData.append('url', url);

        const res = await fetch(`${API_BASE}/analyze/url`, {
            method: 'POST',
            body: formData,
        });

        const data = await res.json();

        if (data.status === 'error') {
            showError(data.error || 'Analysis failed');
            return;
        }

        currentTaskId = data.task_id;
        startPolling();
    } catch (err) {
        showError(`Request failed: ${err.message}`);
    }
}

async function handleFileUpload(file) {
    resetUI();
    showProgress();
    progressStep.textContent = `Uploading ${file.name}...`;

    try {
        const formData = new FormData();
        formData.append('file', file);

        const res = await fetch(`${API_BASE}/analyze/upload`, {
            method: 'POST',
            body: formData,
        });

        const data = await res.json();

        if (data.status === 'error') {
            showError(data.error || 'Upload failed');
            return;
        }

        currentTaskId = data.task_id;
        startPolling();
    } catch (err) {
        showError(`Upload failed: ${err.message}`);
    }
}

// ---- Polling ----

function startPolling() {
    if (pollInterval) clearInterval(pollInterval);
    pollInterval = setInterval(pollStatus, 1000);
}

async function pollStatus() {
    if (!currentTaskId) return;

    try {
        const res = await fetch(`${API_BASE}/status/${currentTaskId}`);
        const data = await res.json();

        updateProgress(data.progress, data.current_step);

        if (data.status === 'complete') {
            clearInterval(pollInterval);
            pollInterval = null;
            await fetchResult();
        } else if (data.status === 'error') {
            clearInterval(pollInterval);
            pollInterval = null;
            showError(data.error || 'Analysis failed');
        }
    } catch (err) {
        // Network error — keep polling
    }
}

async function fetchResult() {
    try {
        const res = await fetch(`${API_BASE}/result/${currentTaskId}`);
        const data = await res.json();
        currentResult = data;
        hideProgress();
        renderResults(data);
    } catch (err) {
        showError(`Failed to fetch results: ${err.message}`);
    }
}

// ---- PDF / Text Export ----

async function handlePdfDownload() {
    if (!currentTaskId) return;
    try {
        const res = await fetch(`${API_BASE}/export/pdf`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ task_id: currentTaskId, format: 'pdf' }),
        });

        if (!res.ok) throw new Error('PDF generation failed');

        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `analysis_${currentTaskId}.pdf`;
        a.click();
        URL.revokeObjectURL(url);
        showToast('PDF downloaded!');
    } catch (err) {
        showError(`PDF export failed: ${err.message}`);
    }
}

async function handleTextCopy() {
    if (!currentTaskId) return;
    try {
        const res = await fetch(`${API_BASE}/export/text`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ task_id: currentTaskId, format: 'text' }),
        });

        const data = await res.json();
        copyToClipboard(data.report, 'Text report copied!');
    } catch (err) {
        showError(`Text export failed: ${err.message}`);
    }
}

// ---- Rendering ----

function renderResults(data) {
    resultsSection.classList.remove('hidden');

    // Profile card
    document.getElementById('track-title').textContent = data.title || 'Unknown';
    document.getElementById('track-artist').textContent = data.artist || 'Unknown';
    document.getElementById('genre-badge').textContent = capitalize(data.genre.primary_genre);
    document.getElementById('mood-badge').textContent = capitalize(data.mood.primary_mood);
    document.getElementById('bpm-value').textContent = data.tempo.bpm.toFixed(1);
    document.getElementById('key-value').textContent = `${data.key.key} ${data.key.scale}`;
    document.getElementById('energy-value').textContent = `${(data.mood.energy_level * 100).toFixed(0)}%`;
    document.getElementById('valence-value').textContent = `${(data.mood.valence * 100).toFixed(0)}%`;
    document.getElementById('duration-value').textContent = formatDuration(data.duration);

    // Waveform
    drawWaveform(data.waveform);

    // Genre bars
    renderBarChart('genre-bars', data.genre.genre_scores, '#6c5ce7');

    // Mood bars
    renderBarChart('mood-bars', data.mood.mood_scores, '#e94560');

    // Instruments
    renderInstruments(data.instruments);

    // Instrument timeline
    drawInstrumentTimeline(data.instruments, data.duration);

    // Tempo graph
    drawTempoGraph(data.tempo);

    // Mood timeline
    drawMoodTimeline(data.mood, data.duration);

    // Structure
    renderStructure(data.structure);

    // Lyrics
    renderLyrics(data.lyrics);

    // Suno prompt
    document.getElementById('suno-prompt').textContent = data.suno_prompt;

    // Scroll to results
    resultsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function renderBarChart(containerId, scores, color) {
    const container = document.getElementById(containerId);
    container.innerHTML = '';

    const sorted = Object.entries(scores)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 8);

    const maxVal = sorted.length > 0 ? sorted[0][1] : 1;

    sorted.forEach(([label, value]) => {
        const pct = maxVal > 0 ? (value / maxVal) * 100 : 0;
        const row = document.createElement('div');
        row.className = 'bar-row';
        row.innerHTML = `
            <span class="bar-label">${label}</span>
            <div class="bar-track">
                <div class="bar-fill" style="width: ${pct}%; background: ${color};"></div>
            </div>
            <span class="bar-value">${(value * 100).toFixed(1)}%</span>
        `;
        container.appendChild(row);
    });
}

function renderInstruments(instruments) {
    const container = document.getElementById('instrument-chips');
    container.innerHTML = '';

    instruments.detected_instruments.forEach((inst) => {
        const chip = document.createElement('span');
        chip.className = 'chip active';
        chip.textContent = inst.replace(/_/g, ' ');
        container.appendChild(chip);
    });

    // Show undetected at lower opacity
    Object.keys(instruments.instrument_scores).forEach((inst) => {
        if (!instruments.detected_instruments.includes(inst)) {
            const chip = document.createElement('span');
            chip.className = 'chip';
            chip.textContent = inst.replace(/_/g, ' ');
            container.appendChild(chip);
        }
    });
}

function renderStructure(structure) {
    document.getElementById('structure-pattern').textContent =
        `Pattern: ${structure.structure_pattern}`;

    const timeline = document.getElementById('structure-timeline');
    timeline.innerHTML = '';

    const total = structure.total_duration || 1;

    structure.sections.forEach((section) => {
        const dur = section.end - section.start;
        const widthPct = (dur / total) * 100;
        const block = document.createElement('div');
        block.className = `structure-block section-${section.label.replace(/[^a-z_]/g, '')}`;
        block.style.width = `${Math.max(widthPct, 2)}%`;
        block.textContent = section.label;
        block.title = `${section.label} (${section.start.toFixed(1)}s - ${section.end.toFixed(1)}s)`;
        timeline.appendChild(block);
    });
}

function renderLyrics(lyrics) {
    const container = document.getElementById('lyrics-content');
    container.innerHTML = '';

    const html = `
        <p><strong>Vocals Detected:</strong> ${lyrics.has_vocals ? 'Yes' : 'No'}</p>
        ${lyrics.themes.length > 0 ? `<p><strong>Themes:</strong> ${lyrics.themes.join(', ')}</p>` : ''}
        ${lyrics.topic_summary ? `<p><strong>Summary:</strong> ${lyrics.topic_summary}</p>` : ''}
        ${lyrics.narrative_arc ? `<p><strong>Narrative:</strong> ${lyrics.narrative_arc}</p>` : ''}
        ${lyrics.emotional_tone ? `<p><strong>Emotional Tone:</strong> ${lyrics.emotional_tone}</p>` : ''}
    `;
    container.innerHTML = html;
}

// ---- Canvas Drawing ----

function drawWaveform(waveform) {
    const canvas = document.getElementById('waveform-canvas');
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;

    canvas.width = canvas.offsetWidth * dpr;
    canvas.height = 120 * dpr;
    ctx.scale(dpr, dpr);

    const w = canvas.offsetWidth;
    const h = 120;
    const peaks = waveform.waveform_peaks;
    const n = peaks.length;

    ctx.clearRect(0, 0, w, h);

    // Gradient
    const grad = ctx.createLinearGradient(0, 0, w, 0);
    grad.addColorStop(0, '#6c5ce7');
    grad.addColorStop(0.5, '#a29bfe');
    grad.addColorStop(1, '#fd79a8');

    ctx.fillStyle = grad;
    const mid = h / 2;
    const barWidth = Math.max(1, w / n);

    for (let i = 0; i < n; i++) {
        const x = (i / n) * w;
        const amp = peaks[i] * mid * 0.9;
        ctx.fillRect(x, mid - amp, Math.max(barWidth - 0.5, 1), amp * 2);
    }
}

function drawInstrumentTimeline(instruments, duration) {
    const canvas = document.getElementById('timeline-canvas');
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;

    canvas.width = canvas.offsetWidth * dpr;
    canvas.height = 200 * dpr;
    ctx.scale(dpr, dpr);

    const w = canvas.offsetWidth;
    const h = 200;

    ctx.clearRect(0, 0, w, h);

    const timeline = instruments.instrument_timeline;
    if (!timeline || timeline.length === 0) return;

    const rowHeight = Math.min(24, (h - 20) / timeline.length);
    const colors = [
        '#6c5ce7', '#e94560', '#2ecc71', '#f39c12', '#3498db',
        '#e67e22', '#9b59b6', '#1abc9c', '#e74c3c', '#00bcd4',
    ];

    timeline.forEach((entry, idx) => {
        const y = idx * rowHeight + 10;

        // Label
        ctx.fillStyle = '#a0a0c0';
        ctx.font = '11px sans-serif';
        ctx.textAlign = 'right';
        ctx.fillText(entry.instrument.replace(/_/g, ' '), 90, y + rowHeight * 0.7);

        // Segments
        const color = colors[idx % colors.length];
        if (entry.segments) {
            entry.segments.forEach((seg) => {
                const x = 100 + (seg.time_start / duration) * (w - 110);
                const segW = ((seg.time_end - seg.time_start) / duration) * (w - 110);
                const alpha = Math.max(0.15, seg.intensity);

                ctx.fillStyle = hexToRGBA(color, alpha);
                ctx.fillRect(x, y, Math.max(segW, 2), rowHeight - 3);
            });
        }
    });
}

function drawTempoGraph(tempo) {
    const canvas = document.getElementById('tempo-canvas');
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;

    canvas.width = canvas.offsetWidth * dpr;
    canvas.height = 180 * dpr;
    ctx.scale(dpr, dpr);

    const w = canvas.offsetWidth;
    const h = 180;

    ctx.clearRect(0, 0, w, h);

    const variations = tempo.tempo_variations;
    if (!variations || variations.length === 0) return;

    const bpms = variations.map((v) => v.bpm);
    const minBpm = Math.min(...bpms) - 10;
    const maxBpm = Math.max(...bpms) + 10;
    const range = maxBpm - minBpm || 1;

    const padLeft = 50;
    const padBottom = 30;
    const padTop = 10;
    const plotW = w - padLeft - 10;
    const plotH = h - padTop - padBottom;

    // Grid lines
    ctx.strokeStyle = '#2a2a55';
    ctx.lineWidth = 0.5;
    for (let i = 0; i <= 4; i++) {
        const y = padTop + (i / 4) * plotH;
        ctx.beginPath();
        ctx.moveTo(padLeft, y);
        ctx.lineTo(w - 10, y);
        ctx.stroke();

        ctx.fillStyle = '#6a6a90';
        ctx.font = '10px sans-serif';
        ctx.textAlign = 'right';
        ctx.fillText((maxBpm - (i / 4) * range).toFixed(0), padLeft - 6, y + 4);
    }

    // Line
    ctx.beginPath();
    ctx.strokeStyle = '#6c5ce7';
    ctx.lineWidth = 2;

    const lastTime = variations[variations.length - 1].time_end;

    variations.forEach((v, i) => {
        const x = padLeft + ((v.time_start + v.time_end) / 2 / lastTime) * plotW;
        const y = padTop + (1 - (v.bpm - minBpm) / range) * plotH;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
    });
    ctx.stroke();

    // Dots
    ctx.fillStyle = '#a29bfe';
    variations.forEach((v) => {
        const x = padLeft + ((v.time_start + v.time_end) / 2 / lastTime) * plotW;
        const y = padTop + (1 - (v.bpm - minBpm) / range) * plotH;
        ctx.beginPath();
        ctx.arc(x, y, 4, 0, Math.PI * 2);
        ctx.fill();
    });

    // Average line
    const avgBpm = tempo.bpm;
    const avgY = padTop + (1 - (avgBpm - minBpm) / range) * plotH;
    ctx.setLineDash([5, 5]);
    ctx.strokeStyle = '#f39c12';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(padLeft, avgY);
    ctx.lineTo(w - 10, avgY);
    ctx.stroke();
    ctx.setLineDash([]);

    ctx.fillStyle = '#f39c12';
    ctx.font = '10px sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText(`avg: ${avgBpm.toFixed(1)}`, w - 80, avgY - 6);
}

function drawMoodTimeline(mood, duration) {
    const canvas = document.getElementById('mood-timeline-canvas');
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;

    canvas.width = canvas.offsetWidth * dpr;
    canvas.height = 180 * dpr;
    ctx.scale(dpr, dpr);

    const w = canvas.offsetWidth;
    const h = 180;

    ctx.clearRect(0, 0, w, h);

    const timeline = mood.mood_timeline;
    if (!timeline || timeline.length === 0) return;

    const moodColors = {
        energetic: '#e74c3c',
        peaceful: '#2ecc71',
        uplifting: '#f39c12',
        chill: '#3498db',
        aggressive: '#e91e63',
        melancholic: '#9b59b6',
        happy: '#f1c40f',
        dark: '#34495e',
    };

    const padLeft = 10;
    const padBottom = 30;
    const padTop = 10;
    const plotW = w - padLeft - 10;
    const plotH = h - padTop - padBottom;

    timeline.forEach((entry) => {
        const x = padLeft + (entry.time_start / duration) * plotW;
        const segW = ((entry.time_end - entry.time_start) / duration) * plotW;
        const barH = entry.energy * plotH;

        const color = moodColors[entry.mood] || '#6c5ce7';
        ctx.fillStyle = color;
        ctx.fillRect(x, padTop + plotH - barH, Math.max(segW - 1, 2), barH);

        // Label
        if (segW > 40) {
            ctx.fillStyle = '#e8e8f0';
            ctx.font = '9px sans-serif';
            ctx.textAlign = 'center';
            ctx.fillText(entry.mood, x + segW / 2, padTop + plotH + 16);
        }
    });

    // Energy label
    ctx.fillStyle = '#6a6a90';
    ctx.font = '10px sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText('Energy', 10, padTop + 8);
}

// ---- UI Helpers ----

function showProgress() {
    progressSection.classList.remove('hidden');
    errorSection.classList.add('hidden');
    resultsSection.classList.add('hidden');
}

function hideProgress() {
    progressSection.classList.add('hidden');
}

function updateProgress(pct, step) {
    progressFill.style.width = `${pct}%`;
    progressPercent.textContent = `${Math.round(pct)}%`;
    if (step) progressStep.textContent = step;
}

function showError(msg) {
    hideProgress();
    errorSection.classList.remove('hidden');
    errorMessage.textContent = msg;
}

function resetUI() {
    errorSection.classList.add('hidden');
    resultsSection.classList.add('hidden');
    currentResult = null;
    if (pollInterval) {
        clearInterval(pollInterval);
        pollInterval = null;
    }
}

function showToast(msg) {
    toastMessage.textContent = msg;
    toast.classList.remove('hidden');
    toast.classList.add('visible');
    setTimeout(() => {
        toast.classList.remove('visible');
        toast.classList.add('hidden');
    }, 2500);
}

function copyToClipboard(text, successMsg) {
    navigator.clipboard.writeText(text).then(() => {
        showToast(successMsg || 'Copied!');
    }).catch(() => {
        // Fallback
        const ta = document.createElement('textarea');
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
        showToast(successMsg || 'Copied!');
    });
}

function capitalize(s) {
    if (!s) return '';
    return s.charAt(0).toUpperCase() + s.slice(1);
}

function formatDuration(seconds) {
    const m = Math.floor(seconds / 60);
    const s = Math.round(seconds % 60);
    return `${m}:${s.toString().padStart(2, '0')}`;
}

function hexToRGBA(hex, alpha) {
    const r = parseInt(hex.slice(1, 3), 16);
    const g = parseInt(hex.slice(3, 5), 16);
    const b = parseInt(hex.slice(5, 7), 16);
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}
