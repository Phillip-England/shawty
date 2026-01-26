// Shawty Web UI

// State
let currentMovie = null;
let generationPollInterval = null;
let currentJobId = null;
let draggingSceneCard = null;
let scenesDragSetup = false;
let expandedScenes = new Set();

function formatDb(value) {
    const numeric = Math.max(0, Number(value) || 0);
    return `${numeric} dB`;
}

function formatSeconds(value) {
    const numeric = Number(value) || 0;
    return `${numeric.toFixed(1)}s`;
}

// DOM Elements
const moviesView = document.getElementById('movies-view');
const editorView = document.getElementById('editor-view');
const moviesGrid = document.getElementById('movies-grid');
const scenesList = document.getElementById('scenes-list');
const movieTitle = document.getElementById('movie-title');
const modalOverlay = document.getElementById('modal-overlay');
const newMovieName = document.getElementById('new-movie-name');
const volumeSlider = document.getElementById('volume-slider');
const volumeValue = document.getElementById('volume-value');
const duckSlider = document.getElementById('duck-slider');
const duckValue = document.getElementById('duck-value');
const frameLengthSlider = document.getElementById('frame-length-slider');
const frameLengthValue = document.getElementById('frame-length-value');
const backgroundFilename = document.getElementById('background-filename');
const backgroundPreview = document.getElementById('background-preview');
const removeBackgroundBtn = document.getElementById('remove-background-btn');
const backgroundUpload = document.getElementById('background-upload');
const subtitlePosition = document.getElementById('subtitle-position');
const finishLoopCheckbox = document.getElementById('finish-loop-checkbox');
const generateBtn = document.getElementById('generate-btn');
const generationModal = document.getElementById('generation-modal');
const generationTitle = document.getElementById('generation-title');
const progressFill = document.getElementById('progress-fill');
const progressPercent = document.getElementById('progress-percent');
const generationMessage = document.getElementById('generation-message');
const generationResult = document.getElementById('generation-result');
const generationError = document.getElementById('generation-error');
const generationClose = document.getElementById('generation-close');
const downloadLink = document.getElementById('download-link');
const previewVideo = document.getElementById('preview-video');

// API Helpers
async function api(path, options = {}) {
    const response = await fetch(`/api${path}`, {
        headers: {
            'Content-Type': 'application/json',
            ...options.headers,
        },
        ...options,
    });
    if (!response.ok) {
        const error = await response.json().catch(() => ({ error: 'Unknown error' }));
        throw new Error(error.error || 'Request failed');
    }
    return response.json();
}

async function uploadFile(path, formData) {
    const response = await fetch(`/api${path}`, {
        method: 'POST',
        body: formData,
    });
    if (!response.ok) {
        const error = await response.json().catch(() => ({ error: 'Unknown error' }));
        throw new Error(error.error || 'Upload failed');
    }
    return response.json();
}

// Views
function showMoviesView() {
    moviesView.classList.add('active');
    editorView.classList.remove('active');
    currentMovie = null;
    loadMovies();
}

function showEditorView(movieName) {
    moviesView.classList.remove('active');
    editorView.classList.add('active');
    loadMovie(movieName);
}

// Movies
async function loadMovies() {
    try {
        const data = await api('/movies');
        renderMovies(data.movies);
    } catch (err) {
        console.error('Failed to load movies:', err);
        moviesGrid.innerHTML = '<div class="empty-state"><p>Failed to load movies</p></div>';
    }
}

function renderMovies(movies) {
    if (movies.length === 0) {
        moviesGrid.innerHTML = `
            <div class="empty-state">
                <p>No movies yet. Create your first movie!</p>
            </div>
        `;
        return;
    }

    moviesGrid.innerHTML = movies.map(movie => `
        <div class="movie-card" data-name="${escapeHtml(movie.name)}">
            <h3>${escapeHtml(movie.name)}</h3>
            <div class="meta">
                <span>${movie.sceneCount} scene${movie.sceneCount !== 1 ? 's' : ''}</span>
                ${movie.hasBackground ? '<span>Has audio</span>' : ''}
            </div>
        </div>
    `).join('');

    // Add click handlers
    moviesGrid.querySelectorAll('.movie-card').forEach(card => {
        card.addEventListener('click', () => {
            showEditorView(card.dataset.name);
        });
    });
}

