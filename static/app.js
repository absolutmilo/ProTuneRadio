// ProTune Radio - Client App Logic

let allStations = [];
let currentStationIndex = -1;
let currentStation = null;
let currentTab = 'all'; // 'all', 'custom', 'loved'
let nowPlayingInterval = null;
let isMuted = false;
let previousVolume = 0.8;

// Elements
const audioPlayer = document.getElementById('audioPlayer');
const stationsGrid = document.getElementById('stationsGrid');
const emptyState = document.getElementById('emptyState');
const searchInput = document.getElementById('searchInput');
const clearSearchBtn = document.getElementById('clearSearchBtn');
const genreFilters = document.getElementById('genreFilters');
const totalCountSpan = document.getElementById('totalStationsCount');
const customBadge = document.getElementById('customBadge');
const lovedBadge = document.getElementById('lovedBadge');

// Player Elements
const playerLogo = document.getElementById('playerLogo');
const playerName = document.getElementById('playerName');
const playerSongTitle = document.getElementById('playerSongTitle');
const liveIndicator = document.getElementById('liveIndicator');
const playPauseBtn = document.getElementById('playPauseBtn');
const playIcon = document.getElementById('playIcon');
const prevBtn = document.getElementById('prevBtn');
const nextBtn = document.getElementById('nextBtn');
const visualizer = document.getElementById('visualizer');
const playerLoveBtn = document.getElementById('playerLoveBtn');
const volumeSlider = document.getElementById('volumeSlider');
const muteBtn = document.getElementById('muteBtn');

// Modal Elements
const addModal = document.getElementById('addModal');
const openAddModalBtn = document.getElementById('openAddModalBtn');
const openAddModalBtnTop = document.getElementById('openAddModalBtnTop');
const closeModalBtn = document.getElementById('closeModalBtn');
const cancelModalBtn = document.getElementById('cancelModalBtn');
const addStationForm = document.getElementById('addStationForm');
const testStreamBtn = document.getElementById('testStreamBtn');
const testFeedback = document.getElementById('testFeedback');
const emptyActionBtn = document.getElementById('emptyActionBtn');

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    loadStations();
    setupEventListeners();
});

function setupEventListeners() {
    // Navigation Tabs
    document.querySelectorAll('.nav-item').forEach(btn => {
        btn.addEventListener('click', (e) => {
            document.querySelectorAll('.nav-item').forEach(b => b.classList.remove('active'));
            const target = e.currentTarget;
            target.classList.add('active');
            currentTab = target.dataset.tab;
            updateSectionHeader();
            renderStations();
        });
    });

    // Search
    searchInput.addEventListener('input', () => {
        if (searchInput.value.trim().length > 0) {
            clearSearchBtn.classList.remove('hidden');
        } else {
            clearSearchBtn.classList.add('hidden');
        }
        renderStations();
    });

    clearSearchBtn.addEventListener('click', () => {
        searchInput.value = '';
        clearSearchBtn.classList.add('hidden');
        renderStations();
    });

    // Player controls
    playPauseBtn.addEventListener('click', togglePlayPause);
    prevBtn.addEventListener('click', playPrevious);
    nextBtn.addEventListener('click', playNext);
    playerLoveBtn.addEventListener('click', toggleCurrentFavorite);

    // Audio events
    audioPlayer.addEventListener('playing', () => {
        playIcon.textContent = '⏸';
        visualizer.classList.add('playing');
        liveIndicator.classList.remove('hidden');
    });

    audioPlayer.addEventListener('pause', () => {
        playIcon.textContent = '▶';
        visualizer.classList.remove('playing');
    });

    audioPlayer.addEventListener('error', (e) => {
        console.warn('Audio playback error, trying proxy stream...', e);
        if (currentStation && !audioPlayer.src.includes('/api/proxy-stream')) {
            // Fallback to proxy endpoint for CORS/HTTP bypass
            audioPlayer.src = `/api/proxy-stream?url=${encodeURIComponent(currentStation.stream_url)}`;
            audioPlayer.play().catch(err => {
                playerSongTitle.textContent = '⚠️ Error conectando al stream';
                liveIndicator.classList.add('hidden');
            });
        }
    });

    // Volume
    volumeSlider.addEventListener('input', (e) => {
        audioPlayer.volume = e.target.value;
        if (audioPlayer.volume == 0) {
            muteBtn.textContent = '🔇';
        } else if (audioPlayer.volume < 0.5) {
            muteBtn.textContent = '🔉';
        } else {
            muteBtn.textContent = '🔊';
        }
    });

    muteBtn.addEventListener('click', () => {
        if (audioPlayer.muted) {
            audioPlayer.muted = false;
            muteBtn.textContent = '🔊';
            volumeSlider.value = previousVolume;
            audioPlayer.volume = previousVolume;
        } else {
            previousVolume = audioPlayer.volume;
            audioPlayer.muted = true;
            muteBtn.textContent = '🔇';
            volumeSlider.value = 0;
        }
    });

    // Modal controls
    openAddModalBtn.addEventListener('click', openModal);
    openAddModalBtnTop.addEventListener('click', openModal);
    emptyActionBtn.addEventListener('click', openModal);
    closeModalBtn.addEventListener('click', closeModal);
    cancelModalBtn.addEventListener('click', closeModal);

    testStreamBtn.addEventListener('click', testStreamUrl);
    addStationForm.addEventListener('submit', handleAddStation);
}

