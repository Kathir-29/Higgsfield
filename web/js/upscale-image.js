// Upscale Image: upload a photo, then pick the model, scale and settings here (the website opens its editor for this).
var PHE = {url: null, w: 0, h: 0};
var PHE_INFO = {
  "fal/seedvr2-upscale-image": "High-resolution upscaling with ByteDance SeedVR2.",
  "fal/topaz-upscale-image-precision": "The default model for general-purpose use.",
  "fal/topaz-upscale-image-generative": "Diffusion-based model that adds creative details on its own.",
  "fal/clarity-upscaler": "Adds fine texture and detail."
};
var PHE_PRESETS = {
  "standard": "The default for general-purpose use.",
  "high-fidelity": "Keeps detail in professional shots.",
  "low-resolution": "Recovers small or compressed pictures.",
  "cgi": "For renders and illustrations.",
  "text-refine": "For text and shapes."
};
function pheEl(id) { return document.getElementById(id); }
function pheUpload(input) {
  var file = input.files[0];
  input.value = "";
  if (file) pheSend(file);
}
function pheSend(file) {
  var err = pheEl("pheErr");
  err.textContent = "";
  err.classList.remove("show");
  stToolUpload(file, pheEl("pheDrop")).then(function(res) {
    if (!res.ok) {
      err.textContent = res.d.error && res.d.error.message || "Upload failed.";
      err.classList.add("show");
      pheEl("pheHero").style.display = "";
      return;
    }
    PHE.url = res.d.url;
    var img = pheEl("phePreview");
    img.onload = function() { PHE.w = img.naturalWidth; PHE.h = img.naturalHeight; pheQuote(); };
    img.src = res.d.url;
    pheEl("pheHero").style.display = "none";
    pheEl("pheForm").style.display = "";
    pheEl("pheGenBtn").disabled = false;
    pheSync();
  }).catch(function() {});
}
// Only what the chosen model takes is shown: Topaz has settings, SeedVR2 alone goes to 8x.
function pheSync() {
  var m = pheEl("pheModel").value, precision = m === "fal/topaz-upscale-image-precision";
  pheEl("pheDesc").textContent = PHE_INFO[m] || "";
  pheEl("pheAdv").style.display = precision || m === "fal/topaz-upscale-image-generative" ? "" : "none";
  pheEl("pheTopaz").style.display = precision ? "" : "none";
  pheEl("phePresetDesc").textContent = PHE_PRESETS[pheEl("phePreset").value] || "";
  var scale = pheEl("pheScale"), keep = scale.value || "1", options = m === "fal/seedvr2-upscale-image" ? [1, 2, 4, 8] : [1, 2, 4];
  scale.innerHTML = options.map(function(v) { return '<option value="' + v + '">x' + v + "</option>"; }).join("");
  scale.value = options.indexOf(+keep) >= 0 ? keep : "4";
  pheQuote();
}
document.addEventListener("change", function(e) {
  if (e.target && e.target.id === "phePreset") pheEl("phePresetDesc").textContent = PHE_PRESETS[e.target.value] || "";
  if (e.target && e.target.id === "pheScale") pheQuote();
});
var pheQuoteSeq = 0;
function pheQuote() {
  var seq = ++pheQuoteSeq, est = pheEl("phePrice"), model = pheEl("pheModel").value;
  est.textContent = "";
  if (!model || !(PHE.w > 0 && PHE.h > 0)) return;
  var qs = "kind=image&upscale=1&model=" + encodeURIComponent(model) + "&in_w=" + PHE.w + "&in_h=" + PHE.h + "&scale=" + pheEl("pheScale").value;
  fetch("/studio/api/estimate?" + qs).then(function(r) {
    return r.json();
  }).then(function(d) {
    if (seq !== pheQuoteSeq) return;
    var price = d && d.available ? stFmtUsd(d.total) : "";
    est.textContent = price ? "Est. {price}".replace("{price}", price) : "";
  }).catch(function() {});
}
function pheBody() {
  var m = pheEl("pheModel").value, b = {model: m, scale_factor: +pheEl("pheScale").value,
    input_references: [{image_url: {url: PHE.url}}]};
  if (m === "fal/topaz-upscale-image-precision") {
    b.upscale_preset = pheEl("phePreset").value;
    b.sharpen = +pheEl("pheSharpen").value / 100;
    b.denoise = +pheEl("pheDenoise").value / 100;
  }
  if (m === "fal/topaz-upscale-image-precision" || m === "fal/topaz-upscale-image-generative") b.face_enhancement = pheEl("pheFace").checked;
  return b;
}
function pheGenerate() {
  var err = pheEl("pheErr"), btn = pheEl("pheGenBtn");
  err.textContent = "";
  err.classList.remove("show");
  if (!PHE.url) { err.textContent = "Upload a file first."; err.classList.add("show"); return; }
  btn.disabled = true;
  btn.textContent = "Generating…";
  var list = pheEl("pheGallery");
  var waiting = list.insertBefore(buildItemEl({mode: "images", status: 200, ts: (new Date).toISOString(), media_urls: []}), list.firstChild);
  function done() { btn.disabled = false; btn.textContent = "Generate"; if (waiting) waiting.remove(); }
  fetch("/studio/api/generate/image", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(pheBody())})
    .then(function(r) { return r.json().then(function(d) { return {ok: r.ok, d: d}; }); })
    .then(function(res) {
      done();
      if (!res.ok) {
        err.textContent = res.d.error && res.d.error.message || "Generation failed.";
        err.classList.add("show");
        return;
      }
      var urls = (res.d.data || []).map(function(x) { return x.url; }).filter(Boolean);
      list.insertBefore(buildItemEl({mode: "images", status: 200, ts: (new Date).toISOString(), media_urls: urls}), list.firstChild);
    }).catch(function() {
      done();
      err.textContent = "Network error — try again.";
      err.classList.add("show");
    });
}
