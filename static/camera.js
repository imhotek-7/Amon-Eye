// Grab optional page elements (some templates only have the video and canvas).
const video = document.getElementById("preview");
const placeholder = document.getElementById("placeholder");
const startBtn = document.getElementById("startBtn");
const stopBtn = document.getElementById("stopBtn");
const statusEl = document.getElementById("status");
const snap = document.getElementById("snap");
const snapCtx = snap ? snap.getContext("2d") : null;
const captureStatus = document.getElementById("captureStatus");

// Runtime state shared by the three modes: "images", "video" and "live".
let stream = null;
let timer = null;
let framesSent = 0;
let mode = "images";
let liveIntervalMs = 100;
let liveWidth = 480;
let liveHeight = 360;
let liveQuality = 0.55;
let liveRunning = false;
let liveTimer = null;
let recorder = null;
let recorderFile = null;
let chunkQueue = Promise.resolve();

// Human-readable descriptions of the server modes.
const MODE_LABELS = {
    images: "image capture (1 JPEG/sec)",
    video: "video recording",
    live: "live stream"
};

function setStatus(message, type = "") {
    if (!statusEl) return;
    statusEl.textContent = message;
    statusEl.className = "status" + (type ? " " + type : "");
}

function setCaptureStatus(message) {
    if (!captureStatus) return;
    captureStatus.textContent = message;
}

// Show a visible camera notice even when the template has no status element.
function showCameraNotice(message) {
    // Reuse the existing notice when it was already created.
    let notice = document.getElementById("cameraNotice");
    // Create the notice on first use.
    if (!notice) {
        // Create a div element for the notice.
        notice = document.createElement("div");
        // Give it a stable id so later calls update the same box.
        notice.id = "cameraNotice";
        // Style it inline so it works on any template without its stylesheet.
        notice.style.cssText = "position:fixed;left:50%;bottom:16px;transform:translateX(-50%);z-index:99999;max-width:min(92vw,680px);padding:12px 16px;border:1px solid #ff4d5c;border-radius:10px;background:#1a0d10;color:#f4f4f7;font:14px/1.5 system-ui,sans-serif;text-align:center;box-shadow:0 6px 24px rgba(0,0,0,.45);";
        // Add the notice to the page once the body exists.
        if (document.body) document.body.appendChild(notice);
    }
    // Write the explanation text.
    notice.textContent = message;
    // Make sure the notice is visible.
    notice.style.display = "block";
}

// Hide the camera notice once the camera is active.
function hideCameraNotice() {
    // Look for an existing notice.
    const notice = document.getElementById("cameraNotice");
    // Hide it only when it exists.
    if (notice) notice.style.display = "none";
}

// Ask the local server which mode is active and its live stream settings.
function fetchMode() {
    return fetch("/api/mode")
        .then(function (response) {
            if (!response.ok) throw new Error("HTTP " + response.status);
            return response.json();
        })
        .then(function (data) {
            liveIntervalMs = Number(data.live_interval_ms) || 100;
            liveWidth = Number(data.live_width) || 480;
            liveHeight = Number(data.live_height) || 360;
            liveQuality = Number(data.live_quality) || 0.55;
            return data.mode || "images";
        })
        .catch(function () {
            return "images";
        });
}

// IMAGE MODE: draw the video into the canvas and send a JSON JPEG to /frame.
function captureFrame() {
    if (!stream || !video || !snap || !snapCtx) return;
    if (video.readyState < 2) return;

    snapCtx.drawImage(video, 0, 0, snap.width, snap.height);
    const dataUrl = snap.toDataURL("image/jpeg", 0.8);

    fetch("/frame", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ image: dataUrl })
    })
        .then(function (response) {
            if (!response.ok) throw new Error("HTTP " + response.status);
            return response.json();
        })
        .then(function (data) {
            framesSent += 1;
            setCaptureStatus("Capture: " + framesSent + " frame(s) sent — " + (data.file || "saved"));
        })
        .catch(function (error) {
            setCaptureStatus("Capture error: " + error.message);
        });
}

// LIVE MODE: schedule the next frame only after the current one is sent (no pile-up).
function scheduleLiveFrame() {
    if (!liveRunning || liveTimer) return;
    liveTimer = setTimeout(function () {
        liveTimer = null;
        captureLiveFrame();
    }, liveIntervalMs);
}

