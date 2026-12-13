function stToolUpload(file, host, filename) {
  return new Promise(function(resolve) {
    var ov = null, pct = null;
    if (host) {
      if (!host._stUp && getComputedStyle(host).position === "static") {
        host._stPrevPos = host.style.position;
        host.style.position = "relative";
      }
      host._stUp = (host._stUp || 0) + 1;
      host.classList.add("st-uploading");
      ov = document.createElement("div");
      ov.className = "st-up-overlay";
      ov.innerHTML = '<div class="st-up-spin"></div><div class="st-up-pct">0%</div>';
      host.appendChild(ov);
      pct = ov.lastChild;
    }
    function done(res) {
      if (host) {
        ov.remove();
        if (--host._stUp <= 0) {
          host.classList.remove("st-uploading");
          if (host._stPrevPos !== undefined) {
            host.style.position = host._stPrevPos;
            delete host._stPrevPos;
          }
        }
      }
      resolve(res);
    }
    var fd = new FormData;
    if (filename) fd.append("file", file, filename); else fd.append("file", file);
    fd.append("drive", "0");
    var x = new XMLHttpRequest;
    x.open("POST", "/studio/api/uploads");
    x.upload.onprogress = function(e) {
      if (pct && e.lengthComputable) pct.textContent = e.loaded >= e.total ? "Processing…" : Math.round(e.loaded / e.total * 100) + "%";
    };
    x.upload.onload = function() {
      if (pct) pct.textContent = "Processing…";
    };
    x.onload = function() {
      var d = {};
      try {
        d = JSON.parse(x.responseText);
      } catch (e) {
        d = {
          error: {
            message: "Upload failed (HTTP {status}).".replace("{status}", x.status)
          }
        };
      }
      done({
        ok: x.status >= 200 && x.status < 300 && !d.error,
        d: d
      });
    };
    x.onerror = function() {
      done({
        ok: false,
        d: {
          error: {
            message: "Network error — upload failed. Try again."
          }
        }
      });
    };
    x.send(fd);
  });
}

function stVtileClick(tile, fileId) {
  var v = tile.querySelector("video");
  if (tile.classList.contains("filled") && v && v.src) openLightbox(v.src, "video"); else document.getElementById(fileId).click();
}

function stMiniPickerParts(o) {
  var base = o.getAttribute("data-base") || o.textContent, name = o.getAttribute("data-name"), price = o.getAttribute("data-price");
  if (name == null) {
    var i = base.lastIndexOf(" — ");
    name = i > 0 ? base.slice(0, i) : base;
    if (i > 0 && price == null) price = base.slice(i + 3);
  }
  if (o.getAttribute("data-base") && o.textContent.indexOf(" — ") > 0 && price == null) price = o.textContent.slice(o.textContent.lastIndexOf(" — ") + 3);
  return {
    name: name,
    price: price,
    meta: o.getAttribute("data-meta")
  };
}

function stMiniPickerNum(price) {
  var m = /[$]([0-9.]+)/.exec(price || "");
  return m ? parseFloat(m[1]) : null;
}

function stMiniPickerGroups(sel) {
  var out = [], byLabel = {};
  Array.prototype.forEach.call(sel.options, function(o, idx) {
    var grp = o.parentNode.tagName === "OPTGROUP" ? o.parentNode.label : null, p = stMiniPickerParts(o);
    if (grp === null) {
      out.push({
        label: p.name,
        flat: true,
        opts: [ {
          idx: idx,
          p: p
        } ]
      });
      return;
    }
    var g = byLabel[grp];
    if (!g) {
      g = byLabel[grp] = {
        label: grp,
        flat: false,
        opts: []
      };
      out.push(g);
    }
    g.opts.push({
      idx: idx,
      p: p
    });
  });
  return out;
}

function stMiniPickerCheapest(g) {
  var best = null;
  g.opts.forEach(function(x) {
    var v = stMiniPickerNum(x.p.price);
    if (v != null && (!best || v < best.v)) best = {
      v: v,
      x: x
    };
  });
  return best;
}

