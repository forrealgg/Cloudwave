// Each section is its own <ul> in the dropdown, in this order (top to bottom).
const SECTIONS = [
    {
        id: 'cw-lyrics-menu',
        tabs: [
            ['live-lyrics', 'Live Lyrics'],
        ],
    },
    {
        id: 'cw-menu',
        tabs: [
            ['settings', 'Cloudwave Settings'],
            ['themes', 'Themes'],
            ['changelog', 'Changelog'],
            ['credits', 'Credits'],
        ],
    },
];

let lastUrl = location.href;

// The page is a fixed overlay, so it needs its own background. Read it from
// the body each time instead of copying it once, so theme changes show live.
function syncPageBackground() {
    const page = document.getElementById('cw-page');
    if (page) {
        page.style.backgroundColor = getComputedStyle(document.body).backgroundColor;
    }
}

document.addEventListener('cloudwave:theme-changed', syncPageBackground);

// Lets other injected scripts open or close a Cloudwave page, e.g.
// document.dispatchEvent(new CustomEvent('cloudwave:open-page', { detail: { id: 'live-lyrics' } }))
document.addEventListener('cloudwave:open-page', event => {
    const id = event.detail?.id;
    if (id) openPage(id);
});

document.addEventListener('cloudwave:close-page', () => closePage());

function closePage() {
    document.getElementById('cw-page')?.remove();
    document.documentElement.classList.remove('cw-open');
}

function openPage(id) {
    const template = document.getElementById(`cw-page-${id}`);

    if (!template) {
        console.error(`Cloudwave: missing HTML template cw-page-${id}`);
        return;
    }

    closePage();

    const page = document.createElement('main');
    page.id = 'cw-page';
    page.appendChild(template.content.cloneNode(true));

    const header = document.querySelector('header.header');
    const player = document.querySelector('.playControls.m-visible');

    // Sit just below the header so SoundCloud's dropdown menus open on top.
    const headerZ = parseInt(getComputedStyle(header || document.body).zIndex, 10);
    const pageZ = Number.isFinite(headerZ) ? Math.max(headerZ - 1, 1) : 100;

    Object.assign(page.style, {
        position: 'fixed',
        left: '0',
        right: '0',
        top: `${header?.offsetHeight || 46}px`,
        bottom: `${player?.offsetHeight || 0}px`,
        overflowY: 'auto',
        zIndex: String(pageZ),
    });

    document.body.appendChild(page);
    document.documentElement.classList.add('cw-open');
    syncPageBackground();

    document.dispatchEvent(new CustomEvent('cloudwave:page-open', {
        detail: { id, page }
    }));
}

function buildSection(section, list, link, more) {
    const menu = document.createElement('ul');
    menu.id = section.id;
    menu.className = list.className;
    menu.classList.add('cw-section');

    for (const [id, label] of section.tabs) {
        const item = document.createElement('li');
        item.className = link.closest('li')?.className || '';

        const button = document.createElement('button');
        button.type = 'button';
        button.className = `${link.className} cw-tab`;
        button.textContent = label;

        button.addEventListener('click', event => {
            event.preventDefault();
            event.stopPropagation();
            openPage(id);
            more.click();
        });

        item.appendChild(button);
        menu.appendChild(item);
    }

    return menu;
}

function addMenu() {
    const more = document.querySelector('.header__moreButton.selected');
    if (!more) return;

    const dropdownId = more.getAttribute('aria-owns');
    const dropdown =
        (dropdownId && document.getElementById(dropdownId)) ||
        document.querySelector('.dropdownMenu');

    if (!dropdown) return;

    const list = dropdown.querySelector('ul');
    const link = list?.querySelector('a');
    if (!list || !link) return;

    // Add whichever sections are missing, always in SECTIONS order.
    for (const section of SECTIONS) {
        if (dropdown.querySelector(`#${section.id}`)) continue;

        list.parentElement.appendChild(
            buildSection(section, list, link, more)
        );
    }
}

document.addEventListener('click', event => {
    const link = event.target.closest('a[href]');
    if (link && !link.matches('.header__moreButton')) closePage();
}, true);

document.addEventListener('submit', closePage, true);

const observer = new MutationObserver(addMenu);
observer.observe(document.body, {
    childList: true,
    subtree: true,
    attributes: true,
    attributeFilter: ['class', 'aria-expanded'],
});

setInterval(() => {
    if (location.href !== lastUrl) {
        lastUrl = location.href;
        closePage();
    }
}, 500);

addMenu();