// LIVE MODE: draw a smaller frame, encode it as JPEG and send raw bytes to /frame.
function captureLiveFrame() {
    if (!liveRunning || !stream || !video || !snap || !snapCtx) return;
    if (video.readyState < 2) {
        scheduleLiveFrame();
        return;
    }

    snapCtx.drawImage(video, 0, 0, snap.width, snap.height);

    // toBlob gives binary JPEG directly: no base64 text, so 33% less data to send.
    snap.toBlob(function (blob) {
        if (!liveRunning) return;
        if (!blob) {
            scheduleLiveFrame();
            return;
        }

        fetch("/frame", {
            method: "POST",
            headers: { "Content-Type": "image/jpeg" },
            body: blob
        })
            .then(function (response) {
                if (!response.ok) throw new Error("HTTP " + response.status);
                return response.json();
            })
            .then(function () {
                framesSent += 1;
                setCaptureStatus("Live: " + framesSent + " frame(s) streamed to /live");
            })
            .catch(function (error) {
                setCaptureStatus("Live error: " + error.message);
            })
            .then(function () {
                // Wait for this upload to finish before drawing the next frame.
                scheduleLiveFrame();
            });
    }, "image/jpeg", liveQuality);
}

// IMAGE + LIVE MODES: start the capture loop.
function startFrameLoop() {
    if (!snap || timer || liveRunning) return;

    framesSent = 0;
    if (mode === "live") {
        // Smaller canvas for live mode: fewer pixels to encode and send.
        snap.width = liveWidth;
        snap.height = liveHeight;
        liveRunning = true;
        setCaptureStatus("Live: streaming to /live…");
        // Send the first frame immediately, then chain the next ones.
        captureLiveFrame();
    } else {
        setCaptureStatus("Capture: sending 1 frame/sec to local server…");
        timer = setInterval(captureFrame, 1000);
    }
}

// Stop the image / live capture loop.
function stopFrameLoop() {
    if (timer) {
        clearInterval(timer);
        timer = null;
    }
    liveRunning = false;
    if (liveTimer) {
        clearTimeout(liveTimer);
        liveTimer = null;
    }
}

// VIDEO MODE: pick the best video format supported by this browser.
function pickVideoMime() {
    if (!window.MediaRecorder || !MediaRecorder.isTypeSupported) return "";
    const candidates = [
        "video/webm;codecs=vp9",
        "video/webm;codecs=vp8",
        "video/webm",
        "video/mp4"
    ];
    for (let i = 0; i < candidates.length; i += 1) {
        if (MediaRecorder.isTypeSupported(candidates[i])) return candidates[i];
    }
    return "";
}

// VIDEO MODE: convert a binary Blob chunk into base64 text for JSON transport.
function blobToBase64(blob) {
    return new Promise(function (resolve, reject) {
        const reader = new FileReader();
        reader.onload = function () {
            const result = String(reader.result || "");
            const comma = result.indexOf(",");
            resolve(comma >= 0 ? result.slice(comma + 1) : result);
        };
        reader.onerror = function () {
            reject(reader.error || new Error("FileReader error"));
        };
        reader.readAsDataURL(blob);
    });
}

// VIDEO MODE: send one video chunk to /video/chunk, keeping uploads in order.
function sendVideoChunk(blob) {
    if (!blob || blob.size === 0) return chunkQueue;

    chunkQueue = chunkQueue
        .then(function () {
            return blobToBase64(blob);
        })
        .then(function (base64) {
            return fetch("/video/chunk", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ chunk: base64 })
            });
        })
        .then(function (response) {
            if (!response.ok) throw new Error("HTTP " + response.status);
            return response.json();
        })
        .then(function (data) {
            setCaptureStatus("Recording: " + Math.round((data.size || 0) / 1024) + " KB sent — " + (recorderFile || "recording"));
        })
        .catch(function (error) {
            setCaptureStatus("Recording error: " + error.message);
        });

    return chunkQueue;
}