async function createMovie(name) {
    try {
        await api('/movies', {
            method: 'POST',
            body: JSON.stringify({ name }),
        });
        closeModal();
        showEditorView(name);
    } catch (err) {
        alert('Failed to create movie: ' + err.message);
    }
}

async function deleteMovie() {
    if (!currentMovie) return;
    if (!confirm(`Delete "${currentMovie.name}" and all its contents?`)) return;

    try {
        await api(`/movies/${encodeURIComponent(currentMovie.name)}`, {
            method: 'DELETE',
        });
        showMoviesView();
    } catch (err) {
        alert('Failed to delete movie: ' + err.message);
    }
}

// Movie Editor
async function loadMovie(name) {
    try {
        const movie = await api(`/movies/${encodeURIComponent(name)}`);
        currentMovie = movie;
        renderMovie(movie);
    } catch (err) {
        console.error('Failed to load movie:', err);
        alert('Failed to load movie: ' + err.message);
        showMoviesView();
    }
}

function renderMovie(movie) {
    movieTitle.textContent = movie.name;

    // Settings
    volumeSlider.value = movie.settings.background_volume;
    volumeValue.textContent = movie.settings.background_volume;
    duckSlider.value = movie.settings.background_duck_db ?? 12;
    duckValue.textContent = formatDb(duckSlider.value);
    frameLengthSlider.value = movie.settings.default_frame_length ?? 2.5;
    frameLengthValue.textContent = formatSeconds(frameLengthSlider.value);
    subtitlePosition.value = movie.settings.subtitle_position || 'none';
    finishLoopCheckbox.checked = movie.settings.finish_loop || false;

    if (movie.hasBackground) {
        backgroundFilename.textContent = movie.backgroundFile;
        backgroundPreview.src = movie.backgroundUrl;
        backgroundPreview.style.display = 'block';
        removeBackgroundBtn.style.display = 'inline-block';
    } else {
        backgroundFilename.textContent = 'No audio';
        backgroundPreview.style.display = 'none';
        removeBackgroundBtn.style.display = 'none';
    }

    // Scenes
    renderScenes(movie.scenes);
}

