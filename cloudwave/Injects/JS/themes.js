(() => {
    if (window.__cloudwaveThemesLoaded) return;
    window.__cloudwaveThemesLoaded = true;

    const DEFAULT_DARK_CSS = `/* Cloudwave Dark theme (default) */
:root {
    color-scheme: dark;
    --cw-bg: #111318;
    --cw-panel: #191d24;
    --cw-card: #202630;
    --cw-text: #f3f5f8;
    --cw-muted: #9aa4b2;
    --cw-border: #303946;
}
html, body {
    background-color: var(--cw-bg);
}
`;

    let prefs = {
        theme: 'Dark',
        custom_css: DEFAULT_DARK_CSS,
        minimize_to_tray: true,
        discord_rpc: true
    };

    let saveTimer = null;
    let cssRequest = 0;

    function ensureStyle(id) {
        let style = document.getElementById(id);
        if (!style) {
            style = document.createElement('style');
            style.id = id;
            document.head.appendChild(style);
        }
        return style;
    }

    async function fetchThemeCss(theme) {
        if (theme === 'Custom') return prefs.custom_css || DEFAULT_DARK_CSS;

        if (window.pywebview?.api?.get_theme_css) {
            try {
                return await window.pywebview.api.get_theme_css(theme);
            } catch (error) {
                console.error('Cloudwave: unable to load theme CSS', error);
            }
        }
        return DEFAULT_DARK_CSS;
    }

    async function applyTheme() {
        const request = ++cssRequest;
        const css = await fetchThemeCss(prefs.theme);
        if (request !== cssRequest) return;

        ensureStyle('cw-selected-theme').textContent = css || '';
        document.documentElement.dataset.cloudwaveTheme = prefs.theme.toLowerCase();
        document.dispatchEvent(new CustomEvent('cloudwave:theme-changed'));
        document.dispatchEvent(new CustomEvent('cloudwave:accent-changed'));
    }

    function saveSoon() {
        clearTimeout(saveTimer);
        saveTimer = setTimeout(async () => {
            if (window.pywebview?.api?.save_preferences) {
                try {
                    await window.pywebview.api.save_preferences(JSON.stringify(prefs));
                } catch (error) {
                    console.error('Cloudwave: could not save preferences', error);
                }
            }
        }, 250);
    }

    function setStatus(message) {
        const status = document.getElementById('cw-theme-status');
        if (status) status.textContent = message;
    }

    function bindThemes(page) {
        const select = page.querySelector('#cw-theme-select');
        const customWrap = page.querySelector('#cw-custom-css-wrap');
        const editor = page.querySelector('#cw-custom-css');
        const reset = page.querySelector('#cw-reset-custom-css');
        if (!select || !customWrap || !editor || !reset) return;

        select.value = prefs.theme;
        editor.value = prefs.custom_css || DEFAULT_DARK_CSS;
        customWrap.hidden = prefs.theme !== 'Custom';

        select.addEventListener('change', async () => {
            prefs.theme = select.value;
            customWrap.hidden = prefs.theme !== 'Custom';
            await applyTheme();
            saveSoon();
            setStatus(`${prefs.theme} theme applied`);
        });

        editor.addEventListener('input', async () => {
            prefs.custom_css = editor.value;
            if (prefs.theme === 'Custom') await applyTheme();
            saveSoon();
            setStatus('Custom CSS updated');
        });

        reset.addEventListener('click', async () => {
            prefs.custom_css = DEFAULT_DARK_CSS;
            editor.value = DEFAULT_DARK_CSS;
            if (prefs.theme === 'Custom') await applyTheme();
            saveSoon();
            setStatus('Custom CSS reset to Dark');
        });
    }

    function bindSettings(page) {
        const tray = page.querySelector('#cw-setting-tray');
        const discord = page.querySelector('#cw-setting-discord');
        if (!tray || !discord) return;

        tray.checked = !!prefs.minimize_to_tray;
        discord.checked = !!prefs.discord_rpc;

        tray.addEventListener('change', () => {
            prefs.minimize_to_tray = tray.checked;
            saveSoon();
        });

        discord.addEventListener('change', () => {
            prefs.discord_rpc = discord.checked;
            saveSoon();
        });
    }

    async function loadPreferences() {
        if (window.pywebview?.api?.get_preferences) {
            try {
                const loaded = await window.pywebview.api.get_preferences();
                if (loaded && typeof loaded === 'object') {
                    prefs = { ...prefs, ...loaded };
                    delete prefs.accent;
                    if (!prefs.custom_css) prefs.custom_css = DEFAULT_DARK_CSS;
                }
            } catch (error) {
                console.error('Cloudwave: could not load preferences', error);
            }
        }
        await applyTheme();
    }

    document.addEventListener('cloudwave:page-open', event => {
        const { id, page } = event.detail || {};
        if (!page) return;
        if (id === 'themes') bindThemes(page);
        if (id === 'settings') bindSettings(page);
    });

    document.addEventListener('pywebviewready', loadPreferences);
    if (window.pywebview?.api) loadPreferences();
})();
