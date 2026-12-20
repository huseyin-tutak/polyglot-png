// @ts-check
/**
 * Built-in starter HTML templates and instant Canvas cover PNG generator for the Web Studio.
 */
(function (global) {
  "use strict";

  const TEMPLATES = {
    business_card: {
      name: "İnteraktif Kartvizit",
      html: `<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Polyglot PNG — İnteraktif Kartvizit</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0; min-height: 100vh; display: grid; place-items: center; padding: 20px;
      font-family: system-ui, -apple-system, sans-serif; color: #f8fafc;
      background: radial-gradient(circle at 20% 20%, rgba(56,189,248,.22), transparent 45%),
                  radial-gradient(circle at 80% 80%, rgba(168,85,247,.22), transparent 45%), #070b14;
    }
    .card {
      max-width: 480px; width: 100%; background: rgba(15,23,42,.86);
      border: 1px solid rgba(148,163,184,.25); border-radius: 22px; padding: 26px;
      box-shadow: 0 24px 60px rgba(0,0,0,.5); transition: transform .15s ease-out;
    }
    .pill {
      display: inline-flex; align-items: center; gap: 8px; font-size: 11px; font-weight: 700;
      text-transform: uppercase; letter-spacing: .05em; color: #38bdf8;
      background: rgba(56,189,248,.12); border: 1px solid rgba(56,189,248,.3);
      padding: 5px 11px; border-radius: 999px; margin-bottom: 16px;
    }
    .dot { width: 8px; height: 8px; border-radius: 50%; background: #22c55e; }
    h1 { margin: 0; font-size: 24px; }
    .role { margin: 4px 0 14px; color: #94a3b8; font-size: 14px; }
    p { line-height: 1.6; font-size: 14px; color: #cbd5e1; margin: 0 0 18px; }
    .tags { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 18px; }
    .tags span { font-size: 12px; padding: 5px 10px; border-radius: 999px; border: 1px solid rgba(148,163,184,.25); }
    button {
      width: 100%; padding: 11px; border: none; border-radius: 12px; font-weight: 700;
      background: linear-gradient(135deg, #38bdf8, #a855f7); color: #fff; cursor: pointer;
    }
    #msg { margin-top: 10px; font-size: 12px; color: #7dd3fc; min-height: 18px; text-align: center; }
  </style>
</head>
<body>
  <main class="card" id="card">
    <div class="pill"><span class="dot"></span>PNG İçinde Canlı Uygulama</div>
    <h1>Deniz Kaya</h1>
    <div class="role">Yazılım Mühendisi &bull; Polyglot Sistemler</div>
    <p>Bu kartvizit bir <strong>.png</strong> dosyasının içindeki <code>tEXt</code> chunk'ından çalışıyor!</p>
    <div class="tags">
      <span>Python 3.11+</span><span>PNG Binary Spec</span><span>TypeScript</span><span>Web Crypto</span>
    </div>
    <button id="btn" type="button">vCard (.vcf) İndir</button>
    <div id="msg"></div>
  </main>
  <script>
    var card = document.getElementById("card");
    card.addEventListener("mousemove", function (e) {
      var r = card.getBoundingClientRect();
      var x = (e.clientX - r.left) / r.width - 0.5;
      var y = (e.clientY - r.top) / r.height - 0.5;
      card.style.transform = "perspective(900px) rotateY(" + (x * 10) + "deg) rotateX(" + (-y * 10) + "deg)";
    });
    card.addEventListener("mouseleave", function () { card.style.transform = "none"; });
    document.getElementById("btn").addEventListener("click", function () {
      var vcf = "BEGIN:VCARD\\r\\nVERSION:3.0\\r\\nFN:Deniz Kaya\\r\\nEMAIL:deniz@example.dev\\r\\nEND:VCARD";
      var a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([vcf], { type: "text/vcard" }));
      a.download = "deniz-kaya.vcf";
      a.click();
      document.getElementById("msg").textContent = "vCard indirildi!";
    });
  </script>
</body>
</html>`,
    },
    snake_game: {
      name: "Neon Yılan Oyunu",
      html: `<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Polyglot Snake</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0; min-height: 100vh; display: flex; flex-direction: column;
      align-items: center; justify-content: center; gap: 12px; padding: 16px;
      background: #060913; color: #f8fafc; font-family: system-ui, sans-serif;
    }
    .bar { width: 360px; max-width: 92vw; display: flex; justify-content: space-between; font-size: 14px; }
    canvas { background: #0c1326; border: 2px solid #38bdf8; border-radius: 14px; max-width: 92vw; }
    button {
      border: none; padding: 9px 18px; border-radius: 10px; font-weight: 700; cursor: pointer;
      background: linear-gradient(135deg, #38bdf8, #a855f7); color: #fff;
    }
    .hint { font-size: 12px; color: #94a3b8; }
  </style>
</head>
<body>
  <div class="bar"><strong>POLYGLOT SNAKE</strong><span>Skor: <b id="s">0</b></span></div>
  <canvas id="c" width="360" height="360"></canvas>
  <button id="go" type="button">Başlat / Yeniden Başlat</button>
  <div class="hint">Ok tuşları veya WASD ile yön verin</div>
  <script>
    var cv = document.getElementById("c"), ctx = cv.getContext("2d"), sEl = document.getElementById("s");
    var G = 18, C = cv.width / G, sn = [], d = {x:1,y:0}, nd = {x:1,y:0}, fd = {x:10,y:9}, sc = 0, run = false, tm = 0;
    function food() { fd = { x: Math.floor(Math.random()*G), y: Math.floor(Math.random()*G) }; }
    function start() { sn = [{x:8,y:9},{x:7,y:9},{x:6,y:9}]; d = {x:1,y:0}; nd = {x:1,y:0}; sc = 0; sEl.textContent = "0"; food(); run = true; }
    function tick() {
      d = nd; var h = { x: sn[0].x + d.x, y: sn[0].y + d.y };
      if (h.x<0||h.x>=G||h.y<0||h.y>=G||sn.some(function(p){return p.x===h.x&&p.y===h.y;})) { run = false; return; }
      sn.unshift(h);
      if (h.x===fd.x && h.y===fd.y) { sc += 10; sEl.textContent = String(sc); food(); } else sn.pop();
    }
    function draw(ts) {
      if (run && ts - tm > 110) { tm = ts; tick(); }
      ctx.fillStyle = "#0c1326"; ctx.fillRect(0,0,cv.width,cv.height);
      ctx.fillStyle = "#fb7185"; ctx.beginPath(); ctx.arc(fd.x*C+C/2, fd.y*C+C/2, C*0.36, 0, Math.PI*2); ctx.fill();
      sn.forEach(function(p, i){ ctx.fillStyle = i===0 ? "#38bdf8" : "#0284c7"; ctx.fillRect(p.x*C+2, p.y*C+2, C-4, C-4); });
      requestAnimationFrame(draw);
    }
    document.addEventListener("keydown", function(e){
      var m = {ArrowUp:[0,-1],w:[0,-1],ArrowDown:[0,1],s:[0,1],ArrowLeft:[-1,0],a:[-1,0],ArrowRight:[1,0],d:[1,0]}[e.key];
      if (m) { e.preventDefault(); if (m[0]!==-d.x || m[1]!==-d.y) nd = {x:m[0],y:m[1]}; }
    });
    document.getElementById("go").addEventListener("click", start);
    start(); requestAnimationFrame(draw);
  </script>
</body>
</html>`,
    },
    encrypted_notes: {
      name: "Şifreli Not Kasası",
      html: `<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>AES-256-GCM Not Kasası</title>
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; min-height: 100vh; display: grid; place-items: center; padding: 18px; background: #090d16; color: #f8fafc; font-family: system-ui, sans-serif; }
    .box { max-width: 520px; width: 100%; background: #111827; border: 1px solid rgba(148,163,184,.25); border-radius: 18px; padding: 20px; }
    h2 { margin: 0 0 12px; font-size: 18px; }
    input, textarea { width: 100%; background: #0b1120; border: 1px solid rgba(148,163,184,.25); border-radius: 10px; color: #f8fafc; padding: 10px; margin-bottom: 10px; font-family: inherit; }
    textarea { min-height: 100px; }
    .row { display: flex; gap: 8px; margin-bottom: 10px; }
    button { flex: 1; padding: 10px; border: none; border-radius: 10px; font-weight: 700; cursor: pointer; background: #1e293b; color: #f8fafc; }
    button.p { background: linear-gradient(135deg, #10b981, #0ea5e9); color: #04121d; }
    #st { font-size: 12px; color: #7dd3fc; }
  </style>
</head>
<body>
  <div class="box">
    <h2>AES-256-GCM Şifreli Not Kasası</h2>
    <input id="pw" type="password" placeholder="Parola..." />
    <textarea id="pt" placeholder="Gizli notunuz..."></textarea>
    <div class="row"><button class="p" id="e">Şifrele</button><button id="d">Çöz</button></div>
    <textarea id="ct" style="min-height:70px;font-family:monospace;font-size:12px" placeholder="Şifreli çıktı (Base64)..."></textarea>
    <div id="st">Hazır — Web Crypto API ile çevrimdışı şifreleme.</div>
  </div>
  <script>
    var pw=document.getElementById("pw"), pt=document.getElementById("pt"), ct=document.getElementById("ct"), st=document.getElementById("st");
    async function key(pass, salt){
      var k = await crypto.subtle.importKey("raw", new TextEncoder().encode(pass), "PBKDF2", false, ["deriveKey"]);
      return crypto.subtle.deriveKey({name:"PBKDF2",salt:salt,iterations:120000,hash:"SHA-256"}, k, {name:"AES-GCM",length:256}, false, ["encrypt","decrypt"]);
    }
    document.getElementById("e").onclick = async function(){
      try {
        var s=crypto.getRandomValues(new Uint8Array(16)), iv=crypto.getRandomValues(new Uint8Array(12));
        var out=new Uint8Array(await crypto.subtle.encrypt({name:"AES-GCM",iv:iv}, await key(pw.value,s), new TextEncoder().encode(pt.value)));
        var all=new Uint8Array(28+out.length); all.set(s,0); all.set(iv,16); all.set(out,28);
        ct.value=btoa(String.fromCharCode.apply(null, all)); st.textContent="Şifrelendi ("+all.length+" B)";
      } catch(err){ st.textContent="Hata: "+err.message; }
    };
    document.getElementById("d").onclick = async function(){
      try {
        var bin=atob(ct.value.trim()), raw=new Uint8Array(bin.length);
        for(var i=0;i<bin.length;i++) raw[i]=bin.charCodeAt(i);
        var dec=await crypto.subtle.decrypt({name:"AES-GCM",iv:raw.slice(16,28)}, await key(pw.value,raw.slice(0,16)), raw.slice(28));
        pt.value=new TextDecoder().decode(dec); st.textContent="Başarıyla çözüldü!";
      } catch(_){ st.textContent="Parola hatalı veya veri bozuk."; }
    };
  </script>
</body>
</html>`,
    },
    living_notebook: {
      name: "Yaşayan Not Defteri (Self-Saving)",
      html: `<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Yaşayan Polyglot PNG Not Defteri</title>
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; min-height: 100vh; padding: 20px; background: #070b14; color: #f8fafc; font-family: system-ui, sans-serif; }
    .app { max-width: 640px; margin: 0 auto; background: #0f172a; border: 1px solid rgba(52,211,153,.35); border-radius: 20px; padding: 22px; }
    .top { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 14px; }
    h1 { margin: 0; font-size: 20px; }
    .save { border: none; padding: 10px 15px; border-radius: 10px; font-weight: 700; cursor: pointer; background: linear-gradient(135deg,#34d399,#38bdf8); color: #04131c; }
    form { display: flex; gap: 8px; margin-bottom: 14px; }
    input[type=text] { flex: 1; padding: 10px; border-radius: 10px; border: 1px solid rgba(148,163,184,.3); background: #080d1a; color: #f8fafc; }
    form button { padding: 10px 14px; border-radius: 10px; border: none; background: #1e293b; color: #f8fafc; font-weight: 700; cursor: pointer; }
    ul { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 8px; }
    li { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-radius: 12px; background: #080d1a; }
    li.done span { text-decoration: line-through; color: #64748b; }
    li span { flex: 1; font-size: 14px; }
    .del { background: none; border: none; color: #94a3b8; cursor: pointer; font-size: 16px; }
    #st { margin-top: 12px; font-size: 12px; color: #7dd3fc; }
  </style>
</head>
<body>
  <main class="app">
    <div class="top">
      <h1>&#9889; Yaşayan PNG Not Defteri</h1>
      <button class="save" id="saveBtn" type="button">Güncel PNG İndir</button>
    </div>
    <form id="f"><input id="inp" type="text" placeholder="Yeni not yazın..." required /><button type="submit">Ekle</button></form>
    <ul id="ul"></ul>
    <div id="st">Not ekleyin ve 'Güncel PNG İndir' ile bu uygulamanın yeni halini yeni bir .png içine kaydedin.</div>
  </main>
  <script type="application/json" id="living-state">{"rev":1,"notes":[{"id":1,"text":"Kendi kendini güncelleyen polyglot PNG!","done":false}]}</script>
  <script>
    (function(){
      var sEl=document.getElementById("living-state"), ul=document.getElementById("ul"), st=document.getElementById("st"), inp=document.getElementById("inp");
      var data=JSON.parse(sEl.textContent);
      function render(){
        ul.innerHTML="";
        data.notes.forEach(function(n){
          var li=document.createElement("li"); li.className=n.done?"done":"";
          var cb=document.createElement("input"); cb.type="checkbox"; cb.checked=n.done; cb.onchange=function(){n.done=cb.checked;render();};
          var sp=document.createElement("span"); sp.textContent=n.text;
          var dl=document.createElement("button"); dl.className="del"; dl.textContent="×"; dl.onclick=function(){data.notes=data.notes.filter(function(x){return x.id!==n.id;});render();};
          li.append(cb,sp,dl); ul.appendChild(li);
        });
      }
      document.getElementById("f").onsubmit=function(e){e.preventDefault();if(!inp.value.trim())return;data.notes.unshift({id:Date.now(),text:inp.value.trim(),done:false});inp.value="";render();};
      var T=new Uint32Array(256);for(var n=0;n<256;n++){var c=n;for(var k=0;k<8;k++)c=(c&1)?(0xedb88320^(c>>>1)):(c>>>1);T[n]=c>>>0;}
      function crc32(a,b){var c=0xffffffff;for(var i=0;i<a.length;i++)c=T[(c^a[i])&255]^(c>>>8);for(var j=0;j<b.length;j++)c=T[(c^b[j])&255]^(c>>>8);return(c^0xffffffff)>>>0;}
      function asc(s){var u=new Uint8Array(s.length);for(var i=0;i<s.length;i++)u[i]=s.charCodeAt(i)&255;return u;}
      function b64(u){var p=[];for(var i=0;i<u.length;i+=32768)p.push(String.fromCharCode.apply(null,u.subarray(i,i+32768)));return btoa(p.join(""));}
      document.getElementById("saveBtn").onclick=async function(){
        data.rev=(data.rev||1)+1;
        sEl.textContent=JSON.stringify(data).replace(/<\\/script/gi,"<\\\\/script");
        var clone=document.documentElement.cloneNode(true); clone.querySelector("#ul").innerHTML="";
        var html="<!DOCTYPE html>\\n"+clone.outerHTML;
        var cv=document.createElement("canvas"); cv.width=640; cv.height=360; var x=cv.getContext("2d");
        x.fillStyle="#071520"; x.fillRect(0,0,640,360); x.strokeStyle="#34d399"; x.lineWidth=3; x.strokeRect(24,24,592,312);
        x.fillStyle="#34d399"; x.font="700 16px monospace"; x.fillText("LIVING POLYGLOT PNG • REV #"+data.rev,52,84);
        x.fillStyle="#f8fafc"; x.font="800 34px system-ui"; x.fillText(data.notes.length+" Not Kayıtlı",52,155);
        x.fillStyle="#94a3b8"; x.font="16px system-ui"; x.fillText("Açmak için uzantıyı .html yapın.",52,205);
        var cov=new Uint8Array(await (await new Promise(function(r){cv.toBlob(r,"image/png");})).arrayBuffer());
        var pre="-->\\"'></title></textarea></style></xmp></noscript></iframe></"+"script><style>html{visibility:hidden!important}</style><"+"script>(function(){var p=\\"";
        var suf='\\";function b(){var s=atob(p),a=new Uint8Array(s.length);for(var i=0;i<s.length;i++)a[i]=s.charCodeAt(i);var h=new TextDecoder(\\"utf-8\\").decode(a);document.open();document.write(h);document.close();}if(document.body){while(document.body.firstChild)document.body.removeChild(document.body.firstChild);}if(document.readyState===\\"loading\\"){document.addEventListener(\\"DOMContentLoaded\\",b,{once:true});}else{setTimeout(b,0);}})();</'+'script><'+'!--';
        var wr=asc(pre+b64(new TextEncoder().encode(html))+suf), kw=asc("polyglot-png"), td=new Uint8Array(kw.length+1+wr.length);
        td.set(kw,0); td[kw.length]=0; td.set(wr,kw.length+1);
        var ty=asc("tEXt"), ch=new Uint8Array(12+td.length), dv=new DataView(ch.buffer);
        dv.setUint32(0,td.length,false); ch.set(ty,4); ch.set(td,8); dv.setUint32(8+td.length,crc32(ty,td),false);
        var ie=cov.length-12, out=new Uint8Array(ie+ch.length+12); out.set(cov.subarray(0,ie),0); out.set(ch,ie); out.set(cov.subarray(ie),ie+ch.length);
        var a=document.createElement("a"); a.href=URL.createObjectURL(new Blob([out],{type:"image/png"})); a.download="living_notebook_v"+data.rev+".png"; a.click();
        st.textContent="Sürüm #"+data.rev+" ("+out.length+" B) PNG olarak indirildi!";
      };
      render();
    })();
  </script>
</body>
</html>`,
    },
  };

  const COVER_THEMES = {
    cyber: { bg0: "#0b1930", bg1: "#0a1020", bg2: "#26123b", accent: "#38bdf8", border: "rgba(56, 189, 248, 0.45)" },
    emerald: { bg0: "#052624", bg1: "#08141b", bg2: "#0d2538", accent: "#34d399", border: "rgba(52, 211, 153, 0.48)" },
    sunset: { bg0: "#2e1024", bg1: "#140d1d", bg2: "#2c1709", accent: "#fb923c", border: "rgba(251, 146, 60, 0.48)" },
    mono: { bg0: "#18181b", bg1: "#09090b", bg2: "#27272a", accent: "#e4e4e7", border: "rgba(228, 228, 231, 0.35)" },
  };

  /**
   * Generate a crisp customizable PNG cover directly on an offscreen Canvas (zero external assets).
   * @param {{ title?: string, subtitle?: string, badge?: string, theme?: string }} [opts]
   * @returns {Promise<Uint8Array>}
   */
  async function generateSampleCoverPng(opts = {}) {
    const palette = COVER_THEMES[opts.theme || "cyber"] || COVER_THEMES.cyber;
    const title = (opts.title || "polyglot-png").slice(0, 36);
    const subtitle = (opts.subtitle || "Bu resim aslında çalışan bir web uygulaması.").slice(0, 64);
    const badge = (opts.badge || "VALID PNG + LIVE HTML").slice(0, 34);

    const canvas = document.createElement("canvas");
    canvas.width = 760;
    canvas.height = 420;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("Canvas context oluşturulamadı.");

    const grad = ctx.createLinearGradient(0, 0, canvas.width, canvas.height);
    grad.addColorStop(0, palette.bg0);
    grad.addColorStop(0.55, palette.bg1);
    grad.addColorStop(1, palette.bg2);
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    ctx.strokeStyle = "rgba(148, 163, 184, 0.08)";
    ctx.lineWidth = 1;
    for (let x = 0; x < canvas.width; x += 38) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, canvas.height);
      ctx.stroke();
    }
    for (let y = 0; y < canvas.height; y += 38) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(canvas.width, y);
      ctx.stroke();
    }

    ctx.fillStyle = "rgba(15, 23, 42, 0.78)";
    ctx.strokeStyle = palette.border;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.roundRect(40, 40, canvas.width - 80, canvas.height - 80, 24);
    ctx.fill();
    ctx.stroke();

    ctx.textAlign = "left";
    ctx.fillStyle = palette.accent;
    ctx.font = "700 14px monospace";
    ctx.fillText("● " + badge, 76, 98);

    ctx.fillStyle = "#f8fafc";
    ctx.font = "800 42px system-ui, sans-serif";
    ctx.fillText(title, 76, 168);

    ctx.fillStyle = "#cbd5e1";
    ctx.font = "500 19px system-ui, sans-serif";
    ctx.fillText(subtitle, 76, 214);
    ctx.fillStyle = "#94a3b8";
    ctx.font = "400 16px system-ui, sans-serif";
    ctx.fillText("Rename to .html or drop into polyglot-png Web Studio.", 76, 246);

    const blocks = [
      { x: 76, w: 60, c: "#94a3b8", t: "SIG" },
      { x: 142, w: 74, c: palette.accent, t: "IHDR" },
      { x: 222, w: 220, c: "#6366f1", t: "IDAT (PNG Image)" },
      { x: 448, w: 170, c: "#10b981", t: "tEXt (HTML App)" },
      { x: 624, w: 60, c: "#f43f5e", t: "IEND" },
    ];
    for (const b of blocks) {
      ctx.fillStyle = b.c;
      ctx.beginPath();
      ctx.roundRect(b.x, 294, b.w, 40, 9);
      ctx.fill();
      ctx.fillStyle = "#070b14";
      ctx.font = "700 13px monospace";
      ctx.textAlign = "center";
      ctx.fillText(b.t, b.x + b.w / 2, 319);
    }

    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
    if (!blob) throw new Error("PNG üretilemedi.");
    return new Uint8Array(await blob.arrayBuffer());
  }

  global.PolyglotPng = global.PolyglotPng || {};
  global.PolyglotPng.templates = {
    TEMPLATES,
    generateSampleCoverPng,
  };
})(window);