function stMiniPickerRefresh(selId) {
  var sel = document.getElementById(selId), btn = document.getElementById(selId + "Btn");
  if (!sel || !btn || !sel.options.length) return;
  var o = sel.options[sel.selectedIndex] || sel.options[0], p = stMiniPickerParts(o);
  btn.firstChild.textContent = o.parentNode.tagName === "OPTGROUP" ? o.parentNode.label + " · " + p.name : p.name;
  // A pick fires no "change" event: the panel's hero follows from here.
  if (typeof tlSyncModel === "function") tlSyncModel();
}

function stMiniPickerHideFly(selId) {
  var f = document.getElementById(selId + "Fly");
  if (f) f.classList.remove("open");
}

function stMiniPickerPick(selId, idx) {
  var sel = document.getElementById(selId);
  sel.selectedIndex = idx;
  document.getElementById(selId + "DD").classList.remove("open");
  stMiniPickerHideFly(selId);
  stMiniPickerRefresh(selId);
  if (sel.onchange) sel.onchange();
}

function stMiniPickerFly(selId, g, rowEl) {
  var sel = document.getElementById(selId), fly = document.getElementById(selId + "Fly");
  if (g.flat) {
    fly.classList.remove("open");
    return;
  }
  var cheap = stMiniPickerCheapest(g), vals = g.opts.map(function(x) {
    return stMiniPickerNum(x.p.price);
  }).filter(function(v) {
    return v != null;
  });
  var distinct = vals.length > 1 && Math.min.apply(null, vals) < Math.max.apply(null, vals);
  fly.innerHTML = '<div class="studio-dd-flyhead">Choose host</div>' + g.opts.map(function(x) {
    var seld = x.idx === sel.selectedIndex;
    return '<div class="studio-dd-subitem' + (seld ? " sel" : "") + '" data-i="' + x.idx + '">' + stModelIcon({
      label: x.p.name
    }) + '<div class="studio-dd-main"><span class="sub-name">' + escapeHtml(x.p.name) + "</span>" + (distinct && cheap && cheap.x === x ? '<span class="sub-tag">Cheapest</span>' : "") + '<span class="sub-price">' + escapeHtml(x.p.price || "") + "</span></div>" + '<svg class="studio-dd-check" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" style="display:' + (seld ? "block" : "none") + '"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></div>';
  }).join("");
  Array.prototype.forEach.call(fly.querySelectorAll(".studio-dd-subitem"), function(el) {
    el.onclick = function(e) {
      e.stopPropagation();
      stMiniPickerPick(selId, parseInt(el.getAttribute("data-i"), 10));
    };
  });
  var dd = document.getElementById(selId + "DD"), r = rowEl.getBoundingClientRect();
  fly.style.left = dd.getBoundingClientRect().right - 6 + "px";
  fly.classList.add("open");
  fly.style.top = Math.max(8, Math.min(r.top, window.innerHeight - fly.offsetHeight - 8)) + "px";
}

function stMiniPickerRender(selId, q) {
  var sel = document.getElementById(selId), list = document.getElementById(selId + "List");
  q = (q || "").toLowerCase();
  stMiniPickerHideFly(selId);
  var groups = stMiniPickerGroups(sel).filter(function(g) {
    return !q || g.label.toLowerCase().indexOf(q) >= 0;
  });
  if (!groups.length) {
    list.innerHTML = '<div class="studio-dd-empty">No matches</div>';
    return;
  }
  list.innerHTML = groups.map(function(g, gi) {
    var chips = [], n = g.opts.length, cheap = stMiniPickerCheapest(g), meta = g.opts[0].p.meta;
    if (g.flat) {
      if (g.opts[0].p.price) chips.push(g.opts[0].p.price);
    } else {
      if (cheap) chips.push(cheap.x.p.price);
      if (meta) chips.push(meta);
      chips.push((n > 1 ? "{n} hosts" : "{n} host").replace("{n}", n));
    }
    var selGroup = g.opts.some(function(x) {
      return x.idx === sel.selectedIndex;
    });
    return '<div class="studio-dd-item has-sub' + (selGroup ? " sel" : "") + '" data-g="' + gi + '">' + stModelIcon({
      label: g.label
    }) + '<div class="studio-dd-main"><div class="studio-dd-name">' + escapeHtml(g.label) + '</div><div class="studio-dd-chips">' + chips.map(function(c) {
      return '<span class="studio-dd-chip">' + escapeHtml(c) + "</span>";
    }).join("") + "</div></div>" + '<svg class="studio-dd-check" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></div>';
  }).join("");
  Array.prototype.forEach.call(list.querySelectorAll(".studio-dd-item"), function(el) {
    var g = groups[parseInt(el.getAttribute("data-g"), 10)];
    el.onclick = function() {
      var c = stMiniPickerCheapest(g);
      stMiniPickerPick(selId, (c ? c.x : g.opts[0]).idx);
    };
    el.addEventListener("mouseenter", function() {
      stMiniPickerFly(selId, g, el);
    });
  });
}

