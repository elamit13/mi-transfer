// ==UserScript==
// @name         Mi Transfer - Descargador de Videos IDM
// @namespace    https://github.com/elamit13/mi-transfer
// @version      1.0.0
// @description  Botón flotante inteligente estilo IDM para descargar videos y transmisiones directamente a Mi Transfer.
// @author       Mi Transfer
// @match        *://*/*
// @grant        GM_xmlhttpRequest
// @grant        GM_setValue
// @grant        GM_getValue
// @connect      127.0.0.1
// @run-at       document_idle
// ==/UserScript==

(function () {
  "use strict";

  if (window.__miTransferUserscriptInjected) return;
  window.__miTransferUserscriptInjected = true;

  const BRIDGE_URL = "http://127.0.0.1:16890";
  let activeVideo = null;
  let overlayRoot = null;
  let panelEl = null;
  let dragHandleEl = null;
  let quickBtn = null;
  let resBtn = null;
  let dropdownEl = null;
  let statusBadge = null;

  let cachedQualitiesUrl = "";
  let cachedChoices = null;
  let selectedQuality = "1080p";

  let userCustomPos = null;
  let isDragging = false;
  let dragStartX = 0;
  let dragStartY = 0;
  let panelStartLeft = 0;
  let panelStartTop = 0;

  try {
    const saved = typeof GM_getValue === "function" ? GM_getValue("idmOverlayPos", null) : null;
    if (saved && typeof saved.left === "number") userCustomPos = saved;
  } catch (_e) {}

  function isStreamSite() {
    const h = location.hostname.toLowerCase();
    return (
      h.includes("youtube.com") ||
      h.includes("youtu.be") ||
      h.includes("vimeo.com") ||
      h.includes("twitch.tv") ||
      h.includes("dailymotion.com") ||
      h.includes("tiktok.com")
    );
  }

  function getEffectiveStreamUrl(videoEl) {
    if (isStreamSite()) return location.href;
    if (videoEl) {
      const src = videoEl.currentSrc || videoEl.src || "";
      if (src && !src.startsWith("blob:") && !src.toLowerCase().includes("un1v3rs4l.mp4")) {
        return src;
      }
    }
    return location.href;
  }

  function cleanPageMovieTitle() {
    const raw = (document.title || "").trim();
    if (!raw) return "";
    return raw
      .replace(/^\(\d+\)\s*/, "")
      .replace(/\s*[-|]\s*(YouTube|Cuevana.*|Ver.*)/i, "")
      .replace(/^Ver\s+/i, "")
      .replace(/\s+online\s+gratis.*$/i, "")
      .trim();
  }

  function updateOverlayButtonLabel() {
    if (!quickBtn || !resBtn) return;
    let resText = selectedQuality || "1080p";
    if (activeVideo && activeVideo.videoHeight > 0) {
      resText = `${activeVideo.videoHeight}p`;
    }
    quickBtn.textContent = "⬇ Descargar";
    resBtn.textContent = `Calidad/${resText} ▾`;
  }

  function sendBridgeRequest(endpoint, payload, cb) {
    const url = `${BRIDGE_URL}${endpoint}`;
    if (typeof GM_xmlhttpRequest === "function") {
      GM_xmlhttpRequest({
        method: "POST",
        url: url,
        headers: { "Content-Type": "application/json" },
        data: JSON.stringify(payload),
        onload: (res) => {
          try {
            cb(null, JSON.parse(res.responseText));
          } catch (e) {
            cb(e);
          }
        },
        onerror: (err) => cb(err),
      });
    } else {
      fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      })
        .then((r) => r.json())
        .then((data) => cb(null, data))
        .catch((err) => cb(err));
    }
  }

  function createOverlay() {
    if (overlayRoot) return;
    const host = document.createElement("div");
    host.id = "mi-transfer-idm-host";
    host.style.cssText =
      "position:fixed;z-index:2147483647;top:0;left:0;width:0;height:0;pointer-events:none;";
    const shadow = host.attachShadow({ mode: "open" });

    const style = document.createElement("style");
    style.textContent = `
      .idm-bar {
        position: fixed;
        pointer-events: auto;
        display: none;
        align-items: center;
        gap: 6px;
        background: linear-gradient(135deg, rgba(15, 23, 42, 0.96), rgba(15, 118, 110, 0.96));
        color: #f8fafc;
        padding: 5px 9px;
        border-radius: 8px;
        border: 1px solid rgba(46, 204, 113, 0.6);
        box-shadow: 0 6px 18px rgba(0, 0, 0, 0.5);
        font-family: system-ui, -apple-system, sans-serif;
        font-size: 12px;
        font-weight: 600;
        user-select: none;
        backdrop-filter: blur(6px);
      }
      .idm-drag-handle {
        cursor: grab;
        padding: 2px 5px;
        color: #94a3b8;
      }
      .idm-btn {
        background: #10b981;
        color: #ffffff;
        border: none;
        border-radius: 6px;
        padding: 4px 10px;
        font-size: 12px;
        font-weight: bold;
        cursor: pointer;
        display: flex;
        align-items: center;
        gap: 4px;
        box-shadow: 0 2px 6px rgba(16, 185, 129, 0.4);
      }
      .idm-btn:hover { background: #059669; }
      .idm-select-btn {
        background: rgba(30, 41, 59, 0.85);
        color: #34d399;
        border: 1px solid rgba(52, 211, 153, 0.4);
        border-radius: 6px;
        padding: 4px 8px;
        font-size: 11px;
        font-weight: 600;
        cursor: pointer;
      }
      .idm-select-btn:hover { background: rgba(51, 65, 85, 0.9); }
      .idm-dropdown {
        position: fixed;
        pointer-events: auto;
        z-index: 2147483647;
        background: #0f172a;
        border: 1px solid rgba(46, 204, 113, 0.55);
        border-radius: 8px;
        box-shadow: 0 10px 25px rgba(0,0,0,0.65);
        display: none;
        flex-direction: column;
        padding: 4px;
        min-width: 140px;
      }
      .idm-option {
        padding: 6px 10px;
        color: #e2e8f0;
        font-size: 12px;
        border-radius: 5px;
        cursor: pointer;
        display: flex;
        justify-content: space-between;
      }
      .idm-option:hover {
        background: rgba(16, 185, 129, 0.25);
        color: #ffffff;
      }
      .idm-status {
        font-size: 11px;
        color: #a7f3d0;
        margin-left: 3px;
      }
    `;

    panelEl = document.createElement("div");
    panelEl.className = "idm-bar";

    dragHandleEl = document.createElement("span");
    dragHandleEl.className = "idm-drag-handle";
    dragHandleEl.textContent = "⠿";
    dragHandleEl.title = "Arrastra para mover";

    quickBtn = document.createElement("button");
    quickBtn.className = "idm-btn";
    quickBtn.textContent = "⬇ Descargar";

    resBtn = document.createElement("button");
    resBtn.className = "idm-select-btn";
    resBtn.textContent = "Calidad/1080p ▾";

    statusBadge = document.createElement("span");
    statusBadge.className = "idm-status";

    dropdownEl = document.createElement("div");
    dropdownEl.className = "idm-dropdown";

    const startDrag = (e) => {
      if (e.button !== 0) return;
      const tag = (e.target && e.target.tagName) || "";
      if (tag === "BUTTON" || (e.target && e.target.closest && e.target.closest(".idm-dropdown"))) return;
      e.preventDefault();
      e.stopPropagation();
      isDragging = true;
      dragStartX = e.clientX;
      dragStartY = e.clientY;
      const rect = panelEl.getBoundingClientRect();
      panelStartLeft = rect.left;
      panelStartTop = rect.top;
    };

    dragHandleEl.addEventListener("mousedown", startDrag);
    panelEl.addEventListener("mousedown", startDrag);

    window.addEventListener(
      "mousemove",
      (e) => {
        if (!isDragging || !panelEl) return;
        const dx = e.clientX - dragStartX;
        const dy = e.clientY - dragStartY;
        const newLeft = Math.max(4, Math.min(window.innerWidth - 120, panelStartLeft + dx));
        const newTop = Math.max(4, Math.min(window.innerHeight - 36, panelStartTop + dy));
        panelEl.style.left = `${newLeft}px`;
        panelEl.style.top = `${newTop}px`;
        userCustomPos = { left: newLeft, top: newTop };
        if (typeof GM_setValue === "function") GM_setValue("idmOverlayPos", userCustomPos);
      },
      true
    );

    window.addEventListener(
      "mouseup",
      () => {
        isDragging = false;
      },
      true
    );

    quickBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      triggerDownload(selectedQuality);
    });

    resBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      toggleDropdown();
    });

    panelEl.appendChild(dragHandleEl);
    panelEl.appendChild(quickBtn);
    panelEl.appendChild(resBtn);
    panelEl.appendChild(statusBadge);

    shadow.appendChild(style);
    shadow.appendChild(panelEl);
    shadow.appendChild(dropdownEl);

    document.documentElement.appendChild(host);
    overlayRoot = host;
  }

  function triggerDownload(quality) {
    if (!quickBtn) return;
    const targetUrl = getEffectiveStreamUrl(activeVideo);
    quickBtn.textContent = "⏳ Enviando...";

    sendBridgeRequest(
      "/api/enqueue",
      {
        urls: [targetUrl],
        quality: quality || "1080p",
        source_page: location.href,
        filename: cleanPageMovieTitle(),
      },
      (err, resp) => {
        if (!err && resp && (resp.status === "queued" || resp.status === "ok")) {
          quickBtn.textContent = "✓ ¡Descargando!";
          setTimeout(updateOverlayButtonLabel, 2200);
        } else {
          quickBtn.textContent = "⚠ Reintentar";
          setTimeout(updateOverlayButtonLabel, 2500);
        }
      }
    );
  }

  function toggleDropdown() {
    if (!dropdownEl || !resBtn) return;
    if (dropdownEl.style.display === "flex") {
      dropdownEl.style.display = "none";
      return;
    }

    const rect = resBtn.getBoundingClientRect();
    dropdownEl.style.left = `${Math.max(4, rect.left - 20)}px`;
    dropdownEl.style.top = `${rect.bottom + 6}px`;
    dropdownEl.innerHTML = "";

    const targetUrl = getEffectiveStreamUrl(activeVideo);

    const renderOptions = (items) => {
      dropdownEl.innerHTML = "";
      items.forEach((q) => {
        const opt = document.createElement("div");
        opt.className = "idm-option";
        opt.textContent = q.label;
        opt.addEventListener("click", () => {
          selectedQuality = q.val;
          dropdownEl.style.display = "none";
          updateOverlayButtonLabel();
          triggerDownload(q.val);
        });
        dropdownEl.appendChild(opt);
      });
      dropdownEl.style.display = "flex";
    };

    if (cachedChoices && cachedQualitiesUrl === targetUrl) {
      renderOptions(cachedChoices);
      return;
    }

    const standardQualities = [
      { label: "1080p (Full HD)", val: "1080p" },
      { label: "720p (HD)", val: "720p" },
      { label: "480p (SD)", val: "480p" },
      { label: "Mejor disponible", val: "best" },
      { label: "Solo Audio (MP3)", val: "audio" },
    ];
    renderOptions(standardQualities);

    if (isStreamSite() || targetUrl.includes("youtube.com") || targetUrl.includes("youtu.be")) {
      sendBridgeRequest(`/api/formats?url=${encodeURIComponent(targetUrl)}`, {}, (err, res) => {
        if (!err && res && Array.isArray(res.formats) && res.formats.length > 0) {
          cachedChoices = res.formats.map((f) => ({
            label: `${f.format_note || f.resolution || f.format_id} (${f.ext || "mp4"})`,
            val: f.format_id || f.resolution || "best",
          }));
          cachedChoices.push({ label: "Solo Audio (MP3)", val: "audio" });
          cachedQualitiesUrl = targetUrl;
          if (dropdownEl.style.display === "flex") {
            renderOptions(cachedChoices);
          }
        }
      });
    }
  }

  document.addEventListener("click", (e) => {
    if (dropdownEl && dropdownEl.style.display === "flex") {
      dropdownEl.style.display = "none";
    }
  });

  function positionOverlayForVideo(video) {
    if (!panelEl || !video) return;
    const rect = video.getBoundingClientRect();
    if (rect.width < 120 || rect.height < 80) return;

    if (userCustomPos) {
      panelEl.style.left = `${userCustomPos.left}px`;
      panelEl.style.top = `${userCustomPos.top}px`;
    } else {
      panelEl.style.left = `${Math.max(8, rect.right - 230)}px`;
      panelEl.style.top = `${Math.max(8, rect.top + 10)}px`;
    }
    panelEl.style.display = "flex";
  }

  function inspectVideos() {
    const videos = Array.from(document.querySelectorAll("video"));
    for (const v of videos) {
      if (v.offsetWidth > 160 && v.offsetHeight > 100) {
        activeVideo = v;
        createOverlay();
        positionOverlayForVideo(v);
        updateOverlayButtonLabel();
        return;
      }
    }
    if (panelEl && !userCustomPos && (!activeVideo || activeVideo.offsetWidth < 50)) {
      panelEl.style.display = "none";
    }
  }

  setInterval(inspectVideos, 1500);
  window.addEventListener("scroll", () => {
    if (activeVideo && !userCustomPos) positionOverlayForVideo(activeVideo);
  });
  window.addEventListener("resize", () => {
    if (activeVideo && !userCustomPos) positionOverlayForVideo(activeVideo);
  });
})();
