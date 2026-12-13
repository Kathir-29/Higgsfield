var ST = {
  kind: "video",
  mode: "text_to_video",
  subtab: "text_to_video",
  subtabModes: [ "text_to_video" ],
  catalogs: {},
  refs: [],
  endRef: null,
  model: null,
  provider: null,
  polling: {},
  elements: [],
  elementsLoaded: false,
  voices: [],
  mentionFrom: -1,
  mentionTo: -1,
  flyoutHideTimer: null,
  assetsCreativesLoaded: false,
  assetsCreativesPage: 0,
  assetsUploadsPage: 0,
  driveFolder: null,
  driveFolders: [],
  assetsCreativesQuery: "",
  driveQuery: "",
  assetsElementsPage: 0,
  assetsVoicesPage: 0
};

var ST_PREFS_KEY = "llmr-studio-prefs" + (location.pathname.indexOf("/studio/nsfw") === 0 ? "-nsfw" : "");

function stLoadPrefs() {
  try {
    return JSON.parse(localStorage.getItem(ST_PREFS_KEY)) || {};
  } catch (e) {
    return {};
  }
}

var ST_PREFS = stLoadPrefs();

var ST_IMG_ASPECTS_DEFAULT = [ "21:9", "16:9", "3:2", "4:3", "1:1", "3:4", "2:3", "9:16" ];

var ST_VID_ASPECTS = [ "16:9", "9:16", "1:1", "4:3", "3:4", "21:9" ];

function stFillAspectOptions(kind, ratios) {
  var sel = document.getElementById("stAspect");
  if (!sel) return;
  var want = kind === "image" ? "image" : "video";
  var list = want === "image" ? ratios || ST_IMG_ASPECTS_DEFAULT : ST_VID_ASPECTS;
  var sig = want + "|" + list.join(",");
  if (sel.getAttribute("data-sig") === sig) return;
  var prev = sel.value;
  sel.innerHTML = "";
  if (want === "image") {
    var oa = document.createElement("option");
    oa.value = "auto";
    oa.textContent = "Auto";
    sel.appendChild(oa);
  }
  list.forEach(function(a) {
    var o = document.createElement("option");
    o.value = a;
    o.textContent = a;
    if (want === "video" && a === "21:9") {
      o.id = "stAspect219";
      o.hidden = true;
      o.disabled = true;
    }
    sel.appendChild(o);
  });
  sel.setAttribute("data-sig", sig);
  function offered(v) {
    return !!v && Array.prototype.some.call(sel.options, function(o) {
      return o.value === v && !o.disabled;
    });
  }
  sel.value = want === "image" ? "auto" : "16:9";
  if (offered(ST.aspectWanted)) sel.value = ST.aspectWanted; else if (offered(prev)) sel.value = prev;
}

function stSetAspectIfOffered(v) {
  var sel = document.getElementById("stAspect");
  if (sel && Array.prototype.some.call(sel.options, function(o) {
    return o.value === v && !o.disabled;
  })) sel.value = v;
  ST.aspectWanted = v;
}

function stUpdateAspectOptions() {
  if (ST.kind !== "image") return;
  var r = ST.provider && Array.isArray(ST.provider.ratios) ? ST.provider.ratios : null;
  stFillAspectOptions("image", r);
}

function stKindPrefs() {
  if (ST.kind !== "image" && ST.kind !== "video") return null;
  return ST_PREFS[ST.kind] || (ST_PREFS[ST.kind] = {});
}

function stStorePrefs() {
  try {
    var toStore = JSON.parse(JSON.stringify(ST_PREFS));
    if (toStore.video) delete toStore.video.n;
    localStorage.setItem(ST_PREFS_KEY, JSON.stringify(toStore));
  } catch (e) {}
}

function stRemember(name, value) {
  var p = stKindPrefs();
  if (!p) return;
  p[name] = value;
  stStorePrefs();
}

function stPickModel(group, preferredProvider) {
  stSelectModel(group, preferredProvider);
  var p = stKindPrefs();
  if (!p || !ST.model || !ST.provider) return;
  p.modelKey = ST.model.key;
  p.provider = ST.provider.provider;
  p.modes = p.modes || {};
  p.modes[ST.mode] = {
    modelKey: p.modelKey,
    provider: p.provider
  };
  stStorePrefs();
}

function stRestoreSettings(kind) {
  var p = ST_PREFS[kind] || {};
  ST.aspectWanted = p.aspect || "";
  stFillAspectOptions(kind, null);
  if (p.aspect) stSetAspectIfOffered(p.aspect);
  document.getElementById("stN").value = p.n || "1";
  document.getElementById("stPe").checked = !!p.pe;
  if (kind === "image") {
    ST.imgResWanted = p.imgRes || "";
    ST.imgQualityWanted = p.imgQuality || "";
    ST.imgFormatWanted = p.imgFormat || "";
    ST.imgBgWanted = p.imgBg || "";
  } else {
    ST.durWanted = p.duration ? String(p.duration) : "";
    ST.resWanted = p.resolution || "";
    ST.draftWanted = !!p.draft;
    ST.upscaleWanted = !!p.autoUpscale;
    stSetAudio(document.getElementById("stAudio"), p.audio !== false);
    document.getElementById("stSeed").value = p.seed || "";
  }
}

var MODE_LABELS = {
  text_to_image: "Text to Image",
  reference_to_image: "Reference to Image",
  text_to_video: "Text to Video",
  image_to_video: "Image to Video",
  reference_to_video: "Reference to Video"
};

var SUBTAB_GROUPS = {
  video: [ {
    id: "create",
    label: "Create"
  }, {
    id: "edit",
    label: "Edit"
  }, {
    id: "characters",
    label: "Characters"
  } ]
};

var SUBTABS = {
  video: [ {
    id: "text_to_video",
    group: "create",
    label: "Text to Video",
    type: "create",
    modes: [ "text_to_video" ]
  }, {
    id: "image_to_video",
    group: "create",
    label: "Image to Video",
    type: "create",
    modes: [ "image_to_video" ]
  }, {
    id: "reference_to_video",
    group: "create",
    label: "Reference to Video",
    type: "create",
    modes: [ "reference_to_video" ]
  }, {
    id: "edit_video",
    group: "edit",
    label: "Edit Video",
    type: "tool",
    tool: "editvideo"
  }, {
    id: "extend_video",
    group: "edit",
    label: "Extend Video",
    type: "tool",
    tool: "extendvideo"
  }, {
    id: "reframe_video",
    group: "edit",
    label: "Reframe",
    type: "tool",
    tool: "reframevideo"
  }, {
    id: "upscale_video",
    group: "edit",
    label: "Upscale Video",
    type: "tool",
    tool: "videoenhance"
  }, {
    id: "remix",
    group: "characters",
    label: "Remix",
    type: "tool",
    tool: "remix"
  }, {
    id: "motion_control",
    group: "characters",
    label: "Motion Control",
    type: "tool",
    tool: "act"
  }, {
    id: "language_swap",
    group: "characters",
    label: "Language Swap",
    type: "tool",
    tool: "languageswap"
  }, {
    id: "lip_sync",
    group: "characters",
    label: "Lip Sync",
    type: "tool",
    tool: "lipsync"
  } ],
  image: [ {
    id: "text_to_image",
    label: "Create Image",
    type: "create",
    modes: [ "text_to_image" ]
  }, {
    id: "layers",
    label: "Layers",
    type: "page",
    href: "/studio/layers"
  }, {
    id: "ai_influencer",
    label: "AI Influencer",
    type: "tool",
    tool: "influencer"
  }, {
    id: "face_swap",
    label: "Face Swap",
    type: "tool",
    tool: "faceswapphoto"
  }, {
    id: "upscale_image",
    label: "Upscale Image",
    type: "tool",
    tool: "photoenhance"
  } ]
};

if (location.pathname.indexOf("/studio/nsfw") === 0) SUBTABS.image = SUBTABS.image.filter(function(s) {
  return s.id !== "face_swap" && s.id !== "ai_influencer";
});

var DEFAULT_MODEL = {
  video: {
    key: "minimaxh3",
    slug: "machgen/minimax-h3"
  },
  image: {
    key: "gptimage26flare",
    slug: "atlascloud/gpt-image-2.6-flare"
  }
};

var _stConfirmCb = null;

function stConfirm(message, onConfirm, opts) {
  opts = opts || {};
  document.getElementById("stConfirmTitle").textContent = opts.title || "Are you sure?";
  document.getElementById("stConfirmMsg").textContent = message;
  var okBtn = document.getElementById("stConfirmOkBtn");
  okBtn.textContent = opts.confirmLabel || "Delete";
  _stConfirmCb = onConfirm;
  okBtn.onclick = function() {
    var cb = _stConfirmCb;
    stCloseConfirm();
    if (cb) cb();
  };
  document.getElementById("stConfirmModal").classList.add("open");
}

function stCloseConfirm() {
  document.getElementById("stConfirmModal").classList.remove("open");
  _stConfirmCb = null;
}

var _stNameSubmit = null;

function stAskName(title, initial, okLabel, onSubmit) {
  var input = document.getElementById("stNameInput");
  document.getElementById("stNameTitle").textContent = title;
  document.getElementById("stNameOkBtn").textContent = okLabel;
  input.value = initial || "";
  _stNameSubmit = onSubmit;
  stNameChanged();
  document.getElementById("stNameModal").classList.add("open");
  input.focus();
  input.select();
}

function stNameChanged() {
  document.getElementById("stNameError").style.display = "none";
  document.getElementById("stNameOkBtn").disabled = !document.getElementById("stNameInput").value.trim();
}

function stCloseName() {
  document.getElementById("stNameModal").classList.remove("open");
  document.getElementById("stNameInput").blur();
  _stNameSubmit = null;
}

function stNameKey(e) {
  if (e.key === "Enter" && (e.isComposing || e.keyCode === 229)) e.preventDefault(); else if (e.key === "Escape") stCloseName();
}

function stSubmitName(e) {
  e.preventDefault();
  var ok = document.getElementById("stNameOkBtn"), submit = _stNameSubmit;
  if (!submit || ok.disabled) return;
  ok.disabled = true;
  submit(document.getElementById("stNameInput").value).then(function() {
    if (_stNameSubmit === submit) stCloseName();
  }, function(err) {
    if (_stNameSubmit !== submit) return;
    var line = document.getElementById("stNameError");
    line.textContent = err.message;
    line.style.display = "";
    ok.disabled = false;
  });
}

var _EXTRA_VIEWS = [ "stElementsView", "stPetLipSyncView", "stPhotoEnhanceView", "stFaceSwapPhotoView", "stInfluencerView", "stVideoEnhanceView", "stVoiceStudioView", "stActView", "stEditVideoView", "stExtendVideoView", "stReframeVideoView", "stLanguageSwapView", "stRemixView" ];

function _hideExtraViews() {
  _EXTRA_VIEWS.forEach(function(id) {
    document.getElementById(id).style.display = "none";
  });
}

var _TOOL_VIEW_ID = {
  elements: "stElementsView",
  petlipsync: "stPetLipSyncView",
  avatarvideo: "stPetLipSyncView",
  lipsync: "stPetLipSyncView",
  photoenhance: "stPhotoEnhanceView",
  videoenhance: "stVideoEnhanceView",
  editvideo: "stEditVideoView",
  extendvideo: "stExtendVideoView",
  reframevideo: "stReframeVideoView",
  languageswap: "stLanguageSwapView",
  voicestudio: "stVoiceStudioView",
  act: "stActView",
  remix: "stRemixView",
  faceswapphoto: "stFaceSwapPhotoView",
  influencer: "stInfluencerView"
};

var _TOOL_INIT = {
  elements: function() {
    stSetAssetsTab("creatives");
  },
  petlipsync: function() {
    plsToggleGeneric(false);
  },
  avatarvideo: function() {
    plsToggleGeneric(true);
  },
  lipsync: function() {
    plsToggleGeneric(PLS.genericPreferred !== undefined ? PLS.genericPreferred : true);
    PLS.genericPreferred = undefined;
  },
  voicestudio: function() {
    vstInit();
  },
  act: function() {
    actInit();
  },
  remix: function() {
    rmInit();
  },
  faceswapphoto: function() {
    fspInit();
  },
  influencer: function() {
    aiiInit();
  }
};

var _TOOL_TO_SUBTAB = {
  act: {
    kind: "video",
    subtab: "motion_control"
  },
  remix: {
    kind: "video",
    subtab: "remix"
  },
  editvideo: {
    kind: "video",
    subtab: "edit_video"
  },
  extendvideo: {
    kind: "video",
    subtab: "extend_video"
  },
  reframevideo: {
    kind: "video",
    subtab: "reframe_video"
  },
  videoenhance: {
    kind: "video",
    subtab: "upscale_video"
  },
  videoupscale: {
    kind: "video",
    subtab: "upscale_video"
  },
  languageswap: {
    kind: "video",
    subtab: "language_swap"
  },
  lipsync: {
    kind: "video",
    subtab: "lip_sync"
  },
  petlipsync: {
    kind: "video",
    subtab: "lip_sync",
    generic: false
  },
  avatarvideo: {
    kind: "video",
    subtab: "lip_sync",
    generic: true
  },
  photoenhance: {
    kind: "image",
    subtab: "upscale_image"
  }
};

function _setKindNavActive(kind) {
  document.documentElement.setAttribute("data-st-kind", kind);
  document.documentElement.removeAttribute("data-st-sub");
  if (window.llmrNavKind) llmrNavKind(kind);
  var active = kind === "image" ? "kindImage" : kind === "video" ? "kindVideo" : kind === "voicestudio" ? "kindAudio" : null;
  document.getElementById("studioKindNav").style.display = active ? "" : "none";
  [ "kindImage", "kindVideo", "kindAudio" ].forEach(function(id) {
    document.getElementById(id).className = id === active ? "active" : "";
  });
}

function stSetKind(kind) {
  if (_TOOL_TO_SUBTAB[kind]) {
    var t = _TOOL_TO_SUBTAB[kind];
    if (t.generic !== undefined) PLS.genericPreferred = t.generic;
    stSetSubtab(t.kind, t.subtab);
    return;
  }
  if (kind === "image" || kind === "video") {
    stSetSubtab(kind, SUBTABS[kind][0].id);
    return;
  }
  _setKindNavActive(kind);
  document.getElementById("studioSubtabRow").style.display = "none";
  document.getElementById("studioGroupRow").style.display = "none";
  document.getElementById("stGenView").style.display = "none";
  _hideExtraViews();
  document.getElementById(_TOOL_VIEW_ID[kind]).style.display = "block";
  if (_TOOL_INIT[kind]) _TOOL_INIT[kind](kind);
}