function stMiniPicker(selId) {
  var sel = document.getElementById(selId);
  if (!sel || document.getElementById(selId + "Btn")) {
    stMiniPickerRefresh(selId);
    return;
  }
  var wrap = document.createElement("div");
  wrap.className = "studio-pick studio-pick-wrap st-mini";
  wrap.innerHTML = '<button type="button" class="studio-pickbtn" id="' + selId + 'Btn"><span>—</span></button>' + '<div class="studio-dd" id="' + selId + 'DD"><div class="studio-dd-search"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>' + '<input placeholder="Search models"/></div><div class="studio-dd-list" id="' + selId + 'List"></div></div>' + '<div class="studio-dd-flyout" id="' + selId + 'Fly"></div>';
  sel.parentNode.insertBefore(wrap, sel);
  sel.style.display = "none";
  var dd = wrap.querySelector(".studio-dd"), input = dd.querySelector("input"), fly = wrap.querySelector(".studio-dd-flyout");
  wrap.querySelector(".studio-pickbtn").onclick = function() {
    var open = !dd.classList.contains("open");
    Array.prototype.forEach.call(document.querySelectorAll(".studio-dd.open"), function(d) {
      d.classList.remove("open");
    });
    stMiniPickerHideFly(selId);
    if (!open) return;
    dd.classList.add("open");
    input.value = "";
    stMiniPickerRender(selId, "");
    input.focus();
    if (typeof tlPlaceDD === "function") tlPlaceDD(dd);
  };
  input.oninput = function() {
    stMiniPickerRender(selId, input.value);
  };
  document.addEventListener("click", function(e) {
    if (!wrap.contains(e.target)) {
      dd.classList.remove("open");
      fly.classList.remove("open");
    }
  });
  document.addEventListener("mousemove", function(e) {
    if (!fly.classList.contains("open")) return;
    var a = dd.getBoundingClientRect(), b = fly.getBoundingClientRect();
    if (!(e.clientX >= Math.min(a.left, b.left) && e.clientX <= Math.max(a.right, b.right) && e.clientY >= Math.min(a.top, b.top) && e.clientY <= Math.max(a.bottom, b.bottom))) fly.classList.remove("open");
  });
  stMiniPickerRefresh(selId);
}

function pollVideo(videoId) {
  if (ST.polling[videoId]) return;
  ST.polling[videoId] = true;
  var startedAt = Date.now();
  var delay = 4e3;
  var BACKOFF_START_MS = 10 * 60 * 1e3;
  var MAX_DELAY_MS = 3e4;
  var GIVE_UP_MS = 3 * 60 * 60 * 1e3;
  function tick() {
    fetch("/studio/api/generate/video/" + encodeURIComponent(videoId)).then(function(r) {
      return r.json().then(function(d) {
        return {
          ok: r.ok,
          d: d
        };
      });
    }).then(function(res) {
      var d = res.d;
      if (d.status === "completed" || d.status === "succeeded") {
        delete ST.polling[videoId];
        var urls = (d.data || []).map(function(x) {
          return x.url;
        }).filter(Boolean);
        updateGalleryItem(videoId, urls);
        if (d.draft && !d.final_id) {
          var di = document.querySelector('.studio-item[data-video-id="' + videoId + '"]');
          if (di) stAddFinalizeBtn(di, videoId);
        }
        return;
      }
      if (d.status === "failed" || !res.ok) {
        delete ST.polling[videoId];
        var msg = typeof d.error === "string" ? d.error : d.error && d.error.message || null;
        updateGalleryItem(videoId, [], true, msg);
        return;
      }
      // a video made on this computer can take much longer than a cloud one
      if (Date.now() - startedAt > GIVE_UP_MS && videoId.indexOf("local-") !== 0) {
        delete ST.polling[videoId];
        return;
      }
      if (Date.now() - startedAt >= BACKOFF_START_MS) {
        delay = Math.min(MAX_DELAY_MS, Math.round(delay * 1.4));
      }
      setTimeout(tick, delay);
    }).catch(function() {
      if (Date.now() - startedAt > GIVE_UP_MS) {
        delete ST.polling[videoId];
        return;
      }
      setTimeout(tick, delay);
    });
  }
  setTimeout(tick, delay);
}

