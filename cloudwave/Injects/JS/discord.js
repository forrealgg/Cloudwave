
(() => {
    if (window.__cloudwaveDiscordStarted) return;
    window.__cloudwaveDiscordStarted = true;

    function parseTime(value) {
        if (!value) return 0;

        const parts = value.split(":").map(Number);

        if (parts.some(Number.isNaN)) return 0;

        return parts.reduce(
            (total, part) => total * 60 + part,
            0
        );
    }

    function extractTime(element) {
        if (!element) return "0:00";

        const match = element.innerText.match(/\d+:\d+/);

        return match ? match[0] : "0:00";
    }



    function getArtwork() {
        const artwork = document.querySelector(
            ".image.image__lightOutline.sc-artwork-4x.sc-artwork"
        );

        if (!artwork) {
            console.warn("Cloudwave: Artwork element not found");
            return null;
        }

        const image = artwork.querySelector(
            "span.sc-artwork.image__full"
        );

        if (!image) {
            console.warn("Cloudwave: Artwork image span not found");
            return null;
        }

        const background = image.style.backgroundImage;

        const match = background.match(
            /url\(["']?(.*?)["']?\)/
        );

        if (!match) {
            console.warn("Cloudwave: Artwork URL not found");
            return null;
        }

        const url = match[1]
            .replace("-t50x50.", "-t500x500.");

        console.log("Cloudwave artwork:", url);

        return url;
    }



    function getCurrentTrack() {
        const titleElement = document.querySelector(
            ".playbackSoundBadge__titleLink"
        );

        const authorElement = document.querySelector(
            ".playbackSoundBadge__lightLink"
        );

        if (!titleElement || !authorElement) {
            return null;
        }

        const title = (
            titleElement.title ||
            titleElement.innerText ||
            "Unknown track"
        ).trim();

        const author = (
            authorElement.title ||
            authorElement.innerText ||
            "Unknown artist"
        ).trim();

        const playButton = document.querySelector(".playControl");

        const buttonLabel = (
            playButton?.getAttribute("aria-label") ||
            playButton?.getAttribute("title") ||
            ""
        ).toLowerCase();

        const playing =
            buttonLabel.includes("pause") ||
            buttonLabel.includes("stop current");

        const currentTime = extractTime(
            document.querySelector(
                ".playbackTimeline__timePassed"
            )
        );

        const duration = extractTime(
            document.querySelector(
                ".playbackTimeline__duration"
            )
        );

        return {
            title,
            author,
            artwork: getArtwork(),
            playing,
            currentTime,
            duration,
            currentSeconds: parseTime(currentTime),
            durationSeconds: parseTime(duration),
            url: titleElement.href || ""
        };
    }

    let lastTrack = null;
    let lastUpdate = 0;

    async function updateDiscord() {
        try {
            if (!window.pywebview?.api) return;

            const track = getCurrentTrack();

            if (!track) {
                if (lastTrack !== null) {
                    lastTrack = null;
                    await window.pywebview.api.clear_track();
                }

                return;
            }

            // Include artwork so Python receives it too.
            const signature = JSON.stringify(track);

            if (signature === lastTrack) return;

            lastTrack = signature;
            lastUpdate = Date.now();

            await window.pywebview.api.update_track(track);

        } catch (error) {
            console.error(
                "Cloudwave Discord RPC:",
                error
            );
        }
    }

    function start() {
        if (window.__cloudwaveDiscordInterval) return;

        updateDiscord();

        window.__cloudwaveDiscordInterval = setInterval(
            updateDiscord,
            1000
        );
    }

    if (window.pywebview?.api) {
        start();
    } else {
        window.addEventListener("pywebviewready", start, {
            once: true
        });
    }
})();
