function changeBannerText() {
    const content = document.querySelector(
        '.l-product-banners .banner__content'
    );

    if (!content || content.dataset.cloudwaveModified) return;

    const span = content.querySelector('span');

    if (!span) return;

    span.innerHTML = `
        <strong>Warning!</strong>
        This is still a Beta version that has a lot of bugs.
    `;

    content.dataset.cloudwaveModified = 'true';
}

const observer = new MutationObserver(changeBannerText);

observer.observe(document.body, {
    childList: true,
    subtree: true
});

changeBannerText();