// Data fetching
async function loadStations() {
    try {
        const res = await fetch('/api/stations');
        const data = await res.json();
        allStations = data.stations || [];
        updateCounts();
        renderGenreFilters();
        renderStations();
    } catch (err) {
        console.error('Error loading stations:', err);
    }
}

function updateCounts() {
    totalCountSpan.textContent = allStations.length;
    const customCount = allStations.filter(s => s.is_custom).length;
    const lovedCount = allStations.filter(s => s.is_loved).length;
    customBadge.textContent = customCount;
    lovedBadge.textContent = lovedCount;
}

function updateSectionHeader() {
    const title = document.getElementById('sectionTitle');
    const subtitle = document.getElementById('sectionSubtitle');
    if (currentTab === 'all') {
        title.textContent = 'Explorar Emisoras';
        subtitle.textContent = 'Transmisiones globales en alta calidad con detección de canción en vivo';
    } else if (currentTab === 'custom') {
        title.textContent = 'Mis Radios (Caster.fm & Propias)';
        subtitle.textContent = 'Emisoras transmitidas por ti o agregadas manualmente';
    } else if (currentTab === 'loved') {
        title.textContent = 'Emisoras Favoritas';
        subtitle.textContent = 'Tus estaciones preferidas guardadas';
    }
}

function renderGenreFilters() {
    const genres = new Set();
    allStations.forEach(s => {
        if (s.genre) genres.add(s.genre.split('/')[0].trim());
    });
    
    genreFilters.innerHTML = '<span class="pill active" data-genre="all">Todos</span>';
    Array.from(genres).slice(0, 7).forEach(g => {
        const pill = document.createElement('span');
        pill.className = 'pill';
        pill.dataset.genre = g;
        pill.textContent = g;
        pill.addEventListener('click', (e) => {
            document.querySelectorAll('.pill').forEach(p => p.classList.remove('active'));
            e.target.classList.add('active');
            renderStations();
        });
        genreFilters.appendChild(pill);
    });

    genreFilters.querySelector('[data-genre="all"]').addEventListener('click', (e) => {
        document.querySelectorAll('.pill').forEach(p => p.classList.remove('active'));
        e.target.classList.add('active');
        renderStations();
    });
}

function getFilteredStations() {
    const query = searchInput.value.toLowerCase().trim();
    const activeGenre = document.querySelector('.pill.active')?.dataset.genre || 'all';

    return allStations.filter(s => {
        // Tab filter
        if (currentTab === 'custom' && !s.is_custom) return false;
        if (currentTab === 'loved' && !s.is_loved) return false;

        // Genre filter
        if (activeGenre !== 'all' && !s.genre?.toLowerCase().includes(activeGenre.toLowerCase())) {
            return false;
        }

        // Search query
        if (query) {
            const matchName = s.name.toLowerCase().includes(query);
            const matchCountry = s.country?.toLowerCase().includes(query);
            const matchGenre = s.genre?.toLowerCase().includes(query);
            if (!matchName && !matchCountry && !matchGenre) return false;
        }

        return true;
    });
}

