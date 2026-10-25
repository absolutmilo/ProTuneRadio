// ProTune Radio - Client App Logic

let allStations = [];
let currentStationIndex = -1;
let currentStation = null;
let currentTab = 'all'; // 'all', 'custom', 'loved'
let nowPlayingInterval = null;
let isMuted = false;
let previousVolume = 0.8;
let modalReturnFocus = null;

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
        console.warn('Audio playback error', e);
        playerSongTitle.textContent = '⚠️ Error conectando al stream';
        liveIndicator.classList.add('hidden');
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
    addModal.addEventListener('keydown', handleModalKeydown);
}

// Data fetching
async function loadStations() {
    try {
        const res = await fetch('/api/stations');
        const data = await res.json();
        allStations = data.stations || [];
        document.getElementById('emptyTitle').textContent = 'No se encontraron emisoras';
        document.getElementById('emptyDesc').textContent = 'Prueba con otra búsqueda o agrega tu propia emisora de Caster.fm';
        emptyActionBtn.classList.remove('hidden');
        updateCounts();
        renderGenreFilters();
        renderStations();
    } catch (err) {
        console.error('Error loading stations:', err);
        document.getElementById('emptyTitle').textContent = 'No se pudo conectar con ProTune Radio';
        document.getElementById('emptyDesc').textContent = 'Revisa tu conexión a Internet e inténtalo de nuevo. El catálogo necesita que el servidor esté disponible.';
        emptyActionBtn.classList.add('hidden');
        emptyState.classList.remove('hidden');
        stationsGrid.classList.add('hidden');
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
    
    genreFilters.replaceChildren();
    const allGenresButton = document.createElement('button');
    allGenresButton.type = 'button';
    allGenresButton.className = 'pill active';
    allGenresButton.dataset.genre = 'all';
    allGenresButton.textContent = 'Todos';
    allGenresButton.addEventListener('click', selectGenreFilter);
    genreFilters.appendChild(allGenresButton);

    Array.from(genres).slice(0, 7).forEach(g => {
        const pill = document.createElement('button');
        pill.type = 'button';
        pill.className = 'pill';
        pill.dataset.genre = g;
        pill.textContent = g;
        pill.addEventListener('click', selectGenreFilter);
        genreFilters.appendChild(pill);
    });
}

function selectGenreFilter(e) {
    document.querySelectorAll('.pill').forEach(pill => pill.classList.remove('active'));
    e.currentTarget.classList.add('active');
    renderStations();
}

function getFilteredStations() {
    const query = searchInput.value.toLowerCase().trim();
    const activeGenre = document.querySelector('.pill.active')?.dataset.genre || 'all';

    return allStations.filter(station => {
        if (currentTab === 'custom' && !station.is_custom) return false;
        if (currentTab === 'loved' && !station.is_loved) return false;
        if (
            activeGenre !== 'all'
            && !station.genre?.toLowerCase().includes(activeGenre.toLowerCase())
        ) {
            return false;
        }
        if (query) {
            const matchesName = station.name.toLowerCase().includes(query);
            const matchesCountry = station.country?.toLowerCase().includes(query);
            const matchesGenre = station.genre?.toLowerCase().includes(query);
            if (!matchesName && !matchesCountry && !matchesGenre) return false;
        }
        return true;
    });
}

function safeImageUrl(value) {
    if (typeof value !== 'string' || !value.trim()) return '/static/img/default_radio.svg';
    if (value.startsWith('/static/')) return value;
    try {
        const url = new URL(value, window.location.origin);
        if (['http:', 'https:'].includes(url.protocol) && url.hostname && !url.username && !url.password) {
            return url.href;
        }
    } catch (err) {
        console.warn('Ignoring invalid station image URL', err);
    }
    return '/static/img/default_radio.svg';
}

function renderStations() {
    const list = getFilteredStations();
    stationsGrid.replaceChildren();

    if (list.length === 0) {
        emptyState.classList.remove('hidden');
        stationsGrid.classList.add('hidden');
        return;
    }

    emptyState.classList.add('hidden');
    stationsGrid.classList.remove('hidden');

    list.forEach(station => {
        const isCurrent = currentStation && currentStation.id === station.id;
        const card = document.createElement('article');
        card.className = `station-card ${isCurrent ? 'active-playing' : ''}`;

        const playButton = document.createElement('button');
        playButton.type = 'button';
        playButton.className = 'station-card-play';
        playButton.setAttribute('aria-label', `Reproducir ${station.name}`);
        playButton.addEventListener('click', () => playStation(station));

        const imageWrap = document.createElement('div');
        imageWrap.className = 'card-image-wrap';
        const image = document.createElement('img');
        image.src = safeImageUrl(station.image_url);
        image.alt = `Logo de ${station.name}`;
        image.addEventListener('error', () => {
            image.src = '/static/img/default_radio.svg';
        }, { once: true });
        imageWrap.appendChild(image);

        const overlay = document.createElement('div');
        overlay.className = 'card-play-overlay';
        const overlayIcon = document.createElement('span');
        overlayIcon.className = 'overlay-play-icon';
        overlayIcon.textContent = isCurrent && !audioPlayer.paused ? '⏸' : '▶';
        overlay.appendChild(overlayIcon);
        imageWrap.appendChild(overlay);

        if (station.is_custom) {
            const tag = document.createElement('span');
            tag.className = 'custom-tag';
            tag.textContent = 'Caster.fm';
            imageWrap.appendChild(tag);
        }
        playButton.appendChild(imageWrap);

        const meta = document.createElement('div');
        meta.className = 'card-meta';
        const name = document.createElement('h4');
        name.textContent = station.name;
        const sub = document.createElement('div');
        sub.className = 'card-sub';
        const genre = document.createElement('span');
        genre.textContent = station.genre || 'General';
        const country = document.createElement('span');
        country.textContent = station.country ? station.country.toUpperCase() : '🌐';
        sub.append(genre, country);
        meta.append(name, sub);
        playButton.appendChild(meta);
        card.appendChild(playButton);

        const favoriteButton = document.createElement('button');
        favoriteButton.type = 'button';
        favoriteButton.className = 'card-favorite-btn';
        favoriteButton.title = station.is_loved ? 'Quitar de favoritos' : 'Agregar a favoritos';
        favoriteButton.setAttribute('aria-label', favoriteButton.title);
        favoriteButton.textContent = station.is_loved ? '❤️' : '🤍';
        favoriteButton.addEventListener('click', () => toggleFavorite(station.id));
        card.appendChild(favoriteButton);

        if (station.is_custom) {
            const deleteButton = document.createElement('button');
            deleteButton.type = 'button';
            deleteButton.className = 'card-delete-btn';
            deleteButton.title = `Eliminar ${station.name}`;
            deleteButton.setAttribute('aria-label', deleteButton.title);
            deleteButton.textContent = '🗑️';
            deleteButton.addEventListener('click', () => {
                if (confirm(`¿Eliminar la emisora "${station.name}"?`)) {
                    deleteStation(station.id);
                }
            });
            card.appendChild(deleteButton);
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
    playerLogo.src = safeImageUrl(station.image_url);
    playerLoveBtn.textContent = station.is_loved ? '❤️' : '🤍';
    playerSongTitle.textContent = 'Conectando con la transmisión...';
    liveIndicator.classList.remove('hidden');

    // Increment play count
    fetch(`/api/stations/${station.id}/listen`, { method: 'POST' });

    audioPlayer.src = `/api/proxy-stream?url=${encodeURIComponent(station.stream_url)}`;
    audioPlayer.play().catch(err => {
        console.warn('Unable to start station playback', err);
        playerSongTitle.textContent = '⚠️ Error conectando al stream';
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
    modalReturnFocus = document.activeElement;
    addStationForm.reset();
    testFeedback.classList.add('hidden');
    testFeedback.textContent = '';
    addModal.classList.remove('hidden');
    document.getElementById('stationName').focus();
}

function closeModal() {
    addModal.classList.add('hidden');
    if (modalReturnFocus instanceof HTMLElement) {
        modalReturnFocus.focus();
    }
}

function handleModalKeydown(event) {
    if (event.key === 'Escape') {
        closeModal();
        return;
    }
    if (event.key !== 'Tab') return;

    const focusable = Array.from(addModal.querySelectorAll(
        'button:not([disabled]), input:not([disabled]), [href], [tabindex]:not([tabindex="-1"])'
    )).filter(element => !element.classList.contains('hidden'));
    if (focusable.length === 0) return;

    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
    }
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