// VIDEO MODE: start recording the camera stream with MediaRecorder.
function startRecording() {
    if (!stream) return;

    if (!window.MediaRecorder) {
        setCaptureStatus("Recording error: MediaRecorder is not supported by this browser.");
        return;
    }

    const mime = pickVideoMime();
    try {
        recorder = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
    } catch (error) {
        recorder = null;
        setCaptureStatus("Recording error: " + error.message);
        return;
    }

    recorderFile = null;
    framesSent = 0;

    fetch("/video/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mime: recorder.mimeType || mime || "" })
    })
        .then(function (response) {
            if (!response.ok) throw new Error("HTTP " + response.status);
            return response.json();
        })
        .then(function (data) {
            recorderFile = data.file || "video.webm";
            setCaptureStatus("Recording: 0 KB sent — " + recorderFile);

            recorder.ondataavailable = function (event) {
                if (event.data && event.data.size > 0) sendVideoChunk(event.data);
            };
            recorder.onstop = function () {
                // Wait for all chunks to be uploaded, then tell the server the file is complete.
                chunkQueue
                    .then(function () {
                        return fetch("/video/stop", { method: "POST" });
                    })
                    .then(function (response) {
                        if (!response.ok) throw new Error("HTTP " + response.status);
                        return response.json();
                    })
                    .then(function (info) {
                        setCaptureStatus("Recording saved: " + (info.file || recorderFile) + " (" + Math.round((info.size || 0) / 1024) + " KB)");
                    })
                    .catch(function (error) {
                        setCaptureStatus("Recording error: " + error.message);
                    });
                recorder = null;
            };
            // Emit a chunk every second so the server receives the video progressively.
            recorder.start(1000);
        })
        .catch(function (error) {
            recorder = null;
            setCaptureStatus("Recording error: " + error.message);
        });
}

// VIDEO MODE: stop the current recording (the server saves and closes the file).
function stopRecording() {
    if (recorder && recorder.state !== "inactive") {
        recorder.stop();
    } else {
        setCaptureStatus("Recording: off.");
    }
}

async function startCamera() {
    if (stream) return;

    if (startBtn) startBtn.disabled = true;
    setStatus("Requesting camera access…");

    try {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            throw new Error("Camera needs a secure page — open the printed https://… link (HTTPS is on by default; check [8] in the Amon-Eye menu), and accept the self-signed certificate warning once on this device");
        }

        // Ask the local server which mode is active before starting anything.
        mode = await fetchMode();

        stream = await navigator.mediaDevices.getUserMedia({
            video: true,
            audio: false
        });

        if (video) {
            video.srcObject = stream;
            await video.play();
        }

        if (placeholder) placeholder.style.display = "none";
        if (startBtn) startBtn.disabled = true;
        if (stopBtn) stopBtn.disabled = false;
        setStatus(
            video
                ? "Camera active — " + (MODE_LABELS[mode] || mode) + "."
                : "Camera active — click “Stop” to turn it off.",
            "ok"
        );
        // Hide any previous camera error notice.
        hideCameraNotice();

        // Start the correct loop for the active mode.
        if (mode === "video") {
            startRecording();
        } else {
            startFrameLoop();
        }
    } catch (error) {
        stream = null;
        stopFrameLoop();
        if (video) video.srcObject = null;
        if (placeholder) placeholder.style.display = "flex";
        if (startBtn) startBtn.disabled = false;
        if (stopBtn) stopBtn.disabled = true;
        setStatus("Unable to access the camera: " + error.name + " — " + error.message, "error");
        // Show the error on the page too, so a failed camera is never silent.
        showCameraNotice("Camera unavailable — " + error.message);
    }
}

function stopCamera() {
    // Stop the video recording first so the last chunks can be uploaded.
    if (recorder && recorder.state !== "inactive") {
        recorder.stop();
    }

    stopFrameLoop();

    if (stream) {
        stream.getTracks().forEach(function (track) {
            track.stop();
        });
        stream = null;
    }

    if (video) video.srcObject = null;
    if (placeholder) placeholder.style.display = "flex";
    if (startBtn) startBtn.disabled = false;
    if (stopBtn) stopBtn.disabled = true;
    setStatus("Camera stopped.");
}

if (startBtn) startBtn.addEventListener("click", startCamera);
if (stopBtn) stopBtn.addEventListener("click", stopCamera);

// Auto-start the camera when the page loads.
startCamera();
