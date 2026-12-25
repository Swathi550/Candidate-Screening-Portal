const $ = id => document.getElementById(id);
const token = document.querySelector(".desk")?.dataset.token;
const FEMALE_RE = /heera|neerja|zira|hazel|susan|catherine|linda|samantha|veena|victoria|karen|aria|jenny|emma|libby|sonia|natasha|female/i;

let voiceOn = true;
let timer = null;
let speakTimer = null;
let keepAlive = null;
let speakSeq = 0;
let currentUtterance = null;
let currentAudio = null;
let lastSpokenText = $("caption")?.textContent?.trim() || "";
let totalSteps = 0;
let cachedVoices = [];

function refreshVoices() {
    if (!window.speechSynthesis) return [];
    const list = window.speechSynthesis.getVoices() || [];
    if (list.length) cachedVoices = list;
    return cachedVoices;
}

if (window.speechSynthesis) {
    refreshVoices();
    window.speechSynthesis.addEventListener?.("voiceschanged", refreshVoices);
}

function pickFemaleVoice() {
    const voices = refreshVoices();
    const en = voices.filter(v => (v.lang || "").toLowerCase().startsWith("en"));
    return (
        en.find(v => v.localService && FEMALE_RE.test(v.name)) ||
        en.find(v => FEMALE_RE.test(v.name)) ||
        en.find(v => v.localService) ||
        en[0] ||
        null
    );
}

function setSpeakingUI(on) {
    window.setAvatarSpeaking?.(on);
    const dot = $("speaking-dot");
    const status = $("speaking-status");
    if (dot) dot.classList.toggle("speaking", on);
    if (status) {
        const name = status.textContent.split("·")[0].trim();
        status.textContent = `${name} · ${on ? "Speaking…" : "Listening"}`;
    }
}

function stopSpeech() {
    clearTimeout(timer);
    clearTimeout(speakTimer);
    clearInterval(keepAlive);
    keepAlive = null;
    speakSeq++;
    currentUtterance = null;
    if (currentAudio) {
        currentAudio.pause();
        currentAudio = null;
    }
    try {
        window.speechSynthesis?.cancel();
    } catch (_) { }
    setSpeakingUI(false);
}

function unlockBrowserAudio() {
    if (!window.speechSynthesis) return;
    try {
        window.speechSynthesis.resume();
    } catch (_) { }
}

async function fallbackLocalTTS(text, seq) {
    try {
        const res = await fetch("/api/tts", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text })
        });
        if (!res.ok || seq !== speakSeq || !voiceOn) return;
        const blob = await res.blob();
        if (seq !== speakSeq || !voiceOn) return;
        const url = URL.createObjectURL(blob);
        const audio = new Audio(url);
        currentAudio = audio;
        audio.onended = () => {
            URL.revokeObjectURL(url);
            if (seq === speakSeq) {
                clearTimeout(timer);
                setSpeakingUI(false);
            }
        };
        audio.onerror = () => {
            URL.revokeObjectURL(url);
            if (seq === speakSeq) setSpeakingUI(false);
        };
        await audio.play();
    } catch (_) {
        // Keep caption + lip-sync timer as graceful fallback.
    }
}

function say(text) {
    lastSpokenText = text;
    if ($("caption")) $("caption").textContent = text;
    stopSpeech();

    const seq = speakSeq;
    setSpeakingUI(true);

    const hasSynth = Boolean(window.speechSynthesis && typeof SpeechSynthesisUtterance !== "undefined");
    timer = setTimeout(() => {
        if (seq === speakSeq) setSpeakingUI(false);
    }, voiceOn ? Math.max(2500, text.length * 115) : Math.min(text.length * 55, 6500));

    if (!voiceOn) return;

    if (!hasSynth) {
        fallbackLocalTTS(text, seq);
        return;
    }

    // Small delay after cancel() avoids a Chromium bug where speak() is silently dropped.
    speakTimer = setTimeout(() => {
        if (seq !== speakSeq || !voiceOn) return;
        try {
            window.speechSynthesis.resume();
            const u = new SpeechSynthesisUtterance(text);
            const voice = pickFemaleVoice();
            if (voice) {
                u.voice = voice;
                u.lang = voice.lang;
                u.pitch = FEMALE_RE.test(voice.name) ? 1.05 : 1.2;
            } else {
                u.lang = "en-US";
                u.pitch = 1.15;
            }
            u.rate = 0.96;
            u.volume = 1;
            currentUtterance = u;

            // Keep Chromium from pausing longer utterances mid-sentence.
            keepAlive = setInterval(() => {
                if (window.speechSynthesis?.speaking && !window.speechSynthesis.paused) {
                    window.speechSynthesis.resume();
                }
            }, 4000);

            u.onboundary = () => {
                if (seq === speakSeq) window.pulseAvatarSyllable?.();
            };

            u.onend = () => {
                if (seq === speakSeq) {
                    clearTimeout(timer);
                    clearInterval(keepAlive);
                    keepAlive = null;
                    currentUtterance = null;
                    setSpeakingUI(false);
                }
            };
            u.onerror = () => {
                if (seq === speakSeq) {
                    clearInterval(keepAlive);
                    keepAlive = null;
                    currentUtterance = null;
                    fallbackLocalTTS(text, seq);
                }
            };
            window.speechSynthesis.speak(u);
        } catch (_) {
            fallbackLocalTTS(text, seq);
        }
    }, 60);
}