function renderSubtabRow(kind) {
  var row = document.getElementById("studioSubtabRow"), groupRow = document.getElementById("studioGroupRow");
  var groups = SUBTAB_GROUPS[kind], cur = SUBTABS[kind].filter(function(s) {
    return s.id === ST.subtab;
  })[0];
  var activeGroup = groups && cur ? cur.group : null;
  if (groups) {
    groupRow.innerHTML = groups.map(function(g) {
      var items = SUBTABS[kind].map(function(s, i) {
        return {
          s: s,
          i: i
        };
      }).filter(function(x) {
        return x.s.group === g.id;
      });
      return '<div class="sg-group' + (g.id === activeGroup ? " active" : "") + '"><div class="sg-label">' + g.label + '</div><div class="sg-tabs">' + items.map(function(x) {
        return '<button data-i="' + x.i + '" class="' + (x.s.id === ST.subtab ? "active" : "") + '">' + x.s.label + "</button>";
      }).join("") + "</div></div>";
    }).join("");
    Array.prototype.forEach.call(groupRow.querySelectorAll(".sg-tabs button"), function(b) {
      b.onclick = function() {
        stSetSubtab(kind, SUBTABS[kind][Number(b.getAttribute("data-i"))].id);
      };
    });
    groupRow.style.display = "";
    row.innerHTML = "";
    row.style.display = "none";
    return;
  } else {
    groupRow.innerHTML = "";
    groupRow.style.display = "none";
  }
  if (kind === "image") {
    var card = document.querySelector("#stGenView .studio-card");
    if (cur && cur.type === "create") card.insertBefore(row, card.firstChild); else groupRow.parentNode.insertBefore(row, groupRow.nextSibling);
  }
  var tabs = SUBTABS[kind].map(function(s, i) {
    return {
      s: s,
      i: i
    };
  });
  row.innerHTML = tabs.map(function(x) {
    return '<button data-i="' + x.i + '" class="' + (x.s.id === ST.subtab ? "active" : "") + '">' + x.s.label + "</button>";
  }).join("");
  Array.prototype.forEach.call(row.querySelectorAll("button"), function(el) {
    el.onclick = function() {
      var s = SUBTABS[kind][Number(el.getAttribute("data-i"))];
      if (s.href) {
        location.href = s.href;
        return;
      }
      stSetSubtab(kind, s.id);
    };
  });
}

function stSetSubtab(kind, subtabId, hub) {
  ST.kind = kind;
  ST.subtab = subtabId;
  ST.hub = !!hub;
  _setKindNavActive(kind);
  document.documentElement.setAttribute("data-st-sub", subtabId);
  stRenderVTabs();
  document.getElementById("studioSubtabRow").style.display = "";
  renderSubtabRow(kind);
  var sub = SUBTABS[kind].filter(function(s) {
    return s.id === subtabId;
  })[0];
  _hideExtraViews();
  if (sub.type === "create") {
    document.getElementById("stGenView").style.display = "";
    ST.mode = sub.modes[0];
    ST.subtabModes = sub.modes;
    document.getElementById("stNWrap").style.display = kind === "image" || kind === "video" ? "" : "none";
    document.getElementById("stDuration").style.display = kind === "video" ? "" : "none";
    document.getElementById("stResolution").style.display = kind === "video" ? "" : "none";
    stRestoreSettings(kind);
    loadCatalog(kind, function() {
      stApplyMode();
    });
  } else {
    document.getElementById("stGenView").style.display = "none";
    document.getElementById(_TOOL_VIEW_ID[sub.tool]).style.display = "block";
    if (_TOOL_INIT[sub.tool]) _TOOL_INIT[sub.tool](sub.tool);
    ST_TOOL_PAGE[_TOOL_VIEW_ID[sub.tool]] = 0;
    stLoadToolGallery(_TOOL_VIEW_ID[sub.tool]);
  }
}

function stSetAssetsTab(tab) {
  stCloseMenu();
  document.getElementById("assetsTabCreatives").className = tab === "creatives" ? "active" : "";
  document.getElementById("assetsTabUploads").className = tab === "uploads" ? "active" : "";
  document.getElementById("assetsTabElements").className = tab === "elements" ? "active" : "";
  document.getElementById("assetsTabVoices").className = tab === "voices" ? "active" : "";
  document.getElementById("assetsCreativesView").style.display = tab === "creatives" ? "" : "none";
  document.getElementById("assetsUploadsView").style.display = tab === "uploads" ? "" : "none";
  document.getElementById("assetsElementsSubView").style.display = tab === "elements" ? "" : "none";
  document.getElementById("assetsVoicesSubView").style.display = tab === "voices" ? "" : "none";
  if (tab === "creatives" && !ST.assetsCreativesLoaded) {
    ST.assetsCreativesLoaded = true;
    loadAssetsCreatives();
  }
  if (tab === "uploads") loadAssetsUploads();
  if (tab === "elements") {
    stLoadElements();
  }
  if (tab === "voices") {
    stLoadVoices(renderVoicesGallery);
  }
}

var ASSETS_PAGE_SIZE = 15;

var _stSearchTimers = {};

function stAssetsSearch(input, apply, event) {
  if (event && event.isComposing) return;
  clearTimeout(_stSearchTimers[input.id]);
  _stSearchTimers[input.id] = setTimeout(function() {
    apply(input.value.trim());
  }, 300);
}

function stSearchCreatives(query) {
  if (query === ST.assetsCreativesQuery) return;
  ST.assetsCreativesQuery = query;
  ST.assetsCreativesPage = 0;
  loadAssetsCreatives();
}

function stChangeCreativesPage(delta) {
  ST.assetsCreativesPage = Math.max(0, ST.assetsCreativesPage + delta);
  loadAssetsCreatives();
}

function loadAssetsCreatives() {
  var offset = ST.assetsCreativesPage * ASSETS_PAGE_SIZE;
  var query = ST.assetsCreativesQuery;
  var load = ST.creativesLoad = (ST.creativesLoad || 0) + 1;
  fetch("/studio/api/history?limit=" + (ASSETS_PAGE_SIZE + 1) + "&offset=" + offset + (query ? "&q=" + encodeURIComponent(query) : "")).then(function(r) {
    return r.json();
  }).then(function(d) {
    if (load !== ST.creativesLoad) return;
    var items = d.items || [];
    var hasNext = items.length > ASSETS_PAGE_SIZE;
    items = items.slice(0, ASSETS_PAGE_SIZE);
    var gallery = document.getElementById("assetsCreativesGallery");
    gallery.innerHTML = "";
    var none = items.length === 0 && ST.assetsCreativesPage === 0;
    document.getElementById("assetsCreativesEmpty").style.display = none && !query ? "block" : "none";
    document.getElementById("assetsCreativesNoMatch").style.display = none && query ? "block" : "none";
    items.forEach(function(item) {
      gallery.appendChild(buildItemEl(item));
    });
    var pager = document.getElementById("assetsCreativesPager");
    pager.style.display = ST.assetsCreativesPage > 0 || hasNext ? "flex" : "none";
    document.getElementById("assetsCreativesPrevBtn").disabled = ST.assetsCreativesPage === 0;
    document.getElementById("assetsCreativesNextBtn").disabled = !hasNext;
    document.getElementById("assetsCreativesPageLbl").textContent = "Page {n}".replace("{n}", ST.assetsCreativesPage + 1);
  });
}

function stChangeUploadsPage(delta) {
  ST.assetsUploadsPage = Math.max(0, ST.assetsUploadsPage + delta);
  loadAssetsUploads();
}

function stDriveEl(tag, cls, text) {
  var el = document.createElement(tag);
  if (cls) el.className = cls;
  if (text !== undefined) el.textContent = text;
  return el;
}

function stDriveFind(id) {
  return ST.driveFolders.filter(function(f) {
    return f.id === id;
  })[0];
}

function stDrivePath(id) {
  var path = [], f = stDriveFind(id);
  while (f && path.indexOf(f) < 0) {
    path.unshift(f);
    f = stDriveFind(f.parent_id);
  }
  return path;
}

function stDriveMsg(text) {
  document.getElementById("driveMsg").textContent = text || "";
}

function stDriveCall(method, url, body) {
  var opts = {
    method: method
  };
  if (body) {
    opts.headers = {
      "Content-Type": "application/json"
    };
    opts.body = JSON.stringify(body);
  }
  return fetch(url, opts).then(function(r) {
    return r.json().then(function(d) {
      if (!r.ok || d.error) throw new Error(d.error && d.error.message || "HTTP " + r.status);
      return d;
    });
  });
}

function stDriveChange(method, url, body) {
  stDriveMsg("");
  return stDriveCall(method, url, body).catch(function(e) {
    stDriveMsg(e.message);
  }).then(function() {
    loadAssetsUploads();
  });
}

function stDriveClearSearch() {
  clearTimeout(_stSearchTimers.driveSearch);
  document.getElementById("driveSearch").value = "";
  ST.driveQuery = "";
}

function stSearchDrive(query) {
  if (query === ST.driveQuery) return;
  ST.driveQuery = query;
  ST.assetsUploadsPage = 0;
  stDriveMsg("");
  loadAssetsUploads();
}

function stHasWords(text, query) {
  text = text.toLowerCase();
  return query.toLowerCase().split(/\s+/).every(function(word) {
    return text.indexOf(word) !== -1;
  });
}

function stDriveOpen(id) {
  stDriveClearSearch();
  ST.driveFolder = id;
  ST.assetsUploadsPage = 0;
  stDriveMsg("");
  loadAssetsUploads();
}

function stDriveSaveName(method, url, body) {
  stDriveMsg("");
  return stDriveCall(method, url, body).then(function() {
    loadAssetsUploads();
  });
}

function stDriveNewFolder() {
  stSearchDrive("");
  stDriveClearSearch();
  var parent = ST.driveFolder;
  stAskName("New folder", "", "Create", function(name) {
    return stDriveSaveName("POST", "/studio/api/folders", {
      name: name,
      parent_id: parent
    });
  });
}

var _stMenu = null;

function stCloseMenu(refocus) {
  var m = _stMenu;
  if (!m) return;
  _stMenu = null;
  m.el.remove();
  m.anchor.setAttribute("aria-expanded", "false");
  document.removeEventListener("pointerdown", m.outside, true);
  window.removeEventListener("scroll", m.moved, true);
  window.removeEventListener("resize", m.moved);
  if (refocus) m.anchor.focus();
}

function stOpenMenu(anchor, items) {
  var again = _stMenu && _stMenu.anchor === anchor;
  stCloseMenu();
  if (again) return;
  var el = stDriveEl("div", "st-menu");
  el.setAttribute("role", "menu");
  items.forEach(function(item) {
    if (item.line) {
      el.appendChild(stDriveEl("div", "line"));
      return;
    }
    if (item.heading) {
      el.appendChild(stDriveEl("div", "heading", item.heading));
      return;
    }
    var b = stDriveEl("button", item.danger ? "danger" : "", item.label);
    b.type = "button";
    b.title = item.label;
    b.setAttribute("role", "menuitem");
    b.onclick = function(e) {
      e.stopPropagation();
      stCloseMenu(true);
      item.run();
    };
    el.appendChild(b);
  });
  el.onclick = function(e) {
    e.stopPropagation();
  };
  el.onkeydown = function(e) {
    var all = Array.prototype.slice.call(el.querySelectorAll("button")), at = all.indexOf(document.activeElement), to = null;
    if (e.key === "ArrowDown") to = (at + 1) % all.length; else if (e.key === "ArrowUp") to = (at - 1 + all.length) % all.length; else if (e.key === "Home") to = 0; else if (e.key === "End") to = all.length - 1; else if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      stCloseMenu(true);
    } else if (e.key === "Tab") stCloseMenu(true);
    if (to !== null) {
      e.preventDefault();
      all[to].focus();
    }
  };
  document.body.appendChild(el);
  var at = anchor.getBoundingClientRect(), gap = 6, edge = 8;
  var below = window.innerHeight - at.bottom - gap - edge, above = at.top - gap - edge;
  var up = el.offsetHeight > below && above > below;
  el.style.maxHeight = Math.max(120, Math.min(320, up ? above : below)) + "px";
  el.style.top = (up ? at.top - gap - el.offsetHeight : at.bottom + gap) + "px";
  var left = at.left;
  if (anchor.classList.contains("drive-more")) {
    var dots = document.createRange();
    dots.selectNodeContents(anchor);
    left = dots.getBoundingClientRect().left;
  }
  el.style.left = Math.max(edge, Math.min(left, window.innerWidth - el.offsetWidth - edge)) + "px";
  anchor.setAttribute("aria-expanded", "true");
  _stMenu = {
    el: el,
    anchor: anchor,
    outside: function(e) {
      if (!el.contains(e.target) && !anchor.contains(e.target)) stCloseMenu();
    },
    moved: function(e) {
      if (e.target !== el) stCloseMenu();
    }
  };
  document.addEventListener("pointerdown", _stMenu.outside, true);
  window.addEventListener("scroll", _stMenu.moved, true);
  window.addEventListener("resize", _stMenu.moved);
  var first = el.querySelector("button");
  if (first) first.focus({
    preventScroll: true
  });
}

function stDriveMenuButton(cls, text, label, items) {
  var b = stDriveEl("button", cls, text);
  b.type = "button";
  b.setAttribute("aria-haspopup", "menu");
  b.setAttribute("aria-expanded", "false");
  b.setAttribute("aria-label", label);
  b.title = label;
  b.onclick = function(e) {
    e.stopPropagation();
    stOpenMenu(b, items());
  };
  return b;
}

function stDriveMoveItems(from, skip, onMove) {
  var targets = [ {
    id: null,
    label: "My Drive"
  } ].concat(ST.driveFolders.filter(function(f) {
    return !skip || !stDrivePath(f.id).some(function(p) {
      return p.id === skip;
    });
  }).map(function(f) {
    return {
      id: f.id,
      label: stDrivePath(f.id).map(function(p) {
        return p.name;
      }).join(" / ")
    };
  }).sort(function(a, b) {
    return a.label.localeCompare(b.label, undefined, {
      numeric: true
    });
  })).filter(function(t) {
    return t.id !== from;
  });
  if (!targets.length) return [];
  return [ {
    heading: "Move to"
  } ].concat(targets.map(function(t) {
    return {
      label: t.label,
      run: function() {
        onMove(t.id);
      }
    };
  }));
}

function stDriveFolderCard(folder) {
  var card = stDriveEl("div", "drive-folder"), open = stDriveEl("button", "open");
  open.type = "button";
  open.title = folder.name;
  open.onclick = function() {
    stDriveOpen(folder.id);
  };
  var count = folder.uploads + ST.driveFolders.filter(function(f) {
    return f.parent_id === folder.id;
  }).length;
  open.appendChild(stDriveEl("span", "name", "📁 " + folder.name));
  open.appendChild(stDriveEl("span", "count", "Items: {n}".replace("{n}", count)));
  var url = "/studio/api/folders/" + encodeURIComponent(folder.id);
  var more = stDriveMenuButton("drive-more", "⋯", "Folder actions", function() {
    var move = stDriveMoveItems(folder.parent_id, folder.id, function(target) {
      stDriveChange("PATCH", url, {
        parent_id: target
      });
    });
    return [ {
      label: "Rename",
      run: function() {
        stAskName("Rename folder", folder.name, "Save", function(name) {
          return stDriveSaveName("PATCH", url, {
            name: name
          });
        });
      }
    } ].concat(move.length ? [ {
      line: true
    } ].concat(move) : [], [ {
      line: true
    }, {
      label: "Delete",
      danger: true,
      run: function() {
        stConfirm("Delete the folder “{name}”? No files are deleted. What's inside moves up one level.".replace("{name}", function() {
          return folder.name;
        }), function() {
          stDriveChange("DELETE", url);
        }, {
          title: "Delete folder",
          confirmLabel: "Delete"
        });
      }
    } ]);
  });
  card.appendChild(open);
  card.appendChild(more);
  return card;
}

function stDriveUpload(input) {
  var files = Array.prototype.slice.call(input.files), folder = ST.driveFolder, failed = [];
  input.value = "";
  if (!files.length) return;
  stDriveClearSearch();
  var btn = document.getElementById("driveUploadBtn");
  btn.disabled = true;
  files.reduce(function(chain, file, i) {
    return chain.then(function() {
      stDriveMsg("Uploading {i}/{n}…".replace("{i}", i + 1).replace("{n}", files.length));
      var fd = new FormData;
      fd.append("file", file);
      fd.append("drive", "1");
      if (folder) fd.append("folder_id", folder);
      return fetch("/studio/api/uploads", {
        method: "POST",
        body: fd
      }).then(function(r) {
        return r.json().then(function(d) {
          if (!r.ok || d.error) throw new Error(d.error && d.error.message || "HTTP " + r.status);
        });
      }).catch(function(e) {
        failed.push(file.name + ": " + e.message);
      });
    });
  }, Promise.resolve()).then(function() {
    btn.disabled = false;
    stDriveMsg(failed.join(" · "));
    loadAssetsUploads();
  });
}

