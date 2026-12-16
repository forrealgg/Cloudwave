function removeArtistTools() {
    document.querySelectorAll(
        'iframe.webiEmbeddedModuleIframe[src*="credit-tracker"]'
    ).forEach(iframe => {
        iframe.remove();
    });
}

const observer = new MutationObserver(removeArtistTools);

observer.observe(document.body, {
    childList: true,
    subtree: true
});

removeArtistTools();