function renderScenes(scenes) {
    if (scenes.length === 0) {
        scenesList.innerHTML = `
            <div class="empty-state">
                <p>No scenes yet</p>
            </div>
        `;
        return;
    }

    const currentSceneNumbers = new Set(scenes.map(scene => scene.number));
    expandedScenes = new Set([...expandedScenes].filter(num => currentSceneNumbers.has(num)));

    scenesList.innerHTML = scenes.map((scene, index) => {
        const sceneItems = Array.isArray(scene.items) ? scene.items : [];
        return `
        <div class="scene-card ${expandedScenes.has(scene.number) ? 'expanded' : ''}" data-number="${scene.number}" data-display-index="${index + 1}">
            <div class="scene-header">
                <span class="drag-handle" title="Drag to reorder" draggable="true">drag</span>
                <h4>Scene ${index + 1}</h4>
                <span class="scene-meta">${sceneItems.length} item${sceneItems.length !== 1 ? 's' : ''}</span>
                <span class="expand-icon">▾</span>
            </div>
            <div class="scene-content">
                <div class="script-editor">
                    <label>Script <span class="save-indicator" id="save-indicator-${scene.number}">saved</span></label>
                    <textarea data-scene="${scene.number}" placeholder="Enter narration...">${escapeHtml(scene.script)}</textarea>
                </div>
                <div class="image-gallery">
                    <div class="image-gallery-header">
                        <label>Media</label>
                    </div>
                    <div class="media-grid" id="media-${scene.number}">
                        ${sceneItems.map(item => `
                            <div class="media-item" data-filename="${escapeHtml(item.filename)}" data-type="${escapeHtml(item.type)}">
                                <div class="media-preview">
                                    ${item.type === 'video' ? `
                                        <video src="${escapeHtml(item.url)}" muted loop playsinline></video>
                                    ` : `
                                        <img src="${escapeHtml(item.url)}" alt="${escapeHtml(item.filename)}">
                                    `}
                                    <button class="delete-btn" title="Delete">×</button>
                                    ${item.type === 'video' ? '<span class="media-badge">video</span>' : ''}
                                </div>
                                ${item.type === 'video' ? `
                                    <div class="media-controls">
                                        <label>Audio</label>
                                        <select class="video-audio-mode" data-filename="${escapeHtml(item.filename)}">
                                            <option value="full" ${item.audio_mode === 'full' ? 'selected' : ''}>Full</option>
                                            <option value="muted" ${item.audio_mode === 'muted' ? 'selected' : ''}>Muted</option>
                                            <option value="duck" ${item.audio_mode === 'duck' ? 'selected' : ''}>Duck</option>
                                        </select>
                                        <div class="ducking-control ${item.audio_mode === 'duck' ? '' : 'hidden'}" data-filename="${escapeHtml(item.filename)}">
                                            <label>Ducking</label>
                                            <input type="range" min="0" max="30" step="1" value="${item.duck_db ?? 12}">
                                            <span class="ducking-value">${formatDb(item.duck_db ?? 12)}</span>
                                        </div>
                                    </div>
                                ` : ''}
                            </div>
                        `).join('')}
                    </div>
                    <div class="dropzone" data-scene="${scene.number}">
                        <p>Drop media</p>
                        <input type="file" accept="image/*,video/*" multiple>
                    </div>
                </div>
                <div class="scene-actions">
                    <button class="btn btn-danger btn-small delete-scene-btn">Delete</button>
                </div>
            </div>
        </div>
    `;
    }).join('');

    // Setup event handlers for each scene
    scenesList.querySelectorAll('.scene-card').forEach(card => {
        const sceneNum = parseInt(card.dataset.number);
        const displayIndex = parseInt(card.dataset.displayIndex);
        const dragHandle = card.querySelector('.drag-handle');

        // Toggle expand
        card.querySelector('.scene-header').addEventListener('click', () => {
            card.classList.toggle('expanded');
            if (card.classList.contains('expanded')) {
                expandedScenes.add(sceneNum);
            } else {
                expandedScenes.delete(sceneNum);
            }
        });

        dragHandle.addEventListener('click', (event) => {
            event.stopPropagation();
        });

        // Script auto-save
        const textarea = card.querySelector('textarea');
        let saveTimeout;
        textarea.addEventListener('input', () => {
            clearTimeout(saveTimeout);
            saveTimeout = setTimeout(() => saveScript(sceneNum, textarea.value), 500);
        });

        // Dropzone
        setupDropzone(card.querySelector('.dropzone'), sceneNum);

        // Delete image buttons
        card.querySelectorAll('.media-item .delete-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                const filename = btn.closest('.media-item').dataset.filename;
                deleteMedia(sceneNum, filename);
            });
        });

        card.querySelectorAll('.video-audio-mode').forEach(select => {
            select.addEventListener('click', (event) => event.stopPropagation());
            select.addEventListener('change', () => {
                const filename = select.dataset.filename;
                const ducking = select.closest('.media-item').querySelector('.ducking-control');
                if (select.value === 'duck') {
                    ducking.classList.remove('hidden');
                } else {
                    ducking.classList.add('hidden');
                }
                updateSceneItem(sceneNum, filename, { audio_mode: select.value });
            });
        });

        card.querySelectorAll('.ducking-control input[type="range"]').forEach(range => {
            range.addEventListener('click', (event) => event.stopPropagation());
            range.addEventListener('input', () => {
                const value = parseInt(range.value, 10);
                const label = range.closest('.ducking-control').querySelector('.ducking-value');
                label.textContent = formatDb(value);
            });
            range.addEventListener('change', () => {
                const filename = range.closest('.ducking-control').dataset.filename;
                updateSceneItem(sceneNum, filename, { duck_db: parseFloat(range.value) });
            });
        });

        // Delete scene button
        card.querySelector('.delete-scene-btn').addEventListener('click', () => {
            deleteScene(sceneNum, displayIndex);
        });
    });

    setupSceneReorder();
}

// Script
async function saveScript(sceneNum, text) {
    if (!currentMovie) return;

    try {
        await api(`/movies/${encodeURIComponent(currentMovie.name)}/scenes/${sceneNum}/script`, {
            method: 'PUT',
            body: JSON.stringify({ text }),
        });

        // Show saved indicator
        const indicator = document.getElementById(`save-indicator-${sceneNum}`);
        if (indicator) {
            indicator.classList.add('visible');
            setTimeout(() => indicator.classList.remove('visible'), 1500);
        }
    } catch (err) {
        console.error('Failed to save script:', err);
    }
}

// Scenes
async function addScene() {
    if (!currentMovie) return;

    try {
        await api(`/movies/${encodeURIComponent(currentMovie.name)}/scenes`, {
            method: 'POST',
        });
        loadMovie(currentMovie.name);
    } catch (err) {
        alert('Failed to add scene: ' + err.message);
    }
}

