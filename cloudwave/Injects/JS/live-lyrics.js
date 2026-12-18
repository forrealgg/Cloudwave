// Cloudwave: Live Lyrics
//
// Injected by app.py -> inject_js(), which already wraps this file in an
// IIFE with try/catch and a once-per-page guard (window.__cloudwave[name]).
//
// This file is the lyrics engine: it follows the playing track, looks up the
// lyrics and works out the current line. It feeds two views, both drawn by
// lyrics-view.js:
//   - the Live Lyrics page (opened from the "More" menu, see menu.js)
//   - the always-on-top mini window (opened by the page's "Mini player"
//     button or the tray menu). The mini window is a separate web page, so
//     the state is sent to Python (push_lyrics_state), which forwards it.
//
// Needs: HTML/live-lyrics.html (template "cw-page-live-lyrics"),
//        JS/lyrics-view.js, CSS/lyrics-view.css

// ==========================================
// CONFIGURATION
// ==========================================

const UPDATE_INTERVAL = 300;
const MINI_POLL_INTERVAL = 1000;

// ==========================================
// STATE
// ==========================================

const state = {
    key: null,        // "title|artist" of the track the lyrics belong to
    title: '',
    artist: '',
    art: '',
    status: 'Play a track to see its lyrics.',
    lines: [],        // [{ time, text }] time-synced lyrics
    texts: [],        // same lines, text only (what the views get)
    plain: '',        // lyrics without timestamps
    version: 0        // bumped whenever lines / plain / status change
};

let requestId = 0;
let view = null;
let viewRoot = null;
let miniOpen = false;
let lastMiniCheck = 0;
let lastViewSignature = '';
let lastMiniSignature = '';

function bump() {
    state.version++;
}

function setStatus(message) {
    state.status = message;
    bump();
}

// ==========================================
// TIME HELPERS
// ==========================================

function parseTime(value) {
    // The elements contain extra hidden text, e.g. "Current time: 0:12".
    const match = String(value || '').match(/\d+(?::\d+)+/);

    if (!match) return 0;

    return match[0]
        .split(':')
        .map(Number)
        .reduce((total, part) => total * 60 + part, 0);
}

function getPlaybackTime() {
    const element = document.querySelector('.playbackTimeline__timePassed');
    return element ? parseTime(element.textContent) : 0;
}

// ==========================================
// TRACK DETECTION
// ==========================================

function getTrack() {
    const titleElement =
        document.querySelector('.playbackSoundBadge__titleLink') ||
        document.querySelector('.playbackSoundBadge__lightLink');

    if (!titleElement) return null;

    const artistElement = document.querySelector(
        '.playbackSoundBadge__lightLink'
    );

    const title = (titleElement.title || titleElement.textContent).trim();

    let artist = artistElement
        ? (artistElement.title || artistElement.textContent).trim()
        : '';

    if (artistElement === titleElement) artist = '';

    if (!title) return null;

    const durationElement = document.querySelector(
        '.playbackTimeline__duration'
    );

    return {
        title,
        artist,
        duration: durationElement ? parseTime(durationElement.textContent) : 0
    };
}

