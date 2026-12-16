(() => {
    if (window.__cloudwaveRecolorLoaded) return;
    window.__cloudwaveRecolorLoaded = true;

    // SoundCloud's original orange shades. Computed styles are normalized to RGB.
    const ORIGINAL_ORANGE = /rgba?\(\s*255\s*,\s*(?:85|72|51)\s*,\s*0\s*(?:,\s*[\d.]+)?\s*\)/gi;
    const PROPS = [
        'color', 'background-color', 'background-image', 'fill', 'stroke',
        'border-top-color', 'border-right-color', 'border-bottom-color',
        'border-left-color', 'box-shadow'
    ];

    // Keep the first/original value so changing --cw-accent can recolor an element again.
    const originals = new WeakMap();

    function getAccent() {
        const value = getComputedStyle(document.documentElement)
            .getPropertyValue('--cw-accent').trim();
        return /^#[0-9a-f]{6}$/i.test(value) ? value : '#FF5500';
    }

    function recolor() {
        const accent = getAccent();
        document.querySelectorAll('body *').forEach(el => {
            let saved = originals.get(el);
            if (!saved) {
                saved = new Map();
                originals.set(el, saved);
            }

            const computed = getComputedStyle(el);
            for (const prop of PROPS) {
                if (!saved.has(prop)) {
                    const value = computed.getPropertyValue(prop);
                    if (ORIGINAL_ORANGE.test(value)) {
                        saved.set(prop, value);
                    }
                    ORIGINAL_ORANGE.lastIndex = 0;
                }

                const original = saved.get(prop);
                if (original && ORIGINAL_ORANGE.test(original)) {
                    el.style.setProperty(prop, original.replace(ORIGINAL_ORANGE, accent), 'important');
                }
                ORIGINAL_ORANGE.lastIndex = 0;
            }
        });
    }

    let timer = null;
    function scheduleRecolor() {
        if (timer) return;
        timer = setTimeout(() => {
            timer = null;
            recolor();
        }, 250);
    }

    new MutationObserver(scheduleRecolor).observe(document.body, {
        childList: true,
        subtree: true,
        attributes: true,
        attributeFilter: ['class', 'style']
    });

    document.addEventListener('cloudwave:accent-changed', scheduleRecolor);
    document.addEventListener('cloudwave:theme-changed', scheduleRecolor);
    document.addEventListener('pywebviewready', scheduleRecolor);
    recolor();
})();