function stCheckVideoNow(videoId, btnEl) {
  if (btnEl) btnEl.classList.add("spin");
  fetch("/studio/api/generate/video/" + encodeURIComponent(videoId)).then(function(r) {
    return r.json().then(function(d) {
      return {
        ok: r.ok,
        d: d
      };
    });
  }).then(function(res) {
    var d = res.d;
    if (d.status === "completed" || d.status === "succeeded") {
      var urls = (d.data || []).map(function(x) {
        return x.url;
      }).filter(Boolean);
      updateGalleryItem(videoId, urls);
      return;
    }
    if (d.status === "failed" || !res.ok) {
      var msg = typeof d.error === "string" ? d.error : d.error && d.error.message || null;
      updateGalleryItem(videoId, [], true, msg);
      return;
    }
    if (btnEl) btnEl.classList.remove("spin");
  }).catch(function() {
    if (btnEl) btnEl.classList.remove("spin");
  });
}

function stRefreshAllPending() {
  document.querySelectorAll(".studio-item .thumb .refresh").forEach(function(btn) {
    var el = btn.closest(".studio-item");
    var videoId = el && el.getAttribute("data-video-id");
    if (videoId) stCheckVideoNow(videoId, btn);
  });
}

function openLightbox(url, mode, item) {
  var body = document.getElementById("stLightboxBody");
  body.innerHTML = mode === "video" ? '<video src="' + url + '" controls autoplay playsinline></video>' : '<img src="' + url + '"/>';
  if (item && item.trace_id) {
    var info = document.createElement("div");
    info.className = "studio-lightbox-info";
    var rid = item.request_id || item.trace_id;
    info.innerHTML = (item.prompt ? '<div class="li-prompt">' + escapeHtml(item.prompt) + "</div>" : "") + '<div class="li-meta">' + (item.model ? "<span>" + escapeHtml(item.model) + "</span>" : "") + (item.ts ? "<span>" + escapeHtml(stWhen(item.ts)) + "</span>" : "") + "<span>" + escapeHtml(rid) + "</span>" + '<a href="/logs?trace=' + encodeURIComponent(item.trace_id) + '" target="_blank" rel="noopener">View request log</a>' + "</div>";
    body.appendChild(info);
  }
  ST.lightboxUrl = url;
  ST.lightboxMode = mode;
  document.getElementById("stLightbox").classList.add("open");
}

function closeLightbox() {
  document.getElementById("stLightbox").classList.remove("open");
  document.getElementById("stLightboxBody").innerHTML = "";
}

document.addEventListener("keydown", function(e) {
  if (e.key === "Escape") closeLightbox();
});

function stDownloadCurrent() {
  if (ST.lightboxUrl) studioDownload(ST.lightboxUrl, ST.lightboxMode);
}

function isDurableUrl(url) {
  try {
    var u = new URL(url, location.href);
    return u.hostname.indexOf("r2.cloudflarestorage.com") !== -1 || u.pathname.indexOf("/media/") === 0;
  } catch (e) {
    return false;
  }
}

function stClock(secs) {
  var s = Math.max(0, Math.floor(secs)), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
  return (h ? h + ":" + (m < 10 ? "0" : "") : "") + m + ":" + (s % 60 < 10 ? "0" : "") + s % 60;
}

var ST_ETA = {};

function stEta(model, secs) {
  var key = model + "|" + secs;
  if (!ST_ETA[key]) {
    ST_ETA[key] = fetch("/studio/api/video-eta?model=" + encodeURIComponent(model) + (secs ? "&secs=" + encodeURIComponent(secs) : "")).then(function(r) {
      return r.ok ? r.json() : {};
    }).then(function(d) {
      return d.seconds || null;
    }).catch(function() {
      return null;
    });
  }
  return ST_ETA[key];
}

