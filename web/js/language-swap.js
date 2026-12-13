(function() {
  const el = id => document.getElementById("ls" + id);
  const form = el("Form");
  if (!form) return;
  const lang = el("Lang"), file = el("File"), preview = el("Preview"), pick = el("Pick");
  const consent = el("Consent"), go = el("Go"), status = el("Status");
  const names = new Intl.DisplayNames([ document.documentElement.lang || "en" ], {
    type: "language"
  });
  for (const code of [ "ko", "en", "zh", "ja", "de", "fr", "pt-BR", "th", "id", "vi", "ms", "fil", "it", "ru", "nl", "pl", "tr", "sv", "es-ES", "es-MX", "ar", "pt-PT", "fi", "da", "no", "cs", "hu", "el", "ro", "hi" ]) lang.add(new Option(names.of(code), code));
  let ready = false, busy = false, url = "";
  function sync() {
    go.disabled = busy || !ready || !consent.checked;
    pick.disabled = file.disabled = lang.disabled = consent.disabled = busy;
    el("Code").textContent = lang.value.split("-")[0].toUpperCase();
  }
  lang.onchange = consent.onchange = sync;
  pick.onclick = () => file.click();
  file.onchange = () => {
    const clip = file.files[0];
    if (!clip) return;
    ready = consent.checked = false;
    url = status.textContent = "";
    sync();
    if (preview.src) URL.revokeObjectURL(preview.src);
    preview.hidden = true;
    preview.removeAttribute("src");
    pick.textContent = "Choose another video";
    if (!/[.](mov|mp4)$/i.test(clip.name) || clip.size > 50 * 1024 * 1024) {
      status.textContent = "Choose an MP4 or MOV up to 50 MB.";
      return;
    }
    preview.onerror = () => {
      ready = false;
      sync();
      status.textContent = "Cannot preview this file. Try an H.264 MP4.";
    };
    preview.onloadedmetadata = () => {
      const seconds = preview.duration;
      if (!(seconds >= 4 && seconds <= 360)) {
        status.textContent = "Choose a video between 4 seconds and 6 minutes.";
        return;
      }
      preview.hidden = false;
      pick.style.minHeight = "0";
      pick.textContent = "Replace video";
      ready = true;
      status.textContent = "Estimated cost $" + (Math.ceil(seconds) * .0048).toFixed(3);
      sync();
    };
    preview.src = URL.createObjectURL(clip);
  };
  form.onsubmit = async event => {
    event.preventDefault();
    if (go.disabled) return;
    busy = true;
    sync();
    try {
      preview.pause();
      if (!url) {
        status.textContent = "Uploading…";
        const upload = await stToolUpload(file.files[0], pick);
        if (!upload.ok || !upload.d.url) throw Error(upload.d?.error?.message || "Upload failed.");
        url = upload.d.url;
      }
      status.textContent = "Dubbing… Keep this page open.";
      const response = await fetch("/studio/api/language-swap", {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          video_url: url,
          language: lang.value,
          consent: consent.checked
        })
      });
      const result = await response.json();
      if (!response.ok) throw Error(result.error?.message || "Dubbing failed.");
      const files = result.data.filter(f => /^https?:/.test(f.url));
      const video = files.find(f => f.type === "video" || f.content_type?.startsWith("video/"));
      const row = document.createElement("article");
      const title = document.createElement("h3");
      title.textContent = file.files[0].name + " · " + names.of(lang.value);
      row.append(title);
      if (video) {
        const player = document.createElement("video");
        player.controls = player.playsInline = true;
        player.src = video.url;
        row.append(player);
      }
      for (const f of files) {
        const a = document.createElement("a");
        a.href = f.url;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.textContent = {
          video: "Video",
          mixed: "Audio",
          subtitle: "Subtitles"
        }[f.type] || f.name || "Open file";
        row.append(a);
      }
      el("Guide").hidden = true;
      el("Results").prepend(row);
      status.textContent = video ? "Ready. Save your files before leaving." : "No video returned. Check the available files.";
    } catch (err) {
      status.textContent = err.message;
    } finally {
      busy = false;
      sync();
    }
  };
})();