function loadAssetsUploads() {
  var load = ST.driveLoad = (ST.driveLoad || 0) + 1;
  stDriveCall("GET", "/studio/api/folders").then(function(reply) {
    ST.driveFolders = reply.folders;
    if (ST.driveFolder && !stDriveFind(ST.driveFolder)) {
      ST.driveFolder = null;
      ST.assetsUploadsPage = 0;
    }
    var offset = ST.assetsUploadsPage * ASSETS_PAGE_SIZE;
    var query = ST.driveQuery;
    var where = query ? "drive=true&q=" + encodeURIComponent(query) : "folder=" + encodeURIComponent(ST.driveFolder || "root");
    return stDriveCall("GET", "/studio/api/uploads?" + where + "&limit=" + (ASSETS_PAGE_SIZE + 1) + "&offset=" + offset).then(function(d) {
      d.query = query;
      return d;
    });
  }).then(function(d) {
    if (load === ST.driveLoad) stDriveDraw(d);
  }).catch(function(e) {
    if (load === ST.driveLoad) stDriveMsg(e.message);
  });
}

function stDriveDraw(d) {
  stCloseMenu();
  var items = d.items || [];
  var hasNext = items.length > ASSETS_PAGE_SIZE;
  items = items.slice(0, ASSETS_PAGE_SIZE);
  if (!items.length && ST.assetsUploadsPage > 0) {
    ST.assetsUploadsPage--;
    loadAssetsUploads();
    return;
  }
  var crumbs = document.getElementById("driveCrumbs");
  crumbs.innerHTML = "";
  var query = d.query;
  if (ST.driveFolder && !query) {
    [ {
      id: null,
      name: "My Drive"
    } ].concat(stDrivePath(ST.driveFolder)).forEach(function(f, i) {
      if (i) crumbs.appendChild(stDriveEl("span", "", "›"));
      var b = stDriveEl("button", f.id === ST.driveFolder ? "on" : "", f.name);
      b.type = "button";
      b.onclick = function() {
        stDriveOpen(f.id);
      };
      crumbs.appendChild(b);
    });
  }
  var inside = ST.driveFolders.filter(function(f) {
    return query ? stHasWords(f.name, query) : f.parent_id === ST.driveFolder;
  }).sort(function(a, b) {
    return a.name.localeCompare(b.name, undefined, {
      numeric: true
    });
  });
  var grid = document.getElementById("driveFolders");
  grid.innerHTML = "";
  if (ST.assetsUploadsPage === 0) inside.forEach(function(f) {
    grid.appendChild(stDriveFolderCard(f));
  });
  var gallery = document.getElementById("assetsUploadsGallery");
  gallery.innerHTML = "";
  var empty = !items.length && !inside.length;
  document.getElementById("assetsUploadsEmpty").style.display = empty && !query && !ST.driveFolder ? "block" : "none";
  document.getElementById("driveFolderEmpty").style.display = empty && !query && ST.driveFolder ? "block" : "none";
  document.getElementById("driveNoMatch").style.display = empty && query ? "block" : "none";
  items.forEach(function(u) {
    var itemEl = buildItemEl({
      media_urls: [ u.url ],
      mode: u.media_type,
      prompt: u.filename || "",
      ts: u.ts,
      status: 200
    });
    itemEl.style.position = "relative";
    var delBtn = document.createElement("button");
    delBtn.className = "btn btn-sm";
    delBtn.textContent = "×";
    delBtn.title = "Delete to free up space";
    delBtn.style.cssText = "position:absolute;top:6px;right:6px;z-index:2;padding:0 8px;line-height:22px";
    delBtn.onclick = function(e) {
      e.stopPropagation();
      stConfirm("Delete this upload? This cannot be undone.", function() {
        stDriveChange("DELETE", "/studio/api/uploads/" + u.id);
      }, {
        title: "Delete upload?",
        confirmLabel: "Delete"
      });
    };
    itemEl.appendChild(delBtn);
    if (query) {
      var path = u.folder_id ? stDrivePath(u.folder_id).map(function(f) {
        return f.name;
      }).join(" / ") : "My Drive";
      var place = stDriveEl("button", "drive-place", "📁 " + path);
      place.type = "button";
      place.title = path;
      place.onclick = function(e) {
        e.stopPropagation();
        stDriveOpen(u.folder_id || null);
      };
      (itemEl.querySelector(".meta") || itemEl).appendChild(place);
    }
    if (ST.driveFolders.length) {
      var move = stDriveMenuButton("drive-move", "Move to… ▾", "Move to", function() {
        return stDriveMoveItems(u.folder_id, null, function(target) {
          stDriveChange("PATCH", "/studio/api/uploads/" + u.id, {
            folder_id: target
          });
        });
      });
      (itemEl.querySelector(".meta") || itemEl).appendChild(move);
    }
    gallery.appendChild(itemEl);
  });
  if (d.usage) {
    var lbl = document.getElementById("assetsStorageLbl");
    if (lbl) lbl.textContent = "Storage: {used} / {quota} GB used".replace("{used}", (d.usage.used_bytes / 1073741824).toFixed(2)).replace("{quota}", (d.usage.quota_bytes / 1073741824).toFixed(0));
  }
  var pager = document.getElementById("assetsUploadsPager");
  pager.style.display = ST.assetsUploadsPage > 0 || hasNext ? "flex" : "none";
  document.getElementById("assetsUploadsPrevBtn").disabled = ST.assetsUploadsPage === 0;
  document.getElementById("assetsUploadsNextBtn").disabled = !hasNext;
  document.getElementById("assetsUploadsPageLbl").textContent = "Page {n}".replace("{n}", ST.assetsUploadsPage + 1);
}

function loadCatalog(kind, cb) {
  if (ST.catalogs[kind]) {
    cb();
    return;
  }
  var nsfwQS = location.pathname.indexOf("/studio/nsfw") === 0 ? "&nsfw=1" : "";
  fetch("/studio/api/catalog?local=1&kind=" + kind + nsfwQS).then(function(r) {
    return r.json();
  }).then(function(d) {
    ST.catalogs[kind] = d.models || [];
    cb();
  }).catch(function() {
    stShowErr("Could not load models — refresh to try again.");
  });
}

function modelsForMode() {
  return (ST.catalogs[ST.kind] || []).map(function(g) {
    var providers = g.providers.filter(function(p) {
      return p.modes.indexOf(ST.mode) !== -1;
    });
    var seenHost = {};
    providers = providers.filter(function(p) {
      if (seenHost[p.provider]) return false;
      seenHost[p.provider] = true;
      return true;
    });
    return providers.length ? {
      key: g.key,
      label: g.label,
      search_alias: g.search_alias,
      creator: g.creator,
      nsfw: g.nsfw,
      providers: providers
    } : null;
  }).filter(Boolean);
}

function stApplyMode() {
  if (typeof mpClose === "function") mpClose();
  if (!stMentionAllowed()) stCloseMentionPop();
  var refCapable = ST.kind === "image" || ST.mode.indexOf("reference") === 0 || ST.mode === "image_to_video";
  document.getElementById("stRefs").style.display = refCapable && ST.kind !== "video" ? "flex" : "none";
  document.getElementById("stElementsBtn").style.display = refCapable ? "" : "none";
  var isV = ST.kind === "video";
  document.getElementById("stTextOnly").style.display = "none";
  stSyncTiles();
  document.getElementById(ST.kind === "image" ? "stPlusAt" : "stStartSlot").prepend(document.getElementById("stAddRefWrap"));
  stSelectModeModel();
  clearRefs();
  clearEndRef();
  if (ST.pendingReuse) {
    var rp = ST.pendingReuse;
    ST.pendingReuse = null;
    stApplyReuse(rp);
  }
  if (ST.afterApply) {
    var af = ST.afterApply;
    ST.afterApply = null;
    af();
  }
}

function stSelectModeModel() {
  var models = modelsForMode();
  var def = DEFAULT_MODEL[ST.kind];
  var prefs = ST_PREFS[ST.kind] || {};
  var saved = null, pick = null;
  [ prefs, (prefs.modes || {})[ST.mode] ].forEach(function(c) {
    var m = !saved && c && models.find(function(x) {
      return x.key === c.modelKey;
    });
    if (m) {
      saved = m;
      pick = c;
    }
  });
  var sameModel = ST.model && models.find(function(m) {
    return m.key === ST.model.key;
  });
  var chosen = saved || sameModel || def && models.find(function(m) {
    return m.key === def.key;
  }) || models[0];
  var hostName = pick && pick.provider || chosen === sameModel && ST.provider && ST.provider.provider;
  var preferredProvider = hostName && chosen && chosen.providers.find(function(p) {
    return p.provider === hostName;
  }) || def;
  stSelectModel(chosen, preferredProvider);
}

function stSetImageRefMode(mode) {
  if (ST.mode === mode) return;
  var was = ST.model;
  ST.mode = mode;
  stClearErr();
  stSelectModeModel();
  if (was && ST.model && !modelsForMode().some(function(m) {
    return m.key === was.key;
  })) stShowErr("{from} can't use reference images, so {to} was selected.".replace("{from}", was.label).replace("{to}", ST.model.label));
}

function stSelectModel(group, preferredProvider) {
  if (!group) {
    ST.model = null;
    ST.provider = null;
    document.getElementById("stModelLbl").textContent = "—";
    stUpdateFrameSlots();
    stUpdateResolutionOptions();
    stUpdateDurationOptions();
    stUpdateAspectOptions();
    stUpdateEstimate();
    return;
  }
  ST.model = group;
  var provider = preferredProvider && group.providers.find(function(p) {
    return p.slug === preferredProvider.slug;
  }) || group.providers[0];
  ST.provider = provider;
  var lbl = group.label + (group.providers.length > 1 ? " · " + provider.provider : "");
  document.getElementById("stModelLbl").textContent = lbl;
  stRenderMHero();
  stUpdateFrameSlots();
  stUpdateResolutionOptions();
  stUpdateDurationOptions();
  stUpdateAspectOptions();
  stUpdateEstimate();
}

var ST_DEFAULT_DURS = [ 4, 6, 8, 10, 12, 15, 20, 30 ];

function stUpdateDurationOptions() {
  var sel = document.getElementById("stDuration");
  if (!sel || ST.kind !== "video") return;
  var p = ST.provider || {};
  var opts = p.durations && p.durations.length ? p.durations.slice() : ST_DEFAULT_DURS.slice();
  var note = document.getElementById("stDurCapNote");
  var refSecs = ST.mode === "reference_to_video" && p.ref_max_total_secs ? stRefVideoSecsTotal() : 0;
  var cap = null;
  if (refSecs > 0) {
    cap = Math.floor(p.ref_max_total_secs - refSecs + 1e-9);
    var fit = opts.filter(function(d) {
      return d <= cap;
    });
    opts = fit.length ? fit : opts.slice(0, 1);
  }
  var autoOk = !!p.auto_duration && !stHasRefVideo() && !stSeedOptState().draft;
  var auto = autoOk && (ST.durWanted || sel.value) === "auto";
  var w = parseFloat(ST.durWanted || sel.value);
  var keep = opts.filter(function(d) {
    return d <= w;
  }).pop();
  if (keep === undefined) keep = opts[0];
  if (isNaN(w)) keep = opts.indexOf(8) !== -1 ? 8 : opts[0];
  sel.innerHTML = (autoOk ? '<option value="auto"' + (auto ? " selected" : "") + ">Auto</option>" : "") + opts.map(function(d) {
    return '<option value="' + d + '"' + (!auto && d === keep ? " selected" : "") + ">" + d + "s</option>";
  }).join("");
  if (note) {
    if (cap !== null) {
      note.style.display = "inline";
      note.textContent = "Reference clip is {ref}s — new clip up to {cap}s ({total}s total)".replace("{ref}", refSecs.toFixed(1)).replace("{cap}", cap).replace("{total}", p.ref_max_total_secs);
    } else {
      note.style.display = "none";
    }
  }
}

function stFillImgSelect(id, opts, wanted, def, labels) {
  var sel = document.getElementById(id);
  if (!sel) return;
  var wrap = sel.parentNode;
  if (ST.kind !== "image" || !opts || opts.length < 2) {
    sel.style.display = "none";
    wrap.style.display = "none";
    sel.innerHTML = "";
    return;
  }
  var keep = opts.indexOf(wanted) !== -1 ? wanted : def;
  sel.innerHTML = opts.map(function(r) {
    return '<option value="' + r + '"' + (r === keep ? " selected" : "") + ">" + (labels && labels[r] || r) + "</option>";
  }).join("");
  sel.style.display = "";
  wrap.style.display = "";
}

function stUpdateImageQualityOptions() {
  var p = ST.provider || {};
  var tiers = p.img_tiers || [], quals = p.img_qualities || [];
  stFillImgSelect("stImgRes", tiers, ST.imgResWanted, tiers[0]);
  stFillImgSelect("stImgQuality", quals, ST.imgQualityWanted, quals.indexOf("medium") !== -1 ? "medium" : quals[0], {
    low: "Low",
    medium: "Medium",
    high: "High"
  });
  var fmts = p.img_format_text_only && ST.mode === "reference_to_image" ? [] : p.img_formats || [];
  var bgs = p.img_backgrounds || [];
  stFillImgSelect("stImgFormat", fmts, ST.imgFormatWanted, fmts[0], {
    auto: "Auto",
    png: "PNG",
    jpeg: "JPEG",
    webp: "WEBP"
  });
  stFillImgSelect("stImgBg", bgs, ST.imgBgWanted, bgs[0], {
    auto: "Auto",
    opaque: "Opaque",
    transparent: "Transparent"
  });
  stSyncAlphaFormat();
}

function stSyncAlphaFormat() {
  var fmt = document.getElementById("stImgFormat"), bg = document.getElementById("stImgBg");
  if (!fmt || !bg) return;
  var alpha = bg.value === "transparent";
  Array.prototype.forEach.call(fmt.options, function(o) {
    o.disabled = alpha && o.value === "jpeg";
  });
  if (alpha && fmt.value === "jpeg") fmt.value = "png";
}

function stImgOutputFields() {
  var out = {};
  var fmt = document.getElementById("stImgFormat"), bg = document.getElementById("stImgBg");
  var b = bg && bg.style.display !== "none" ? bg.value : "";
  if (b && b !== "auto") out.background = b;
  if (fmt && fmt.style.display !== "none" && fmt.value && fmt.value !== "auto" && (fmt.selectedIndex > 0 || out.background === "transparent")) out.output_format = fmt.value;
  return out;
}

function stUpdateResolutionOptions() {
  stUpdateImageQualityOptions();
  var sel = document.getElementById("stResolution");
  if (!sel) return;
  var opts = ST.kind === "video" && ST.provider ? ST.provider.resolutions || [] : [];
  if (!opts.length) {
    sel.style.display = "none";
    sel.innerHTML = "";
    return;
  }
  var def = ST.provider.default_resolution;
  var prev = sel.disabled ? sel.value : ST.resWanted || sel.value;
  var keep = opts.indexOf(prev) !== -1 ? prev : opts.indexOf(def) !== -1 ? def : opts[0];
  sel.innerHTML = opts.map(function(r) {
    return '<option value="' + r + '"' + (r === keep ? " selected" : "") + ">" + r + "</option>";
  }).join("");
  sel.style.display = "";
}

