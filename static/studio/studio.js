(() => {
  "use strict";
  const root = document.querySelector(".st");
  if (!root) return;
  const $ = q => root.querySelector(q);
  const all = q => [...root.querySelectorAll(q)];
  const modeDark = () => document.documentElement.dataset.mode === "dark";
  const parse = str => {
    const colors = (str || "").trim().toUpperCase().split(/[،,\s]+/);
    return colors.length <= 6 && colors.every(c => /^#[0-9A-F]{6}$/.test(c)) ? colors : [];
  };
  const stripMarks = str => str.normalize("NFKD").toLowerCase().replace(/[\u0640\u064b-\u065f]/g, "").replace(/ى/g,"ي").trim();
  const query = $("#st-search");
  if (query) {
    const tiles = all("[data-search]");
    const update = () => {
      const q = stripMarks(query.value);
      let count = 0;
      tiles.forEach(tile => {
        tile.hidden = !stripMarks(tile.dataset.search).includes(q);
        if (!tile.hidden) count++;
      });
      $("#st-count").textContent = q ? count + " / " + tiles.length : "";
      $("#st-none").hidden = count > 0;
    };
    query.addEventListener("input", update);
    update();
  }
  // Keep the selected style visible in the horizontal scroller without moving the page.
  all(".st-style-list [aria-current],.st-tabs [aria-current]").forEach(node => {
    const bar = node.parentElement;
    const bounds = bar.getBoundingClientRect();
    const item = node.getBoundingClientRect();
    if (item.left < bounds.left || item.right > bounds.right)
      bar.scrollLeft += (item.left + item.right - bounds.left - bounds.right) / 2;
  });

  all("[data-ink]").forEach(el => {
    if (parse(el.dataset.ink).length === 1) el.style.backgroundColor = el.dataset.ink;
  });
  const input = $(".colors-input");
  const choices = () => input ? parse(input.value) : [];
  let delayed;
  const refreshAfterInput = () => {
    clearTimeout(delayed);
    delayed = setTimeout(refresh, 75);
  };
  all("[data-colors]").forEach(box => {
    const bar = box.querySelector(".st-swatches");
    const fixed = Number(box.dataset.count);
    const draw = () => {
      const colors = choices();
      if (!colors.length || (fixed && colors.length !== fixed)) return;
      bar.replaceChildren();
      colors.forEach((color, index) => {
        const picker = document.createElement("input");
        picker.type = "color";
        picker.value = color;
        picker.setAttribute("aria-label", "اللون " + (index + 1));
        picker.title = color;
        picker.addEventListener("input", () => {
          colors[index] = picker.value.toUpperCase();
          picker.title = colors[index];
          input.value = colors.join(" ");
          refreshAfterInput();
        });
        if (fixed || colors.length===1) bar.append(picker);
        else {
          const holder = document.createElement("span");
          holder.className = "st-swatch-one";
          const drop = document.createElement("button");
          drop.type = "button";
          drop.className = "st-color-out";
          drop.textContent = "حذف";
          drop.setAttribute("aria-label", "حذف اللون " + (index+1));
          drop.onclick = () => {
            colors.splice(index,1);
            input.value=colors.join(" ");
            draw();
            refreshAfterInput();
            bar.querySelectorAll("input")[Math.min(index,colors.length-1)]?.focus();
          };
          holder.append(picker,drop);
          bar.append(holder);
        }
      });
      if (fixed) return;
      const action = (txt, title, fn, disabled) => {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = txt;
        button.disabled = disabled;
        button.title = title;
        button.setAttribute("aria-label", title);
        button.onclick = () => {
          fn();
          input.value = colors.join(" ");
          draw();
          refreshAfterInput();
        };
        bar.append(button);
      };
      action("+", "إضافة لون", () => colors.push("#876BD9"), colors.length >= 6);

    };
    const presets = box.querySelector("[data-presets]");
    if (presets) presets.onchange = () => {
      if (presets.value) {
        input.value = presets.value;
        input.dispatchEvent(new Event("input"));
        presets.value = "";
      }
    };
    input.addEventListener("input", () => { draw(); refreshAfterInput(); });
    draw();
  });

  const light = $("#id_image");
  const dark = $("#id_dark");
  const same = $("#id_clear_dark");
  const lightImg = $("#st-light-img");
  const darkImg = $("#st-dark-img");
  const oldLight = lightImg?.getAttribute("src");
  const oldDark = darkImg?.getAttribute("src");
  let uploadedLight = "", uploadedDark = "";
  // In the app editor the two file previews must include the inherited tint.
  const master = $("[data-native-preview] [data-art]");
  if (master && light) {
    Object.assign(lightImg.dataset, master.dataset, {fixedMode:"light"});
    Object.assign(darkImg.dataset, master.dataset, {fixedMode:"dark"});
  }
  // A small weighted color histogram for suggesting editable source colors.
  function suggestedPalette(image) {
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 90;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(image, 0, 0, 90, 90);
    const data = ctx.getImageData(0, 0, 90, 90).data;
    const buckets = new Map();
    for (let i=0; i<data.length; i+=4) {
      const [r,g,b,a] = data.subarray(i, i+4);
      if (a < 150 || Math.min(r,g,b) > 239) continue;
      const key = (r >> 5)*64 + (g >> 5)*8 + (b >> 5);
      const row = buckets.get(key) || [0,0,0,0];
      row[0]+=r; row[1]+=g; row[2]+=b; row[3]++;
      buckets.set(key,row);
    }
    const sorted = [...buckets.values()].sort((a,b) => b[3] - a[3]);
    const chosen = [];
    for (const row of sorted) {
      const c = row.slice(0,3).map(v => Math.round(v/row[3]));
      if (row[3] < sorted[0][3]*.035 || chosen.length === 3) break;
      if (!chosen.some(v => v.reduce((sum,n,i) => sum + (n-c[i])**2,0) < 78**2)) chosen.push(c);
    }
    return chosen.map(c => "#" + c.map(v => v.toString(16).padStart(2, "0")).join("").toUpperCase());
  }
  if (light) {
    const suggest = $("[data-suggest]");
    const note = $("[data-suggest-note]");
    if (suggest) suggest.onclick = async () => {
      try {
        const current = uploadedLight;
        await lightImg.decode();
        if (!current || current !== uploadedLight) return;
        const hex = suggestedPalette(lightImg);
        if (!hex.length) throw Error();
        input.value = hex.join(" ");
        input.dispatchEvent(new Event("input"));
        note.textContent = "هذه ألوان تقريبية. راجعها قبل الحفظ.";
      } catch {
        note.textContent = "تعذّر اقتراح ألوان لهذه الصورة. يمكنك ضبط الألوان يدويًا.";
      }
    };
    const replace = (file, prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return file && file.size <= 5 * 1024 * 1024 ? URL.createObjectURL(file) : "";
    };
    const show = (image, src) => {
      image.hidden = !src;
      image.nextElementSibling.hidden = !!src;
      image.nextElementSibling.textContent = "معاينة الصورة";
      image.onerror = () => {
        image.hidden = true;
        image.nextElementSibling.hidden = false;
        image.nextElementSibling.textContent = "تعذّرت المعاينة";
      };
      if (src) image.src = src;
    };
    const filesChanged = () => {
      show(lightImg, uploadedLight || oldLight);
      show(darkImg, uploadedDark || uploadedLight || (same?.checked ? oldLight : oldDark || oldLight));
      refresh();
    };
    light.onchange = () => {
      uploadedLight = replace(light.files[0], uploadedLight);
      if (suggest) {
        suggest.disabled = !uploadedLight;
        note.textContent = "";
      }
      filesChanged();
    };
    dark.onchange = () => {
      uploadedDark = replace(dark.files[0], uploadedDark);
      if (uploadedDark && same) same.checked = false;
      filesChanged();
    };
    if (same) same.onchange = () => {
      if (same.checked) {
        dark.value = "";
        uploadedDark = replace(null, uploadedDark);
      }
      filesChanged();
    };
  }

  // Luminance-aware recoloring keeps the source's highlights and shadows.
  async function tint(url, original, chosen, engine, size) {
    if (!original.length || !chosen.length || original.join() === chosen.join()) return url;
    const img = new Image();
    img.src = url;
    await img.decode();
    const canvas = document.createElement("canvas");
    const scale = size / Math.max(img.naturalWidth,img.naturalHeight);
    canvas.width = Math.max(1,Math.round(img.naturalWidth * scale));
    canvas.height = Math.max(1,Math.round(img.naturalHeight * scale));
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(img,0,0,canvas.width,canvas.height);
    const pixels = ctx.getImageData(0,0,canvas.width,canvas.height);
    const rgb = h => [1,3,5].map(i => parseInt(h.slice(i,i+2),16));
    const from = original.map(rgb);
    const to = original.map((c,i) => rgb(chosen[i % chosen.length]));
    const lum = ([r,g,b]) => .285*r+.56*g+.155*b;
    // A one-color classic tile still needs a contrasting glyph.
    if (engine === "classic" && from.length === 2 && chosen.length === 1)
      to[1] = lum(to[0])>205 ? [32,35,51] : [255,255,255];
    const clamp = x => Math.max(0,Math.min(1,x));
    const values = from.map(lum);
    const beta = ["naht","raff"].includes(engine) ? .53 : .92;
    const cache = new Map();
    const data = pixels.data;
    for (let j=0; j<data.length; j+=4) {
      if (!data[j+3]) continue;
      const r=data[j],g=data[j+1],b=data[j+2], hash=(r<<16)|(g<<8)|b;
      let result = cache.get(hash);
      if (!result) {
        const y=.285*r+.56*g+.155*b;
        let weight=0,red=0,green=0,blue=0;
        for (let n=0; n<from.length; n++) {
          const q=from[n], t=to[n], L=values[n], shade=clamp(y/(L||1));
          let high=clamp((y-L)/Math.max(25,255-L));
          const dist=(r-q[0]*shade-(255-q[0])*high)**2 +
            (g-q[1]*shade-(255-q[1])*high)**2 +
            (b-q[2]*shade-(255-q[2])*high)**2 + beta*(y-L)**2;
          let w=1/((dist+75)*(dist+75));
          if (engine==="classic" && from.length===2) {
            w=n===0 ? 1-clamp((y-183)/64) : clamp((y-183)/64);
            if (n===1) high=0;
          }
          weight+=w;
          red+=w*(t[0]*shade+(255-t[0])*high);
          green+=w*(t[1]*shade+(255-t[1])*high);
          blue+=w*(t[2]*shade+(255-t[2])*high);
        }
        result=[red/weight,green/weight,blue/weight];
        cache.set(hash,result);
      }
      data[j]=result[0]; data[j+1]=result[1]; data[j+2]=result[2];
    }
    ctx.putImageData(pixels,0,0);
    return canvas.toDataURL("image/png");
  }

  const version = new WeakMap();
  async function paint(image) {
    const meta = image.dataset;
    const sample = image.closest("[data-sample]");
    const live = sample || meta.fixedMode || image.closest("[data-native-preview]");
    const darkPreview = meta.fixedMode ? meta.fixedMode === "dark" : modeDark();
    const night = !!(darkPreview && meta.dark && !(same?.checked && live));
    let url = night ? meta.dark : meta.url;
    const base = parse(night && meta.hexDark ? meta.hexDark : meta.hex);
    let from = parse(night ? meta.sourceDark : meta.source);
    let to = base;
    if (live && input && !image.closest("[data-fixed]")) {
      const target = choices();
      if (!sample && (uploadedLight || (uploadedDark && darkPreview))) {
        url = darkPreview && uploadedDark ? uploadedDark : uploadedLight;
        from = [];
      } else if (target.length && (sample || target.join() !== parse(meta.hex).join())) {
        to = target;
        if (!from.length) from = base;
      }
    }
    const rev = (version.get(image) || 0) + 1;
    version.set(image,rev);
    try {
      const src = await tint(url,from,to,meta.engine,live ? 260 : 146);
      if (version.get(image) === rev && src !== image.getAttribute("src")) image.src=src;
    } catch {
      if (version.get(image) === rev) image.src=url;
    }
  }
  const engine = $("#id_engine");
  const samples = all("[data-sample]");
  const images = all("[data-art]");
  function refresh() {
    if (engine) samples.forEach(node => { node.hidden = node.dataset.sample !== engine.value; });
    images.forEach(image => {
      if (!image.closest("[hidden]") && !image.hasAttribute("data-lazy-paint")) paint(image);
    });
  }
  if ("IntersectionObserver" in window) {
    const watcher = new IntersectionObserver(entries => {
      for (const entry of entries) if(entry.isIntersecting) {
        watcher.unobserve(entry.target);
        entry.target.removeAttribute("data-lazy-paint");
        paint(entry.target);
      }
    },{rootMargin:"260px"});
    images.filter(image => image.loading === "lazy").forEach(image => {
      image.setAttribute("data-lazy-paint","");
      watcher.observe(image);
    });
  }
  engine?.addEventListener("change", refresh);
  document.documentElement.addEventListener("art-tab", refresh);
  const observer = new MutationObserver(refresh);
  observer.observe(document.documentElement,{attributes:true,attributeFilter:["data-mode"]});
  refresh();
})();


// Share the ballot's existing renderers for alternative shapes in the app editor.
(() => {
  const panel = document.querySelector(".st-ideas[data-app]");
  if (!panel) return;
  const meta = document.querySelector("[data-native-preview] [data-art]").dataset;
  const model = meta.engine;
  const inherited = model !== panel.dataset.style;
  const isPOS = panel.dataset.app === "14";
  const colors = () => {
    const night = document.documentElement.dataset.mode === "dark";
    const list = (night && meta.hexDark ? meta.hexDark : meta.hex).split(" ");
    if (panel.dataset.style === "odoo")
      list.push(...["#FBB945","#985184","#F78613"].filter(c => !list.includes(c)));
    return [list[0],list[1]||(model === "classic" ? "#FFFFFF" : list[0]),list[2]||list[0]];
  };
  const preview = async shape => {
    const pigment = colors();
    if (isPOS) {
      const n = Number(shape.slice(3));
      if (model === "naht") return inherited ? NahtPaint.url(n,pigment.slice(0,2)) : nahtModels[n];
      if (model === "raff") return inherited ? ModelPaint.url(n-1,pigment) : models[n-1];
      return "data:image/svg+xml;charset=utf-8," + encodeURIComponent(drawMark(n,model,pigment));
    }
    if (["naht","raff"].includes(model)) return reliefURL(shape,model,pigment);
    return "data:image/svg+xml;charset=utf-8," + encodeURIComponent(graphicSVG(shape,model,pigment));
  };
  const mounted = new Set();
  const draw = async el => {
    const shape = el.dataset.shape.replace("!","");
    const image = new Image();
    image.alt = "";
    image.hidden = true;
    image.onload = () => {
      image.hidden = false;
      el.replaceChildren(image);
    };
    try { image.src = await preview(shape); }
    catch { /* Keep the slot number if a browser lacks canvas support. */ }
  };
  const nodes = panel.querySelectorAll("[data-shape]");
  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) if (entry.isIntersecting) {
        mounted.add(entry.target);
        observer.unobserve(entry.target);
        draw(entry.target);
      }
    },{ rootMargin: "200px" });
    nodes.forEach(node => observer.observe(node));
  } else nodes.forEach(node => { mounted.add(node); draw(node); });
  if (meta.hexDark) {
    const refresh = new MutationObserver(() => mounted.forEach(draw));
    refresh.observe(document.documentElement,{ attributes:true,attributeFilter:["data-mode"] });
  }
})();


document.querySelector('[data-art-tabs]')?.addEventListener('click', event => {
  const button = event.target.closest('[data-panel]');
  if (!button) return;
  for (const tab of event.currentTarget.querySelectorAll('button')) {
    tab.setAttribute('aria-pressed', String(button === tab));
    tab.classList.toggle('primary', button === tab);
  }
  for (const pane of document.querySelectorAll('.st-app-workspace [data-pane]')) {
    pane.hidden = pane.dataset.pane !== button.dataset.panel;
  }
  document.documentElement.dispatchEvent(new Event('art-tab'));
});

const invalidFields=document.querySelectorAll('.st [aria-invalid=true]');
for(const field of invalidFields){
 const error=field.closest('.st-field')?.querySelector('.errorlist');
 if(error){
  error.id ||= field.id+'_error';
  field.setAttribute('aria-describedby',error.id);
  error.setAttribute('role','alert')
 }
}
invalidFields[0]?.focus();
