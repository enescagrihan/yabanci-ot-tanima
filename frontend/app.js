// Yabancı Ot Tespiti — frontend (ES6 module, framework yok)
//
// Üç giriş yolu, tek gösterim alanı:
//   a) Örnek       -> önceden hesaplanmış sonuç JSON'u çekilir, analiz beklenmez.
//   b) Fotoğraf    -> POST /api/images, sonuç aynı istekte döner (tek kare, hızlı).
//   c) Video       -> POST /api/videos -> job_id -> durumu sorgula -> sonuç.
// Sonuç ister fotoğraf ister video olsun, kutular medyanın üstündeki canvas'a çizilir.

const $ = (id) => document.getElementById(id);
const COLOR = { weed: "#FF5A1F", crop: "#7ED957", ink: "#17251C" };
const POLL_MS = 1000;

const state = {
  kind: null,            // "video" | "image"
  result: null,
  layers: { weed: true, crop: true },
  busy: false,
  maxUploadMb: 50,
  objectUrl: null,
};

// ---------------------------------------------------------------- ağ
async function api(path, options = {}) {
  const res = await fetch(path, options);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error || `Sunucu hatası (${res.status})`);
  return body;
}

// fetch() yükleme ilerlemesini bildirmez; mobilde büyük dosya yüklerken kullanıcı
// "donmuş mu?" diye düşünmesin diye XMLHttpRequest'in upload.onprogress olayını kullanıyoruz.
function upload(path, field, file, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", path);
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    xhr.onload = () => {
      let body = {};
      try { body = JSON.parse(xhr.responseText); } catch { /* boş yanıt */ }
      if (xhr.status >= 200 && xhr.status < 300) resolve(body);
      else reject(new Error(body.error || `Sunucu hatası (${xhr.status})`));
    };
    xhr.onerror = () => reject(new Error("Bağlantı kurulamadı. İnternetini kontrol edip tekrar dene."));
    const form = new FormData();
    form.append(field, file);
    xhr.send(form);
  });
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitForJob(jobId, onProgress) {
  for (;;) {
    const job = await api(`/api/jobs/${jobId}`);
    onProgress(job.progress);
    if (job.status === "done") return api(`/api/jobs/${jobId}/result`);
    if (job.status === "error") throw new Error(job.error || "Analiz tamamlanamadı.");
    await sleep(POLL_MS);
  }
}

// ---------------------------------------------------------------- arayüz durumları
function setMessage(text, isError = false) {
  $("message").textContent = text;
  $("message").classList.toggle("error", isError);
}

function setProgress(phase, p) {
  $("busy").hidden = false;
  $("phase").textContent = phase;
  $("progress-text").textContent = `%${Math.round(p * 100)}`;
  $("bar-fill").style.width = `${p * 100}%`;
}

function setBusy(busy) {
  state.busy = busy;
  document.querySelectorAll(".btn, .sample").forEach((el) => el.classList.toggle("disabled", busy));
  if (!busy) $("busy").hidden = true;
}

function showMedia(kind, src, title) {
  const video = $("video"), photo = $("photo");
  if (state.objectUrl && state.objectUrl !== src) {
    URL.revokeObjectURL(state.objectUrl);
    state.objectUrl = null;
  }
  state.kind = kind;
  state.result = null;
  $("empty").hidden = true;
  video.hidden = kind !== "video";
  photo.hidden = kind !== "image";
  if (kind === "video") {
    photo.removeAttribute("src");
    video.src = src;
  } else {
    video.pause();
    video.removeAttribute("src");
    video.load();
    photo.src = src;
  }
  $("now-title").textContent = title;
  updateTally();
  draw();
}

// ---------------------------------------------------------------- çizim
// Videoda kareler zamana göre sıralı: o anki zamana en yakın analiz karesini
// ikili arama (binary search) ile O(log n)'de buluyoruz.
function nearestFrame(frames, t) {
  let lo = 0, hi = frames.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (frames[mid].t < t) lo = mid + 1; else hi = mid;
  }
  if (lo > 0 && Math.abs(frames[lo - 1].t - t) < Math.abs(frames[lo].t - t)) lo -= 1;
  return frames[lo];
}