function stToggleDD() {
  var dd = document.getElementById("stModelDD");
  var willOpen = !dd.classList.contains("open");
  dd.classList.remove("open");
  stHideFlyout();
  if (!willOpen) return;
  dd.classList.add("open");
  stRenderDDList("");
  dd.querySelector("input").value = "";
  dd.querySelector("input").focus();
  if (document.documentElement.getAttribute("data-st-kind") === "video" && window.innerWidth > 980) {
    var card = document.querySelector("#stGenView .studio-card"), cr = card.getBoundingClientRect();
    var top = Math.max(72, cr.top);
    dd.style.position = "fixed";
    dd.style.left = cr.right + 10 + "px";
    dd.style.top = top + "px";
    dd.style.bottom = "auto";
    dd.style.maxHeight = "calc(100vh - " + (top + 16) + "px)";
  } else {
    dd.style.position = dd.style.left = dd.style.top = dd.style.bottom = dd.style.maxHeight = "";
    dd.scrollIntoView({
      block: "nearest",
      behavior: "smooth"
    });
  }
}

document.addEventListener("click", function(e) {
  if (!e.target.closest(".studio-pick")) {
    document.getElementById("stModelDD").classList.remove("open");
    stHideFlyout();
  }
  if (!e.target.closest("#stPrompt, #stPromptRich, #stAtBtn") && !e.target.closest("#stMentionPop")) {
    stCloseMentionPop();
  }
});

function stModelIcon(it) {
  var name = it.creator || it.label || "?";
  var h = 0;
  for (var i = 0; i < name.length; i++) {
    h = (h * 31 + name.charCodeAt(i)) % 360;
  }
  var ch = (name.replace(/[^A-Za-z0-9]/g, "").charAt(0) || "?").toUpperCase();
  return '<div class="studio-dd-ico" style="background:hsla(' + h + ",55%,50%,.16);color:hsl(" + h + ',65%,55%)">' + ch + "</div>";
}

function stResRank(r) {
  var m = /(\d+)\s*p/i.exec(r);
  if (m) return parseInt(m[1], 10);
  m = /(\d+)\s*k/i.exec(r);
  if (m) return parseInt(m[1], 10) * 540;
  return 0;
}

function stHasLocalHost(it) {
  return it.providers.some(function(p) {
    return p.slug.indexOf("local/") === 0;
  });
}

function stModelChips(it) {
  var chips = [];
  var best = null;
  it.providers.forEach(function(p) {
    (p.resolutions || []).forEach(function(r) {
      if (!best || stResRank(r) > stResRank(best)) best = r;
    });
  });
  var icoRes = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 3h12l4 6-10 12L2 9z"/></svg>';
  var icoLen = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>';
  if (best) chips.push('<span class="studio-dd-chip" title="Highest resolution">' + icoRes + escapeHtml(best) + "</span>");
  var lo = null, hi = null;
  it.providers.forEach(function(p) {
    (p.durations || []).forEach(function(d) {
      if (lo === null || d < lo) lo = d;
      if (hi === null || d > hi) hi = d;
    });
  });
  if (lo !== null) chips.push('<span class="studio-dd-chip" title="Clip length">' + icoLen + (lo === hi ? lo + "s" : lo + "s–" + hi + "s") + "</span>");
  var n = it.providers.length;
  if (stHasLocalHost(it)) chips.push('<span class="studio-dd-chip">Local</span>');
  chips.push('<span class="studio-dd-chip">' + (n > 1 ? "{n} hosts" : "{n} host").replace("{n}", n) + "</span>");
  if (it.nsfw) chips.push('<span class="studio-dd-chip nsfw">NSFW</span>');
  return chips.join("");
}

function stRenderDDList(q) {
  q = (q || "").toLowerCase();
  var listEl = document.getElementById("stModelList");
  var items = modelsForMode();
  var filtered = items.filter(function(it) {
    return (it.label + " " + (it.search_alias || "")).toLowerCase().indexOf(q) !== -1 || q === "local" && stHasLocalHost(it);
  });
  stHideFlyout();
  if (!filtered.length) {
    listEl.innerHTML = '<div class="studio-dd-empty">No matches</div>';
    return;
  }
  listEl.innerHTML = filtered.map(function(it) {
    var selGroup = ST.model && ST.model.key === it.key;
    return '<div class="studio-dd-item has-sub' + (selGroup ? " sel" : "") + '" data-k="' + it.key + '">' + stModelIcon(it) + '<div class="studio-dd-main"><div class="studio-dd-name">' + escapeHtml(it.label) + "</div>" + '<div class="studio-dd-chips">' + stModelChips(it) + "</div></div>" + '<svg class="studio-dd-check" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></div>';
  }).join("");
  Array.prototype.forEach.call(listEl.querySelectorAll(".studio-dd-item"), function(el) {
    el.onclick = function() {
      var g = modelsForMode().find(function(m) {
        return m.key === el.getAttribute("data-k");
      });
      if (window.matchMedia("(hover: none)").matches && g.providers.length > 1) {
        stShowFlyout(el);
        return;
      }
      var pick = function() {
        var best = stRankHosts(g).rows.find(function(r) {
          return r.avail && r.v != null;
        });
        stPickModel(g, best ? best.p : undefined);
      };
      var rk0 = stRankHosts(g);
      if (rk0.pending) stFetchHostEst(g, rk0).then(pick); else pick();
      stHideFlyout();
      document.getElementById("stModelDD").classList.remove("open");
    };
  });
  Array.prototype.forEach.call(listEl.querySelectorAll(".studio-dd-item"), function(el) {
    el.addEventListener("mouseenter", function() {
      if (!window.matchMedia("(hover: none)").matches) stShowFlyout(el);
    });
  });
}

function stFilterDD(q) {
  stRenderDDList(q);
}

function stFmtRate(v) {
  var t = String(parseFloat(v.toFixed(4)));
  var dec = t.indexOf(".") === -1 ? 0 : t.length - t.indexOf(".") - 1;
  return "$" + (dec < 2 ? v.toFixed(2) : t) + "/s";
}

function stRankHosts(g) {
  var resEl = document.getElementById("stResolution");
  var res = ST.kind === "video" && resEl && resEl.style.display !== "none" && resEl.value ? resEl.value : "";
  var resKey = res.toLowerCase();
  var isRef = ST.kind === "video" && ST.mode === "reference_to_video";
  var dur = parseFloat((document.getElementById("stDuration") || {}).value) || 5;
  var refSecs = isRef ? Math.ceil(stRefVideoSecsTotal()) : 0;
  if (refSecs > 0 && stDurationLocked()) dur = Math.min(30, Math.max(4, refSecs));
  var nImg = isRef ? stRefsOfKind("image").length : 0;
  var assumed = isRef && refSecs <= 0;
  if (assumed) refSecs = dur;
  var exact = refSecs > 0, pending = false;
  var rows = g.providers.map(function(p) {
    var v = p.price_value, label = p.price || "", avail = true;
    if (resKey) {
      if (p.res_prices) {
        if (p.res_prices[resKey] !== undefined) {
          v = p.res_prices[resKey];
          label = stFmtRate(v);
        } else avail = false;
      } else if (p.resolutions && p.resolutions.length && p.resolutions.map(function(x) {
        return x.toLowerCase();
      }).indexOf(resKey) === -1) {
        avail = false;
      }
    }
    if (ST.kind === "video") label = label.replace(/^from /, "");
    if (exact && avail) {
      var ek = stHostEstKey(p.slug, res, dur, refSecs, nImg), t = ST.hostEst[ek];
      if (t === undefined) {
        pending = true;
      } else if (t === null) {
        v = null;
        label = "n/a";
      } else {
        v = t / dur;
        label = (assumed ? "~" : "") + stFmtRate(v);
      }
    }
    return {
      p: p,
      v: v,
      label: label,
      avail: avail
    };
  });
  rows.sort(function(a, b) {
    if (a.avail !== b.avail) return a.avail ? -1 : 1;
    var av = a.v == null ? Infinity : a.v, bv = b.v == null ? Infinity : b.v;
    return av - bv;
  });
  return {
    res: res,
    rows: rows,
    exact: exact && !pending && !assumed,
    assumed: assumed,
    pending: pending,
    dur: dur,
    refSecs: refSecs,
    nImg: nImg
  };
}

ST.hostEst = {};

function stHostEstKey(slug, res, dur, refSecs, nImg) {
  return [ slug, res, dur, refSecs, nImg ].join("|");
}

function stFetchHostEst(g, rk) {
  ST.hostEstBusy = ST.hostEstBusy || {};
  return Promise.all(g.providers.map(function(p) {
    var k = stHostEstKey(p.slug, rk.res, rk.dur, rk.refSecs, rk.nImg);
    if (ST.hostEst[k] !== undefined) return null;
    if (ST.hostEstBusy[k]) return ST.hostEstBusy[k];
    var aspect = document.getElementById("stAspect").value;
    return ST.hostEstBusy[k] = fetch("/studio/api/estimate?kind=video&model=" + encodeURIComponent(p.slug) + "&aspect_ratio=" + encodeURIComponent(aspect) + "&duration_secs=" + rk.dur + "&resolution=" + encodeURIComponent(rk.res) + "&ref_video_secs=" + rk.refSecs + (rk.nImg ? "&ref_images=" + rk.nImg : "")).then(function(r) {
      return r.json();
    }).then(function(d) {
      ST.hostEst[k] = d && d.available ? d.total : null;
    }).catch(function() {
      ST.hostEst[k] = null;
    }).then(function() {
      delete ST.hostEstBusy[k];
    });
  }));
}

function stShowFlyout(rowEl) {
  clearTimeout(ST.flyoutHideTimer);
  var g = modelsForMode().find(function(m) {
    return m.key === rowEl.getAttribute("data-k");
  });
  if (!g) return;
  var flyout = document.getElementById("stModelFlyout");
  if (flyout.parentNode !== document.body) document.body.appendChild(flyout);
  var rk = stRankHosts(g), res = rk.res, rows = rk.rows;
  var priced = rows.filter(function(r) {
    return r.avail && r.v != null;
  });
  if (rk.pending) stFetchHostEst(g, rk).then(function() {
    var fl = document.getElementById("stModelFlyout");
    if (fl.classList.contains("open") && rowEl.getAttribute("data-k") === g.key) stShowFlyout(rowEl);
  });
  flyout.innerHTML = '<div class="studio-dd-flyhead">Choose host' + (res ? " · " + escapeHtml(res) : "") + "</div>" + rows.map(function(r) {
    var p = r.p;
    var selProv = ST.model && ST.model.key === g.key && ST.provider && ST.provider.slug === p.slug;
    var cheapest = priced.length > 1 && r === priced[0] && priced[0].v < priced[priced.length - 1].v;
    return '<div class="studio-dd-subitem' + (selProv ? " sel" : "") + (r.avail ? "" : " off") + '" data-mk="' + g.key + '" data-pk="' + p.slug + '">' + stModelIcon({
      label: p.provider
    }) + '<div class="studio-dd-main"><span class="sub-name">' + escapeHtml(p.provider) + "</span>" + (cheapest ? '<span class="sub-tag">Cheapest</span>' : "") + '<span class="sub-price">' + (r.avail ? escapeHtml(r.label) : "No {res}".replace("{res}", escapeHtml(res))) + "</span></div>" + '<svg class="studio-dd-check" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" style="display:' + (selProv ? "block" : "none") + '"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></div>';
  }).join("");
  Array.prototype.forEach.call(flyout.querySelectorAll(".studio-dd-subitem"), function(el) {
    el.onclick = function(e) {
      e.stopPropagation();
      var gg = modelsForMode().find(function(m) {
        return m.key === el.getAttribute("data-mk");
      });
      var pp = gg.providers.find(function(p) {
        return p.slug === el.getAttribute("data-pk");
      });
      stPickModel(gg, pp);
      stHideFlyout();
      document.getElementById("stModelDD").classList.remove("open");
    };
  });
  var r = rowEl.getBoundingClientRect();
  flyout.style.left = document.getElementById("stModelDD").getBoundingClientRect().right - 6 + "px";
  flyout.style.top = r.top + "px";
  flyout.classList.add("open");
  var maxTop = window.innerHeight - flyout.offsetHeight - 8;
  flyout.style.top = Math.max(8, Math.min(r.top, maxTop)) + "px";
}

function stScheduleHideFlyout() {
  clearTimeout(ST.flyoutHideTimer);
  ST.flyoutHideTimer = setTimeout(stHideFlyout, 150);
}

function stHideFlyout() {
  document.getElementById("stModelFlyout").classList.remove("open");
}

document.addEventListener("mousemove", function(e) {
  var flyout = document.getElementById("stModelFlyout");
  if (!flyout.classList.contains("open")) return;
  var dd = document.getElementById("stModelDD").getBoundingClientRect();
  var fly = flyout.getBoundingClientRect();
  var inSafeZone = e.clientX >= Math.min(dd.left, fly.left) && e.clientX <= Math.max(dd.right, fly.right) && e.clientY >= Math.min(dd.top, fly.top) && e.clientY <= Math.max(dd.bottom, fly.bottom);
  if (inSafeZone) clearTimeout(ST.flyoutHideTimer); else stScheduleHideFlyout();
});

function clearRefs() {
  ST.refs = [];
  var box = document.getElementById("stRefs");
  Array.prototype.slice.call(box.querySelectorAll(".studio-ref:not(.studio-end-ref)")).forEach(function(el) {
    el.remove();
  });
  stSyncTiles();
  stUpdateRefVideoNote();
}

function stAddRefEntry(url, kind, label, filename) {
  if (ST.kind === "image") stSetImageRefMode("reference_to_image");
  var single = ST.mode === "image_to_video";
  if (single) clearRefs();
  var ref = {
    url: url,
    kind: kind,
    label: label || null
  };
  ST.refs.push(ref);
  var box = document.getElementById("stRefs");
  var el = document.createElement("div");
  el.className = "studio-ref" + (kind === "audio" ? " audio" : "");
  var media = kind === "video" ? '<video src="' + url + '" muted></video>' : kind === "audio" ? '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>' + (filename ? '<div class="nm" title="' + escapeHtml(filename) + '">' + escapeHtml(filename) + "</div>" : "") : '<img src="' + url + '"/>';
  el.innerHTML = media + (label ? '<div class="el-src-badge" title="' + "From Element: {name}".replace("{name}", escapeHtml(label)) + '">@' + escapeHtml(label) + "</div>" : "") + '<div class="ref-idx"></div><div class="ref-busy"><div class="spin"></div></div><div class="rm">×</div>';
  ref.el = el;
  var vid = el.querySelector("video");
  if (vid) {
    el.classList.add("busy");
    var done = function() {
      el.classList.remove("busy");
    };
    vid.addEventListener("loadeddata", done);
    vid.addEventListener("error", done);
    vid.preload = "auto";
  }
  el.querySelector(".rm").onclick = function() {
    ST.refs = ST.refs.filter(function(r) {
      return r !== ref;
    });
    el.remove();
    stRenumberRefs();
    stUpdateEstimate();
    stAfterRefRemoved();
  };
  box.insertBefore(el, document.getElementById("stStartSlot"));
  stRenumberRefs();
  stMeasureRefVideo(ref);
}

function stUpdateRefVideoNote() {
  var el = document.getElementById("stRefVideoNote");
  stUpdateDurationOptions();
  if (!el) return;
  stUpdateSeedanceOpts();
  var hostNote = document.getElementById("stRefHostNote"), hostErr = stRefHostError();
  if (hostNote) {
    hostNote.textContent = hostErr;
    hostNote.style.display = hostErr ? "block" : "none";
  }
  var slug = ST.provider && ST.provider.slug || "";
  var show = ST.mode === "reference_to_video" && stDurationLocked() && (ST.taskType || "auto") === "auto";
  el.style.display = show ? "block" : "none";
}

ST.taskType = "auto";

ST.refVideoSecs = {};

