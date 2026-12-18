// Cloudwave: shared live-lyrics view

window.CWLyricsView = (() => {
    const AHEAD = 3;
    const LEAVE_MS = 700;

    function el(tag, className, parent) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (parent) parent.appendChild(node);
        return node;
    }

    function create(root, options = {}) {
        root.classList.add('cwv');
        if (options.mini) root.classList.add('mini');
        root.replaceChildren();

        const stage = el('div', 'cwv-stage', root);

        const left = el('div', 'cwv-left', stage);
        const art = el('div', 'cwv-art empty', left);
        const image = el('img', '', art);
        const title = el('div', 'cwv-title', left);
        const artist = el('div', 'cwv-artist', left);

        const lyrics = el('div', 'cwv-lyrics', stage);
        const lines = el('div', 'cwv-lines', lyrics);
        const status = el('div', 'cwv-status', lyrics);
        const plain = el('div', 'cwv-plain', lyrics);

        image.alt = '';
        image.draggable = false;

        image.addEventListener('load', () => {
            art.classList.remove('empty');
        });

        image.addEventListener('error', () => {
            art.classList.add('empty');
        });

        status.hidden = true;
        plain.hidden = true;

        const items = new Map();
        let key = null;
        let artUrl = null;
        let plainText = null;

        function setSlot(item, slot) {
            const nextClass = `s${slot}`;

            // Don't restart animations when the slot hasn't changed.
            if (
                item.classList.contains(nextClass) &&
                !item.classList.contains('enter') &&
                !item.classList.contains('past')
            ) {
                return;
            }

            item.classList.remove(
                'enter',
                'past',
                's0',
                's1',
                's2',
                's3'
            );

            item.classList.add(nextClass);
        }

        function retire(index, item) {
            item.classList.remove(
                'enter',
                's0',
                's1',
                's2',
                's3'
            );

            item.classList.add('past');

            clearTimeout(item._timer);

            item._timer = setTimeout(() => {
                if (item.classList.contains('past')) {
                    item.remove();

                    if (items.get(index) === item) {
                        items.delete(index);
                    }
                }
            }, LEAVE_MS);
        }

        function insertInOrder(item) {
            for (const other of lines.children) {
                if (other._index > item._index) {
                    lines.insertBefore(item, other);
                    return;
                }
            }

            lines.appendChild(item);
        }

        function renderLines(texts, active, fresh) {
            const textOf = index => (
                index < 0 ? '\u266A' : texts[index]
            );

            const wanted = [];

            if (texts.length) {
                const last = Math.min(
                    active + AHEAD,
                    texts.length - 1
                );

                for (
                    let index = active;
                    index <= last;
                    index++
                ) {
                    wanted.push(index);
                }
            }

            const wantedSet = new Set(wanted);

            for (const [index, item] of items) {
                if (
                    !wantedSet.has(index) &&
                    !item.classList.contains('past')
                ) {
                    retire(index, item);
                }
            }

            for (const index of wanted) {
                let item = items.get(index);

                if (!item) {
                    item = el('div', 'cwv-line enter');
                    item.textContent = textOf(index);
                    item._index = index;

                    items.set(index, item);
                    insertInOrder(item);
                } else {
                    clearTimeout(item._timer);
                }
            }

            void lines.offsetWidth;

            for (const index of wanted) {
                setSlot(
                    items.get(index),
                    index - active
                );
            }

            if (fresh) {
                void lines.offsetWidth;
                lines.classList.remove('noanim');
            }
        }

        function update(state) {
            const s = state || {};

            title.textContent = s.title || 'Nothing playing';
            artist.textContent = s.artist || '';

            const nextArt = s.art || '';

            if (nextArt !== artUrl) {
                artUrl = nextArt;

                if (nextArt) {
                    image.src = nextArt;
                } else {
                    image.removeAttribute('src');
                    art.classList.add('empty');
                }
            }

            status.textContent = s.status || '';
            status.hidden = !s.status;

            const usePlain = !!s.plain;

            plain.hidden = !usePlain;
            lines.hidden = usePlain;

            if (usePlain) {
                if (plainText !== s.plain) {
                    plainText = s.plain;
                    plain.textContent = s.plain;
                    plain.scrollTop = 0;
                }
            } else {
                plainText = null;
            }

            let fresh = false;

            if ((s.key ?? null) !== key) {
                key = s.key ?? null;

                items.clear();
                lines.replaceChildren();
                lines.classList.add('noanim');

                fresh = true;
            }

            if (!usePlain) {
                const texts = Array.isArray(s.lines)
                    ? s.lines
                    : [];

                const active = Number.isInteger(s.active)
                    ? Math.max(s.active, -1)
                    : -1;

                renderLines(texts, active, fresh);
            } else if (fresh) {
                lines.classList.remove('noanim');
            }
        }

        return { update };
    }

    return { create };
})();