/** Şu an ekranda gösterilmesi gereken kutular (katman filtresinden önce). */
function currentBoxes() {
  const { result, kind } = state;
  if (!result) return null;
  if (kind === "image") return result.boxes;
  if (!result.frames.length) return [];
  const t = $("video").currentTime;
  const frame = nearestFrame(result.frames, t);
  return Math.abs(frame.t - t) <= result.sample_interval ? frame.boxes : [];
}

const visible = (b) => (b.is_weed ? state.layers.weed : state.layers.crop);
const labelOf = (b) => (b.is_weed ? "ot" : b.label === "crop" ? "ekin" : b.label);

function draw() {
  const canvas = $("overlay");
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;            // telefonda keskin çizim için
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  const boxes = currentBoxes();
  if (!boxes) return;

  // Medyanın gerçek en-boy oranı: tarayıcının bildiği değer telefon videolarındaki
  // döndürmeyi ve fotoğraflardaki EXIF yönünü zaten hesaba katmıştır.
  const el = state.kind === "video" ? $("video") : $("photo");
  const mw = el.videoWidth || el.naturalWidth || (state.result.video || state.result.image).width;
  const mh = el.videoHeight || el.naturalHeight || (state.result.video || state.result.image).height;
  const scale = Math.min(w / mw, h / mh);               // object-fit: contain ile aynı hesap
  const dw = mw * scale, dh = mh * scale, ox = (w - dw) / 2, oy = (h - dh) / 2;

  const small = w < 520;
  const font = small ? 11 : 13;
  ctx.font = `700 ${font}px "Schibsted Grotesk", Arial, sans-serif`;
  ctx.textBaseline = "middle";

  // Önce ekinler, sonra otlar: üst üste binerse turuncu üstte kalsın.
  const ordered = boxes.filter(visible).sort((a, b) => a.is_weed - b.is_weed);
  for (const b of ordered) {
    const color = b.is_weed ? COLOR.weed : COLOR.crop;
    const x = ox + b.x * dw, y = oy + b.y * dh, bw = b.w * dw, bh = b.h * dh;
    ctx.lineWidth = b.is_weed ? (small ? 2.5 : 3) : (small ? 1.5 : 2);
    ctx.strokeStyle = color;
    ctx.strokeRect(x, y, bw, bh);

    // Etiket: sahadaki işaretleme şeridi gibi, kutunun sol üst köşesine asılı küçük bayrak.
    const text = `${labelOf(b)} ${Math.round(b.conf * 100)}`;
    const tw = ctx.measureText(text).width + 10, th = font + 7;
    const ty = y - th < oy ? y : y - th;
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(x, ty);
    ctx.lineTo(x + tw + 5, ty);
    ctx.lineTo(x + tw, ty + th / 2);
    ctx.lineTo(x + tw + 5, ty + th);
    ctx.lineTo(x, ty + th);
    ctx.closePath();
    ctx.fill();
    ctx.fillStyle = COLOR.ink;
    ctx.fillText(text, x + 5, ty + th / 2 + 0.5);
  }
}

