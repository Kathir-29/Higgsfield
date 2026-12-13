var RF = {
  videoUrl: null,
  secs: 0,
  rows: {}
};

function rfLoadModels() {
  var sel = document.getElementById("rfModel");
  if (!sel || sel.options.length) return;
  fetch("/studio/api/reframe-video/models").then(function(r) {
    return r.json();
  }).then(function(d) {
    var groups = {};
    (d.models || []).forEach(function(m) {
      RF.rows[m.slug] = m;
      var g = groups[m.family];
      if (!g) {
        g = groups[m.family] = document.createElement("optgroup");
        g.label = m.family;
        sel.appendChild(g);
      }
      var o = document.createElement("option");
      o.value = m.slug;
      o.textContent = m.family + " · " + m.provider;
      o.setAttribute("data-name", m.provider);
      if (m.price) o.setAttribute("data-price", m.price);
      o.setAttribute("data-meta", m.max + "s");
      g.appendChild(o);
    });
    stMiniPicker("rfModel");
    rfModelChanged();
  }).catch(function() {});
}

document.addEventListener("DOMContentLoaded", rfLoadModels);

function rfFill(id, values, wanted) {
  var sel = document.getElementById(id), keep = values.indexOf(sel.value) >= 0 ? sel.value : values.indexOf(wanted) >= 0 ? wanted : values[0];
  sel.innerHTML = "";
  values.forEach(function(v) {
    var o = document.createElement("option");
    o.value = v;
    o.textContent = v;
    o.selected = v === keep;
    sel.appendChild(o);
  });
}

function rfModelChanged() {
  var m = RF.rows[document.getElementById("rfModel").value];
  if (!m) return;
  rfFill("rfRatio", m.ratios, "9:16");
  rfFill("rfResolution", m.res, m.defres);
  document.getElementById("rfPositionTile").style.display = m.positions ? "" : "none";
  document.getElementById("rfPromptBox").style.display = m.prompt ? "" : "none";
  rfRefreshPrice();
}

var rfPriceSeq = 0;

function rfRefreshPrice() {
  var seq = ++rfPriceSeq, model = document.getElementById("rfModel").value, est = document.getElementById("rfEstPrice");
  est.textContent = "";
  if (!model || !(RF.secs > 0)) return;
  var qs = "kind=video&motion=true&orientation=video&model=" + encodeURIComponent(model) + "&in_secs=" + RF.secs + "&resolution=" + document.getElementById("rfResolution").value + "&aspect_ratio=" + encodeURIComponent(document.getElementById("rfRatio").value);
  fetch("/studio/api/estimate?" + qs).then(function(r) {
    return r.json();
  }).then(function(d) {
    if (seq !== rfPriceSeq) return;
    var price = d && d.available ? stFmtUsd(d.total) : "";
    est.textContent = price ? "Est. {price}".replace("{price}", price) : "";
  }).catch(function() {});
}

function rfUpload(input) {
  var file = input.files[0];
  if (!file) return;
  stToolUpload(file, document.getElementById("rfDrop")).then(function(res) {
    input.value = "";
    var errEl = document.getElementById("rfErr");
    errEl.textContent = "";
    errEl.classList.remove("show");
    if (!res.ok) {
      errEl.textContent = res.d.error && res.d.error.message || "Upload failed.";
      errEl.classList.add("show");
      return;
    }
    RF.videoUrl = res.d.url;
    RF.secs = 0;
    var probe = document.createElement("video");
    probe.preload = "metadata";
    probe.onloadedmetadata = function() {
      RF.secs = probe.duration || 0;
      rfRefreshPrice();
    };
    probe.src = res.d.url;
    document.getElementById("rfEmpty").style.display = "none";
    var prev = document.getElementById("rfPreview");
    prev.src = res.d.url;
    prev.style.display = "";
    document.getElementById("rfDrop").classList.add("filled");
    document.getElementById("rfGenBtn").disabled = false;
  }).catch(function() {});
}

function rfGenerate() {
  var errEl = document.getElementById("rfErr");
  errEl.textContent = "";
  errEl.classList.remove("show");
  if (!RF.videoUrl) {
    errEl.textContent = "Upload a video first.";
    errEl.classList.add("show");
    return;
  }
  var m = RF.rows[document.getElementById("rfModel").value];
  if (!m) return;
  var btn = document.getElementById("rfGenBtn");
  btn.disabled = true;
  var body = {
    model: m.slug,
    input_video_url: RF.videoUrl,
    aspect_ratio: document.getElementById("rfRatio").value,
    resolution: document.getElementById("rfResolution").value
  };
  if (m.positions) body.position = document.getElementById("rfPosition").value;
  var prompt = document.getElementById("rfPrompt").value.trim();
  if (m.prompt && prompt) body.prompt = prompt;
  fetch("/studio/api/generate/video", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(body)
  }).then(function(r) {
    return r.json().then(function(d) {
      return {
        ok: r.ok,
        d: d
      };
    });
  }).then(function(res) {
    btn.disabled = false;
    if (!res.ok) {
      errEl.textContent = res.d.error && res.d.error.message || "Generation failed.";
      errEl.classList.add("show");
      return;
    }
    var gallery = document.getElementById("rfGallery");
    var item = {
      mode: "video",
      model: body.model,
      status: 200,
      ts: (new Date).toISOString(),
      media_urls: [],
      video_id: res.d.id
    };
    gallery.insertBefore(buildItemEl(item), gallery.firstChild);
    tlSetRTab(gallery.closest(".tl-grid"), "history");
    if (res.d.id) pollVideo(res.d.id);
  }).catch(function() {
    btn.disabled = false;
    errEl.textContent = "Network error — try again.";
    errEl.classList.add("show");
  });
}
