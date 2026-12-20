// Yabancı Ot Tanıma — frontend (ES6 module, framework yok)
//
// Akış: dosya seç -> POST /api/videos -> job_id -> durumu sorgula (polling)
//       -> sonuç JSON'unu al -> videoyu oynatırken her karede kutuları canvas'a çiz.

const $ = (id) => document.getElementById(id);
const COLORS = { weed: "#e0402c", other: "#2e9d4f" };
const POLL_MS = 1000;

const state = { result: null, objectUrl: null };

// ---------- API katmanı ----------
async function api(path, options = {}) {
  const res = await fetch(path, options);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error || `HTTP ${res.status}`);
  return body;
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitForJob(jobId, onProgress) {
  while (true) {
    const job = await api(`/api/jobs/${jobId}`);
    onProgress(job.progress);
    if (job.status === "done") return api(`/api/jobs/${jobId}/result`);
    if (job.status === "error") throw new Error(job.error || "İşlem başarısız.");
    await sleep(POLL_MS);
  }
}

// ---------- UI yardımcıları ----------
function setMessage(text, isError = false) {
  $("message").textContent = text;
  $("message").classList.toggle("error", isError);
}

function setProgress(p) {
  $("progress-wrap").hidden = false;
  $("progress").value = p;
  $("progress-text").textContent = `${Math.round(p * 100)}%`;
}

// ---------- Kutuların zamanla eşlenmesi ----------
// frames dizisi zamana göre sıralı. O anki video zamanına en yakın analiz
// karesini ikili arama (binary search) ile O(log n)'de buluyoruz.
function nearestFrame(frames, t) {
  let lo = 0, hi = frames.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (frames[mid].t < t) lo = mid + 1; else hi = mid;
  }
  if (lo > 0 && Math.abs(frames[lo - 1].t - t) < Math.abs(frames[lo].t - t)) lo -= 1;
  return frames[lo];
}

function drawBoxes() {
  const video = $("video");
  const canvas = $("overlay");
  const ctx = canvas.getContext("2d");
  const { result } = state;

  // Canvas'ın piksel boyutu, ekranda göründüğü boyutla aynı olmalı.
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  ctx.clearRect(0, 0, w, h);
  if (!result || result.frames.length === 0) return;

  // Video, 'contain' mantığıyla oturur: kenarlarda siyah bant olabilir.
  const vr = result.video.width / result.video.height;
  const dispW = Math.min(w, h * vr), dispH = dispW / vr;
  const offX = (w - dispW) / 2, offY = (h - dispH) / 2;

  const frame = nearestFrame(result.frames, video.currentTime);
  if (Math.abs(frame.t - video.currentTime) > result.sample_interval) return;

  ctx.lineWidth = 2;
  ctx.font = "13px system-ui";
  for (const b of frame.boxes) {
    const color = b.is_weed ? COLORS.weed : COLORS.other;
    const x = offX + b.x * dispW, y = offY + b.y * dispH;
    ctx.strokeStyle = color;
    ctx.strokeRect(x, y, b.w * dispW, b.h * dispH);
    const label = `${b.label} ${(b.conf * 100).toFixed(0)}%`;
    ctx.fillStyle = color;
    ctx.fillRect(x, y - 18, ctx.measureText(label).width + 8, 18);
    ctx.fillStyle = "#fff";
    ctx.fillText(label, x + 4, y - 5);
  }
}

function startRenderLoop() {
  const video = $("video");
  // requestVideoFrameCallback her yeni video karesinde tetiklenir (Chrome/Edge/Safari).
  if ("requestVideoFrameCallback" in HTMLVideoElement.prototype) {
    const tick = () => { drawBoxes(); video.requestVideoFrameCallback(tick); };
    video.requestVideoFrameCallback(tick);
  } else {
    const tick = () => { drawBoxes(); requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  }
  // Duraklatılmışken ileri/geri sarınca da çiz.
  video.addEventListener("seeked", drawBoxes);
  window.addEventListener("resize", drawBoxes);
}

function renderSummary(result) {
  const s = result.summary;
  const rows = [
    ["Video süresi", `${result.video.duration} sn`],
    ["Analiz edilen kare", s.analysed_frames],
    ["Ot görülen kare", s.weed_frames],
    ["Ot görülen kare oranı", `${(s.weed_frame_ratio * 100).toFixed(1)}%`],
    ["Model", result.model.model],
  ];
  $("summary").innerHTML = rows.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("");
  const entries = Object.entries(s.detections_per_class).sort((a, b) => b[1] - a[1]);
  $("class-table").innerHTML = entries.length
    ? entries.map(([c, n]) => `<tr><td>${c}</td><td>${n}</td></tr>`).join("")
    : `<tr><td colspan="2">Tespit yok</td></tr>`;
  $("summary-card").hidden = false;
}

// ---------- Olaylar ----------
async function onSubmit(event) {
  event.preventDefault();
  const file = $("video-input").files[0];
  if (!file) return;

  $("submit-btn").disabled = true;
  state.result = null;
  $("summary-card").hidden = true;
  setMessage("Yükleniyor…");
  setProgress(0);

  // Videoyu sunucudan geri indirmiyoruz; tarayıcıdaki dosyayı doğrudan oynatıyoruz.
  if (state.objectUrl) URL.revokeObjectURL(state.objectUrl);
  state.objectUrl = URL.createObjectURL(file);
  $("video").src = state.objectUrl;
  $("player-card").hidden = false;

  try {
    const form = new FormData();
    form.append("video", file);
    const job = await api("/api/videos", { method: "POST", body: form });
    setMessage("Analiz ediliyor…");
    state.result = await waitForJob(job.id, setProgress);
    setProgress(1);
    setMessage("Analiz tamamlandı. Videoyu oynatın.");
    renderSummary(state.result);
    drawBoxes();
  } catch (err) {
    setMessage(err.message, true);
  } finally {
    $("submit-btn").disabled = false;
  }
}

// Genel modelde 80 sınıf olabilir; başlığı kalabalıklaştırmamak için ilk birkaçını göster.
function summarizeClasses(classes, max = 6) {
  return classes.length <= max
    ? classes.join(", ")
    : `${classes.slice(0, max).join(", ")} ve ${classes.length - max} sınıf daha`;
}

async function loadModelInfo() {
  try {
    const info = await api("/api/health");
    $("model-info").textContent = info.is_fallback
      ? `⚠ Eğitilmiş model yok, genel model (${info.model}) kullanılıyor — ot tanımaz.`
      : `Model: ${info.model} · Sınıflar: ${summarizeClasses(info.classes)}`;
  } catch {
    $("model-info").textContent = "Sunucuya ulaşılamadı.";
  }
}

$("upload-form").addEventListener("submit", onSubmit);
startRenderLoop();
loadModelInfo();