function renderStations() {
    const list = getFilteredStations();
    stationsGrid.innerHTML = '';

    if (list.length === 0) {
        emptyState.classList.remove('hidden');
        stationsGrid.classList.add('hidden');
        return;
    }

    emptyState.classList.add('hidden');
    stationsGrid.classList.remove('hidden');

    list.forEach(station => {
        const card = document.createElement('div');
        const isCurrent = currentStation && currentStation.id === station.id;
        card.className = `station-card ${isCurrent ? 'active-playing' : ''}`;
        
        const fallbackLogo = station.is_custom ? '🎙️' : '📻';
        const imgHtml = station.image_url 
            ? `<img src="${station.image_url}" alt="${station.name}" onerror="this.onerror=null; this.src='/static/img/default_radio.svg';">`
            : `<div style="display:flex;align-items:center;justify-content:center;height:100%;font-size:40px;">${fallbackLogo}</div>`;

        card.innerHTML = `
            <div class="card-image-wrap">
                ${imgHtml}
                <div class="card-play-overlay">
                    <div class="overlay-play-icon">${isCurrent && !audioPlayer.paused ? '⏸' : '▶'}</div>
                </div>
                ${station.is_custom ? '<span class="custom-tag">Caster.fm</span>' : ''}
                <button class="card-favorite-btn" data-id="${station.id}" title="Favorito">
                    ${station.is_loved ? '❤️' : '🤍'}
                </button>
                ${station.is_custom ? `<button class="card-delete-btn" data-id="${station.id}" title="Eliminar">🗑️</button>` : ''}
            </div>
            <div class="card-meta">
                <h4>${station.name}</h4>
                <div class="card-sub">
                    <span>${station.genre || 'General'}</span>
                    <span>${station.country ? station.country.toUpperCase() : '🌐'}</span>
                </div>
            </div>
        `;

        // Card play click
        card.addEventListener('click', (e) => {
            if (e.target.closest('.card-favorite-btn') || e.target.closest('.card-delete-btn')) {
                return;
            }
            playStation(station);
        });

        // Favorite click
        const favBtn = card.querySelector('.card-favorite-btn');
        favBtn.addEventListener('click', async (e) => {
            e.stopPropagation();
            await toggleFavorite(station.id);
        });

        // Delete click
        const delBtn = card.querySelector('.card-delete-btn');
        if (delBtn) {
            delBtn.addEventListener('click', async (e) => {
                e.stopPropagation();
                if (confirm(`¿Eliminar la emisora "${station.name}"?`)) {
                    await deleteStation(station.id);
                }
            });
        }

        stationsGrid.appendChild(card);
    });
}

// Playback handling
function playStation(station) {
    if (currentStation && currentStation.id === station.id && !audioPlayer.paused) {
        audioPlayer.pause();
        return;
    }

    currentStation = station;
    currentStationIndex = allStations.findIndex(s => s.id === station.id);

    // Update bottom player
    playerName.textContent = station.name;
    playerLogo.src = station.image_url || '/static/img/default_radio.svg';
    playerLoveBtn.textContent = station.is_loved ? '❤️' : '🤍';
    playerSongTitle.textContent = 'Conectando con la transmisión...';
    liveIndicator.classList.remove('hidden');

    // Increment play count
    fetch(`/api/stations/${station.id}/listen`, { method: 'POST' });

    // Set audio source (try direct, if custom HTTP try proxy right away to prevent mixed content)
    if (station.stream_url.startsWith('http://') && window.location.protocol === 'https:') {
        audioPlayer.src = `/api/proxy-stream?url=${encodeURIComponent(station.stream_url)}`;
    } else {
        audioPlayer.src = station.stream_url;
    }

    audioPlayer.play().catch(err => {
        console.log('Direct play failed, switching to audio proxy...', err);
        audioPlayer.src = `/api/proxy-stream?url=${encodeURIComponent(station.stream_url)}`;
        audioPlayer.play().catch(e => {
            playerSongTitle.textContent = '⚠️ Error conectando al stream';
        });
    });

    // Start metadata polling for live song
    startNowPlayingPolling();
    renderStations();
}

function togglePlayPause() {
    if (!currentStation) {
        if (allStations.length > 0) {
            playStation(allStations[0]);
        }
        return;
    }

    if (audioPlayer.paused) {
        audioPlayer.play();
    } else {
        audioPlayer.pause();
    }
}

function playPrevious() {
    if (allStations.length === 0) return;
    currentStationIndex = (currentStationIndex - 1 + allStations.length) % allStations.length;
    playStation(allStations[currentStationIndex]);
}

function playNext() {
    if (allStations.length === 0) return;
    currentStationIndex = (currentStationIndex + 1) % allStations.length;
    playStation(allStations[currentStationIndex]);
}

// Live "Now Playing" Song polling
function startNowPlayingPolling() {
    if (nowPlayingInterval) clearInterval(nowPlayingInterval);

    // Initial fetch
    fetchNowPlaying();

    // Poll every 8 seconds
    nowPlayingInterval = setInterval(fetchNowPlaying, 8000);
}