ST.noAutoHosts = [];

ST.noRefVideoHosts = [];

ST.pinned = false;

ST.taskForced = false;

function stRefHostError() {
  var slug = ST.provider && ST.provider.slug || "";
  if (!ST.pinned || !stHasRefVideo() || ST.noRefVideoHosts.indexOf(slug) < 0) return "";
  return "{host} doesn’t accept reference videos. Remove the video or pick another host.".replace("{host}", stHostName());
}

function stIsSeedanceFamily() {
  return ST.kind === "video" && /seedance-2[.-]5/i.test(ST.provider && ST.provider.slug || "");
}

function stIsUnrestricted() {
  return /unrestricted/i.test(ST.provider && ST.provider.slug || "");
}

function stIsSeedance25() {
  return stIsSeedanceFamily() && !stIsUnrestricted();
}

function stHasRefVideo() {
  return ST.mode === "reference_to_video" && ST.refs.some(function(r) {
    return r.kind === "video";
  });
}

function stSetTaskType(t) {
  ST.taskType = t;
  ST.taskForced = false;
  stUpdateSeedanceOpts();
  stUpdateRefVideoNote();
  stUpdateEstimate();
}

function stOnSeedOptChange(box) {
  if (box.id === "stDraft") {
    ST.draftWanted = box.checked;
    stRemember("draft", box.checked);
    if (box.checked) {
      ST.upscaleWanted = false;
      stRemember("autoUpscale", false);
    }
  } else {
    ST.upscaleWanted = box.checked;
    stRemember("autoUpscale", box.checked);
  }
  stUpdateSeedanceOpts();
  stUpdateDurationOptions();
  stUpdateEstimate();
}

var ST_TASK_HINTS = {
  auto: "The prompt decides whether this is a reference, edit or extension job; an edit/extension follows the clip’s own length and ratio.",
  reference: "Generate a NEW video guided by your references — you choose the duration and aspect ratio.",
  edit: "Edit the reference clip. Output length and ratio follow the clip (4–30s), so the price is based on its length.",
  extend: "Continue the reference clip. Aspect ratio follows the clip; you choose how long to generate."
};

ST.pinCaps = null;

ST.seedHosts = [];

ST.peHosts = [];

ST.audioHosts = [];

ST.autoLocks = [];

ST.upscaleHosts = [];

ST.draftHosts = [];

ST.ultraHosts = [];

function stDurationLocked() {
  if (!stIsSeedanceFamily() || !stHasRefVideo()) return false;
  if (ST.taskType === "edit") return true;
  return ST.taskType === "auto" && ST.autoLocks.indexOf(ST.provider && ST.provider.slug || "") >= 0;
}

function stLoadPinCaps() {
  if (ST.pinCaps !== null || ST.pinCapsLoading) return;
  ST.pinCapsLoading = true;
  fetch("/studio/api/task-pin-caps").then(function(r) {
    return r.json();
  }).then(function(d) {
    ST.pinCaps = d && d.caps || {};
    ST.autoLocks = d && d.auto_locks_duration || [];
    ST.upscaleHosts = d && d.auto_upscale || [];
    ST.draftHosts = d && d.draft || [];
    ST.ultraHosts = d && d.ultrawide || [];
    ST.seedHosts = d && d.seed || [];
    ST.peHosts = d && d.prompt_extend || [];
    ST.audioHosts = d && d.audio || [];
    ST.noAutoHosts = d && d.no_auto || [];
    ST.noRefVideoHosts = d && d.no_ref_video || [];
    ST.pinned = !!(d && d.pinned);
    stUpdatePromptExtend();
    stUpdateAudioChip();
    stUpdateRefVideoNote();
    stUpdateEstimate();
  }).catch(function() {
    ST.pinCapsLoading = false;
  });
}

function stPinOps() {
  if (ST.pinCaps === null) return [ "reference", "edit", "extend" ];
  return ST.pinCaps[ST.provider && ST.provider.slug || ""] || [];
}

function stHostName() {
  var h = (ST.provider && ST.provider.slug || "").split("/")[0];
  return {
    wavespeed: "WaveSpeed",
    toapis: "TOAPIS",
    opensand: "OpenSand",
    sandbase: "SandBase",
    openrouter: "OpenRouter",
    machgen: "MachGen",
    atlascloud: "Atlas Cloud",
    fal: "Fal",
    socheap: "SoCheap"
  }[h] || h;
}

function stPromptExtendSupported() {
  return (ST.kind === "video" || ST.kind === "image") && ST.peHosts.indexOf(ST.provider && ST.provider.slug || "") >= 0;
}

function stUpdatePromptExtend() {
  var w = document.getElementById("stPeWrap");
  if (w) w.style.display = stPromptExtendSupported() ? "inline-flex" : "none";
}

function stAudioIsOn(btn) {
  return btn.getAttribute("aria-pressed") !== "false";
}

function stSetAudio(btn, on) {
  btn.setAttribute("aria-pressed", on ? "true" : "false");
}

function stToggleAudio(btn) {
  stSetAudio(btn, !stAudioIsOn(btn));
}

function stAudioSupported() {
  return ST.kind === "video" && ST.audioHosts.indexOf(ST.provider && ST.provider.slug || "") >= 0;
}

function stUpdateAudioChip() {
  var b = document.getElementById("stAudio");
  if (b) b.style.display = stAudioSupported() ? "inline-flex" : "none";
}

function stSeedSupported() {
  return ST.kind === "video" && ST.seedHosts.indexOf(ST.provider && ST.provider.slug || "") >= 0;
}

function stSeedValue() {
  var el = document.getElementById("stSeed");
  if (!stSeedSupported() || !el || el.value.trim() === "") return null;
  var n = Number(el.value);
  return Number.isInteger(n) && n >= 0 && n <= 2147483647 ? n : null;
}

function stUpdateSeedRow() {
  var row = document.getElementById("stSeedRow");
  if (!row) return;
  row.style.display = stSeedSupported() ? "inline-flex" : "none";
  var el = document.getElementById("stSeed");
  document.getElementById("stSeedClear").style.display = el && el.value !== "" ? "inline-block" : "none";
}

function stOnSeedChange() {
  stRemember("seed", document.getElementById("stSeed").value);
  stUpdateSeedRow();
}

function stRandomSeed() {
  document.getElementById("stSeed").value = Math.floor(Math.random() * 2147483648);
  stOnSeedChange();
}

function stClearSeed() {
  document.getElementById("stSeed").value = "";
  stOnSeedChange();
}

function stUpdateSeedanceOpts() {
  stUpdateSeedRow();
  stUpdatePromptExtend();
  stUpdateAudioChip();
  var wrap = document.getElementById("stSeedOpts");
  if (!wrap) return;
  stLoadPinCaps();
  var on = stIsSeedance25(), fam = stIsSeedanceFamily();
  wrap.style.display = fam ? "block" : "none";
  var taskRow = document.getElementById("stTaskRow");
  var hasVid = fam && stHasRefVideo();
  var ops = stPinOps();
  if (!hasVid || ST.taskType !== "auto" && ops.indexOf(ST.taskType) < 0) ST.taskType = "auto";
  var noAuto = hasVid && ST.noAutoHosts.indexOf(ST.provider && ST.provider.slug || "") >= 0 && ops.indexOf("reference") >= 0;
  var noAutoText = noAuto ? "{host} can’t use Auto with a reference video, so Reference is selected.".replace("{host}", stHostName()) : "";
  if (ST.taskForced && !noAuto) {
    if (ST.taskType === "reference") ST.taskType = "auto";
    ST.taskForced = false;
  }
  if (noAuto && ST.taskType === "auto") {
    ST.taskType = "reference";
    ST.taskForced = true;
  }
  taskRow.style.display = hasVid ? "flex" : "none";
  var autoLocked = ops.indexOf("reference") < 0;
  var NAMES = {
    reference: "Reference",
    edit: "Video Edit",
    extend: "Extend"
  };
  Array.prototype.forEach.call(document.querySelectorAll(".st-task-chip"), function(b) {
    var t = b.getAttribute("data-t"), active = t === ST.taskType;
    if (t === "auto") {
      var lockedAuto = autoLocked && active;
      b.classList.toggle("btn-accent", active && !lockedAuto);
      b.style.cssText = lockedAuto ? "background:var(--surface-3,#e5e7eb);color:var(--text-muted);border-color:var(--border-2)" : "";
      b.textContent = (lockedAuto ? "✓ " : "") + "Auto";
      b.disabled = noAuto;
      b.title = noAuto ? noAutoText : autoLocked ? "{host} decides from your prompt whether this is a new generation, an edit or an extension.".replace("{host}", stHostName()) : "";
      return;
    }
    var off = ops.indexOf(t) < 0;
    b.classList.toggle("btn-accent", active);
    b.disabled = off;
    b.title = off ? "{task} can’t be pinned on {host} — pick Atlas Cloud, Fal or MachGen.".replace("{task}", NAMES[t]).replace("{host}", stHostName()) : "";
  });
  var hint = ST_TASK_HINTS[ST.taskType] || "";
  if (ST.taskType === "auto" && !autoLocked && ST.autoLocks.indexOf(ST.provider && ST.provider.slug || "") < 0) {
    hint += " If the prompt reads like an edit, this host may reject your duration/ratio — choose Video Edit or Extend to be explicit.";
  }
  if (ST.taskType === "auto" && autoLocked) {
    hint = ops.length ? "{host} decides from your prompt whether this is a new generation, an edit or an extension. Reference can’t be pinned on this host — only {ops} can.".replace("{host}", stHostName()).replace("{ops}", ops.map(function(o) {
      return NAMES[o];
    }).join(" and ")) : "{host} decides from your prompt whether this is a new generation, an edit or an extension, and none of the task types can be pinned on it — pick Atlas Cloud, Fal or MachGen to choose one.".replace("{host}", stHostName());
  }
  if (noAuto) hint = noAutoText + " " + hint;
  document.getElementById("stTaskHint").textContent = hint;
  var curSlug = ST.provider && ST.provider.slug || "";
  var draftOk = on && ST.mode !== "reference_to_video" && ST.draftHosts.indexOf(curSlug) >= 0;
  var upOk = on && ST.upscaleHosts.indexOf(curSlug) >= 0;
  document.getElementById("stDraftWrap").style.display = draftOk ? "" : "none";
  document.getElementById("stUpscaleWrap").style.display = upOk ? "" : "none";
  var draft = document.getElementById("stDraft"), up = document.getElementById("stAutoUpscale");
  draft.checked = draftOk && !!ST.draftWanted;
  up.checked = upOk && !!ST.upscaleWanted;
  var res = document.getElementById("stResolution");
  if (draft.checked) {
    up.checked = false;
    up.disabled = true;
    if (res.value !== "480p") {
      ST.preDraftRes = res.value;
      res.value = "480p";
    }
    res.disabled = true;
  } else {
    up.disabled = false;
    if (res.disabled) {
      res.disabled = false;
      if (ST.preDraftRes) {
        res.value = ST.preDraftRes;
        ST.preDraftRes = null;
      }
    }
  }
  var asp219 = document.getElementById("stAspect219"), aspSel = document.getElementById("stAspect");
  if (asp219) {
    var ultraFam = /seedance-2[.-]5/i.test(curSlug) ? "25" : /seedance-2/i.test(curSlug) ? "20" : "";
    var ultraOk = ST.kind === "video" && ultraFam !== "" && ST.mode !== "image_to_video" && ST.taskType !== "edit" && ST.ultraHosts.some(function(h) {
      return (/seedance-2[.-]5/i.test(h) ? "25" : "20") === ultraFam;
    }) && !document.getElementById("stAutoUpscale").checked;
    asp219.hidden = !ultraOk;
    asp219.disabled = !ultraOk;
    if (!ultraOk && aspSel.value === "21:9") {
      aspSel.value = "16:9";
      stUpdateEstimate();
    } else if (ultraOk && ST.aspectWanted === "21:9" && aspSel.value !== "21:9") {
      aspSel.value = "21:9";
      stUpdateEstimate();
    }
  }
  var dur = document.getElementById("stDuration"), asp = document.getElementById("stAspect");
  var lockDur = stDurationLocked(), lockAsp = lockDur || stIsSeedanceFamily() && stHasRefVideo() && ST.taskType === "extend";
  if (ST.kind === "video") dur.style.display = lockDur ? "none" : "";
  asp.style.display = lockAsp ? "none" : "";
  dur.disabled = false;
  asp.disabled = false;
  var lockNote = document.getElementById("stDurLockNote");
  if (lockNote) {
    lockNote.style.display = lockDur || lockAsp ? "inline" : "none";
    lockNote.textContent = lockDur ? "Length & ratio set by the model" : "Ratio follows the clip";
  }
}

function stSeedOptState() {
  var on = stIsSeedance25();
  return {
    task: stIsSeedanceFamily() && stHasRefVideo() ? ST.taskType : "auto",
    draft: on && !!document.getElementById("stDraft").checked,
    upscale: on && !!document.getElementById("stAutoUpscale").checked
  };
}

function stMeasureRefVideo(ref) {
  if (!ref || ref.kind !== "video" || !ref.url) return;
  var v = document.createElement("video");
  v.preload = "metadata";
  v.onloadedmetadata = function() {
    ST.refVideoSecs[ref.url] = v.duration || 0;
    stUpdateDurationOptions();
    stUpdateEstimate();
  };
  v.src = ref.url;
}

function stRefVideoSecsTotal() {
  return ST.refs.filter(function(r) {
    return r.kind === "video";
  }).reduce(function(a, r) {
    return a + (ST.refVideoSecs[r.url] || 0);
  }, 0);
}

var ST_KIND_LABEL = {
  image: "Image",
  video: "Video",
  audio: "Audio"
};

function stRefsOfKind(kind) {
  return ST.refs.filter(function(r) {
    return (r.kind || "image") === kind;
  });
}

function stRenumberRefs() {
  [ "image", "video", "audio" ].forEach(function(k) {
    stRefsOfKind(k).forEach(function(r, i) {
      var b = r.el && r.el.querySelector(".ref-idx");
      if (b) b.textContent = ST_KIND_LABEL[k] + " " + (i + 1);
    });
  });
  stSyncTiles();
  stUpdateRefVideoNote();
}

