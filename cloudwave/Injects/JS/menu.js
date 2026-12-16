const TABS = [
    ['settings', 'Cloudwave Settings'],
    ['themes', 'Themes'],
    ['credits', 'Credits'],
];

let lastUrl = location.href;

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

    Object.assign(page.style, {
        position: 'fixed',
        left: '0',
        right: '0',
        top: `${header?.offsetHeight || 46}px`,
        bottom: `${player?.offsetHeight || 0}px`,
        overflowY: 'auto',
        zIndex: '99999',
        backgroundColor: getComputedStyle(document.body).backgroundColor,
    });

    document.body.appendChild(page);
    document.documentElement.classList.add('cw-open');

    document.dispatchEvent(new CustomEvent('cloudwave:page-open', {
        detail: { id, page }
    }));
}

function addMenu() {
    const more = document.querySelector('.header__moreButton.selected');
    if (!more) return;

    const dropdownId = more.getAttribute('aria-owns');
    const dropdown =
        (dropdownId && document.getElementById(dropdownId)) ||
        document.querySelector('.dropdownMenu');

    if (!dropdown || dropdown.querySelector('#cw-menu')) return;

    const list = dropdown.querySelector('ul');
    const link = list?.querySelector('a');
    if (!list || !link) return;

    const menu = document.createElement('ul');
    menu.id = 'cw-menu';
    menu.className = list.className;

    for (const [id, label] of TABS) {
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

    list.parentElement.appendChild(menu);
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