async function deleteScene(sceneNum, displayIndex) {
    if (!currentMovie) return;
    const label = displayIndex || sceneNum;
    if (!confirm(`Delete Scene ${label}?`)) return;

    try {
        await api(`/movies/${encodeURIComponent(currentMovie.name)}/scenes/${sceneNum}`, {
            method: 'DELETE',
        });
        loadMovie(currentMovie.name);
    } catch (err) {
        alert('Failed to delete scene: ' + err.message);
    }
}

// Scene Reordering
function setupSceneReorder() {
    scenesList.querySelectorAll('.scene-card .drag-handle').forEach(handle => {
        const card = handle.closest('.scene-card');
        handle.addEventListener('dragstart', (event) => startSceneDrag(event, card));
        handle.addEventListener('dragend', endSceneDrag);
    });

    if (scenesDragSetup) return;
    scenesDragSetup = true;

    scenesList.addEventListener('dragover', handleSceneDragOver);
    scenesList.addEventListener('drop', handleSceneDrop);
}

function startSceneDrag(event, card) {
    draggingSceneCard = card;
    card.classList.add('dragging');
    event.dataTransfer.effectAllowed = 'move';
    event.dataTransfer.setData('text/plain', card.dataset.number);
}

function endSceneDrag() {
    if (draggingSceneCard) {
        draggingSceneCard.classList.remove('dragging');
        draggingSceneCard = null;
    }
}

function handleSceneDragOver(event) {
    if (!draggingSceneCard) return;
    event.preventDefault();

    const afterElement = getDragAfterElement(scenesList, event.clientY);
    if (!afterElement) {
        scenesList.appendChild(draggingSceneCard);
        return;
    }

    if (afterElement !== draggingSceneCard) {
        scenesList.insertBefore(draggingSceneCard, afterElement);
    }
}

function handleSceneDrop(event) {
    if (!draggingSceneCard) return;
    event.preventDefault();

    const order = Array.from(scenesList.querySelectorAll('.scene-card'))
        .map(card => parseInt(card.dataset.number));
    reorderScenes(order);
}

function getDragAfterElement(container, y) {
    const draggableElements = Array.from(
        container.querySelectorAll('.scene-card:not(.dragging)')
    );

    return draggableElements.reduce((closest, child) => {
        const box = child.getBoundingClientRect();
        const offset = y - box.top - (box.height / 2);
        if (offset < 0 && offset > closest.offset) {
            return { offset, element: child };
        }
        return closest;
    }, { offset: Number.NEGATIVE_INFINITY, element: null }).element;
}

async function reorderScenes(order) {
    if (!currentMovie) return;
    if (!Array.isArray(order) || order.length === 0) return;
    const currentOrder = currentMovie.scenes.map(scene => scene.number);
    const isSameOrder = order.length === currentOrder.length
        && order.every((num, index) => num === currentOrder[index]);
    if (isSameOrder) return;

    try {
        await api(`/movies/${encodeURIComponent(currentMovie.name)}/scenes/reorder`, {
            method: 'POST',
            body: JSON.stringify({ order }),
        });
        loadMovie(currentMovie.name);
    } catch (err) {
        console.error('Failed to reorder scenes:', err);
        alert('Failed to reorder scenes: ' + err.message);
        loadMovie(currentMovie.name);
    }
}

// Images
function setupDropzone(dropzone, sceneNum) {
    const input = dropzone.querySelector('input');

    dropzone.addEventListener('click', () => input.click());

    dropzone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropzone.classList.add('dragover');
    });

    dropzone.addEventListener('dragleave', () => {
        dropzone.classList.remove('dragover');
    });

    dropzone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropzone.classList.remove('dragover');
        uploadMedia(sceneNum, e.dataTransfer.files);
    });

    input.addEventListener('change', () => {
        if (input.files.length > 0) {
            uploadMedia(sceneNum, input.files);
            input.value = '';
        }
    });
}

async function uploadMedia(sceneNum, files) {
    if (!currentMovie || files.length === 0) return;

    const formData = new FormData();
    for (const file of files) {
        formData.append('media', file);
    }

    try {
        await uploadFile(`/movies/${encodeURIComponent(currentMovie.name)}/scenes/${sceneNum}/media`, formData);
        loadMovie(currentMovie.name);
    } catch (err) {
        alert('Failed to upload media: ' + err.message);
    }
}