async function fetchNowPlaying() {
    if (!currentStation) return;

    try {
        const url = `/api/now-playing?alias=${encodeURIComponent(currentStation.alias || '')}&url=${encodeURIComponent(currentStation.stream_url || '')}`;
        const res = await fetch(url);
        const data = await res.json();

        if (data && data.title && data.title !== 'Transmisión en Vivo') {
            playerSongTitle.textContent = data.title;
        } else if (data.station_name) {
            playerSongTitle.textContent = `${data.station_name} • En vivo`;
        } else {
            playerSongTitle.textContent = `${currentStation.name} • En vivo HD`;
        }
    } catch (err) {
        // Keep current or station name
    }
}

// Favorite handling
async function toggleFavorite(stationId) {
    try {
        const res = await fetch(`/api/stations/${stationId}/favorite`, { method: 'POST' });
        const data = await res.json();
        const station = allStations.find(s => s.id === stationId);
        if (station) {
            station.is_loved = data.is_loved;
            if (currentStation && currentStation.id === stationId) {
                playerLoveBtn.textContent = station.is_loved ? '❤️' : '🤍';
            }
            updateCounts();
            renderStations();
        }
    } catch (err) {
        console.error('Error toggling favorite:', err);
    }
}

async function toggleCurrentFavorite() {
    if (!currentStation) return;
    await toggleFavorite(currentStation.id);
}

// Delete custom station
async function deleteStation(stationId) {
    try {
        const res = await fetch(`/api/stations/${stationId}`, { method: 'DELETE' });
        const data = await res.json();
        if (data.ok) {
            if (currentStation && currentStation.id === stationId) {
                audioPlayer.pause();
                currentStation = null;
                playerName.textContent = 'Selecciona una estación';
                playerSongTitle.textContent = 'Esperando reproducción...';
                liveIndicator.classList.add('hidden');
            }
            allStations = allStations.filter(s => s.id !== stationId);
            updateCounts();
            renderStations();
        }
    } catch (err) {
        console.error('Error deleting station:', err);
    }
}

// Modal and Custom Station
function openModal() {
    addStationForm.reset();
    testFeedback.classList.add('hidden');
    testFeedback.textContent = '';
    addModal.classList.remove('hidden');
}

function closeModal() {
    addModal.classList.add('hidden');
}

async function testStreamUrl() {
    const url = document.getElementById('stationStream').value.trim();
    if (!url) {
        showTestFeedback('Ingresa una URL antes de probar', false);
        return;
    }

    testFeedback.classList.remove('hidden');
    testFeedback.className = 'test-feedback';
    testFeedback.textContent = '⏳ Probando conexión con el servidor Caster.fm...';

    try {
        const res = await fetch(`/api/test-stream?url=${encodeURIComponent(url)}`);
        const data = await res.json();
        if (data.ok) {
            const info = [
                data.icy_name ? `Emisora: "${data.icy_name}"` : '',
                data.bitrate ? `Bitrate: ${data.bitrate} kbps` : '',
                data.content_type ? `Formato: ${data.content_type}` : ''
            ].filter(Boolean).join(' | ');
            showTestFeedback(`✅ Conexión Exitosa. ${info}`, true);
        } else {
            showTestFeedback(`❌ No se pudo conectar: ${data.error || 'Servidor inaccesible'}`, false);
        }
    } catch (err) {
        showTestFeedback(`❌ Error al probar conexión: ${err.message}`, false);
    }
}

function showTestFeedback(msg, success) {
    testFeedback.textContent = msg;
    testFeedback.className = `test-feedback ${success ? 'success' : 'error'}`;
    testFeedback.classList.remove('hidden');
}

async function handleAddStation(e) {
    e.preventDefault();
    const name = document.getElementById('stationName').value.trim();
    const stream_url = document.getElementById('stationStream').value.trim();
    const genre = document.getElementById('stationGenre').value.trim() || 'Caster.fm';
    const country = document.getElementById('stationCountry').value.trim() || 'Online';
    const image_url = document.getElementById('stationLogo').value.trim();

    try {
        const res = await fetch('/api/stations', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, stream_url, genre, country, image_url })
        });
        const data = await res.json();
        if (data.ok) {
            closeModal();
            await loadStations();
            // Automatically switch to custom tab and start playing!
            const customTabBtn = document.querySelector('[data-tab="custom"]');
            if (customTabBtn) customTabBtn.click();
            const newStation = allStations.find(s => s.id === data.id);
            if (newStation) playStation(newStation);
        } else {
            alert('Error al guardar: ' + (data.error || 'Desconocido'));
        }
    } catch (err) {
        alert('Error de conexión al guardar estación');
    }
}
