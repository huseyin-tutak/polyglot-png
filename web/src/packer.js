// @ts-check
/**
 * Browser-side HTML polyglot packer, extractor, and inspector.
 * 100% binary-compatible with src/polyglot_png/packer.py (plain, deflate, and AES-256-GCM modes).
 */
(function (global) {
  "use strict";

  const C = global.PolyglotPng.chunks;
  const POLYGLOT_KEYWORD = "polyglot-png";
  const ENVELOPE_VERSION = 1;
  const FLAG_DEFLATE = 0x01;
  const PBKDF2_ITERATIONS = 150000;

  const SHELL_PREFIX =
    "-->\"'></title></textarea></style></xmp></noscript></iframe></script>" +
    "<style>html{visibility:hidden!important}</style>" +
    "<script>(function(){" +
    'var p="';

  const SHELL_SUFFIX =
    '";' +
    "function b(){" +
    "var s=atob(p),a=new Uint8Array(s.length);" +
    "for(var i=0;i<s.length;i++)a[i]=s.charCodeAt(i);" +
    'var h=new TextDecoder("utf-8").decode(a);' +
    "document.open();document.write(h);document.close();" +
    "}" +
    "if(document.body){" +
    "while(document.body.firstChild)document.body.removeChild(document.body.firstChild);" +
    "}" +
    'if(document.readyState==="loading"){' +
    'document.addEventListener("DOMContentLoaded",b,{once:true});' +
    "}else{setTimeout(b,0);}" +
    "})();</script><!--";

  const SHELL_DEFLATE_SUFFIX =
    '";' +
    "function b(){" +
    "var s=atob(p),a=new Uint8Array(s.length);" +
    "for(var i=0;i<s.length;i++)a[i]=s.charCodeAt(i);" +
    'new Response(new Blob([a]).stream().pipeThrough(new DecompressionStream("deflate")))' +
    ".text().then(function(h){" +
    "document.open();document.write(h);document.close();" +
    "});" +
    "}" +
    "if(document.body){" +
    "while(document.body.firstChild)document.body.removeChild(document.body.firstChild);" +
    "}" +
    'if(document.readyState==="loading"){' +
    'document.addEventListener("DOMContentLoaded",b,{once:true});' +
    "}else{setTimeout(b,0);}" +
    "})();</script><!--";

  // Must remain character-for-character identical to _SHELL_ENCRYPTED_SUFFIX in packer.py
  const SHELL_ENCRYPTED_SUFFIX =
    '";' +
    "function b(){" +
    'var st=document.querySelectorAll("style");for(var k=0;k<st.length;k++)st[k].remove();' +
    'document.documentElement.style.visibility="visible";' +
    'document.head.innerHTML="<meta charset=utf-8><meta name=viewport content=width=device-width,initial-scale=1>' +
    "<title>polyglot-png \\u2014 Kilitli Uygulama</title>" +
    "<style>*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;" +
    "padding:20px;background:#070b14;color:#f8fafc;font-family:system-ui,-apple-system,sans-serif}" +
    "form{width:100%;max-width:380px;background:#0f172a;border:1px solid rgba(56,189,248,.3);" +
    "border-radius:18px;padding:24px;box-shadow:0 24px 60px rgba(0,0,0,.5)}" +
    "h1{margin:0 0 6px;font-size:19px}p{margin:0 0 16px;font-size:13px;color:#94a3b8}" +
    "input{width:100%;padding:11px 12px;border-radius:10px;border:1px solid rgba(148,163,184,.3);" +
    "background:#080d1a;color:#f8fafc;font-size:14px;margin-bottom:12px}" +
    "button{width:100%;padding:11px;border:none;border-radius:10px;font-weight:700;font-size:14px;" +
    "background:linear-gradient(135deg,#38bdf8,#a855f7);color:#fff;cursor:pointer}" +
    '#e{margin-top:10px;min-height:18px;font-size:12px;color:#fda4af}</style>";' +
    'document.body.innerHTML="<form id=f><h1>\\uD83D\\uDD12 Kilitli Polyglot PNG</h1>' +
    "<p>Bu g\\u00f6rselin i\\u00e7indeki uygulama AES-256-GCM ile \\u015fifrelenmi\\u015ftir.</p>" +
    "<input id=w type=password placeholder=Parola... autocomplete=off autofocus required>" +
    '<button type=submit>Kilidi A\\u00e7</button><div id=e></div></form>";' +
    'document.getElementById("f").addEventListener("submit",async function(ev){' +
    "ev.preventDefault();" +
    'var e=document.getElementById("e"),pw=document.getElementById("w").value;' +
    'e.textContent="\\u00c7\\u00f6z\\u00fcl\\u00fcyor...";' +
    "try{" +
    "var s=atob(p),r=new Uint8Array(s.length);" +
    "for(var i=0;i<s.length;i++)r[i]=s.charCodeAt(i);" +
    "var ad=r.slice(0,2),fl=r[1],sa=r.slice(2,18),iv=r.slice(18,30),ct=r.slice(30);" +
    'var bk=await crypto.subtle.importKey("raw",new TextEncoder().encode(pw),"PBKDF2",false,["deriveKey"]);' +
    'var ky=await crypto.subtle.deriveKey({name:"PBKDF2",salt:sa,iterations:150000,hash:"SHA-256"},' +
    'bk,{name:"AES-GCM",length:256},false,["decrypt"]);' +
    'var pt=new Uint8Array(await crypto.subtle.decrypt({name:"AES-GCM",iv:iv,additionalData:ad},ky,ct));' +
    "var h=(fl&1)?await new Response(new Blob([pt]).stream().pipeThrough(" +
    'new DecompressionStream("deflate"))).text():new TextDecoder("utf-8").decode(pt);' +
    "document.open();document.write(h);document.close();" +
    '}catch(_){e.textContent="Parola hatal\\u0131 veya veri bozulmu\\u015f.";}' +
    "});" +
    "}" +
    "if(document.body){" +
    "while(document.body.firstChild)document.body.removeChild(document.body.firstChild);" +
    "}" +
    'if(document.readyState==="loading"){' +
    'document.addEventListener("DOMContentLoaded",b,{once:true});' +
    "}else{setTimeout(b,0);}" +
    "})();</script><!--";

  /** @param {Uint8Array} bytes */
  function bytesToBase64(bytes) {
    const chunkSize = 0x8000;
    const parts = [];
    for (let i = 0; i < bytes.length; i += chunkSize) {
      const slice = bytes.subarray(i, i + chunkSize);
      parts.push(String.fromCharCode.apply(null, /** @type {any} */ (slice)));
    }
    return btoa(parts.join(""));
  }

  /** @param {string} b64 */
  function base64ToBytes(b64) {
    const bin = atob(b64);
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) {
      out[i] = bin.charCodeAt(i);
    }
    return out;
  }

  /** @param {Uint8Array} bytes */
  async function deflateCompress(bytes) {
    if (typeof CompressionStream === "undefined") {
      throw new Error("Bu tarayıcı CompressionStream('deflate') API'sini desteklemiyor.");
    }
    const stream = new Blob([bytes]).stream().pipeThrough(new CompressionStream("deflate"));
    const buf = await new Response(stream).arrayBuffer();
    return new Uint8Array(buf);
  }

  /** @param {Uint8Array} bytes */
  async function deflateDecompress(bytes) {
    if (typeof DecompressionStream === "undefined") {
      throw new Error("Bu tarayıcı DecompressionStream('deflate') API'sini desteklemiyor.");
    }
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate"));
    const buf = await new Response(stream).arrayBuffer();
    return new Uint8Array(buf);
  }

  /** @param {string} password @param {Uint8Array} salt */
  async function deriveAesKey(password, salt) {
    if (!global.crypto || !global.crypto.subtle) {
      throw new Error("Web Crypto API bu bağlamda kullanılamıyor.");
    }
    const baseKey = await global.crypto.subtle.importKey(
      "raw",
      new TextEncoder().encode(password),
      "PBKDF2",
      false,
      ["deriveKey"]
    );
    return global.crypto.subtle.deriveKey(
      { name: "PBKDF2", salt, iterations: PBKDF2_ITERATIONS, hash: "SHA-256" },
      baseKey,
      { name: "AES-GCM", length: 256 },
      false,
      ["encrypt", "decrypt"]
    );
  }

  /** @param {Uint8Array} payload @param {string} password @param {boolean} compressed */
  async function encryptEnvelope(payload, password, compressed) {
    const header = new Uint8Array([ENVELOPE_VERSION, compressed ? FLAG_DEFLATE : 0]);
    const salt = global.crypto.getRandomValues(new Uint8Array(16));
    const iv = global.crypto.getRandomValues(new Uint8Array(12));
    const key = await deriveAesKey(password, salt);
    const ctBuf = await global.crypto.subtle.encrypt(
      { name: "AES-GCM", iv, additionalData: header },
      key,
      payload
    );
    const ct = new Uint8Array(ctBuf);
    const out = new Uint8Array(2 + 16 + 12 + ct.length);
    out.set(header, 0);
    out.set(salt, 2);
    out.set(iv, 18);
    out.set(ct, 30);
    return out;
  }

  /** @param {Uint8Array} envelope @param {string} password */
  async function decryptEnvelope(envelope, password) {
    if (envelope.length < 46 || envelope[0] !== ENVELOPE_VERSION) {
      throw new Error("Geçersiz şifreli paket başlığı.");
    }
    const header = envelope.subarray(0, 2);
    const compressed = Boolean(envelope[1] & FLAG_DEFLATE);
    const salt = envelope.subarray(2, 18);
    const iv = envelope.subarray(18, 30);
    const ct = envelope.subarray(30);
    const key = await deriveAesKey(password, salt);
    const ptBuf = await global.crypto.subtle.decrypt(
      { name: "AES-GCM", iv, additionalData: header },
      key,
      ct
    );
    return { payload: new Uint8Array(ptBuf), compressed };
  }

  /**
   * @param {string | Uint8Array} htmlPayload
   * @param {{ compress?: boolean, password?: string | null }} [options]
   */
  async function wrapHtmlPayload(htmlPayload, options = {}) {
    const compress = Boolean(options.compress);
    const password = options.password || null;
    const rawBytes =
      typeof htmlPayload === "string" ? new TextEncoder().encode(htmlPayload) : htmlPayload;

    if (password) {
      const inner = compress ? await deflateCompress(rawBytes) : rawBytes;
      const env = await encryptEnvelope(inner, password, compress);
      return C.asciiToBytes(SHELL_PREFIX + bytesToBase64(env) + SHELL_ENCRYPTED_SUFFIX);
    }

    if (compress) {
      const deflated = await deflateCompress(rawBytes);
      return C.asciiToBytes(SHELL_PREFIX + bytesToBase64(deflated) + SHELL_DEFLATE_SUFFIX);
    }

    return C.asciiToBytes(SHELL_PREFIX + bytesToBase64(rawBytes) + SHELL_SUFFIX);
  }

  /** @param {Uint8Array} wrappedBytes @param {string | null} [password=null] */
  async function unwrapHtmlPayload(wrappedBytes, password = null) {
    const text = C.bytesToLatin1(wrappedBytes);
    if (text.startsWith(SHELL_PREFIX) && text.endsWith(SHELL_SUFFIX)) {
      const b64 = text.slice(SHELL_PREFIX.length, text.length - SHELL_SUFFIX.length);
      const htmlBytes = base64ToBytes(b64);
      return {
        htmlBytes,
        htmlText: new TextDecoder("utf-8").decode(htmlBytes),
        compression: "none",
        encrypted: false,
      };
    }
    if (text.startsWith(SHELL_PREFIX) && text.endsWith(SHELL_DEFLATE_SUFFIX)) {
      const b64 = text.slice(SHELL_PREFIX.length, text.length - SHELL_DEFLATE_SUFFIX.length);
      const compressed = base64ToBytes(b64);
      const htmlBytes = await deflateDecompress(compressed);
      return {
        htmlBytes,
        htmlText: new TextDecoder("utf-8").decode(htmlBytes),
        compression: "deflate",
        encrypted: false,
      };
    }
    if (text.startsWith(SHELL_PREFIX) && text.endsWith(SHELL_ENCRYPTED_SUFFIX)) {
      const b64 = text.slice(SHELL_PREFIX.length, text.length - SHELL_ENCRYPTED_SUFFIX.length);
      const envelope = base64ToBytes(b64);
      const innerCompressed = envelope.length >= 2 && Boolean(envelope[1] & FLAG_DEFLATE);
      if (!password) {
        return {
          htmlBytes: null,
          htmlText: null,
          compression: innerCompressed ? "deflate" : "none",
          encrypted: true,
          locked: true,
        };
      }
      const dec = await decryptEnvelope(envelope, password);
      const htmlBytes = dec.compressed ? await deflateDecompress(dec.payload) : dec.payload;
      return {
        htmlBytes,
        htmlText: new TextDecoder("utf-8").decode(htmlBytes),
        compression: dec.compressed ? "deflate" : "none",
        encrypted: true,
        locked: false,
      };
    }
    throw new Error("Gömülü tEXt chunk'ı beklenen polyglot kabuk formatında değil.");
  }

  /** @param {Uint8Array} bytes */
  async function sha256Hex(bytes) {
    if (!global.crypto || !global.crypto.subtle) return null;
    const digest = new Uint8Array(await global.crypto.subtle.digest("SHA-256", bytes));
    return Array.from(digest)
      .map((b) => b.toString(16).padStart(2, "0"))
      .join("");
  }

  /**
   * @param {Uint8Array} pngBytes
   * @param {string | Uint8Array} htmlPayload
   * @param {{ compress?: boolean, stripMetadata?: boolean, password?: string | null, includeSha256?: boolean, keyword?: string }} [options]
   */
  async function packPng(pngBytes, htmlPayload, options = {}) {
    const compress = Boolean(options.compress);
    const stripMetadata = Boolean(options.stripMetadata);
    const password = options.password || null;
    const includeSha256 = Boolean(options.includeSha256);
    const keyword = options.keyword || POLYGLOT_KEYWORD;
    const rawHtml =
      typeof htmlPayload === "string" ? new TextEncoder().encode(htmlPayload) : htmlPayload;

    let chunks = C.parseChunks(pngBytes, true, true);
    if (stripMetadata) {
      chunks = C.stripMetadataChunks(chunks);
    } else {
      chunks = chunks.filter((ch) => {
        if (ch.type !== "tEXt") return true;
        try {
          const kw = C.parseTextChunk(ch).keyword;
          return kw !== keyword && kw !== "polyglot-meta";
        } catch (_) {
          return true;
        }
      });
    }

    if (includeSha256) {
      const hash = await sha256Hex(rawHtml);
      if (hash) {
        const metaChunk = C.makeTextChunk(
          "polyglot-meta",
          C.asciiToBytes(JSON.stringify({ sha256: hash }))
        );
        chunks = C.insertChunkBeforeIend(chunks, metaChunk);
      }
    }

    const wrapped = await wrapHtmlPayload(rawHtml, { compress, password });
    const textChunk = C.makeTextChunk(keyword, wrapped);
    const updated = C.insertChunkBeforeIend(chunks, textChunk);
    return C.buildPng(updated);
  }

  /**
   * @param {Uint8Array} pngBytes
   * @param {{ keyword?: string, password?: string | null }} [options]
   */
  async function inspectPng(pngBytes, options = {}) {
    const keyword = options.keyword || POLYGLOT_KEYWORD;
    const password = options.password || null;
    const chunks = C.parseChunks(pngBytes, true, true);
    const ihdr = C.parseIhdr(chunks[0]);

    let hasPolyglotPayload = false;
    let payloadChunkBytes = null;
    let payloadHtmlBytes = null;
    let decodedHtmlBytes = null;
    let compression = null;
    let encrypted = false;
    let locked = false;
    let extractedHtml = null;
    let metadata = null;

    const summaries = [];
    for (let i = 0; i < chunks.length; i++) {
      const ch = chunks[i];
      let detail = "";
      let isPolyglot = false;

      if (ch.type === "tEXt") {
        try {
          const parsed = C.parseTextChunk(ch);
          detail = `keyword="${parsed.keyword}"`;
          if (parsed.keyword === "polyglot-meta") {
            metadata = JSON.parse(C.bytesToLatin1(parsed.textBytes));
            if (metadata && metadata.sha256) {
              detail += ` (sha256=${String(metadata.sha256).slice(0, 12)}...)`;
            }
          } else if (parsed.keyword === keyword && !hasPolyglotPayload) {
            const decoded = await unwrapHtmlPayload(parsed.textBytes, password);
            hasPolyglotPayload = true;
            isPolyglot = true;
            payloadChunkBytes = ch.data.length;
            compression = decoded.compression;
            encrypted = Boolean(decoded.encrypted);
            locked = Boolean(decoded.locked);
            if (!locked && decoded.htmlBytes) {
              decodedHtmlBytes = decoded.htmlBytes;
              payloadHtmlBytes = decoded.htmlBytes.length;
              extractedHtml = decoded.htmlText;
              detail += encrypted
                ? ` (AES-256-GCM, ${payloadHtmlBytes} B HTML, ${compression})`
                : ` (${payloadHtmlBytes} B HTML, ${compression})`;
            } else {
              detail += ` (LOCKED AES-256-GCM, ${compression})`;
            }
          }
        } catch (err) {
          detail = `tEXt parse: ${err.message}`;
        }
      }

      summaries.push({
        index: i,
        type: ch.type,
        length: ch.data.length,
        totalChunkBytes: ch.data.length + 12,
        offset: ch.offset,
        crc: ch.crc,
        crcValid: ch.crcValid,
        isPolyglot,
        detail,
        previewBytes: ch.data.subarray(0, 96),
      });
    }

    let sha256Verified = null;
    if (metadata && metadata.sha256 && decodedHtmlBytes) {
      const actual = await sha256Hex(decodedHtmlBytes);
      if (actual) {
        sha256Verified = actual.toLowerCase() === String(metadata.sha256).toLowerCase();
      }
    }

    const iend = chunks[chunks.length - 1];
    const iendEnd = iend.offset + 12;
    const hasTrailingZip =
      iendEnd + 4 <= pngBytes.length &&
      pngBytes[iendEnd] === 0x50 &&
      pngBytes[iendEnd + 1] === 0x4b &&
      pngBytes[iendEnd + 2] === 0x03 &&
      pngBytes[iendEnd + 3] === 0x04;

    return {
      totalBytes: pngBytes.length,
      ihdr,
      chunks: summaries,
      hasPolyglotPayload,
      payloadChunkBytes,
      payloadHtmlBytes,
      compression,
      encrypted,
      locked,
      extractedHtml,
      metadata,
      sha256Verified,
      hasTrailingZip,
    };
  }

  global.PolyglotPng = global.PolyglotPng || {};
  global.PolyglotPng.packer = {
    POLYGLOT_KEYWORD,
    wrapHtmlPayload,
    unwrapHtmlPayload,
    packPng,
    inspectPng,
  };
})(window);