function fmtTime(t) {
  const s = Math.floor(t);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function updateTally() {
  const boxes = currentBoxes();
  const weeds = boxes ? boxes.filter((b) => b.is_weed).length : 0;
  $("weed-count").textContent = weeds;
  $("crop-count").textContent = boxes ? boxes.length - weeds : 0;
  $("tally-scope").textContent = !boxes
    ? (state.kind ? "Analiz bekleniyor" : "Henüz tarama yok")
    : state.kind === "image"
      ? "Fotoğrafın tamamında"
      : `Videonun ${fmtTime($("video").currentTime)} anındaki karede`;
}

function frameTick() {
  draw();
  updateTally();
}

function startRenderLoop() {
  const video = $("video");
  // requestVideoFrameCallback yeni bir video karesi ekrana geldiğinde tetiklenir.
  if ("requestVideoFrameCallback" in HTMLVideoElement.prototype) {
    const tick = () => { frameTick(); video.requestVideoFrameCallback(tick); };
    video.requestVideoFrameCallback(tick);
  } else {
    const tick = () => { if (state.kind === "video") frameTick(); requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  }
  ["seeked", "loadeddata"].forEach((ev) => video.addEventListener(ev, frameTick));
  $("photo").addEventListener("load", frameTick);
  new ResizeObserver(draw).observe($("overlay"));
}

// ---------------------------------------------------------------- özet
function renderSummary(result) {
  const s = result.summary;
  const facts = result.kind === "image"
    ? [
        ["Yabancı ot", s.weed_count],
        ["Ekin", s.other_count],
        ["Görüntü", `${result.image.width}×${result.image.height}`],
        ["Toplam tespit", s.weed_count + s.other_count],
      ]
    : [
        ["Süre", `${result.video.duration} sn`],
        ["Analiz edilen kare", s.analysed_frames],
        ["Ot görülen kare", `%${(s.weed_frame_ratio * 100).toFixed(0)}`],
        ["Toplam ot tespiti", s.weed_count ?? "–"],
      ];
  $("facts").innerHTML = facts.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("");
  const rows = Object.entries(s.detections_per_class).sort((a, b) => b[1] - a[1]);
  $("class-table").innerHTML = rows.length
    ? rows.map(([c, n]) => `<tr><td>${c}</td><td>${n}</td></tr>`).join("")
    : `<tr><td colspan="2">Bu görüntüde tespit yok</td></tr>`;
  $("summary").hidden = false;
}

function showResult(result) {
  state.result = result;
  renderSummary(result);
  frameTick();
}

// ---------------------------------------------------------------- a) örnekler
async function loadSamples() {
  let items = [];
  try { items = await api("/api/examples"); } catch { return; }
  if (!items.length) return;
  const list = $("sample-list");
  list.innerHTML = items.map((it, i) => `
    <li><button type="button" class="sample" data-i="${i}">
      <span class="sample-thumb">
        <img src="${it.poster_url}" alt="" loading="lazy">
        <span class="sample-kind">${it.kind === "image" ? "Fotoğraf" : "Video"}</span>
      </span>
      <span class="sample-title">${it.title}</span>
      ${it.description ? `<span class="sample-desc">${it.description}</span>` : ""}
    </button></li>`).join("");
  list.querySelectorAll(".sample").forEach((btn) =>
    btn.addEventListener("click", () => openSample(items[Number(btn.dataset.i)], btn)));
  $("samples").hidden = false;
  // İlk ziyarette görüntü alanı boş kalmasın: ilk örneği aç.
  if (!state.kind) openSample(items[0], list.querySelector(".sample"), { scroll: false });
}

async function openSample(item, btn, { scroll = true } = {}) {
  if (state.busy) return;
  document.querySelectorAll(".sample").forEach((b) => b.setAttribute("aria-current", String(b === btn)));
  setMessage("");
  showMedia(item.kind, item.media_url, item.title);
  if (scroll && window.matchMedia("(max-width: 979px)").matches) {
    $("quadrat").scrollIntoView({ behavior: "smooth", block: "start" });
  }
  try {
    showResult(await api(item.result_url));
    if (item.kind === "video") $("video").play().catch(() => { /* otomatik oynatma engellendi */ });
  } catch (err) {
    setMessage(`Örnek açılamadı: ${err.message}`, true);
  }
}

// ---------------------------------------------------------------- b, c) kendi dosyan
const IMAGE_EXT = /\.(jpe?g|png|webp|heic|heif)$/i;
const isImage = (file) => file.type.startsWith("image/") || IMAGE_EXT.test(file.name);

async function analyse(file) {
  if (!file || state.busy) return;
  const mb = file.size / 1024 / 1024;
  if (mb > state.maxUploadMb) {
    setMessage(`Dosya ${mb.toFixed(0)} MB; en fazla ${state.maxUploadMb} MB yüklenebilir. `
      + "Daha kısa bir video çek ya da kırp.", true);
    return;
  }
  const kind = isImage(file) ? "image" : "video";
  document.querySelectorAll(".sample").forEach((b) => b.setAttribute("aria-current", "false"));
  setBusy(true);
  setMessage("");
  $("summary").hidden = true;

  // Dosyayı sunucudan geri indirmiyoruz; tarayıcıdaki kopyasını doğrudan gösteriyoruz.
  const url = URL.createObjectURL(file);
  showMedia(kind, url, file.name || (kind === "image" ? "Çekilen fotoğraf" : "Çekilen video"));
  state.objectUrl = url;
  if (window.matchMedia("(max-width: 979px)").matches) {
    $("quadrat").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  try {
    setProgress("Yükleniyor", 0);
    let result;
    if (kind === "image") {
      result = await upload("/api/images", "image", file, (p) => setProgress("Yükleniyor", p));
    } else {
      const job = await upload("/api/videos", "video", file, (p) => setProgress("Yükleniyor", p));
      setProgress("Analiz ediliyor", 0);
      result = await waitForJob(job.id, (p) => setProgress("Analiz ediliyor", p));
    }
    showResult(result);
    if (kind === "video") $("video").play().catch(() => {});
    const s = result.summary;
    setMessage(kind === "image"
      ? `Tarama bitti: ${s.weed_count} yabancı ot, ${s.other_count} ekin.`
      : "Tarama bitti. Videoyu ileri geri sararak her kareyi inceleyebilirsin.");
  } catch (err) {
    setMessage(err.message, true);
  } finally {
    setBusy(false);
  }
}

function bindInputs() {
  ["cam-video", "cam-photo", "pick-file"].forEach((id) => {
    const input = $(id);
    input.addEventListener("change", () => {
      analyse(input.files[0]);
      input.value = "";            // aynı dosya tekrar seçilirse de çalışsın
    });
  });

  // Masaüstünde dosyayı görüntü alanına sürükleyip bırakmak
  const zone = $("quadrat");
  let depth = 0;
  zone.addEventListener("dragenter", (e) => { e.preventDefault(); depth++; $("drop-hint").hidden = state.busy; });
  zone.addEventListener("dragover", (e) => e.preventDefault());
  zone.addEventListener("dragleave", () => { if (--depth <= 0) { depth = 0; $("drop-hint").hidden = true; } });
  zone.addEventListener("drop", (e) => {
    e.preventDefault();
    depth = 0;
    $("drop-hint").hidden = true;
    analyse(e.dataTransfer.files[0]);
  });

  // Katmanları aç/kapat
  document.querySelectorAll(".toggle").forEach((btn) => btn.addEventListener("click", () => {
    const on = btn.getAttribute("aria-pressed") !== "true";
    btn.setAttribute("aria-pressed", String(on));
    state.layers[btn.dataset.layer] = on;
    draw();
  }));
}

// ---------------------------------------------------------------- başlangıç
function summarizeClasses(classes, max = 4) {
  return classes.length <= max ? classes.join(", ") : `${classes.slice(0, max).join(", ")} ve ${classes.length - max} sınıf daha`;
}

async function loadServerInfo() {
  try {
    const info = await api("/api/health");
    state.maxUploadMb = info.max_upload_mb || state.maxUploadMb;
    const drag = window.matchMedia("(pointer: fine)").matches ? " Dosyayı görüntü alanına sürükleyebilirsin." : "";
    $("limit-hint").textContent = `Fotoğraf ya da video, en fazla ${state.maxUploadMb} MB. Video için 10–20 saniye yeterli.${drag}`;
    $("report-links").hidden = !info.report;
    $("model-info").textContent = info.is_fallback
      ? `Eğitilmiş model bulunamadı; genel ${info.model} modeli çalışıyor ve yabancı ot tanımaz.`
      : `Model: ${info.model}, sınıflar: ${summarizeClasses(info.classes)}.`;
  } catch {
    $("model-info").textContent = "Sunucuya ulaşılamadı. Sayfayı yenileyip tekrar dene.";
  }
}

bindInputs();
startRenderLoop();
loadServerInfo();
loadSamples();