function stStartTimer(box, item) {
  var since = item.ts ? new Date(item.ts).getTime() : NaN;
  if (!since) return;
  var out = document.createElement("span");
  out.className = "elapsed";
  box.appendChild(out);
  var usual = "", shown = false;
  function tick() {
    if (out.isConnected) shown = true; else if (shown) return clearInterval(timer);
    out.textContent = stClock((Date.now() - since) / 1e3) + usual;
  }
  var timer = setInterval(tick, 1e3);
  tick();
  var secs = item.params && item.params.duration_secs;
  if (!(secs > 0)) secs = null;
  if (item.mode === "video" && item.model) {
    stEta(item.model, secs).then(function(eta) {
      if (eta) {
        usual = " · " + "usually about {t}".replace("{t}", stClock(eta));
        tick();
      }
    });
  }
}

function buildThumb(item) {
  var thumb = document.createElement("div");
  thumb.className = "thumb";
  var url = (item.media_urls || [])[0];
  if (!url) {
    if (item.status >= 400) {
      var failDiv = document.createElement("div");
      failDiv.className = "pending failed";
      var failLabel = document.createElement("div");
      failLabel.className = "fail-label";
      failLabel.textContent = "Failed";
      failDiv.appendChild(failLabel);
      if (item.error) {
        failDiv.title = item.error;
        var failReason = document.createElement("div");
        failReason.className = "fail-reason";
        failReason.textContent = item.error;
        failDiv.appendChild(failReason);
      }
      if (item.trace_id) {
        var viewLog = document.createElement("a");
        viewLog.className = "fail-viewlog";
        viewLog.href = "/logs?trace=" + encodeURIComponent(item.trace_id);
        viewLog.target = "_blank";
        viewLog.rel = "noopener";
        viewLog.textContent = "View request log";
        viewLog.onclick = function(e) {
          e.stopPropagation();
        };
        failDiv.appendChild(viewLog);
      }
      thumb.appendChild(failDiv);
    } else {
      var pendingLabel = item.mode === "video" ? "Rendering…" : "Generating…";
      thumb.innerHTML = '<div class="pending"><span class="spin"></span> ' + pendingLabel + "</div>";
      stStartTimer(thumb.firstChild, item);
      if (item.mode === "video" && item.video_id) {
        var refreshBtn = document.createElement("div");
        refreshBtn.className = "refresh";
        refreshBtn.title = "Check status now";
        refreshBtn.innerHTML = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-2.64-6.36M21 3v6h-6"/></svg>';
        refreshBtn.onclick = function(e) {
          e.stopPropagation();
          stCheckVideoNow(item.video_id, refreshBtn);
        };
        thumb.appendChild(refreshBtn);
      }
    }
    return thumb;
  }
  var loadFailMsg = isDurableUrl(url) ? "Failed to load" : item.mode === "video" ? "Video expired" : "Image expired";
  thumb.classList.add("clickable");
  thumb.onclick = function() {
    openLightbox(url, item.mode, item);
  };
  var badge = document.createElement("div");
  badge.className = "badge";
  badge.textContent = item.mode === "video" ? "Video" : "Image";
  thumb.appendChild(badge);
  var dl = document.createElement("div");
  dl.className = "dl";
  dl.title = "Download";
  dl.innerHTML = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v13m0 0-4.5-4.5M12 16l4.5-4.5M4 20h16"/></svg>';
  dl.onclick = function(e) {
    e.stopPropagation();
    studioDownload(url, item.mode);
  };
  if (item.mode !== "video") {
    var img = document.createElement("img");
    img.loading = "lazy";
    img.src = url;
    img.onerror = function() {
      thumb.classList.remove("clickable");
      thumb.onclick = null;
      dl.remove();
      thumb.innerHTML = '<div class="pending">' + loadFailMsg + "</div>";
    };
    thumb.appendChild(img);
    thumb.appendChild(dl);
    return thumb;
  }
  var spin = document.createElement("div");
  spin.className = "pending";
  spin.innerHTML = '<span class="spin"></span>';
  thumb.appendChild(spin);
  var video = document.createElement("video");
  video.muted = true;
  video.playsInline = true;
  video.preload = "metadata";
  video.src = url;
  video.onloadeddata = function() {
    spin.remove();
  };
  video.onerror = function() {
    thumb.classList.remove("clickable");
    thumb.onclick = null;
    dl.remove();
    thumb.innerHTML = '<div class="pending">' + loadFailMsg + "</div>";
  };
  thumb.appendChild(video);
  var play = document.createElement("div");
  play.className = "playbtn";
  play.innerHTML = '<span><svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg></span>';
  thumb.appendChild(play);
  thumb.appendChild(dl);
  return thumb;
}