function stPostUpload(file, onProgress) {
  return new Promise(function(resolve) {
    var fd = new FormData;
    fd.append("file", file);
    fd.append("drive", "0");
    var x = new XMLHttpRequest;
    x.open("POST", "/studio/api/uploads");
    x.upload.onprogress = function(e) {
      if (onProgress && e.lengthComputable) onProgress(e.loaded / e.total);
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
      resolve({
        ok: x.status >= 200 && x.status < 300 && !d.error,
        d: d
      });
    };
    x.onerror = function() {
      resolve({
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

function stUploadPlaceholder(file, beforeEl) {
  var el = document.createElement("div");
  el.className = "studio-ref uploading";
  el.innerHTML = '<div class="ref-busy" style="display:flex;color:var(--text-muted);background:none;padding-bottom:14px"><div class="spin" ' + 'style="border-color:var(--border-2);border-top-color:var(--accent)"></div><span class="pct">0%</span></div>' + '<div class="el-src-badge" title="' + escapeHtml(file.name) + '">' + escapeHtml(file.name) + "</div>";
  document.getElementById("stRefs").insertBefore(el, beforeEl || document.getElementById("stStartSlot"));
  var pct = el.querySelector(".pct");
  ST.uploading = (ST.uploading || 0) + 1;
  var removed = false;
  return {
    setProgress: function(f) {
      pct.textContent = f >= 1 ? "Processing…" : Math.round(f * 100) + "%";
    },
    remove: function() {
      if (removed) return;
      removed = true;
      ST.uploading--;
      el.remove();
    }
  };
}

function stUpload(input) {
  var f = input.files[0];
  if (!f) return;
  mpUploadStarted();
  stUploadRefFile(f, mpUploadEnded);
  input.value = "";
}

var ST_EXT_KIND = {
  wav: "audio",
  wave: "audio",
  mp3: "audio",
  m4a: "audio",
  aac: "audio",
  ogg: "audio",
  oga: "audio",
  opus: "audio",
  flac: "audio",
  aif: "audio",
  aiff: "audio",
  caf: "audio",
  mp4: "video",
  mov: "video",
  m4v: "video",
  webm: "video",
  png: "image",
  jpg: "image",
  jpeg: "image",
  webp: "image",
  gif: "image",
  heic: "image",
  heif: "image",
  avif: "image",
  bmp: "image"
};

function stFileKind(f) {
  var m = /^(image|video|audio)[/]/.exec(f.type || "");
  if (m) return m[1];
  var e = /[.]([A-Za-z0-9]+)$/.exec(f.name || "");
  return e && ST_EXT_KIND[e[1].toLowerCase()] || "";
}

function stUploadRefFile(f, done) {
  done = done || function() {};
  var kind = stFileKind(f) || "image";
  if (kind !== "image" && ST.mode !== "reference_to_video") {
    stShowErr("Audio and video references are only supported in Reference to Video mode.");
    done();
    return;
  }
  stClearErr();
  var ph = stUploadPlaceholder(f);
  stPostUpload(f, ph.setProgress).then(function(res) {
    ph.remove();
    done();
    if (!res.ok) {
      stShowErr(res.d.error && res.d.error.message || "Upload failed.");
      return;
    }
    stAddRefEntry(res.d.url, res.d.media_type || kind, null, f.name);
  });
}

function stGenViewActive() {
  var gen = document.getElementById("stGenView");
  return !!(gen && gen.offsetParent !== null);
}

function stDropFilesFrom(list) {
  var out = [];
  Array.prototype.forEach.call(list || [], function(f) {
    if (stFileKind(f)) out.push(f);
  });
  return out;
}

function stSwitchSubtabThen(subtabId, fn) {
  ST.afterApply = fn;
  stSetSubtab(ST.kind, subtabId);
}

function stPlaceFrames(files, endSlot) {
  var ignored = false;
  files.forEach(function(f) {
    if (!ST.refs.length && !ST.startPending) {
      ST.startPending = true;
      stUploadRefFile(f, function() {
        ST.startPending = false;
      });
    } else if (endSlot && !ST.endRef && !ST.endPending) {
      ST.endPending = true;
      stUploadEndFile(f, function() {
        ST.endPending = false;
      });
    } else ignored = true;
  });
  if (ignored) stShowErr(endSlot ? "Start and end frames are already set. Remove one (×) before adding another." : "The start frame is already set. Remove it (×) before adding another.");
}

function stDropPlan(files) {
  var allImg = files.every(function(f) {
    return stFileKind(f) === "image";
  });
  var m = ST.mode, R = "Reference";
  var endSlot = document.getElementById("stEndRefWrap").style.display !== "none";
  function uploadAll(fs) {
    return function() {
      fs.forEach(function(f) {
        stUploadRefFile(f);
      });
    };
  }
  function asRef() {
    return {
      label: R + " · Reference to Video",
      run: function() {
        stSwitchSubtabThen("reference_to_video", uploadAll(files));
      }
    };
  }
  function asStartSwitch() {
    return {
      label: "Start frame · Image to Video",
      run: function() {
        stSwitchSubtabThen("image_to_video", function() {
          stUploadRefFile(files[0]);
        });
      }
    };
  }
  if (ST.kind === "image") {
    if (!allImg) return {
      error: "Image generation only takes image references."
    };
    return {
      run: uploadAll(files)
    };
  }
  if (m === "reference_to_video") return {
    run: uploadAll(files)
  };
  if (m === "image_to_video") {
    if (!allImg) return {
      choices: [ asRef() ]
    };
    return {
      run: function() {
        stPlaceFrames(files, endSlot);
      }
    };
  }
  return {
    choices: allImg ? [ asStartSwitch(), asRef() ] : [ asRef() ]
  };
}

function stCloseDropChoice() {
  document.getElementById("stDropModal").classList.remove("open");
}

function stOfferDropChoice(files, choices) {
  document.getElementById("stDropFiles").textContent = files.map(function(f) {
    return f.name;
  }).join(", ");
  var box = document.getElementById("stDropOpts");
  box.innerHTML = "";
  choices.forEach(function(c) {
    var b = document.createElement("button");
    b.className = "btn btn-sm";
    b.textContent = c.label;
    b.style.justifyContent = "flex-start";
    b.onclick = function() {
      stCloseDropChoice();
      c.run();
    };
    box.appendChild(b);
  });
  document.getElementById("stDropModal").classList.add("open");
}

function stHandleDroppedFiles(list) {
  var files = stDropFilesFrom(list);
  if (!files.length) return;
  stClearErr();
  var plan = stDropPlan(files);
  if (plan.error) stShowErr(plan.error); else if (plan.run) plan.run(); else stOfferDropChoice(files, plan.choices);
}

(function() {
  var card = document.querySelector("#stGenView .studio-card");
  if (!card) return;
  var depth = 0;
  function hasFiles(e) {
    return e.dataTransfer && Array.prototype.indexOf.call(e.dataTransfer.types || [], "Files") >= 0;
  }
  function clear() {
    depth = 0;
    card.classList.remove("st-dragover");
  }
  card.addEventListener("dragenter", function(e) {
    if (!hasFiles(e) || !stGenViewActive()) return;
    e.preventDefault();
    depth++;
    card.classList.add("st-dragover");
  });
  card.addEventListener("dragover", function(e) {
    if (!hasFiles(e) || !stGenViewActive()) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "copy";
  });
  card.addEventListener("dragleave", function(e) {
    if (!hasFiles(e)) return;
    if (--depth <= 0) clear();
  });
  card.addEventListener("drop", function(e) {
    if (!hasFiles(e)) return;
    clear();
    if (!stGenViewActive()) return;
    e.preventDefault();
    stHandleDroppedFiles(e.dataTransfer.files);
  });
  [ "dragover", "drop" ].forEach(function(t) {
    window.addEventListener(t, function(e) {
      if (hasFiles(e) && stGenViewActive()) e.preventDefault();
    });
  });
  document.addEventListener("paste", function(e) {
    if (!stGenViewActive()) return;
    var t = e.target, tag = t && t.tagName;
    if (t && t.id !== "stPrompt" && t.id !== "stPromptRich" && (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || t.isContentEditable)) return;
    var files = stDropFilesFrom(e.clipboardData && e.clipboardData.files);
    if (!files.length) return;
    e.preventDefault();
    stHandleDroppedFiles(files);
  });
  document.addEventListener("keydown", function(e) {
    if (e.key === "Escape") stCloseDropChoice();
  });
})();

function clearEndRef() {
  ST.endRef = null;
  var box = document.getElementById("stRefs");
  Array.prototype.slice.call(box.querySelectorAll(".studio-end-ref")).forEach(function(el) {
    el.remove();
  });
  stSyncTiles();
}

function stAddEndRefEntry(url) {
  clearEndRef();
  ST.endRef = {
    url: url
  };
  var box = document.getElementById("stRefs");
  var el = document.createElement("div");
  el.className = "studio-ref studio-end-ref";
  el.innerHTML = '<img src="' + url + '"/><div class="ref-idx">End frame</div><div class="rm">×</div>';
  el.querySelector(".rm").onclick = function() {
    ST.endRef = null;
    el.remove();
    stAfterRefRemoved();
  };
  box.insertBefore(el, document.getElementById("stEndRefWrap"));
  stSyncTiles();
}

function stUploadEnd(input) {
  var f = input.files[0];
  if (!f) return;
  stUploadEndFile(f);
  input.value = "";
}

function stUploadEndFile(f, done) {
  stClearErr();
  var ph = stUploadPlaceholder(f, document.getElementById("stEndRefWrap"));
  stPostUpload(f, ph.setProgress).then(function(res) {
    ph.remove();
    if (done) done();
    if (!res.ok) {
      stShowErr(res.d.error && res.d.error.message || "Upload failed.");
      return;
    }
    stAddEndRefEntry(res.d.url);
  });
}

function stUpdateFrameSlots() {
  var showEnd = ST.mode === "image_to_video" && ST.provider && ST.provider.end_image;
  var isI2V = ST.mode === "image_to_video";
  document.getElementById("stEndRefWrap").style.display = showEnd ? "flex" : "none";
  stSyncTiles();
  document.getElementById("stStartCap").style.display = isI2V ? "block" : "none";
  document.getElementById("stEndFrameNote").style.display = isI2V && !showEnd ? "block" : "none";
  stRenumberRefs();
  stUpdateRefVideoNote();
  if (!showEnd) clearEndRef();
  var ta = document.getElementById("stPrompt");
  if (showEnd) {
    ta.placeholder = "Upload the starting and end frame images below, then describe what you want to create here…";
  } else if (isI2V) {
    ta.placeholder = "Upload a starting image below, then describe what you want to create here…";
  } else if (ST.mode.indexOf("reference") === 0) {
    ta.placeholder = "Describe what you want to create… (type @ to reference an uploaded file or saved Element)";
  } else {
    ta.placeholder = "Describe what you want to create…";
  }
}

function stAddElementRef(el) {
  if (ST.kind === "image") {
    if (!(el.ref_image_urls || []).length) stShowErr("Image generation only takes image references.");
    (el.ref_image_urls || []).forEach(function(u) {
      stAddRefEntry(u, "image", el.name);
    });
    return;
  }
  if (el.ref_video_url) {
    stAddRefEntry(el.ref_video_url, "video", el.name);
  } else (el.ref_image_urls || []).forEach(function(u) {
    stAddRefEntry(u, "image", el.name);
  });
  if (el.voice && el.voice.ref_audio_url) stAddRefEntry(el.voice.ref_audio_url, "audio", el.name, el.voice.name);
}

function stShowErr(msg) {
  var e = document.getElementById("stErr");
  e.textContent = msg;
  e.classList.add("show");
}

function stClearErr() {
  document.getElementById("stErr").classList.remove("show");
}

var ST_GENBTN_REENABLE_MS = 1e3;

var ST_DUP_SUBMIT_WINDOW_MS = 15 * 60 * 1e3;

function stFmtUsd(v) {
  return "$" + (v < .01 ? v.toFixed(4) : v.toFixed(2));
}

var ST_EST_SEQ = 0;

function stUpdateEstimate() {
  var el = document.getElementById("stEstPrice");
  if (!el) return;
  if (!ST.provider || ST.kind !== "image" && ST.kind !== "video") {
    el.textContent = "";
    var gp0 = document.getElementById("stGenPrice");
    if (gp0) gp0.textContent = "";
    var o0 = document.getElementById("stOutSize");
    if (o0) o0.textContent = "";
    return;
  }
  var seq = ++ST_EST_SEQ;
  var qs = "kind=" + encodeURIComponent(ST.kind) + "&model=" + encodeURIComponent(ST.provider.slug) + "&aspect_ratio=" + encodeURIComponent(document.getElementById("stAspect").value);
  if (ST.kind === "image") {
    qs += "&n=" + encodeURIComponent(document.getElementById("stN").value);
    var ir = document.getElementById("stImgRes"), iq = document.getElementById("stImgQuality");
    if (ir && ir.style.display !== "none" && ir.value) qs += "&img_resolution=" + encodeURIComponent(ir.value);
    if (iq && iq.style.display !== "none" && iq.value) qs += "&img_quality=" + encodeURIComponent(iq.value);
  } else {
    var estDur = document.getElementById("stDuration").value;
    if (stDurationLocked() && stRefVideoSecsTotal() > 0) estDur = Math.min(30, Math.max(4, Math.ceil(stRefVideoSecsTotal())));
    qs += "&duration_secs=" + encodeURIComponent(estDur === "auto" ? -1 : estDur) + "&resolution=" + encodeURIComponent(document.getElementById("stResolution").value);
    if (stAudioSupported() && !stAudioIsOn(document.getElementById("stAudio"))) qs += "&generate_audio=false";
    var so = stSeedOptState();
    if (so.task !== "auto") qs += "&task_type=" + so.task;
    if (so.upscale) qs += "&auto_upscale=true";
    if (so.draft) qs += "&draft=true";
    if (ST.mode === "reference_to_video") {
      var rv = stRefVideoSecsTotal(), ri = stRefsOfKind("image").length;
      if (rv > 0) qs += "&ref_video_secs=" + rv;
      if (ri > 0) qs += "&ref_images=" + ri;
    }
  }
  var cnt = ST.kind === "video" ? Math.max(1, parseInt(document.getElementById("stN").value, 10) || 1) : 1;
  fetch("/studio/api/estimate?" + qs).then(function(r) {
    return r.json();
  }).then(function(d) {
    if (seq !== ST_EST_SEQ) return;
    var osEl = document.getElementById("stOutSize");
    if (osEl) osEl.textContent = ST.kind === "image" && d && d.out_size ? d.out_size.replace("x", "×") + " px" : ST.kind === "image" && d && d.size_error ? "Size not supported" : "";
    if (osEl) {
      osEl.title = d && d.size_error || "Output size in pixels";
      osEl.style.color = d && d.size_error ? "var(--danger, #d33)" : "var(--text-muted)";
      if (d && d.size_error) osEl.setAttribute("data-err", "1"); else osEl.removeAttribute("data-err");
      var resEl = document.getElementById("stImgRes");
      if (resEl) resEl.title = "Resolution" + (osEl.textContent && !(d && d.size_error) ? ": " + osEl.textContent : "");
    }
    var upTo = ST.kind === "video" && document.getElementById("stDuration").value === "auto" ? "≤ " : "";
    el.textContent = d && d.available ? "Est. {price}".replace("{price}", upTo + stFmtUsd(d.total * cnt)) : "";
    var gp = document.getElementById("stGenPrice");
    if (gp) gp.textContent = d && d.available ? upTo + stFmtUsd(d.total * cnt) : "";
    if (d && d.available && d.max_total && d.max_total > d.total * 1.25) {
      el.textContent += " (up to {price} if fallback)".replace("{price}", stFmtUsd(d.max_total * cnt));
      el.title = "If the cheapest host is unavailable your job may run on a pricier one (up to {price}); your balance must cover that.".replace("{price}", stFmtUsd(d.max_total * cnt));
      el.setAttribute("data-fb", "1");
    } else {
      el.title = "";
      el.removeAttribute("data-fb");
    }
  }).catch(function() {
    if (seq === ST_EST_SEQ) {
      el.textContent = "";
      var gp = document.getElementById("stGenPrice");
      if (gp) gp.textContent = "";
    }
  });
}

var ST_REF_TAGS = [ {
  re: /wan-?3\.0/i,
  img: function(n) {
    return "Image " + n;
  },
  vid: function(n) {
    return "Video " + n;
  }
}, {
  re: /happywan/i,
  img: function(n) {
    return "Image " + n;
  },
  vid: function(n) {
    return "Video " + n;
  },
  aud: function(n) {
    return "Audio " + n;
  }
}, {
  re: /seedance-2/i,
  img: function(n) {
    return "@Image" + n;
  },
  vid: function(n) {
    return "@Video" + n;
  },
  aud: function(n) {
    return "@Audio" + n;
  }
}, {
  re: /(^|[\/-])h3(-|$)/i,
  img: function(n) {
    return "@image" + n;
  },
  vid: function(n) {
    return "@video" + n;
  },
  aud: function(n) {
    return "@audio" + n;
  }
}, {
  re: /happy-?horse/i,
  img: function(n) {
    return "[Image " + n + "]";
  },
  vid: function(n) {
    return "[Video " + n + "]";
  }
} ];

function stRefTagFor(slug) {
  for (var i = 0; i < ST_REF_TAGS.length; i++) {
    if (ST_REF_TAGS[i].re.test(slug)) return ST_REF_TAGS[i];
  }
  return null;
}

function stRewriteRefPrompt(prompt, tag, imgs, vids, auds) {
  var out = prompt;
  function subIdx(word, list, fmt) {
    if (!fmt) return;
    out = out.replace(new RegExp("@" + word + "\\s?(\\d+)(?![\\w])", "gi"), function(m, n) {
      var i = parseInt(n, 10);
      return i >= 1 && i <= list.length ? fmt(i) : m;
    });
  }
  subIdx("image", imgs, tag.img);
  subIdx("video", vids, tag.vid);
  subIdx("audio", auds || [], tag.aud);
  function sub(list, fmt) {
    var done = {};
    list.forEach(function(r, i) {
      if (!r.label || done[r.label]) return;
      done[r.label] = true;
      var esc = r.label.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      out = out.replace(new RegExp("@" + esc + "(?![\\w])", "gi"), fmt(i + 1));
    });
  }
  sub(imgs, tag.img);
  sub(vids, tag.vid);
  return out;
}

function stToolRefPrompt(prompt, slug, nImg, nVid) {
  var tag = stRefTagFor(slug);
  if (!tag) return refPlainPrompt(prompt, {
    image: nImg,
    video: nVid
  });
  function blank(n) {
    var a = [];
    for (var i = 0; i < n; i++) a.push({});
    return a;
  }
  return stRewriteRefPrompt(prompt, tag, blank(nImg), blank(nVid), []);
}

function stReuseParamsFromBody(b) {
  function urls(a) {
    return (a || []).map(function(x) {
      var i = x.image_url || x.video_url || x.audio_url;
      return i && i.url;
    }).filter(Boolean);
  }
  function byType(a, t) {
    return (a || []).filter(function(x) {
      return x && (x.type === t || !x.type && x[t]);
    });
  }
  return {
    model: b.model,
    aspect_ratio: b.aspect_ratio,
    n: b.n,
    duration_secs: b.duration_secs,
    resolution: b.resolution,
    quality: b.quality,
    size: b.size,
    output_format: b.output_format,
    background: b.background,
    image_refs: urls(byType(b.input_references, "image_url")),
    video_refs: urls(byType(b.input_references, "video_url").concat(b.input_video_references || [])),
    audio_refs: urls(byType(b.input_references, "audio_url").concat(b.input_audio_references || [])),
    start_image: b.start_image_url || null,
    end_image: b.end_image_url || null,
    task_type: b.task_type || null,
    auto_upscale: !!b.auto_upscale,
    draft: !!b.draft,
    seed: b.seed === undefined ? null : b.seed,
    generate_audio: typeof b.generate_audio === "boolean" ? b.generate_audio : null,
    prompt_extend: typeof b.prompt_extend === "boolean" ? b.prompt_extend : null
  };
}

function stReuseSubtab(kind, p) {
  if (kind === "image") return "text_to_image";
  if (p.start_image) return "image_to_video";
  if ((p.image_refs || []).length || (p.video_refs || []).length || (p.audio_refs || []).length) return "reference_to_video";
  return "text_to_video";
}

function stReuse(item) {
  var p = item.params;
  if (!p) return;
  var kind = item.mode === "video" ? "video" : "image";
  p = Object.assign({}, p, {
    prompt: item.prompt || ""
  });
  ST.pendingReuse = p;
  stSetSubtab(kind, stReuseSubtab(kind, p));
  window.scrollTo({
    top: 0,
    behavior: "smooth"
  });
}

function stApplyReuse(p) {
  if (ST.kind === "image" && (p.image_refs || []).length) {
    stSetImageRefMode("reference_to_image");
    stClearErr();
  }
  var notes = [];
  var catalog = ST.catalogs[ST.kind] || [], wantKey = null, wantHost = null;
  catalog.forEach(function(g) {
    g.providers.forEach(function(pr) {
      if (pr.slug === p.model) {
        wantKey = g.key;
        wantHost = pr.provider;
      }
    });
  });
  var group = wantKey && modelsForMode().find(function(m) {
    return m.key === wantKey;
  });
  if (group) {
    stPickModel(group, group.providers.find(function(pr) {
      return pr.provider === wantHost;
    }));
  } else if (p.model) {
    notes.push("The original model is no longer available here, so {model} was selected.".replace("{model}", ST.model ? ST.model.label : "another model"));
  }
  function setSel(id, v) {
    var el = document.getElementById(id);
    if (!el || v === null || v === undefined || v === "") return;
    v = String(v);
    if (Array.prototype.some.call(el.options, function(o) {
      return o.value === v;
    })) {
      el.value = v;
      el.dispatchEvent(new Event("change"));
    }
  }
  setSel("stAspect", p.aspect_ratio || (ST.kind === "image" ? "auto" : null));
  if (ST.kind === "image") {
    setSel("stN", p.n);
    setSel("stImgRes", p.resolution);
    setSel("stImgQuality", p.quality);
    [ "stImgFormat", "stImgBg" ].forEach(function(id) {
      var el = document.getElementById(id);
      if (el && el.options.length) {
        el.selectedIndex = 0;
        el.dispatchEvent(new Event("change"));
      }
    });
    setSel("stImgFormat", p.output_format);
    setSel("stImgBg", p.background);
    stSyncAlphaFormat();
  } else {
    setSel("stDuration", String(p.duration_secs) === "-1" ? "auto" : p.duration_secs);
    setSel("stResolution", p.resolution);
  }
  if (ST.mode === "image_to_video") {
    if (p.start_image) stAddRefEntry(p.start_image, "image");
    if (p.end_image && ST.provider && ST.provider.end_image) stAddEndRefEntry(p.end_image);
  } else if (ST.mode.indexOf("reference") === 0) {
    (p.image_refs || []).forEach(function(u) {
      stAddRefEntry(u, "image");
    });
    (p.video_refs || []).forEach(function(u) {
      stAddRefEntry(u, "video");
    });
    (p.audio_refs || []).forEach(function(u) {
      stAddRefEntry(u, "audio");
    });
  }
  if (ST.kind === "video") {
    ST.taskType = p.task_type || "auto";
    document.getElementById("stAutoUpscale").checked = !!p.auto_upscale;
    document.getElementById("stDraft").checked = !!p.draft;
    ST.draftWanted = !!p.draft;
    ST.upscaleWanted = !!p.auto_upscale;
    stRemember("draft", ST.draftWanted);
    stRemember("autoUpscale", ST.upscaleWanted);
    document.getElementById("stSeed").value = p.seed === null || p.seed === undefined ? "" : p.seed;
    stOnSeedChange();
    stSetAudio(document.getElementById("stAudio"), p.generate_audio !== false);
    stRemember("audio", p.generate_audio !== false);
    stUpdateSeedanceOpts();
  }
  var peBox = document.getElementById("stPe");
  if (peBox) peBox.checked = p.prompt_extend === true;
  stRemember("pe", p.prompt_extend === true);
  stUpdatePromptExtend();
  var ta = document.getElementById("stPrompt");
  ta.value = p.prompt || "";
  ta.focus();
  stUpdateEstimate();
  if (notes.length) stShowErr(notes.join(" "));
}

function stGenerate() {
  stClearErr();
  if (ST.uploading) {
    stShowErr("Hang on — your file is still uploading.");
    return;
  }
  var prompt = document.getElementById("stPrompt").value.trim();
  if (!prompt && (ST.kind === "image" || ST.mode.indexOf("text") === 0)) {
    stShowErr("Enter a prompt.");
    return;
  }
  if (!ST.provider) {
    stShowErr("Pick a model first.");
    return;
  }
  if (stRefHostError()) {
    stShowErr(stRefHostError());
    return;
  }
  var aspect = document.getElementById("stAspect").value;
  var body, url;
  if (ST.kind === "image") {
    body = {
      model: ST.provider.slug,
      prompt: prompt,
      n: parseInt(document.getElementById("stN").value, 10)
    };
    if (aspect !== "auto") body.aspect_ratio = aspect;
    var imgRes = document.getElementById("stImgRes"), imgQ = document.getElementById("stImgQuality");
    if (imgRes && imgRes.style.display !== "none" && imgRes.value) body.resolution = imgRes.value;
    if (imgQ && imgQ.style.display !== "none" && imgQ.value) body.quality = imgQ.value;
    Object.assign(body, stImgOutputFields());
    if (ST.mode === "reference_to_image" && ST.refs.length) {
      body.input_references = stRefsOfKind("image").map(function(r) {
        return {
          type: "image_url",
          image_url: {
            url: r.url
          }
        };
      });
    }
    if (stPromptExtendSupported()) body.prompt_extend = !!document.getElementById("stPe").checked;
    url = "/studio/api/generate/image";
  } else {
    body = {
      model: ST.provider.slug,
      prompt: prompt,
      aspect_ratio: aspect,
      duration_secs: document.getElementById("stDuration").value === "auto" ? "auto" : parseFloat(document.getElementById("stDuration").value),
      resolution: document.getElementById("stResolution").value
    };
    var so = stSeedOptState();
    body.task_type = so.task;
    if (so.upscale) body.auto_upscale = true;
    if (so.draft) body.draft = true;
    var seedV = stSeedValue();
    var seedRaw = document.getElementById("stSeed").value.trim();
    if (stSeedSupported() && seedRaw !== "" && seedV === null) {
      stShowErr("Seed must be a whole number between 0 and 2147483647.");
      return;
    }
    if (seedV !== null) body.seed = seedV;
    if (stPromptExtendSupported()) body.prompt_extend = !!document.getElementById("stPe").checked;
    if (stAudioSupported()) body.generate_audio = stAudioIsOn(document.getElementById("stAudio"));
    if (ST.mode === "image_to_video" && ST.refs.length) {
      body.start_image_url = ST.refs[0].url;
    }
    if (ST.mode === "image_to_video" && ST.endRef) {
      body.end_image_url = ST.endRef.url;
    }
    if (ST.mode === "reference_to_video" && ST.refs.length) {
      var refImgs = stRefsOfKind("image"), refVids = stRefsOfKind("video"), refAuds = stRefsOfKind("audio");
      var allRefs = refImgs.map(function(r) {
        return {
          type: "image_url",
          image_url: {
            url: r.url
          }
        };
      }).concat(refVids.map(function(r) {
        return {
          type: "video_url",
          video_url: {
            url: r.url
          }
        };
      }), refAuds.map(function(r) {
        return {
          type: "audio_url",
          audio_url: {
            url: r.url
          }
        };
      }));
      if (allRefs.length) body.input_references = allRefs;
    }
    var refTag = ST.mode === "reference_to_video" ? stRefTagFor(ST.provider.slug) : null;
    if (refTag) {
      body.prompt = stRewriteRefPrompt(prompt, refTag, stRefsOfKind("image"), stRefsOfKind("video"), stRefsOfKind("audio"));
    }
    url = "/studio/api/generate/video";
  }
  if (window.ohCameraPrompt) body.prompt = window.ohCameraPrompt(body.prompt);
  var dupKey = url + "|" + JSON.stringify(body);
  var last = ST.lastSubmit;
  if (last && last.key === dupKey && Date.now() - last.at < ST_DUP_SUBMIT_WINDOW_MS && String(body.model).indexOf("local/") !== 0) {
    if (!confirm("You already submitted this exact generation {secs}s ago and it may still be rendering (see Your Creations). Generate another copy and be charged again?".replace("{secs}", Math.max(1, Math.round((Date.now() - last.at) / 1e3))))) return;
  }
  ST.lastSubmit = {
    key: dupKey,
    at: Date.now()
  };
  var btn = document.getElementById("stGenBtn");
  btn.disabled = true;
  setTimeout(function() {
    btn.disabled = false;
  }, ST_GENBTN_REENABLE_MS);
  var submits = ST.kind === "video" ? Math.max(1, Math.min(4, parseInt(document.getElementById("stN").value, 10) || 1)) : 1;
  for (var i = 0; i < submits; i++) {
    var b = body;
    if (body.seed !== undefined && i > 0) {
      b = Object.assign({}, body, {
        seed: Math.min(2147483647, body.seed + i)
      });
    }
    stSubmitOne(url, b, prompt);
  }
}

function stSubmitOne(url, body, prompt) {
  var genId = "gen-" + Date.now() + "-" + Math.random().toString(36).slice(2);
  var genMode = ST.kind === "image" ? "images" : "video";
  prependGalleryItem({
    mode: genMode,
    prompt: prompt,
    model: ST.provider.slug,
    status: 200,
    ts: (new Date).toISOString(),
    media_urls: [],
    gen_id: genId,
    params: stReuseParamsFromBody(body)
  });
  fetch(url, {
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
    if (!res.ok) {
      var msg = res.d.error && res.d.error.message || "Generation failed.";
      stShowErr(msg);
      updateGalleryItemByGenId(genId, genMode, [], true, msg);
      return;
    }
    if (ST.kind === "image") {
      var urls = (res.d.data || []).map(function(x) {
        return x.url;
      }).filter(Boolean);
      if (urls.length) {
        updateGalleryItemByGenId(genId, genMode, urls);
      } else {
        updateGalleryItemByGenId(genId, genMode, [], true, "No image returned.");
      }
    } else if (res.d.id) {
      var el = document.querySelector('.studio-item[data-gen-id="' + genId + '"]');
      if (el) el.setAttribute("data-video-id", res.d.id);
      pollVideo(res.d.id);
    } else {
      updateGalleryItemByGenId(genId, genMode, [], true, "No video id returned.");
    }
  }).catch(function() {
    stShowErr("Network error — try again.");
    updateGalleryItemByGenId(genId, genMode, [], true, null);
  });
}

function prependGalleryItem(item) {
  document.getElementById("stEmpty").style.display = "none";
  var gallery = document.getElementById("stGallery");
  gallery.insertBefore(buildItemEl(item), gallery.firstChild);
}

var HISTORY_PAGE_SIZE = 15;

ST.historyPage = 0;

function stChangePage(delta) {
  ST.historyPage = Math.max(0, ST.historyPage + delta);
  loadHistory();
}

function stWatchIfRunning(item) {
  var ageMs = item.ts ? Date.now() - new Date(item.ts).getTime() : Infinity;
  if (item.video_id && !(item.media_urls || []).length && item.status < 400 && (item.running || ageMs < 20 * 60 * 1e3)) {
    pollVideo(item.video_id);
  }
}

var ST_RUN_WATCH = {};

function stWatchRunning(key, items, reload) {
  clearTimeout(ST_RUN_WATCH[key]);
  var ids = items.filter(function(x) {
    return x.running && !x.video_id;
  }).map(function(x) {
    return x.trace_id;
  });
  if (!ids.length) return;
  function tick() {
    fetch("/studio/api/history/running").then(function(r) {
      return r.json();
    }).then(function(d) {
      if (ids.some(function(id) {
        return (d.ids || []).indexOf(id) < 0;
      })) reload(); else ST_RUN_WATCH[key] = setTimeout(tick, 4e3);
    }).catch(function() {
      ST_RUN_WATCH[key] = setTimeout(tick, 4e3);
    });
  }
  ST_RUN_WATCH[key] = setTimeout(tick, 4e3);
}

var ST_TOOL_GALLERY = {
  stRemixView: [ "rmGallery", "remix" ],
  stActView: [ "actGallery", "motion_control" ],
  stEditVideoView: [ "evGallery", "edit_video" ],
  stExtendVideoView: [ "xvGallery", "extend_video" ],
  stReframeVideoView: [ "rfGallery", "reframe_video" ],
  stVideoEnhanceView: [ "vdeGallery", "upscale_video" ],
  stPhotoEnhanceView: [ "pheGallery", "upscale_image" ],
  stPetLipSyncView: [ "plsGallery", "lip_sync" ],
  stFaceSwapPhotoView: [ "fspGallery", "face_swap_image" ],
  stInfluencerView: [ "aiiGallery", "ai_influencer" ]
};

function stListPager(list, page, hasNext, go) {
  var bar = list.nextElementSibling;
  if (!bar || !bar.classList.contains("st-list-pager")) {
    bar = document.createElement("div");
    bar.className = "pager st-list-pager";
    list.parentNode.insertBefore(bar, list.nextSibling);
  }
  bar.style.display = page > 0 || hasNext ? "flex" : "none";
  bar.innerHTML = "";
  function button(label, to, off) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = "btn btn-sm";
    b.textContent = label;
    b.disabled = off;
    b.onclick = function() {
      go(to);
    };
    bar.appendChild(b);
  }
  button("Prev", page - 1, page === 0);
  var label = document.createElement("span");
  label.textContent = "Page {n}".replace("{n}", page + 1);
  bar.appendChild(label);
  button("Next", page + 1, !hasNext);
}

var ST_TOOL_SEQ = {}, ST_TOOL_PAGE = {};

function stLoadToolGallery(viewId) {
  var cfg = ST_TOOL_GALLERY[viewId];
  if (!cfg) return;
  var seq = ST_TOOL_SEQ[viewId] = (ST_TOOL_SEQ[viewId] || 0) + 1;
  var page = ST_TOOL_PAGE[viewId] || 0;
  fetch("/studio/api/history?live=1&limit=" + (HISTORY_PAGE_SIZE + 1) + "&offset=" + page * HISTORY_PAGE_SIZE + "&tool=" + cfg[1]).then(function(r) {
    return r.json();
  }).then(function(d) {
    if (seq !== ST_TOOL_SEQ[viewId] || !d.items) return;
    var items = d.items.slice(0, HISTORY_PAGE_SIZE);
    if (page > 0 && !items.length) {
      ST_TOOL_PAGE[viewId] = page - 1;
      stLoadToolGallery(viewId);
      return;
    }
    var g = document.getElementById(cfg[0]);
    var cards = Array.prototype.filter.call(g.children, function(el) {
      return el.getAttribute("data-video-id");
    });
    items.forEach(function(item) {
      var own = cards.filter(function(el) {
        return (item.job_ids || []).indexOf(el.getAttribute("data-video-id")) >= 0 || item.request_id && el.getAttribute("data-request") === item.request_id;
      })[0];
      if (own) item.video_id = own.getAttribute("data-video-id");
    });
    var listed = items.map(function(x) {
      return x.video_id;
    });
    var local = page > 0 ? [] : Array.prototype.filter.call(g.children, function(el) {
      var id = el.getAttribute("data-video-id");
      return id && !el.hasAttribute("data-saved") && listed.indexOf(id) < 0;
    });
    g.innerHTML = "";
    local.forEach(function(el) {
      g.appendChild(el);
    });
    items.forEach(function(item) {
      var el = buildItemEl(item);
      el.setAttribute("data-saved", "1");
      g.appendChild(el);
      stWatchIfRunning(item);
      if (viewId === "stInfluencerView") aiiCard(el, item);
    });
    if (viewId === "stInfluencerView") aiiListed(g.children.length);
    var empty = viewId === "stPetLipSyncView" && document.getElementById("plsEmpty");
    if (empty && g.children.length) empty.style.display = "none";
    stListPager(g, page, d.items.length > HISTORY_PAGE_SIZE, function(to) {
      ST_TOOL_PAGE[viewId] = to;
      g.innerHTML = "";
      stLoadToolGallery(viewId);
    });
    stWatchRunning(viewId, items, function() {
      stLoadToolGallery(viewId);
    });
  }).catch(function() {});
}

function stTogglePop(e, id) {
  if (e) e.stopPropagation();
  var p = document.getElementById(id), open = !p.classList.contains("open");
  Array.prototype.forEach.call(document.querySelectorAll(".st-pop.open"), function(x) {
    x.classList.remove("open");
  });
  if (open) p.classList.add("open");
}

document.addEventListener("click", function() {
  Array.prototype.forEach.call(document.querySelectorAll(".st-pop.open"), function(x) {
    x.classList.remove("open");
  });
});

function _stPick(popId, v) {
  Array.prototype.forEach.call(document.querySelectorAll("#" + popId + " button"), function(b) {
    b.classList.toggle("on", b.getAttribute("data-v") === v);
  });
}

function stSetFilter(v) {
  document.getElementById("stGallery").setAttribute("data-filter", v);
  _stPick("stFilterPop", v);
  document.getElementById("stFilterBtn").classList.toggle("on", v !== "all");
  try {
    localStorage.setItem("st-gallery-filter", v);
  } catch (e) {}
}

function stSetOutcomeFilter(galleryId, v) {
  document.getElementById(galleryId).setAttribute("data-filter", v);
  _stPick(galleryId + "FilterPop", v);
  document.getElementById(galleryId + "FilterBtn").classList.toggle("on", v !== "all");
}

function stSetView(v) {
  Array.prototype.forEach.call(document.querySelectorAll(".studio-gallery[data-view]"), function(g) {
    g.setAttribute("data-view", v);
  });
  Array.prototype.forEach.call(document.querySelectorAll(".st-view-pop"), function(p) {
    _stPick(p.id, v);
  });
  try {
    localStorage.setItem("st-gallery-view", v);
  } catch (e) {}
}

(function() {
  try {
    var f = localStorage.getItem("st-gallery-filter"), v = localStorage.getItem("st-gallery-view");
    if (f === "image" || f === "video") stSetFilter(f);
    if (v === "large" || v === "small") stSetView(v);
  } catch (e) {}
})();

(function() {
  var a = document.getElementById("stAudio"), c = document.getElementById("stChips");
  if (a && c) c.appendChild(a);
})();

var ST_EDIT_VIEW = {
  edit_video: "stEditVideoView",
  extend_video: "stExtendVideoView",
  reframe_video: "stReframeVideoView",
  upscale_video: "stVideoEnhanceView"
};

var ST_EDIT_TOOLS = [ {
  id: "edit_video",
  label: "Edit Video",
  desc: "Change part of a clip",
  ico: '<path d="M12 3l1.8 4.6L18.5 9l-4.7 1.4L12 15l-1.8-4.6L5.5 9l4.7-1.4z"/><path d="M18 14l.9 2.1L21 17l-2.1.9L18 20l-.9-2.1L15 17l2.1-.9z"/>'
}, {
  id: "extend_video",
  label: "Extend Video",
  desc: "Keep the clip going",
  ico: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M3 15h18M8 4v16M16 4v16"/>'
}, {
  id: "reframe_video",
  label: "Reframe",
  desc: "Resize and reposition for any format",
  ico: '<path d="M5 9V6a1 1 0 0 1 1-1h5M19 15v3a1 1 0 0 1-1 1h-7M5 15v3a1 1 0 0 0 1 1h1"/><path d="M17 3l1 3 3 1-3 1-1 3-1-3-3-1 3-1z"/>'
}, {
  id: "upscale_video",
  label: "Upscale Video",
  desc: "Increase resolution",
  ico: '<path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/>'
} ];

function stRenderVTabs() {
  var box = document.getElementById("stVTabs");
  if (!box || ST.kind !== "video") return;
  var CREATE = [ "text_to_video", "image_to_video", "reference_to_video" ], EDIT = ST_EDIT_TOOLS.map(function(t) {
    return t.id;
  });
  var tabs = [ {
    label: "Create Video",
    go: "text_to_video",
    ids: CREATE
  }, {
    label: "Edit Video",
    go: "edit_video",
    ids: EDIT,
    hub: true
  }, {
    label: "Motion Control",
    go: "motion_control",
    ids: [ "motion_control" ]
  } ];
  var grp = EDIT.indexOf(ST.subtab) !== -1 ? ST.hub ? "hub" : "edit" : CREATE.indexOf(ST.subtab) !== -1 ? "create" : ST.subtab === "motion_control" ? "motion" : ST.subtab === "remix" ? "remix" : "other";
  document.documentElement.setAttribute("data-st-grp", grp);
  var card = document.querySelector("#stGenView .studio-card"), gen = document.getElementById("stGenView"), hub = document.getElementById("stEditHub");
  if (grp === "create" && card) {
    if (box.parentNode !== card) card.insertBefore(box, card.firstChild);
  } else if (grp === "hub" && hub) {
    if (box.parentNode !== hub) hub.insertBefore(box, hub.firstChild);
  } else if (grp === "edit") {
    var tv = document.querySelector("#" + ST_EDIT_VIEW[ST.subtab] + " .tl-left");
    if (tv && box.parentNode !== tv) tv.insertBefore(box, tv.firstChild);
    if (typeof tlDefaultTab === "function") tlDefaultTab(ST_EDIT_VIEW[ST.subtab]);
  } else if (grp === "motion" && document.querySelector("#stActView .act-floating")) {
    var af = document.querySelector("#stActView .act-floating");
    if (box.parentNode !== af) af.insertBefore(box, af.firstChild);
  } else if (gen && box.parentNode !== gen.parentNode) {
    gen.parentNode.insertBefore(box, gen);
  }
  box.classList.toggle("in-card", grp === "create" || grp === "motion" || grp === "edit");
  box.innerHTML = "";
  tabs.forEach(function(t) {
    var b = document.createElement("button");
    b.type = "button";
    b.textContent = t.label;
    if (t.ids.indexOf(ST.subtab) !== -1) b.className = "on";
    b.onclick = function() {
      stSetSubtab("video", t.go, t.hub);
    };
    box.appendChild(b);
  });
  var list = document.getElementById("stHubList");
  if (list) {
    list.innerHTML = "";
    ST_EDIT_TOOLS.forEach(function(t) {
      var it = document.createElement("button");
      it.type = "button";
      it.className = "st-hubitem";
      it.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">' + t.ico + "</svg>" + '<span class="st-hb"><b>' + t.label + "</b><small>" + t.desc + "</small></span>" + '<svg class="st-hc" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg>';
      it.onclick = function() {
        stSetSubtab("video", t.id);
      };
      list.appendChild(it);
    });
  }
}

function stSyncTiles() {
  var c = document.getElementById("stChoose");
  if (!c) return;
  var isV = ST.kind === "video";
  var mode = ST.mode || "", i2v = mode === "image_to_video", r2v = mode.indexOf("reference") === 0;
  var hasStart = i2v && ST.refs.length > 0, hasEnd = !!ST.endRef, hasRefs = r2v && ST.refs.length > 0;
  var endOK = !!(ST.provider && ST.provider.end_image);
  c.style.display = isV ? "grid" : "none";
  c.classList.toggle("has-end", endOK);
  var st = document.getElementById("stChooseStart"), en = document.getElementById("stChooseEnd"), rf = document.getElementById("stChooseRef");
  function fill(b, on, url) {
    b.classList.toggle("filled", on);
    b.style.backgroundImage = on && url ? 'url("' + url + '")' : "";
  }
  fill(st, hasStart, hasStart && ST.refs[0].kind === "image" ? ST.refs[0].url : "");
  en.style.display = endOK ? "" : "none";
  fill(en, hasEnd, hasEnd ? ST.endRef.url : "");
  st.classList.toggle("dim", hasRefs);
  en.classList.toggle("dim", hasRefs);
  rf.style.display = hasRefs ? "none" : "";
  rf.classList.toggle("dim", hasStart || hasEnd);
  rf.title = hasStart || hasEnd ? "Remove the start/end frame (×) before adding reference media." : "";
  st.title = en.title = hasRefs ? "Remove the reference media (×) before adding a start or end frame." : "";
  if (isV) document.getElementById("stRefs").style.display = hasRefs ? "flex" : "none";
}

function stEnsureMode(mode, fn) {
  if (ST.mode === mode) {
    fn();
    return;
  }
  ST.afterApply = fn;
  stSetSubtab("video", mode);
}

function stTileClick(which, btn) {
  if (btn.classList.contains("filled")) return;
  var m0 = ST.mode || "", hasFrames = m0 === "image_to_video" && ST.refs.length > 0 || !!ST.endRef, hasRefs0 = m0.indexOf("reference") === 0 && ST.refs.length > 0;
  if (which === "ref" && hasFrames) {
    stShowErr("Remove the start/end frame (×) before adding reference media.");
    return;
  }
  if (which !== "ref" && hasRefs0) {
    stShowErr("Remove the reference media (×) before adding a start or end frame.");
    return;
  }
  if (which === "end") {
    stEnsureMode("image_to_video", function() {
      var f = document.getElementById("stEndFile");
      if (f) f.click();
    });
    return;
  }
  var mode = which === "start" ? "image_to_video" : "reference_to_video";
  stEnsureMode(mode, function() {
    mpOpen("uploads", btn);
  });
}

function stTileRemove(which, ev) {
  ev.stopPropagation();
  var el = which === "end" ? document.querySelector("#stRefs .studio-end-ref .rm") : ST.refs[0] && ST.refs[0].el && ST.refs[0].el.querySelector(".rm");
  if (el) el.click();
}

function stAfterRefRemoved() {
  stSyncTiles();
  if (ST.kind === "image" && !ST.refs.length) stSetImageRefMode("text_to_image");
  if (ST.kind === "video" && ST.mode !== "text_to_video" && !ST.refs.length && !ST.endRef) stSetSubtab("video", "text_to_video");
}

function stRenderMHero() {
  var n = document.getElementById("stMHName"), sub = document.getElementById("stMHSub");
  if (!n || !ST.model) return;
  n.textContent = ST.model.label;
  sub.textContent = [ ST.model.creator, ST.provider && ST.provider.provider ].filter(Boolean).join(" · ");
}

function stSetRTab(t, byUser) {
  document.documentElement.setAttribute("data-st-tab", t);
  if (byUser !== false) ST.rtabChosen = true;
}

document.documentElement.setAttribute("data-st-tab", "history");

function stRefreshHero() {
  fetch("/studio/api/history?live=1&limit=1&kind=image").then(function(r) {
    return r.json();
  }).then(function(d) {
    document.documentElement.setAttribute("data-st-has-images", (d.items || []).length ? "1" : "0");
  }).catch(function() {});
}

function loadHistory() {
  stRefreshHero();
  var offset = ST.historyPage * HISTORY_PAGE_SIZE;
  fetch("/studio/api/history?live=1&limit=" + (HISTORY_PAGE_SIZE + 1) + "&offset=" + offset).then(function(r) {
    return r.json();
  }).then(function(d) {
    var items = d.items || [];
    var hasNext = items.length > HISTORY_PAGE_SIZE;
    items = items.slice(0, HISTORY_PAGE_SIZE);
    var isEmpty = items.length === 0 && ST.historyPage === 0;
    if (!ST.rtabChosen) stSetRTab(isEmpty ? "how" : "history", false);
    document.getElementById("stEmpty").style.display = isEmpty ? "block" : "none";
    var pager = document.getElementById("stPager");
    pager.style.display = ST.historyPage > 0 || hasNext ? "flex" : "none";
    document.getElementById("stPrevBtn").disabled = ST.historyPage === 0;
    document.getElementById("stNextBtn").disabled = !hasNext;
    document.getElementById("stPageLbl").textContent = "Page {n}".replace("{n}", ST.historyPage + 1);
    var gallery = document.getElementById("stGallery");
    gallery.innerHTML = "";
    items.forEach(function(item) {
      gallery.appendChild(buildItemEl(item));
      stWatchIfRunning(item);
    });
    stWatchRunning("stGallery", items, loadHistory);
  }).catch(function() {});
}
