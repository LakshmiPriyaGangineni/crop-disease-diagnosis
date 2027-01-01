// Web Speech uses installed or browser-provided services. Never substitute an
// unrelated default voice for a language the device does not support.
const voice = (() => {
    const mic = document.getElementById("mic");
    const auto = document.getElementById("autoRead");
    const status = document.getElementById("voiceStatus");
    if (!mic) return null;

    const synth = window.speechSynthesis;
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    let recognition, playing;
    synth?.getVoices();

    function stopAudio() {
        if (!playing) return;
        playing.button.textContent = t("voice.listen");
        const current = playing;
        playing = null;
        current.controller.abort();
        current.audio?.pause();
        if (current.url) URL.revokeObjectURL(current.url);
        synth?.cancel();
    }

    function play(button, text, language) {
        const toggling = playing?.button === button;
        stopAudio();
        if (toggling) return;
        const voices = synth?.getVoices() || [];
        const locale = language + "-IN";
        const match = voices.find(item => item.lang.toLowerCase() === locale.toLowerCase())
            || voices.find(item => item.lang.toLowerCase().split(/[-_]/)[0] === language);
        const error = button.nextElementSibling;
        error.textContent = "";
        const current = {button, controller: new AbortController()};
        playing = current;
        button.textContent = t("voice.stop");

        async function offlineVoice() {
            if (playing !== current) return;
            try {
                const parts = text.match(/[\s\S]{1,700}(?:[।.!?\n]|\s+|$)|[\s\S]{1,700}/gu) || [];
                for (const part of parts) {
                    const response = await fetch("/api/speech", {
                        method: "POST",
                        headers: {"Content-Type": "application/json"},
                        body: JSON.stringify({language, text: part}),
                        signal: current.controller.signal
                    });
                    if (!response.ok) throw new Error();
                    const blob = await response.blob();
                    if (playing !== current) return;
                    current.url = URL.createObjectURL(blob);
                    current.audio = new Audio(current.url);
                    await new Promise((resolve, reject) => {
                        current.audio.onended = resolve;
                        current.audio.onerror = reject;
                        current.controller.signal.addEventListener("abort", reject, {once: true});
                        current.audio.play().catch(reject);
                    });
                    URL.revokeObjectURL(current.url);
                    current.url = null;
                }
                if (playing === current) stopAudio();
            } catch {
                if (playing !== current) return;
                stopAudio();
                error.textContent = t("voice.noVoice");
            }
        }
        if (!synth || !window.SpeechSynthesisUtterance || !match) return offlineVoice();
        const chunks = text.trim().match(/[\s\S]{1,170}(?:[।.!?\n]|\s+|$)|[\s\S]{1,170}/gu) || [];
        function next() {
            if (playing !== current) return;
            if (!chunks.length) return stopAudio();
            const utterance = new SpeechSynthesisUtterance(chunks.shift());
            utterance.lang = match?.lang || locale;
            if (match) utterance.voice = match;
            utterance.onend = next;
            utterance.onerror = offlineVoice;
            synth.speak(utterance);
        }
        next();
    }

    function attach(container, language, autoplay = false) {
        const text = container.innerText || container.textContent;
        const button = document.createElement("button");
        button.className = "link listen";
        button.dataset.i18n = "voice.listen";
        button.textContent = t("voice.listen");
        button.onclick = () => play(button, text, language);
        const error = document.createElement("small");
        error.setAttribute("role", "status");
        container.after(button, error);
        if (autoplay && auto.checked && getCurrentLanguage() === language) button.click();
    }

    function resetMic() {
        recognition = null;
        mic.setAttribute("aria-pressed", "false");
        mic.querySelector("span").textContent = t("voice.speak");
    }

    mic.onclick = () => {
        if (recognition) {
            recognition.abort();
            resetMic();
            status.textContent = "";
            return;
        }
        stopAudio();
        if (!Recognition) {
            status.textContent = t("voice.noMic");
            return;
        }
        const session = recognition = new Recognition();
        session.lang = getCurrentLanguage() + "-IN";
        session.interimResults = false;
        session.onresult = event => {
            if (recognition !== session) return;
            const transcript = event.results[0][0].transcript.trim();
            resetMic();
            if (!transcript) return;
            document.getElementById("chatInput").value = transcript;
            sendChatMessage();
        };
        session.onerror = () => {
            if (recognition !== session) return;
            resetMic();
            status.textContent = t("voice.error");
        };
        session.onend = () => {
            if (recognition !== session) return;
            resetMic();
            status.textContent = "";
        };
        mic.setAttribute("aria-pressed", "true");
        mic.querySelector("span").textContent = t("voice.stop");
        status.textContent = t("voice.listening");
        auto.checked = true;
        try { session.start(); } catch { session.onerror(); }
    };
    function cancel() {
        stopAudio();
        recognition?.abort();
        resetMic();
        status.textContent = "";
    }
    auto.onchange = () => { if (!auto.checked) stopAudio(); };
    window.addEventListener("cropcureLanguageChanged", cancel);
    window.addEventListener("pagehide", cancel);
    return { attach, cancel };
})();