function stWhen(ts) {
  if (!ts) return "";
  try {
    return new Date(ts).toLocaleString();
  } catch (e) {
    return "";
  }
}

function stCloseCardMenus() {
  Array.prototype.forEach.call(document.querySelectorAll(".card-pop.open"), function(x) {
    x.classList.remove("open");
  });
}

document.addEventListener("click", stCloseCardMenus);

document.addEventListener("keydown", function(e) {
  if (e.key === "Escape") stCloseCardMenus();
});

function stCardMenu(links) {
  var wrap = document.createElement("span");
  wrap.className = "more-wrap";
  var btn = document.createElement("button");
  btn.type = "button";
  btn.className = "reuse more";
  btn.title = "More";
  btn.setAttribute("aria-label", btn.title);
  btn.setAttribute("aria-haspopup", "true");
  btn.innerHTML = '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><circle cx="12" cy="5" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="12" cy="19" r="2"/></svg>';
  var pop = document.createElement("div");
  pop.className = "st-pop card-pop";
  links.forEach(function(a) {
    pop.appendChild(a);
  });
  btn.onclick = function(e) {
    e.stopPropagation();
    var open = !pop.classList.contains("open");
    stCloseCardMenus();
    if (open) pop.classList.add("open");
  };
  wrap.appendChild(btn);
  wrap.appendChild(pop);
  return wrap;
}

function buildItemEl(item) {
  var el = document.createElement("div");
  el.className = "studio-item";
  if (item.mode) el.setAttribute("data-mode", item.mode);
  if (item.video_id) el.setAttribute("data-video-id", item.video_id);
  if (item.request_id) el.setAttribute("data-request", item.request_id);
  if (item.gen_id) el.setAttribute("data-gen-id", item.gen_id);
  el.appendChild(buildThumb(item));
  var meta = document.createElement("div");
  meta.className = "meta";
  meta.innerHTML = '<div class="prompt">' + (item.prompt ? escapeHtml(item.prompt) : "") + "</div>" + '<div class="ts">' + stWhen(item.ts) + "</div>";
  if (item.prompt) meta.querySelector(".prompt").title = item.prompt;
  var acts = document.createElement("div");
  acts.className = "acts";
  var more = [];
  var refill = item.edit ? typeof evReuse === "function" && evReuse : item.params && typeof stReuse === "function" && stReuse;
  if (refill) {
    var reuse = document.createElement("button");
    reuse.type = "button";
    reuse.className = "reuse";
    reuse.title = "Refill the prompt box with this generation’s prompt, references and settings";
    reuse.innerHTML = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-2.64-6.36M21 3v6h-6"/></svg> Reuse';
    reuse.onclick = function(e) {
      e.stopPropagation();
      refill(item);
    };
    acts.appendChild(reuse);
  }
  if (item.trace_id && item.media_urls && item.media_urls.length && (item.mode === "images" || item.mode === "video")) {
    var share = document.createElement("a");
    share.href = "/community/new?trace=" + encodeURIComponent(item.trace_id);
    share.target = "_blank";
    share.rel = "noopener";
    share.title = "Share this generation, with its prompt and settings, to the Creator Community";
    share.innerHTML = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12v7a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-7M16 6l-4-4-4 4M12 2v13"/></svg> Share';
    more.push(share);
  }
  if (item.trace_id && item.media_urls && item.media_urls.length) {
    var logLink = document.createElement("a");
    logLink.href = "/logs?trace=" + encodeURIComponent(item.trace_id);
    logLink.target = "_blank";
    logLink.rel = "noopener";
    logLink.title = "Open this generation’s request log (request id, hosts tried, cost)";
    logLink.textContent = "Log";
    more.push(logLink);
  }
  if (more.length) acts.appendChild(stCardMenu(more));
  if (acts.firstChild) meta.appendChild(acts);
  el.appendChild(meta);
  if (item.video_id && item.params && item.params.draft) stAddFinalizeBtn(el, item.video_id);
  return el;
}

