// @ts-check
/**
 * Main controller for the zero-install polyglot-png Web Studio (TR/EN, Split-Pane,
 * Size Budget, SHA-256 verification, AES-256-GCM lock/unlock, LSB Bit-Plane, and Social Media Simulator).
 */
(function (global) {
  "use strict";

  const { packer, templates } = global.PolyglotPng;

  const I18N = {
    tr: {
      studioTag: "Web Stüdyosu",
      subtitle: "Sıfır kurulum • %100 tarayıcı içi PNG chunk motoru • Python CLI ile tam ikili uyumlu",
      tabPack: "1. Paketle",
      tabDecode: "2. Çöz & Çalıştır",
      tabXray: "3. PNG X-Ray",
      bannerReady: "Hazır — kapak PNG'nizi ve HTML uygulamanızı seçin veya tek tıkla örnek polyglot PNG üretin.",
      coverTitle: "Kapak Görseli (.png)",
      genCover: "Örnek Kapak Oluştur",
      coverDropHint: "Bir .png dosyasını buraya sürükleyin veya seçin",
      pickPng: "PNG Dosyası Seç",
      optCompress: "Deflate Sıkıştırma",
      optStrip: "Metadata Temizle",
      optSha: "SHA-256 Bütünlük",
      passwordLabel: "Parola Koruması (opsiyonel — AES-256-GCM kilit ekranı):",
      btnDownloadPng: "Polyglot PNG İndir",
      btnPreviewXray: "Önizle & X-Ray İncele",
      htmlTitle: "Gömülecek HTML Uygulaması",
      btnLiveSplitOn: "Canlı Bölme: Açık",
      btnLiveSplitOff: "Canlı Bölme: Kapalı",
      loadHtml: ".html Yükle",
      presetsLabel: "Hazır şablonlar:",
      tplCard: "İnteraktif Kartvizit",
      tplSnake: "Neon Yılan Oyunu",
      tplNotes: "Şifreli Not Kasası",
      tplLiving: "Yaşayan Not Defteri",
      livePreviewLabel: "● Canlı Sandbox Önizleme",
      decodeTitle: "Polyglot PNG Çözücü & Canlı Önizleme",
      btnShowSource: "HTML Kaynağını Göster",
      btnDownloadHtml: "HTML İndir",
      decodeDropHint: "Herhangi bir polyglot .png dosyasını buraya sürükleyin",
      pickPolyPng: "Polyglot PNG Seç",
      btnUnlock: "Kilidi Aç",
      sandboxNote: "Gömülü uygulama üst sayfadan (origin/DOM/çerezler) tamamen izole çalışır.",
      xrayTitle: "PNG X-Ray — İkili Chunk Haritası",
      btnLsbInspect: "LSB Bit-Plane Görüntüleyici",
      btnSocialSim: "Sosyal Medya Simülasyonu (WhatsApp / X)",
      xrayEmpty: "Chunk haritasını görmek için önce bir polyglot PNG önizleyin veya sürükleyin.",
      lsbHeading: "LSB Bit-Plane Analizi (Bit 0 × 255) & PGLS Çözücü",
      socialHeading: "Sosyal Medya Yeniden Kodlama Simülasyonu (Canvas Re-Encode)",
      colSize: "Boyut",
      colDetail: "Detay",
      footerNote: "Not: Yerel disk ve GitHub Releases dosyayı bayt-bayt korur; sosyal medya platformları PNG'leri yeniden sıkıştırdığı için ek tEXt chunk'larını silebilir.",
    },
    en: {
      studioTag: "Web Studio",
      subtitle: "Zero-install • 100% in-browser PNG chunk engine • Binary-compatible with Python CLI",
      tabPack: "1. Pack",
      tabDecode: "2. Decode & Run",
      tabXray: "3. PNG X-Ray",
      bannerReady: "Ready — pick a cover PNG and HTML app, or generate a sample polyglot PNG in one click.",
      coverTitle: "Cover Image (.png)",
      genCover: "Generate Sample Cover",
      coverDropHint: "Drop a .png file here or click to select",
      pickPng: "Choose PNG File",
      optCompress: "Deflate Compress",
      optStrip: "Strip Metadata",
      optSha: "SHA-256 Integrity",
      passwordLabel: "Password Protection (optional — AES-256-GCM lock screen):",
      btnDownloadPng: "Download Polyglot PNG",
      btnPreviewXray: "Preview & X-Ray",
      htmlTitle: "HTML App Payload",
      btnLiveSplitOn: "Live Split: On",
      btnLiveSplitOff: "Live Split: Off",
      loadHtml: "Load .html",
      presetsLabel: "Presets:",
      tplCard: "Business Card",
      tplSnake: "Neon Snake",
      tplNotes: "Encrypted Vault",
      tplLiving: "Living Notebook",
      livePreviewLabel: "● Live Sandbox Preview",
      decodeTitle: "Polyglot PNG Decoder & Live Preview",
      btnShowSource: "Toggle HTML Source",
      btnDownloadHtml: "Download HTML",
      decodeDropHint: "Drop any polyglot .png file here to decode and run",
      pickPolyPng: "Choose Polyglot PNG",
      btnUnlock: "Unlock",
      sandboxNote: "Embedded app runs completely isolated from the host page origin, DOM, and storage.",
      xrayTitle: "PNG X-Ray — Binary Chunk Map",
      btnLsbInspect: "LSB Bit-Plane Viewer",
      btnSocialSim: "Social Media Simulator (WhatsApp / X)",
      xrayEmpty: "Preview or drop a polyglot PNG first to inspect its binary chunk layout.",
      lsbHeading: "LSB Bit-Plane Analysis (Bit 0 × 255) & PGLS Extractor",
      socialHeading: "Social Media Re-Encode Simulator (Canvas Re-Encode)",
      colSize: "Size",
      colDetail: "Detail",
      footerNote: "Note: Local disk and GitHub Releases preserve PNG bytes exactly; social platforms re-encode images and strip ancillary tEXt chunks.",
    },
  };

  const state = {
    lang: "tr",
    liveSplit: false,
    coverBytes: /** @type {Uint8Array | null} */ (null),
    coverName: "cover.png",
    lastPackedBytes: /** @type {Uint8Array | null} */ (null),
    lastDecodedBytes: /** @type {Uint8Array | null} */ (null),
    lastDecodedName: "",
    decodedHtml: /** @type {string | null} */ (null),
    inspection: /** @type {any} */ (null),
  };

  /** @param {string} id */
  const $ = (id) => /** @type {HTMLElement} */ (document.getElementById(id));

  /** @param {number} bytes */
  function fmtBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  /** @param {number} crc */
  function fmtCrc(crc) {
    return "0x" + crc.toString(16).toUpperCase().padStart(8, "0");
  }

  /** @param {Uint8Array} bytes */
  function hexDump(bytes) {
    const lines = [];
    for (let i = 0; i < bytes.length; i += 16) {
      const slice = bytes.subarray(i, i + 16);
      const hex = Array.from(slice)
        .map((b) => b.toString(16).padStart(2, "0"))
        .join(" ")
        .padEnd(47, " ");
      const ascii = Array.from(slice)
        .map((b) => (b >= 32 && b <= 126 ? String.fromCharCode(b) : "."))
        .join("");
      lines.push(`${i.toString(16).padStart(4, "0")}  ${hex}  |${ascii}|`);
    }
    return lines.join("\n");
  }

  /** @param {string} lang */
  function applyLang(lang) {
    state.lang = lang === "en" ? "en" : "tr";
    document.documentElement.lang = state.lang;
    const dict = I18N[state.lang];
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (key && dict[key]) el.textContent = dict[key];
    });
    $("liveSplitBtn").textContent = state.liveSplit ? dict.btnLiveSplitOn : dict.btnLiveSplitOff;
    document.querySelectorAll(".lang-btn").forEach((b) => {
      b.classList.toggle("active", b.getAttribute("data-lang") === state.lang);
    });
    updateSizeBudget();
  }

  /** @param {string} msg @param {boolean} [isErr=false] */
  function showBanner(msg, isErr = false) {
    const el = $("statusBanner");
    el.textContent = msg;
    el.className = isErr ? "banner err" : "banner ok";
  }

  /** @param {string} tabName */
  function switchTab(tabName) {
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-tab") === tabName);
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.id === `tab-${tabName}`);
    });
  }

  function updateSizeBudget() {
    const pngLen = state.coverBytes ? state.coverBytes.length : 0;
    const htmlStr = /** @type {HTMLTextAreaElement} */ ($("htmlEditor")).value || "";
    const htmlLen = new TextEncoder().encode(htmlStr).length;
    const compress = /** @type {HTMLInputElement} */ ($("compressToggle")).checked;
    const estPayload = compress ? Math.round(htmlLen * 0.48) + 460 : Math.round(htmlLen * 1.34) + 380;
    const total = Math.max(pngLen + estPayload, 1);
    const pngPct = Math.round((pngLen / total) * 100);
    const htmlPct = 100 - pngPct;

    $("budgetPng").style.width = `${pngPct}%`;
    $("budgetHtml").style.width = `${htmlPct}%`;
    $("budgetLabel").textContent =
      state.lang === "en"
        ? `Estimated budget: Cover PNG ${fmtBytes(pngLen)} (${pngPct}%) + Payload ~${fmtBytes(estPayload)} (${htmlPct}%)`
        : `Tahmini bütçe: Kapak PNG ${fmtBytes(pngLen)} (%${pngPct}) + Yük ~${fmtBytes(estPayload)} (%${htmlPct})`;
  }

  /** @param {Uint8Array} bytes @param {string} name */
  function setCoverPng(bytes, name) {
    state.coverBytes = bytes;
    state.coverName = name;
    const url = URL.createObjectURL(new Blob([bytes], { type: "image/png" }));
    const img = /** @type {HTMLImageElement} */ ($("coverPreview"));
    img.src = url;
    img.style.display = "block";
    $("coverMeta").textContent = `${name} (${fmtBytes(bytes.length)})`;
    updateSizeBudget();
  }

  /** @param {Uint8Array} bytes @param {string} filename @param {string} mime */
  function downloadBytes(bytes, filename, mime) {
    const blob = new Blob([bytes], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  /** @param {string} type @param {boolean} isPolyglot */
  function chunkColor(type, isPolyglot) {
    if (isPolyglot) return "#10b981";
    if (type === "IHDR") return "#38bdf8";
    if (type === "IDAT") return "#6366f1";
    if (type === "IEND") return "#f43f5e";
    if (type === "ZIP") return "#c084fc";
    if (type === "PLTE" || type === "tRNS") return "#f59e0b";
    return "#94a3b8";
  }

  /** @param {any} info @param {string} filename */
  function renderXray(info, filename) {
    state.inspection = info;
    $("xrayEmpty").style.display = "none";
    $("xrayContent").style.display = "block";
    $("socialSimBox").style.display = "none";
    $("lsbBox").style.display = "none";
    /** @type {HTMLButtonElement} */ ($("socialSimBtn")).disabled = false;
    /** @type {HTMLButtonElement} */ ($("lsbInspectBtn")).disabled = false;

    const zipTag = info.hasTrailingZip ? " • Triple Polyglot (+ZIP)" : "";
    $("xrayHeader").textContent =
      `${filename} — ${info.ihdr.width}×${info.ihdr.height}, ` +
      `${info.ihdr.bitDepth}-bit ${info.ihdr.colorTypeName} • ${fmtBytes(info.totalBytes)}${zipTag}`;

    const bar = $("xrayBar");
    bar.innerHTML = "";

    const sigSeg = document.createElement("button");
    sigSeg.type = "button";
    sigSeg.className = "xray-seg";
    sigSeg.style.flexGrow = "1";
    sigSeg.style.background = "#64748b";
    sigSeg.title = "PNG Signature (8 B)";
    sigSeg.textContent = "SIG";
    sigSeg.onclick = () => {
      $("hexTitle").textContent = "PNG Signature (8 B, offset 0)";
      $("hexPre").textContent = hexDump(global.PolyglotPng.chunks.PNG_SIGNATURE);
    };
    bar.appendChild(sigSeg);

    const tbody = $("xrayTableBody");
    tbody.innerHTML = "";

    for (const ch of info.chunks) {
      const pct = Math.max((ch.totalChunkBytes / info.totalBytes) * 100, 3);
      const color = chunkColor(ch.type, ch.isPolyglot);

      const seg = document.createElement("button");
      seg.type = "button";
      seg.className = "xray-seg";
      seg.style.flexGrow = String(Math.max(1, Math.round(pct * 2)));
      seg.style.background = color;
      seg.title = `${ch.type} (${fmtBytes(ch.length)}) ${ch.detail}`;
      seg.textContent = ch.isPolyglot ? "tEXt★" : ch.type;
      seg.onclick = () => selectChunkForHex(ch);
      bar.appendChild(seg);

      const tr = document.createElement("tr");
      if (ch.isPolyglot) tr.className = "poly-row";
      tr.innerHTML = `
        <td>#${String(ch.index).padStart(2, "0")}</td>
        <td><span class="chip" style="border-color:${color};color:${color}">${ch.type}</span></td>
        <td>${ch.offset}</td>
        <td>${fmtBytes(ch.length)}</td>
        <td><code>${fmtCrc(ch.crc)}</code> ${ch.crcValid ? "✓" : "✗"}</td>
        <td>${ch.detail || "—"}</td>
      `;
      tr.onclick = () => selectChunkForHex(ch);
      tbody.appendChild(tr);
    }

    if (info.hasTrailingZip) {
      const zipSeg = document.createElement("span");
      zipSeg.className = "xray-seg";
      zipSeg.style.cssText = "flex-grow:4;background:#c084fc;display:grid;place-items:center;";
      zipSeg.textContent = "ZIP";
      bar.appendChild(zipSeg);
    }

    const polyChunk = info.chunks.find((c) => c.isPolyglot) || info.chunks[0];
    if (polyChunk) selectChunkForHex(polyChunk);
  }

  /** @param {any} ch */
  function selectChunkForHex(ch) {
    $("hexTitle").textContent =
      `[${ch.type}] offset=${ch.offset} • payload=${fmtBytes(ch.length)} • CRC=${fmtCrc(ch.crc)} (first ${ch.previewBytes.length} B)`;
    $("hexPre").textContent = hexDump(ch.previewBytes);
  }

  /** @param {Uint8Array} pngBytes @param {string} filename @param {string | null} [password=null] */
  async function loadIntoDecoderAndXray(pngBytes, filename, password = null) {
    state.lastDecodedBytes = pngBytes;
    state.lastDecodedName = filename;
    const unlockForm = $("unlockForm");
    const shaBadge = $("shaBadge");
    shaBadge.style.display = "none";

    try {
      const info = await packer.inspectPng(pngBytes, { password });
      renderXray(info, filename);

      const thumbUrl = URL.createObjectURL(new Blob([pngBytes], { type: "image/png" }));
      const thumb = /** @type {HTMLImageElement} */ ($("decodeThumb"));
      thumb.src = thumbUrl;
      thumb.style.display = "block";

      const iframe = /** @type {HTMLIFrameElement} */ ($("sandboxFrame"));
      const sourcePre = $("decodedSourcePre");

      if (info.sha256Verified === true) {
        shaBadge.style.display = "inline-block";
        shaBadge.textContent =
          state.lang === "en" ? "✓ SHA-256 Verified" : "✓ SHA-256 Doğrulandı";
      } else if (info.sha256Verified === false) {
        shaBadge.style.display = "inline-block";
        shaBadge.textContent = "✗ SHA-256 Mismatch";
      }

      if (info.hasPolyglotPayload && info.locked) {
        state.decodedHtml = null;
        unlockForm.style.display = "flex";
        iframe.srcdoc =
          "<body style='margin:0;display:grid;place-items:center;height:100vh;background:#090e1c;color:#7dd3fc;font-family:system-ui,sans-serif;text-align:center;padding:24px'><div><h2 style='margin:0 0 8px'>&#128274; AES-256-GCM Encrypted PNG</h2><p style='color:#94a3b8;font-size:14px;margin:0'>Enter password above to unlock inside the studio, or rename the file to .html to use its built-in lock screen.</p></div></body>";
        sourcePre.textContent = "";
        $("decodeMeta").textContent =
          `${filename} • ${info.ihdr.width}×${info.ihdr.height} PNG • LOCKED AES-256-GCM (${info.compression})`;
        /** @type {HTMLButtonElement} */ ($("downloadHtmlBtn")).disabled = true;
        showBanner("AES-256-GCM encrypted polyglot PNG detected — enter password to unlock.");
      } else if (info.hasPolyglotPayload && info.extractedHtml !== null) {
        unlockForm.style.display = "none";
        state.decodedHtml = info.extractedHtml;
        iframe.srcdoc = info.extractedHtml;
        sourcePre.textContent = info.extractedHtml;
        const encNote = info.encrypted ? "AES-256-GCM • " : "";
        $("decodeMeta").textContent =
          `${filename} • ${info.ihdr.width}×${info.ihdr.height} PNG • ` +
          `${encNote}HTML: ${fmtBytes(info.payloadHtmlBytes)} (${info.compression})`;
        /** @type {HTMLButtonElement} */ ($("downloadHtmlBtn")).disabled = false;
        showBanner(`Decoded ${fmtBytes(info.payloadHtmlBytes)} HTML app in sandboxed iframe.`);
      } else {
        unlockForm.style.display = "none";
        state.decodedHtml = null;
        iframe.srcdoc =
          "<body style='margin:0;display:grid;place-items:center;height:100vh;background:#0b1120;color:#94a3b8;font-family:sans-serif'>No embedded polyglot HTML payload found in this PNG.</body>";
        sourcePre.textContent = "";
        $("decodeMeta").textContent =
          `${filename} • Valid ${info.ihdr.width}×${info.ihdr.height} PNG (no polyglot HTML)`;
        /** @type {HTMLButtonElement} */ ($("downloadHtmlBtn")).disabled = true;
        showBanner("Valid PNG loaded, but no polyglot HTML chunk was found.", true);
      }
    } catch (err) {
      showBanner(`Decode / decrypt error: ${err.message || "Invalid password or PNG."}`, true);
    }
  }

  /** @param {boolean} triggerDownload */
  async function runPack(triggerDownload) {
    const htmlInput = /** @type {HTMLTextAreaElement} */ ($("htmlEditor")).value;
    if (!state.coverBytes) {
      showBanner("Select or generate a cover PNG first.", true);
      return;
    }
    if (!htmlInput.trim()) {
      showBanner("HTML payload cannot be empty.", true);
      return;
    }

    const compress = /** @type {HTMLInputElement} */ ($("compressToggle")).checked;
    const stripMetadata = /** @type {HTMLInputElement} */ ($("stripToggle")).checked;
    const includeSha256 = /** @type {HTMLInputElement} */ ($("sha256Toggle")).checked;
    const password = /** @type {HTMLInputElement} */ ($("packPassword")).value || null;

    try {
      const packed = await packer.packPng(state.coverBytes, htmlInput, {
        compress,
        stripMetadata,
        includeSha256,
        password,
      });
      state.lastPackedBytes = packed;
      const rawHtmlLen = new TextEncoder().encode(htmlInput).length;
      const added = packed.length - state.coverBytes.length;
      const tags = [compress ? "deflate" : "plain"];
      if (password) tags.push("AES-256-GCM");
      if (includeSha256) tags.push("SHA-256");

      $("packStats").textContent =
        `Cover: ${fmtBytes(state.coverBytes.length)} + HTML: ${fmtBytes(rawHtmlLen)} ` +
        `→ Output: ${fmtBytes(packed.length)} (+${fmtBytes(added)}, ${tags.join(" + ")})`;

      const outName = state.coverName.replace(/\.png$/i, "") + "_polyglot.png";
      if (triggerDownload) {
        downloadBytes(packed, outName, "image/png");
        showBanner(`Downloaded ${outName} (${fmtBytes(packed.length)})`);
      } else {
        await loadIntoDecoderAndXray(packed, outName, null);
        switchTab("decode");
      }
    } catch (err) {
      showBanner(`Pack error: ${err.message}`, true);
    }
  }

  /** Extract PGLS LSB steganography payload from RGBA canvas pixels (R,G,B channels only). */
  function extractLsbFromImageData(rgba) {
    const pixelCount = rgba.length / 4;
    const capBits = pixelCount * 3;
    if (capBits < 96) return null;

    function readBytes(startByte, count) {
      const out = new Uint8Array(count);
      const startBit = startByte * 8;
      for (let i = 0; i < count; i++) {
        let val = 0;
        for (let b = 0; b < 8; b++) {
          const bitPos = startBit + i * 8 + b;
          const p = Math.floor(bitPos / 3);
          const ch = bitPos % 3;
          val = (val << 1) | (rgba[p * 4 + ch] & 1);
        }
        out[i] = val;
      }
      return out;
    }

    const hdr = readBytes(0, 12);
    if (hdr[0] !== 0x50 || hdr[1] !== 0x47 || hdr[2] !== 0x4c || hdr[3] !== 0x53) {
      return null; // Not "PGLS"
    }
    const dv = new DataView(hdr.buffer);
    const len = dv.getUint32(4, false);
    const expectedCrc = dv.getUint32(8, false);
    if ((12 + len) * 8 > capBits) return null;

    const payload = readBytes(12, len);
    const actualCrc = global.PolyglotPng.chunks.calculateCrc(new Uint8Array(0), payload);
    if (actualCrc !== expectedCrc) return null;
    return new TextDecoder("utf-8").decode(payload);
  }

  /** @param {HTMLElement} zone @param {(file: File) => void} onFile */
  function wireDropZone(zone, onFile) {
    zone.addEventListener("dragover", (e) => {
      e.preventDefault();
      zone.classList.add("drag");
    });
    zone.addEventListener("dragleave", () => zone.classList.remove("drag"));
    zone.addEventListener("drop", (e) => {
      e.preventDefault();
      zone.classList.remove("drag");
      const file = e.dataTransfer && e.dataTransfer.files[0];
      if (file) onFile(file);
    });
  }

  async function init() {
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.getAttribute("data-tab") || "pack"));
    });
    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.addEventListener("click", () => applyLang(btn.getAttribute("data-lang") || "tr"));
    });

    const editor = /** @type {HTMLTextAreaElement} */ ($("htmlEditor"));
    const liveFrame = /** @type {HTMLIFrameElement} */ ($("livePreviewFrame"));
    let liveTimer = null;

    const syncLive = () => {
      updateSizeBudget();
      if (!state.liveSplit) return;
      clearTimeout(liveTimer);
      liveTimer = setTimeout(() => {
        liveFrame.srcdoc = editor.value;
      }, 220);
    };

    editor.value = templates.TEMPLATES.business_card.html;
    editor.addEventListener("input", syncLive);
    $("compressToggle").addEventListener("change", updateSizeBudget);

    $("liveSplitBtn").addEventListener("click", () => {
      state.liveSplit = !state.liveSplit;
      $("editorSplit").classList.toggle("live", state.liveSplit);
      const dict = I18N[state.lang];
      $("liveSplitBtn").textContent = state.liveSplit ? dict.btnLiveSplitOn : dict.btnLiveSplitOff;
      if (state.liveSplit) liveFrame.srcdoc = editor.value;
    });

    document.querySelectorAll("[data-template]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.getAttribute("data-template");
        if (key && templates.TEMPLATES[key]) {
          editor.value = templates.TEMPLATES[key].html;
          syncLive();
          showBanner(`Template loaded: ${templates.TEMPLATES[key].name}`);
        }
      });
    });

    const sampleCover = await templates.generateSampleCoverPng();
    setCoverPng(sampleCover, "demo_cover.png");

    $("toggleDesignerBtn").addEventListener("click", () => {
      const box = $("coverDesigner");
      box.style.display = box.style.display === "none" ? "block" : "none";
    });

    const renderCustomCover = async () => {
      const title = /** @type {HTMLInputElement} */ ($("cdTitle")).value;
      const subtitle = /** @type {HTMLInputElement} */ ($("cdSubtitle")).value;
      const badge = /** @type {HTMLInputElement} */ ($("cdBadge")).value;
      const theme = /** @type {HTMLSelectElement} */ ($("cdTheme")).value;
      const bytes = await templates.generateSampleCoverPng({ title, subtitle, badge, theme });
      setCoverPng(bytes, `custom_${theme}_cover.png`);
      showBanner(`Cover Designer rendered (${theme} theme).`);
    };
    $("genCoverBtn").addEventListener("click", renderCustomCover);
    $("cdTheme").addEventListener("change", renderCustomCover);

    const handleCoverFile = async (file) => {
      const bytes = new Uint8Array(await file.arrayBuffer());
      setCoverPng(bytes, file.name);
      showBanner(`Cover loaded: ${file.name}`);
    };
    $("coverInput").addEventListener("change", (e) => {
      const f = /** @type {HTMLInputElement} */ (e.target).files?.[0];
      if (f) handleCoverFile(f);
    });
    wireDropZone($("coverDrop"), handleCoverFile);

    $("htmlFileInput").addEventListener("change", async (e) => {
      const f = /** @type {HTMLInputElement} */ (e.target).files?.[0];
      if (f) {
        editor.value = await f.text();
        syncLive();
        showBanner(`HTML loaded: ${f.name}`);
      }
    });

    $("packDownloadBtn").addEventListener("click", () => runPack(true));
    $("packPreviewBtn").addEventListener("click", () => runPack(false));

    const handleDecodeFile = async (file) => {
      const bytes = new Uint8Array(await file.arrayBuffer());
      await loadIntoDecoderAndXray(bytes, file.name);
    };
    $("decodeInput").addEventListener("change", (e) => {
      const f = /** @type {HTMLInputElement} */ (e.target).files?.[0];
      if (f) handleDecodeFile(f);
    });
    wireDropZone($("decodeDrop"), handleDecodeFile);

    $("downloadHtmlBtn").addEventListener("click", () => {
      if (!state.decodedHtml) return;
      downloadBytes(new TextEncoder().encode(state.decodedHtml), "extracted_app.html", "text/html");
    });

    $("toggleSourceBtn").addEventListener("click", () => {
      const box = $("decodedSourceWrap");
      box.style.display = box.style.display === "none" ? "block" : "none";
    });

    $("unlockForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!state.lastDecodedBytes) return;
      const pwInput = /** @type {HTMLInputElement} */ ($("unlockPassword"));
      const pw = pwInput.value;
      if (!pw) return;
      await loadIntoDecoderAndXray(state.lastDecodedBytes, state.lastDecodedName, pw);
      pwInput.value = "";
    });

    // LSB Bit-Plane Visualizer & PGLS Extractor
    $("lsbInspectBtn").addEventListener("click", async () => {
      if (!state.lastDecodedBytes) return;
      try {
        const blobUrl = URL.createObjectURL(
          new Blob([state.lastDecodedBytes], { type: "image/png" })
        );
        const img = new Image();
        await new Promise((resolve, reject) => {
          img.onload = resolve;
          img.onerror = reject;
          img.src = blobUrl;
        });
        URL.revokeObjectURL(blobUrl);

        const canvas = /** @type {HTMLCanvasElement} */ ($("lsbCanvas"));
        canvas.width = img.naturalWidth;
        canvas.height = img.naturalHeight;
        const ctx = canvas.getContext("2d", { willReadFrequently: true });
        if (!ctx) throw new Error("Canvas context unavailable.");
        ctx.drawImage(img, 0, 0);
        const imgData = ctx.getImageData(0, 0, canvas.width, canvas.height);
        const d = imgData.data;

        const hiddenText = extractLsbFromImageData(d);

        // Amplify bit 0 of R, G, B channels (0 -> 0, 1 -> 255) for visual bit-plane inspection
        for (let i = 0; i < d.length; i += 4) {
          d[i] = (d[i] & 1) * 255;
          d[i + 1] = (d[i + 1] & 1) * 255;
          d[i + 2] = (d[i + 2] & 1) * 255;
          d[i + 3] = 255;
        }
        ctx.putImageData(imgData, 0, 0);

        $("lsbBox").style.display = "block";
        $("lsbResult").textContent = hiddenText !== null
          ? `PGLS LSB Payload FOUND: "${hiddenText}"`
          : "No PGLS pixel-LSB payload detected (showing amplified bit-0 noise plane).";
        showBanner("LSB bit-plane visualization ready.");
      } catch (err) {
        showBanner(`LSB inspection error: ${err.message}`, true);
      }
    });

    // Social Media Platform Re-Encode Simulator
    $("socialSimBtn").addEventListener("click", async () => {
      if (!state.lastDecodedBytes || !state.inspection) return;
      try {
        const origInfo = state.inspection;
        const blobUrl = URL.createObjectURL(
          new Blob([state.lastDecodedBytes], { type: "image/png" })
        );
        const img = new Image();
        await new Promise((resolve, reject) => {
          img.onload = resolve;
          img.onerror = reject;
          img.src = blobUrl;
        });
        URL.revokeObjectURL(blobUrl);

        const canvas = document.createElement("canvas");
        canvas.width = img.naturalWidth;
        canvas.height = img.naturalHeight;
        const ctx = canvas.getContext("2d");
        if (!ctx) throw new Error("Canvas context unavailable.");
        ctx.drawImage(img, 0, 0);

        const reencodedBlob = await new Promise((resolve) =>
          canvas.toBlob(resolve, "image/png")
        );
        if (!reencodedBlob) throw new Error("Re-encode failed.");
        const reencodedBytes = new Uint8Array(await reencodedBlob.arrayBuffer());
        const afterInfo = await packer.inspectPng(reencodedBytes);

        $("socialSimBox").style.display = "block";
        $("socialSimSummary").textContent =
          `Before: ${origInfo.chunks.length} chunks, ${fmtBytes(origInfo.totalBytes)} → ` +
          `After Re-Encode: ${afterInfo.chunks.length} chunks, ${fmtBytes(afterInfo.totalBytes)} — ` +
          (afterInfo.hasPolyglotPayload ? "tEXt preserved." : "Embedded tEXt chunk STRIPPED!");

        const simBar = $("socialSimBar");
        simBar.innerHTML = "";
        const sig = document.createElement("span");
        sig.className = "xray-seg";
        sig.style.cssText = "flex-grow:1;background:#64748b;display:grid;place-items:center;";
        sig.textContent = "SIG";
        simBar.appendChild(sig);
        for (const ch of afterInfo.chunks) {
          const pct = Math.max((ch.totalChunkBytes / afterInfo.totalBytes) * 100, 3);
          const color = chunkColor(ch.type, ch.isPolyglot);
          const seg = document.createElement("span");
          seg.className = "xray-seg";
          seg.style.cssText = `flex-grow:${Math.max(1, Math.round(pct * 2))};background:${color};display:grid;place-items:center;`;
          seg.textContent = ch.type;
          simBar.appendChild(seg);
        }
        showBanner("Social media re-encode simulation complete.");
      } catch (err) {
        showBanner(`Simulation error: ${err.message}`, true);
      }
    });

    if (
      "serviceWorker" in navigator &&
      (window.location.protocol === "https:" || window.location.protocol === "http:")
    ) {
      navigator.serviceWorker.register("./sw.js").catch(() => {});
    }

    applyLang("tr");
  }

  document.addEventListener("DOMContentLoaded", init);
})(window);
