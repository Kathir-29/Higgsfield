var _TOOL_SLUG_TO_KIND = {
  "face-swap": "faceswap",
  "avatar-video": "avatarvideo",
  act: "act",
  remix: "remix",
  "photo-enhance": "photoenhance",
  "video-enhance": "videoenhance",
  "video-upscale": "videoupscale",
  "pet-lip-sync": "petlipsync",
  "voice-studio": "voicestudio",
  "edit-video": "editvideo",
  "extend-video": "extendvideo",
  "reframe-video": "reframevideo",
  "language-swap": "languageswap",
  "lip-sync": "lipsync"
};

var _KIND_TO_TOOL_SLUG = {};

Object.keys(_TOOL_SLUG_TO_KIND).forEach(function(slug) {
  _KIND_TO_TOOL_SLUG[_TOOL_SLUG_TO_KIND[slug]] = slug;
});

function stOpenTool(toolId) {
  var slug = _KIND_TO_TOOL_SLUG[toolId];
  if (slug && location.pathname !== "/studio/tools/" + slug) {
    history.pushState({
      kind: toolId
    }, "", "/studio/tools/" + slug);
  }
  stSetKind(toolId);
}

window.addEventListener("popstate", function() {
  stSetKind(_kindForPathname(location.pathname));
  _applyTabParam();
});

function _kindForPathname(pathname) {
  if (pathname === "/studio/assets") return "elements";
  var q = pathname === "/studio" || pathname === "/studio/nsfw" ? location.search.match(/[?&]kind=(image|video|audio)(?:&|$)/) : null;
  if (q) return q[1] === "audio" ? "voicestudio" : q[1];
  var m = pathname.match(/^\/studio\/tools\/([a-z0-9-]+)$/);
  if (m && _TOOL_SLUG_TO_KIND[m[1]]) return _TOOL_SLUG_TO_KIND[m[1]];
  return "video";
}

function stWantModel(modelKey, tab) {
  var f = function() {
    if (ST.subtab !== tab) {
      ST.afterApply = f;
      return;
    }
    var g = modelsForMode().find(function(m) {
      return m.key === modelKey;
    });
    if (g) stPickModel(g);
  };
  ST.afterApply = f;
}

window.stWantModel = stWantModel;

var ST_TOOL_SELECT = {
  upscale_image: "pheModel",
  edit_video: "evModel",
  extend_video: "xvModel",
  reframe_video: "rfModel",
  upscale_video: "vdeModel",
  motion_control: "actModel",
  lip_sync: "plsModel"
};

function stPickInTool(tab, ids) {
  var selId = ST_TOOL_SELECT[tab], tries = 0;
  if (!selId) return;
  var timer = setInterval(function() {
    var sel = document.getElementById(selId);
    var have = sel ? Array.prototype.map.call(sel.options, function(o) {
      return o.value;
    }) : [];
    var id = ids.find(function(x) {
      return have.indexOf(x) >= 0;
    });
    if (id) {
      clearInterval(timer);
      sel.value = id;
      sel.dispatchEvent(new Event("change"));
      stMiniPickerRefresh(selId);
      return;
    }
    if (tab === "motion_control" && have.length && typeof actSetOrientation === "function") actSetOrientation("video");
    if (++tries > 50) clearInterval(timer);
  }, 200);
}

function _applyTabParam() {
  if (location.pathname !== "/studio" && location.pathname !== "/studio/nsfw") return;
  var m = location.search.match(/[?&]tab=([a-z_]+)(?:&|$)/);
  if (!m) return;
  var k = _kindForPathname(location.pathname);
  if (m[1] === "edit_image") m[1] = "text_to_image";
  var mm = location.search.match(/[?&]model=([^&]+)/), pm = location.search.match(/[?&]pick=([^&]+)/);
  if (pm) stPickInTool(m[1], decodeURIComponent(pm[1]).split(",")); else if (mm) stWantModel(decodeURIComponent(mm[1]), m[1]);
  if (mm) history.replaceState(history.state, "", location.pathname + location.search.replace(/&(model|pick)=[^&]*/g, ""));
  try {
    if (k === "voicestudio") {
      if (typeof vstSetSubtab === "function") vstSetSubtab(m[1]);
    } else if ((k === "image" || k === "video") && SUBTABS[k].some(function(s) {
      return s.id === m[1];
    })) stSetSubtab(k, m[1]);
  } catch (e) {}
}

(function() {
  try {
    var want = JSON.parse(localStorage.getItem("llmr_create") || "null");
    localStorage.removeItem("llmr_create");
    if (want && location.pathname === "/studio" && !location.search && Date.now() - want.t < 24 * 3600 * 1e3) {
      history.replaceState(history.state, "", want.url);
    }
  } catch (e) {}
})();

stSetKind(_kindForPathname(location.pathname));

_applyTabParam();

loadHistory();