function render(view) {
    say(view.say);

    if ($("details")) {
        $("details").replaceChildren(...view.details.map(d => {
            const li = document.createElement("li");
            li.className = d.state;
            const note = { ok: "Verified", current: "Checking now", pending: "Needs check" }[d.state] || "Pending";
            for (const [tag, text] of [["span", d.label], ["b", d.value || "Not on file"], ["em", note]]) {
                li.appendChild(document.createElement(tag)).textContent = text;
            }
            return li;
        }));
    }

    if (!totalSteps && view.remaining > 0) {
        totalSteps = view.remaining;
    }
    const doneSteps = totalSteps ? Math.max(0, totalSteps - view.remaining) : (view.done ? 1 : 0);
    const pct = view.done ? 100 : (totalSteps ? Math.round((doneSteps / totalSteps) * 100) : 0);
    if ($("progress-bar")) $("progress-bar").style.width = `${pct}%`;

    const stateEl = $("progress-state");
    if (stateEl) {
        stateEl.textContent = view.done ? "Completed" : "In progress";
    }

    const titleEl = $("sheet-title");
    if (titleEl) {
        if (view.done) {
            titleEl.textContent = "Interview Complete";
        } else if (view.phase === "interview") {
            titleEl.textContent = "HR Interview";
        } else {
            titleEl.textContent = "Candidate Verification";
        }
    }

    if ($("start-box")) $("start-box").hidden = true;
    if ($("reply")) $("reply").hidden = view.done || view.confirm;
    if ($("confirm")) $("confirm").hidden = !view.confirm;
    if ($("done-box")) $("done-box").hidden = !view.done;

    if ($("progress")) {
        $("progress").textContent = view.done
            ? "Completed"
            : `${view.remaining} ${view.remaining === 1 ? "item" : "items"} left`;
    }

    if (!view.done && !view.confirm && $("input")) {
        if ($("label")) $("label").textContent = view.label;
        $("input").value = "";
        $("input").rows = view.kind === "text" || view.kind === "address" ? 3 : 1;
        $("input").inputMode = { phone: "tel", email: "email", number: "decimal" }[view.kind] || "text";
        $("input").focus();
    }
}

async function call(path, body) {
    const buttons = document.querySelectorAll(".sheet button");
    buttons.forEach(b => b.disabled = true);
    if ($("error")) $("error").hidden = true;
    try {
        const res = await fetch(`/api/${token}/${path}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body || {})
        });
        const text = await res.text();
        let data;
        try {
            data = JSON.parse(text);
        } catch (_) {
            throw new Error(`Server error (${res.status}). Please refresh and try again.`);
        }
        if (!res.ok) throw new Error(data.error || `Request failed (${res.status}).`);
        render(data);
    } catch (e) {
        if ($("error")) {
            $("error").textContent = e.message || "Could not reach the server. Try again.";
            $("error").hidden = false;
        }
    } finally {
        buttons.forEach(b => b.disabled = false);
    }
}

if ($("begin")) {
    $("begin").onclick = () => {
        unlockBrowserAudio();
        call("start");
    };
}

if ($("reply")) {
    $("reply").onsubmit = e => {
        e.preventDefault();
        const answer = $("input")?.value.trim();
        if (answer && !$("send")?.disabled) call("answer", { answer });
    };
}

if ($("input")) {
    $("input").onkeydown = e => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            $("reply")?.requestSubmit();
        }
    };
}

document.querySelectorAll("[data-answer]").forEach(b => {
    b.onclick = () => call("answer", { answer: b.dataset.answer });
});

if ($("voice")) {
    $("voice").onclick = () => {
        voiceOn = !voiceOn;
        $("voice").textContent = voiceOn ? "\uD83D\uDD0A Voice on" : "\uD83D\uDD07 Voice off";
        $("voice").setAttribute("aria-pressed", String(voiceOn));
        if (!voiceOn) {
            stopSpeech();
        } else {
            unlockBrowserAudio();
            if (lastSpokenText) say(lastSpokenText);
        }
    };
}

if ($("replay")) {
    $("replay").onclick = () => {
        if (!voiceOn) {
            voiceOn = true;
            if ($("voice")) {
                $("voice").textContent = "\uD83D\uDD0A Voice on";
                $("voice").setAttribute("aria-pressed", "true");
            }
        }
        unlockBrowserAudio();
        if (lastSpokenText) say(lastSpokenText);
    };
}

window.addEventListener("beforeunload", stopSpeech);

if (voiceOn && lastSpokenText) {
    // Speak the initial welcome line on load if browser engagement permits.
    setTimeout(() => {
        if (voiceOn && lastSpokenText && !$("start-box")?.hidden) {
            say(lastSpokenText);
        }
    }, 350);
}