// Cover art of the playing track, as a large image URL ('' if not loaded yet).
function getArtwork() {
    const element =
        document.querySelector('.playbackSoundBadge__avatar span.sc-artwork') ||
        document.querySelector('.playbackSoundBadge span.sc-artwork');

    const match = element?.style.backgroundImage.match(/url\(["']?(.*?)["']?\)/);

    if (!match) return '';

    // SoundCloud serves the same picture in many sizes (-t50x50, -t500x500...).
    return match[1].replace(/-t\d+x\d+\./, '-t500x500.');
}

// ==========================================
// LRCLIB API
// ==========================================

// The lookup runs in Python (app.py -> get_lyrics) because SoundCloud's
// content-security policy can block requests from the page to other sites.
// Resolves to lyrics, null (not found) or { error } (network problem).
async function fetchLyrics(track) {
    const api = window.pywebview?.api;

    if (!api?.get_lyrics) {
        return { error: 'bridge' };
    }

    try {
        return await api.get_lyrics(
            track.title,
            track.artist,
            track.duration
        );
    } catch (error) {
        console.error('Cloudwave: get_lyrics failed:', error);
        return { error: 'bridge' };
    }
}

// ==========================================
// LRC PARSER
// ==========================================

function parseLRC(lrc) {
    const lines = [];

    const regex = /\[(\d{1,2}):(\d{2})(?:\.(\d{1,3}))?\](.*)/g;

    for (const line of lrc.split(/\r?\n/)) {
        let match;

        while ((match = regex.exec(line)) !== null) {
            const minutes = Number(match[1]);
            const seconds = Number(match[2]);
            const fraction = match[3] ? Number(`0.${match[3]}`) : 0;

            const time = minutes * 60 + seconds + fraction;
            const text = match[4].trim();

            if (text) lines.push({ time, text });
        }

        regex.lastIndex = 0;
    }

    return lines.sort((a, b) => a.time - b.time);
}

// ==========================================
// LOAD LYRICS
// ==========================================

function setLines(lines) {
    state.lines = lines;
    state.texts = lines.map(line => line.text);
}

function resetLyrics() {
    setLines([]);
    state.plain = '';
}

async function loadLyrics(track) {
    // requestId makes stale responses harmless, so a newer track
    // can always start immediately.
    const id = ++requestId;

    resetLyrics();
    setStatus('Searching for lyrics...');

    try {
        const data = await fetchLyrics(track);

        if (id !== requestId) return;

        if (data?.error) {
            setStatus(
                data.error === 'network'
                    ? "Couldn't reach the lyrics service. Check your connection."
                    : 'Lyrics are unavailable (app bridge not ready).'
            );
            return;
        }

        if (!data) {
            setStatus('No lyrics found for this track.');
            return;
        }

        if (data.syncedLyrics) {
            const lines = parseLRC(data.syncedLyrics);

            if (!lines.length) {
                setStatus('Could not read synchronized lyrics.');
                return;
            }

            setLines(lines);
            setStatus('');

        } else if (data.plainLyrics) {
            state.plain = data.plainLyrics.trim();
            setStatus('');

        } else {
            setStatus('No lyrics available for this track.');
        }

    } catch (error) {
        if (id !== requestId) return;

        console.error('Cloudwave: Lyrics loading failed:', error);
        setStatus('Failed to load lyrics.');
    }
}

// ==========================================
// ACTIVE LYRIC
// ==========================================

// Index of the line being sung, -1 before the first line.
function getActiveIndex() {
    if (!state.lines.length) return -1;

    const time = getPlaybackTime();

    let active = -1;

    for (let i = 0; i < state.lines.length; i++) {
        if (time >= state.lines[i].time) {
            active = i;
        } else {
            break;
        }
    }

    return active;
}

// ==========================================
// VIEWS
// ==========================================

function getViewRoot() {
    return document.getElementById('cw-lv-root');
}

// The page is rebuilt from its template every time it opens, so build a
// fresh view whenever the root element is a new one.
function ensureView() {
    const root = getViewRoot();

    if (!root) {
        view = null;
        viewRoot = null;
        return null;
    }

    if (root !== viewRoot) {
        if (!window.CWLyricsView) return null;

        viewRoot = root;
        view = window.CWLyricsView.create(root);
        lastViewSignature = '';
        updateMiniButton();
    }

    return view;
}

function snapshot(active) {
    return {
        key: state.key,
        title: state.title,
        artist: state.artist,
        art: state.art,
        status: state.status,
        lines: state.texts,
        plain: state.plain,
        active
    };
}

function publish(active) {
    const signature =
        [state.key, state.art, state.version, active].join('|');

    const target = ensureView();

    if (target && signature !== lastViewSignature) {
        lastViewSignature = signature;
        target.update(snapshot(active));
    }

    if (miniOpen && signature !== lastMiniSignature) {
        lastMiniSignature = signature;

        window.pywebview?.api?.push_lyrics_state?.(snapshot(active))
            ?.catch?.(() => {});
    }
}

// ==========================================
// MINI WINDOW
// ==========================================

function updateMiniButton() {
    const button = document.getElementById('cw-live-lyrics-mini');

    if (button) {
        button.textContent = miniOpen ? 'Close mini player' : 'Mini player';
    }
}

function setMiniOpen(open) {
    if (open === miniOpen) return;

    miniOpen = open;
    lastMiniSignature = '';   // send everything again to a new window
    updateMiniButton();
}

// The mini window can also be opened or closed from the tray menu or by
// closing its window, so ask Python now and then.
async function checkMini() {
    try {
        const open = await window.pywebview?.api?.mini_lyrics_open?.();
        setMiniOpen(!!open);
    } catch (error) {
        // Bridge not ready yet; try again on the next poll.
    }
}

async function toggleMini() {
    try {
        const open = await window.pywebview?.api?.toggle_mini_lyrics?.();
        setMiniOpen(!!open);
    } catch (error) {
        console.error('Cloudwave: mini player failed:', error);
    }
}

// ==========================================
// UPDATE LOOP
// ==========================================

function tick() {
    const now = Date.now();

    if (now - lastMiniCheck >= MINI_POLL_INTERVAL) {
        lastMiniCheck = now;
        checkMini();
    }

    // Nothing is showing the lyrics: don't look anything up.
    if (!getViewRoot() && !miniOpen) return;

    const track = getTrack();

    if (!track) {
        if (state.key !== null) {
            state.key = null;
            state.title = '';
            state.artist = '';
            state.art = '';
            requestId++;

            resetLyrics();
            setStatus('Play a track to see its lyrics.');
        }

        publish(-1);
        return;
    }

    const key = `${track.title.toLowerCase()}|${track.artist.toLowerCase()}`;

    state.title = track.title;
    state.artist = track.artist;
    state.art = getArtwork();

    if (key !== state.key) {
        state.key = key;
        loadLyrics(track);
    }

    publish(getActiveIndex());
}

// ==========================================
// PAGE EVENTS
// ==========================================

document.addEventListener('cloudwave:page-open', event => {
    if (event.detail?.id === 'live-lyrics') {
        lastMiniCheck = 0;     // refresh the mini player button right away
        updateMiniButton();
    }
});

document.addEventListener('click', event => {
    if (!(event.target instanceof Element)) return;

    if (event.target.closest('#cw-live-lyrics-close')) {
        document.dispatchEvent(new CustomEvent('cloudwave:close-page'));
    } else if (event.target.closest('#cw-live-lyrics-mini')) {
        toggleMini();
    }
});

// ==========================================
// START
// ==========================================

setInterval(() => {
    try {
        tick();
    } catch (error) {
        console.error('Cloudwave: tick failed:', error);
    }
}, UPDATE_INTERVAL);

console.log('Cloudwave: Live Lyrics ready');