async function deleteMedia(sceneNum, filename) {
    if (!currentMovie) return;
    if (!confirm(`Delete media "${filename}"?`)) return;

    try {
        await api(`/movies/${encodeURIComponent(currentMovie.name)}/scenes/${sceneNum}/media/${encodeURIComponent(filename)}`, {
            method: 'DELETE',
        });
        loadMovie(currentMovie.name);
    } catch (err) {
        alert('Failed to delete media: ' + err.message);
    }
}

async function updateSceneItem(sceneNum, filename, data) {
    if (!currentMovie) return;
    try {
        await api(`/movies/${encodeURIComponent(currentMovie.name)}/scenes/${sceneNum}/items/${encodeURIComponent(filename)}`, {
            method: 'PUT',
            body: JSON.stringify(data),
        });
    } catch (err) {
        console.error('Failed to update scene item:', err);
        alert('Failed to update scene item: ' + err.message);
        loadMovie(currentMovie.name);
    }
}

// Background Audio
async function uploadBackground(file) {
    if (!currentMovie) return;

    const formData = new FormData();
    formData.append('audio', file);

    try {
        await uploadFile(`/movies/${encodeURIComponent(currentMovie.name)}/background`, formData);
        loadMovie(currentMovie.name);
    } catch (err) {
        alert('Failed to upload background audio: ' + err.message);
    }
}

async function removeBackground() {
    if (!currentMovie) return;
    if (!confirm('Remove background audio?')) return;

    try {
        await api(`/movies/${encodeURIComponent(currentMovie.name)}/background`, {
            method: 'DELETE',
        });
        loadMovie(currentMovie.name);
    } catch (err) {
        alert('Failed to remove background audio: ' + err.message);
    }
}

// Settings
async function updateVolume(volume) {
    if (!currentMovie) return;

    try {
        await api(`/movies/${encodeURIComponent(currentMovie.name)}/settings`, {
            method: 'PUT',
            body: JSON.stringify({ background_volume: parseFloat(volume) }),
        });
    } catch (err) {
        console.error('Failed to update volume:', err);
    }
}

async function updateSubtitlePosition(position) {
    if (!currentMovie) return;

    try {
        await api(`/movies/${encodeURIComponent(currentMovie.name)}/settings`, {
            method: 'PUT',
            body: JSON.stringify({ subtitle_position: position }),
        });
    } catch (err) {
        console.error('Failed to update subtitle position:', err);
    }
}

async function updateDuckAmount(value) {
    if (!currentMovie) return;

    try {
        await api(`/movies/${encodeURIComponent(currentMovie.name)}/settings`, {
            method: 'PUT',
            body: JSON.stringify({ background_duck_db: parseFloat(value) }),
        });
    } catch (err) {
        console.error('Failed to update duck amount:', err);
    }
}

async function updateFrameLength(value) {
    if (!currentMovie) return;

    try {
        await api(`/movies/${encodeURIComponent(currentMovie.name)}/settings`, {
            method: 'PUT',
            body: JSON.stringify({ default_frame_length: parseFloat(value) }),
        });
    } catch (err) {
        console.error('Failed to update frame length:', err);
    }
}

async function updateFinishLoop(checked) {
    if (!currentMovie) return;

    try {
        await api(`/movies/${encodeURIComponent(currentMovie.name)}/settings`, {
            method: 'PUT',
            body: JSON.stringify({ finish_loop: checked }),
        });
    } catch (err) {
        console.error('Failed to update finish loop:', err);
    }
}

// Modal
function openModal() {
    newMovieName.value = '';
    modalOverlay.classList.add('active');
    newMovieName.focus();
}

function closeModal() {
    modalOverlay.classList.remove('active');
}

// Movie Generation
async function startGeneration() {
    if (!currentMovie) return;

    // Reset modal state
    generationTitle.textContent = 'Generating Movie...';
    progressFill.style.width = '0%';
    progressPercent.textContent = '0%';
    generationMessage.textContent = 'Starting...';
    generationResult.style.display = 'none';
    generationError.style.display = 'none';
    generationClose.style.display = 'none';
    previewVideo.style.display = 'none';

    // Show modal
    generationModal.classList.add('active');

    try {
        const response = await api(`/movies/${encodeURIComponent(currentMovie.name)}/generate`, {
            method: 'POST',
        });

        currentJobId = response.job_id;
        updateGenerationProgress(response);

        // Start polling for status
        generationPollInterval = setInterval(() => pollGenerationStatus(), 1000);

    } catch (err) {
        showGenerationError(err.message);
    }
}