function stAddFinalizeBtn(itemEl, draftId) {
  var meta = itemEl.querySelector(".meta");
  if (!meta || meta.querySelector(".finalize")) return;
  var b = document.createElement("button");
  b.type = "button";
  b.className = "reuse finalize";
  b.title = "Render the full 1080p version of this draft (billed as a new job)";
  b.textContent = "Render 1080p";
  b.onclick = function(e) {
    e.stopPropagation();
    if (!confirm("Render the 1080p final of this draft? It is billed as a new job at the 1080p rate.")) return;
    b.disabled = true;
    b.textContent = "Rendering…";
    fetch("/studio/api/generate/video", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        draft_id: draftId
      })
    }).then(function(r) {
      return r.json().then(function(d) {
        return {
          ok: r.ok,
          d: d
        };
      });
    }).then(function(res) {
      if (!res.ok) {
        b.disabled = false;
        b.textContent = "Render 1080p";
        alert(res.d.error && res.d.error.message || "Could not finalize this draft.");
        return;
      }
      var genId = "gen-" + Date.now();
      prependGalleryItem({
        mode: "video",
        prompt: "1080p final",
        status: 200,
        ts: (new Date).toISOString(),
        media_urls: [],
        gen_id: genId,
        video_id: res.d.id
      });
      pollVideo(res.d.id);
      b.textContent = "Final rendering";
    }).catch(function() {
      b.disabled = false;
      b.textContent = "Render 1080p";
    });
  };
  meta.appendChild(b);
}

function _updateGalleryItemBy(attr, val, mode, urls, failed, errorMsg) {
  var els = document.querySelectorAll(".studio-item[data-" + attr + '="' + val + '"]');
  Array.prototype.forEach.call(els, function(el) {
    el.querySelector(".thumb").replaceWith(buildThumb({
      mode: mode,
      status: failed ? 500 : 200,
      media_urls: urls,
      error: errorMsg
    }));
  });
  var key = attr === "video-id" ? val : els[0] && els[0].getAttribute("data-trace");
  if (key) stRefreshCards(attr, val, key, failed, errorMsg, 0);
  return els[0] || null;
}

function stRefreshCards(attr, val, key, failed, errorMsg, tries) {
  fetch("/studio/api/history?job=" + encodeURIComponent(key)).then(function(r) {
    return r.json();
  }).then(function(d) {
    var item = (d.items || [])[0];
    if (!item || !(failed ? item.status >= 400 : (item.media_urls || []).length)) throw new Error("not saved yet");
    if (attr === "video-id") item.video_id = val; else item.gen_id = val;
    if (failed && errorMsg) item.error = errorMsg;
    Array.prototype.forEach.call(document.querySelectorAll(".studio-item[data-" + attr + '="' + val + '"]'), function(el) {
      var fresh = buildItemEl(item);
      if (el.hasAttribute("data-saved")) fresh.setAttribute("data-saved", "1");
      el.replaceWith(fresh);
    });
  }).catch(function() {
    if (tries < 5) setTimeout(function() {
      stRefreshCards(attr, val, key, failed, errorMsg, tries + 1);
    }, 2e3);
  });
}

function stCardNote(videoId, text) {
  var thumb = document.querySelector('.studio-item[data-video-id="' + videoId + '"] .thumb');
  if (!thumb) return;
  var note = document.createElement("div");
  note.className = "pending";
  note.textContent = text;
  thumb.innerHTML = "";
  thumb.appendChild(note);
}

function updateGalleryItem(videoId, urls, failed, errorMsg) {
  _updateGalleryItemBy("video-id", videoId, "video", urls, failed, errorMsg);
}

function updateGalleryItemByGenId(genId, mode, urls, failed, errorMsg) {
  return _updateGalleryItemBy("gen-id", genId, mode, urls, failed, errorMsg);
}

function escapeHtml(s) {
  var d = document.createElement("div");
  d.textContent = s;
  return d.innerHTML.replace(/"/g, "&quot;");
}

var ST_PAID_SENT = {};

function stPaidOk(key) {
  var at = ST_PAID_SENT[key];
  if (at && Date.now() - at < 15 * 60 * 1e3 && !confirm("You just submitted this exact request. Generate again and be charged again?")) return false;
  ST_PAID_SENT[key] = Date.now();
  return true;
}