async function pollGenerationStatus() {
    if (!currentMovie || !currentJobId) return;

    try {
        const response = await api(`/movies/${encodeURIComponent(currentMovie.name)}/generation-status?job_id=${currentJobId}`);
        updateGenerationProgress(response);

        if (response.status === 'completed' || response.status === 'failed') {
            stopPolling();
        }
    } catch (err) {
        console.error('Failed to poll status:', err);
    }
}

function updateGenerationProgress(data) {
    progressFill.style.width = `${data.progress}%`;
    progressPercent.textContent = `${data.progress}%`;
    generationMessage.textContent = data.message;

    if (data.status === 'completed') {
        generationTitle.textContent = 'Movie Generated!';
        generationClose.style.display = 'inline-block';

        if (data.output_url) {
            downloadLink.href = data.output_url;
            downloadLink.download = `${currentMovie.name}.mp4`;
            previewVideo.src = data.output_url;
            previewVideo.style.display = 'block';
            generationResult.style.display = 'block';
        }
    } else if (data.status === 'failed') {
        showGenerationError(data.error || 'Generation failed');
    }
}

function showGenerationError(message) {
    generationTitle.textContent = 'Generation Failed';
    generationError.textContent = message;
    generationError.style.display = 'block';
    generationClose.style.display = 'inline-block';
    stopPolling();
}

function stopPolling() {
    if (generationPollInterval) {
        clearInterval(generationPollInterval);
        generationPollInterval = null;
    }
}

function closeGenerationModal() {
    stopPolling();
    generationModal.classList.remove('active');
    currentJobId = null;
    previewVideo.pause();
    previewVideo.src = '';
}

// Utilities
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Event Listeners
document.getElementById('new-movie-btn').addEventListener('click', openModal);
document.getElementById('back-btn').addEventListener('click', showMoviesView);
document.getElementById('delete-movie-btn').addEventListener('click', deleteMovie);
document.getElementById('add-scene-btn').addEventListener('click', addScene);
generateBtn.addEventListener('click', startGeneration);
generationClose.addEventListener('click', closeGenerationModal);

document.getElementById('modal-cancel').addEventListener('click', closeModal);
document.getElementById('modal-create').addEventListener('click', () => {
    const name = newMovieName.value.trim();
    if (name) createMovie(name);
});

newMovieName.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
        const name = newMovieName.value.trim();
        if (name) createMovie(name);
    }
});

modalOverlay.addEventListener('click', (e) => {
    if (e.target === modalOverlay) closeModal();
});

volumeSlider.addEventListener('input', () => {
    volumeValue.textContent = volumeSlider.value;
});

let volumeDebounce;
volumeSlider.addEventListener('change', () => {
    clearTimeout(volumeDebounce);
    volumeDebounce = setTimeout(() => updateVolume(volumeSlider.value), 300);
});

duckSlider.addEventListener('input', () => {
    duckValue.textContent = formatDb(duckSlider.value);
});

let duckDebounce;
duckSlider.addEventListener('change', () => {
    clearTimeout(duckDebounce);
    duckDebounce = setTimeout(() => updateDuckAmount(duckSlider.value), 300);
});

frameLengthSlider.addEventListener('input', () => {
    frameLengthValue.textContent = formatSeconds(frameLengthSlider.value);
});

let frameLengthDebounce;
frameLengthSlider.addEventListener('change', () => {
    clearTimeout(frameLengthDebounce);
    frameLengthDebounce = setTimeout(() => updateFrameLength(frameLengthSlider.value), 300);
});

backgroundUpload.addEventListener('change', () => {
    if (backgroundUpload.files.length > 0) {
        uploadBackground(backgroundUpload.files[0]);
        backgroundUpload.value = '';
    }
});

removeBackgroundBtn.addEventListener('click', removeBackground);

subtitlePosition.addEventListener('change', () => {
    updateSubtitlePosition(subtitlePosition.value);
});

finishLoopCheckbox.addEventListener('change', () => {
    updateFinishLoop(finishLoopCheckbox.checked);
});

// Keyboard shortcuts
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        if (modalOverlay.classList.contains('active')) {
            closeModal();
        }
    }
});

// Initialize
showMoviesView();
