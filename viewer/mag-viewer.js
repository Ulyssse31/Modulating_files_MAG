/**
 * MAG Viewer — Core JavaScript v1.0
 *
 * Dependencies (loaded by index.html):
 *   - JSZip  3.x   (ZIP reading)
 *   - KaTeX  0.16  (LaTeX math rendering)
 *   - Three.js r165 (3-D model / primitive rendering)
 *   - Three.js OrbitControls addon
 *   - Three.js GLTFLoader addon
 */

'use strict';

/* ─────────────────────────────────────────────────────────────────────────
   State
   ───────────────────────────────────────────────────────────────────────── */
const state = {
  zip: null,
  manifest: null,
  theme: null,
  pages: [],          // array of parsed page JSON
  currentPageIdx: 0,
  darkMode: false,
  zoom: 1.0,
  tocOpen: true,
  threeInstances: [], // { renderer, animId } — for cleanup
};

/* ─────────────────────────────────────────────────────────────────────────
   DOM refs
   ───────────────────────────────────────────────────────────────────────── */
const $ = (id) => document.getElementById(id);

/* ─────────────────────────────────────────────────────────────────────────
   Entry-point: called by index.html once DOM is ready
   ───────────────────────────────────────────────────────────────────────── */
function magViewerInit() {
  $('file-input').addEventListener('change', onFileInputChange);
  $('btn-open-welcome').addEventListener('click', () => $('file-input').click());
  $('btn-dark').addEventListener('click', toggleDark);
  $('btn-toc').addEventListener('click', toggleTOC);
  $('btn-zoom-in').addEventListener('click', () => setZoom(state.zoom + 0.1));
  $('btn-zoom-out').addEventListener('click', () => setZoom(state.zoom - 0.1));
  $('btn-zoom-reset').addEventListener('click', () => setZoom(1.0));
  $('btn-print').addEventListener('click', () => window.print());

  // Drag-and-drop on the whole page
  document.addEventListener('dragover', (e) => e.preventDefault());
  document.addEventListener('drop', (e) => {
    e.preventDefault();
    const file = e.dataTransfer?.files?.[0];
    if (file) loadMagFile(file);
  });

  hideLoading();
}

/* ─────────────────────────────────────────────────────────────────────────
   File loading
   ───────────────────────────────────────────────────────────────────────── */
function onFileInputChange(e) {
  const file = e.target.files?.[0];
  if (file) loadMagFile(file);
  e.target.value = '';          // allow reloading same file
}

async function loadMagFile(file) {
  showLoading(`Loading ${file.name}…`);
  cleanupThree();
  try {
    const buf = await file.arrayBuffer();
    const zip = await JSZip.loadAsync(buf);
    state.zip = zip;

    // 1 — manifest
    const manifestFile = zip.file('manifest.json');
    if (!manifestFile) throw new Error('"manifest.json" not found at ZIP root.');
    state.manifest = JSON.parse(await manifestFile.async('text'));
    validateManifest(state.manifest);

    // 2 — theme (optional)
    state.theme = await loadJSON(zip, state.manifest.theme ?? 'styles/theme.json');

    // 3 — pages
    state.pages = [];
    for (const path of state.manifest.pages) {
      const pageFile = zip.file(path);
      if (!pageFile) { console.warn(`Page not found: ${path}`); continue; }
      state.pages.push(JSON.parse(await pageFile.async('text')));
    }
    if (state.pages.length === 0) throw new Error('No readable pages found in the document.');

    applyTheme(state.theme);
    renderTOC();
    renderAllPages();
    $('doc-title').textContent = state.manifest.title ?? 'Untitled';
    $('welcome').style.display = 'none';

  } catch (err) {
    showError(`Failed to open file: ${err.message}`);
    console.error(err);
  } finally {
    hideLoading();
  }
}

async function loadJSON(zip, path) {
  if (!path) return null;
  const f = zip.file(path);
  if (!f) return null;
  try { return JSON.parse(await f.async('text')); }
  catch { return null; }
}

function validateManifest(m) {
  if (!m.mag_version) throw new Error('Missing "mag_version" in manifest.');
  if (!m.title) throw new Error('Missing "title" in manifest.');
  if (!Array.isArray(m.pages) || m.pages.length === 0)
    throw new Error('"pages" must be a non-empty array in manifest.');
}

/* ─────────────────────────────────────────────────────────────────────────
   Theme application
   ───────────────────────────────────────────────────────────────────────── */
function applyTheme(theme) {
  if (!theme) return;
  const root = document.documentElement;
  const isDark = state.darkMode;
  const colors = isDark
    ? { ...theme.colors, ...(theme.dark_mode ?? {}) }
    : (theme.colors ?? {});

  const map = {
    background: '--bg',
    text: '--text',
    heading: '--heading',
    accent: '--accent',
    link: '--link',
    code_bg: '--code-bg',
    code_text: '--code-text',
    border: '--border',
  };
  for (const [key, varName] of Object.entries(map)) {
    if (colors[key]) root.style.setProperty(varName, colors[key]);
  }

  const fonts = theme.fonts ?? {};
  if (fonts.body)       document.body.style.fontFamily = fonts.body;
  if (fonts.custom?.length) {
    // Load custom fonts asynchronously to avoid blocking rendering
    applyCustomFontsAsync(fonts.custom);
  }

  const layout = theme.layout ?? {};
  if (layout.max_width) {
    $('pages-wrap').style.maxWidth = layout.max_width;
  }

  if (theme.custom_css) {
    let el = document.getElementById('mag-custom-css');
    if (!el) { el = document.createElement('style'); el.id = 'mag-custom-css'; document.head.appendChild(el); }
    // Strip any HTML tags to prevent injection via the CSS text node.
    // Using textContent means the browser parses this as CSS, not HTML —
    // but we still strip <...> tags defensively.
    el.textContent = (theme.custom_css ?? '').replace(/<[^>]*>/g, '');
  }
}

/* ─────────────────────────────────────────────────────────────────────────
   TOC rendering
   ───────────────────────────────────────────────────────────────────────── */
function renderTOC() {
  const list = $('toc-list');
  list.innerHTML = '';
  state.pages.forEach((page, idx) => {
    const li = document.createElement('li');
    const a = document.createElement('a');
    a.href = '#';
    a.textContent = page.title ?? `Page ${idx + 1}`;
    a.addEventListener('click', (e) => {
      e.preventDefault();
      scrollToPage(idx);
    });
    li.appendChild(a);
    list.appendChild(li);
  });
  updateTOCActive(0);
}

function updateTOCActive(idx) {
  const items = $('toc-list').querySelectorAll('li');
  items.forEach((li, i) => li.classList.toggle('active', i === idx));
}

function scrollToPage(idx) {
  const el = document.getElementById(`page-block-${idx}`);
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

/* ─────────────────────────────────────────────────────────────────────────
   Page rendering
   ───────────────────────────────────────────────────────────────────────── */
function renderAllPages() {
  const wrap = $('pages-wrap');
  wrap.innerHTML = '';
  state.pages.forEach((page, idx) => {
    wrap.appendChild(renderPage(page, idx));
  });

  // IntersectionObserver to update TOC active state
  const observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          const idx = parseInt(entry.target.dataset.pageIdx, 10);
          updateTOCActive(idx);
        }
      }
    },
    { threshold: 0.3 }
  );
  document.querySelectorAll('.mag-page').forEach((el) => observer.observe(el));
}

function renderPage(page, idx) {
  const div = document.createElement('div');
  div.className = 'mag-page';
  div.id = `page-block-${idx}`;
  div.dataset.pageIdx = idx;

  if (page.style?.background) div.style.background = page.style.background;

  if (page.title) {
    const bar = document.createElement('div');
    bar.className = 'page-title-bar';
    bar.textContent = page.title;
    div.appendChild(bar);
  }

  const columns = page.style?.columns ?? 1;
  if (columns > 1) {
    // Use CSS multi-column flow so elements reflow naturally across columns
    const multiCol = document.createElement('div');
    multiCol.style.columnCount = String(columns);
    multiCol.style.columnGap = '24px';
    for (const elem of page.elements ?? []) multiCol.appendChild(renderElement(elem));
    div.appendChild(multiCol);
  } else {
    for (const elem of page.elements ?? []) div.appendChild(renderElement(elem));
  }
  return div;
}

/* ─────────────────────────────────────────────────────────────────────────
   Element rendering dispatcher
   ───────────────────────────────────────────────────────────────────────── */
function renderElement(el) {
  const wrap = document.createElement('div');
  if (el.id) wrap.id = `elem-${el.id}`;
  applyStyle(wrap, el.style);

  switch (el.type) {
    case 'heading':    return renderHeading(el);
    case 'text':       return renderText(el);
    case 'math':       return renderMath(el);
    case '3d':         return render3D(el);
    case 'image':      return renderImage(el);
    case 'table':      return renderTable(el);
    case 'code':       return renderCode(el);
    case 'list':       return renderList(el);
    case 'callout':    return renderCallout(el);
    case 'divider':    return renderDivider();
    case 'blockquote': return renderBlockquote(el);
    case 'columns':    return renderColumns(el);
    case 'video':      return renderVideo(el);
    case 'audio':      return renderAudio(el);
    case 'annotation': return renderAnnotation(el);
    default: {
      // Unknown element — render nothing but keep DOM-safe
      const unknown = document.createElement('div');
      unknown.style.cssText = 'display:none';
      return unknown;
    }
  }
}

/* ── heading ── */
function renderHeading(el) {
  const lvl = Math.min(Math.max(parseInt(el.level, 10) || 1, 1), 6);
  const h = document.createElement(`h${lvl}`);
  h.className = `mag-heading h${lvl}`;
  h.textContent = el.content ?? '';
  applyStyle(h, el.style);
  return h;
}

/* ── text (with inline markdown) ── */
function renderText(el) {
  const p = document.createElement('p');
  p.className = 'mag-text';
  p.innerHTML = inlineMarkdown(el.content ?? '');
  applyStyle(p, el.style);
  return p;
}

/* ── math ── */
function renderMath(el) {
  const wrap = document.createElement('div');
  wrap.className = `mag-math${el.display === 'inline' ? ' inline' : ''}`;
  applyStyle(wrap, el.style);
  if (typeof katex !== 'undefined') {
    try {
      katex.render(el.content ?? '', wrap, {
        throwOnError: false,
        displayMode: el.display !== 'inline',
        output: 'html',
      });
    } catch (e) {
      wrap.textContent = el.content ?? '';
    }
  } else {
    // Fallback: show raw LaTeX
    wrap.textContent = `\\[${el.content ?? ''}\\]`;
  }
  return wrap;
}

/* ── 3D ── */
function render3D(el) {
  const outer = document.createElement('div');
  outer.className = 'mag-3d-wrap';
  const w = el.width ?? '100%';
  const h = el.height ?? '360px';
  outer.style.width = w;
  outer.style.height = h;
  outer.style.background = el.background ?? '#1a1a2e';
  applyStyle(outer, el.style);

  if (typeof THREE === 'undefined') {
    const msg = document.createElement('div');
    msg.style.cssText = 'color:#fff;padding:20px;font-family:Arial;text-align:center;line-height:' + h;
    msg.textContent = '3D viewer unavailable (Three.js not loaded)';
    outer.appendChild(msg);
    if (el.caption) outer.appendChild(makeCaption(el.caption));
    return outer;
  }

  const canvas = document.createElement('canvas');
  canvas.style.width = '100%';
  canvas.style.height = h;
  outer.appendChild(canvas);

  const hint = document.createElement('div');
  hint.className = 'mag-3d-hint';
  hint.textContent = 'Drag to rotate · Scroll to zoom';
  outer.appendChild(hint);
  if (el.caption) outer.appendChild(makeCaption(el.caption));

  // Defer Three.js setup so the canvas is in the DOM first
  requestAnimationFrame(() => initThreeScene(canvas, el, outer));
  return outer;
}

function initThreeScene(canvas, el, container) {
  const rect = container.getBoundingClientRect();
  const width = rect.width || 600;
  const height = rect.height || 360;

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(window.devicePixelRatio);
  renderer.setSize(width, height);
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  const scene = new THREE.Scene();
  const bgColor = el.background ?? '#1a1a2e';
  scene.background = new THREE.Color(bgColor);

  const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 1000);
  camera.position.set(0, 1.5, 4);

  // Lighting
  scene.add(new THREE.AmbientLight(0xffffff, 0.6));
  const dir = new THREE.DirectionalLight(0xffffff, 0.8);
  dir.position.set(5, 10, 7);
  scene.add(dir);

  // OrbitControls
  let controls = null;
  if (THREE.OrbitControls) {
    controls = new THREE.OrbitControls(camera, canvas);
    controls.enableDamping = true;
    controls.dampingFactor = 0.07;
  }

  // Load model or generate primitive
  if (el.src && state.zip) {
    loadGLTFFromZip(el.src, scene);
  } else if (el.primitive) {
    addPrimitive(scene, el.primitive);
  } else {
    // Default: rotating colour cube
    addPrimitive(scene, { shape: 'box', color: '#4488ff' });
  }

  // Animation loop
  let animId;
  const autoRot = el.autoRotate !== false;
  function animate() {
    animId = requestAnimationFrame(animate);
    if (controls) controls.update();
    if (autoRot) scene.rotation.y += 0.005;
    renderer.render(scene, camera);
  }
  animate();
  state.threeInstances.push({ renderer, animId });

  // Responsive resize
  const ro = new ResizeObserver(() => {
    const r = container.getBoundingClientRect();
    if (r.width < 1) return;
    renderer.setSize(r.width, r.height);
    camera.aspect = r.width / r.height;
    camera.updateProjectionMatrix();
  });
  ro.observe(container);
}

function addPrimitive(scene, cfg) {
  const color = cfg.color ?? '#4488ff';
  const size = cfg.size ?? 1.0;
  let geom;
  switch (cfg.shape) {
    case 'sphere':   geom = new THREE.SphereGeometry(size * 0.8, 32, 32); break;
    case 'cylinder': geom = new THREE.CylinderGeometry(size * 0.5, size * 0.5, size * 1.5, 32); break;
    case 'torus':    geom = new THREE.TorusGeometry(size * 0.6, size * 0.2, 16, 100); break;
    case 'cone':     geom = new THREE.ConeGeometry(size * 0.6, size * 1.2, 32); break;
    default:         geom = new THREE.BoxGeometry(size, size, size); break;
  }
  const mat = cfg.wireframe
    ? new THREE.MeshBasicMaterial({ color, wireframe: true })
    : new THREE.MeshPhongMaterial({ color, shininess: 80 });
  scene.add(new THREE.Mesh(geom, mat));
}

async function loadGLTFFromZip(path, scene) {
  if (typeof THREE.GLTFLoader === 'undefined') {
    console.warn('GLTFLoader not available; skipping model:', path);
    addPrimitive(scene, { shape: 'box', color: '#888888' });
    return;
  }
  try {
    const file = state.zip.file(path);
    if (!file) { console.warn('Model not found in ZIP:', path); return; }
    const blob = new Blob([await file.async('arraybuffer')], { type: 'model/gltf-binary' });
    const url = URL.createObjectURL(blob);
    const loader = new THREE.GLTFLoader();
    loader.load(url, (gltf) => {
      scene.add(gltf.scene);
      URL.revokeObjectURL(url);
    }, undefined, (err) => console.error('GLTF load error', err));
  } catch (e) {
    console.error('loadGLTFFromZip error', e);
  }
}

/* ── image ── */
function renderImage(el) {
  const wrap = document.createElement('figure');
  wrap.className = 'mag-image-wrap';
  applyStyle(wrap, el.style);
  if (el.width) wrap.style.width = el.width;

  const img = document.createElement('img');
  img.alt = el.alt ?? '';
  if (el.src) {
    resolveAssetURL(el.src).then((url) => { img.src = url; });
  }
  wrap.appendChild(img);
  if (el.caption) wrap.appendChild(makeCaption(el.caption));
  return wrap;
}

/* ── table ── */
function renderTable(el) {
  const wrap = document.createElement('div');
  wrap.className = 'mag-table-wrap';
  applyStyle(wrap, el.style);

  if (el.caption) {
    const cap = document.createElement('p');
    cap.className = 'mag-caption';
    cap.style.marginBottom = '6px';
    cap.textContent = el.caption;
    wrap.appendChild(cap);
  }

  const table = document.createElement('table');
  table.className = 'mag-table';

  if (el.headers?.length) {
    const thead = table.createTHead();
    const tr = thead.insertRow();
    for (const h of el.headers) {
      const th = document.createElement('th');
      th.textContent = h;
      tr.appendChild(th);
    }
  }

  const tbody = table.createTBody();
  for (const row of el.rows ?? []) {
    const tr = tbody.insertRow();
    for (const cell of row) {
      const td = tr.insertCell();
      td.innerHTML = inlineMarkdown(cell ?? '');
    }
  }
  wrap.appendChild(table);
  return wrap;
}

/* ── code ── */
function renderCode(el) {
  const wrap = document.createElement('div');
  wrap.className = 'mag-code-wrap';
  applyStyle(wrap, el.style);
  if (el.language) {
    const badge = document.createElement('span');
    badge.className = 'mag-code-lang';
    badge.textContent = el.language;
    wrap.appendChild(badge);
  }
  const pre = document.createElement('pre');
  const code = document.createElement('code');
  code.className = `mag-code language-${el.language ?? 'text'}`;
  code.textContent = el.content ?? '';
  pre.appendChild(code);
  wrap.appendChild(pre);

  // Basic syntax highlighting if Prism.js is loaded
  if (typeof Prism !== 'undefined') {
    requestAnimationFrame(() => Prism.highlightElement(code));
  }
  return wrap;
}

/* ── list ── */
function renderList(el) {
  return buildList(el.items ?? [], el.ordered ?? false, el.style);
}

function buildList(items, ordered, style) {
  const list = document.createElement(ordered ? 'ol' : 'ul');
  list.className = 'mag-list';
  applyStyle(list, style);
  for (const item of items) {
    const li = document.createElement('li');
    if (typeof item === 'string') {
      li.innerHTML = inlineMarkdown(item);
    } else {
      li.innerHTML = inlineMarkdown(item.text ?? '');
      if (item.items?.length) li.appendChild(buildList(item.items, ordered));
    }
    list.appendChild(li);
  }
  return list;
}

/* ── callout ── */
function renderCallout(el) {
  const div = document.createElement('div');
  div.className = `mag-callout ${el.variant ?? 'info'}`;
  applyStyle(div, el.style);
  if (el.title) {
    const t = document.createElement('div');
    t.className = 'mag-callout-title';
    t.textContent = el.title;
    div.appendChild(t);
  }
  const body = document.createElement('div');
  body.innerHTML = inlineMarkdown(el.content ?? '');
  div.appendChild(body);
  return div;
}

/* ── divider ── */
function renderDivider() {
  const hr = document.createElement('hr');
  hr.className = 'mag-divider';
  return hr;
}

/* ── blockquote ── */
function renderBlockquote(el) {
  const bq = document.createElement('blockquote');
  bq.className = 'mag-blockquote';
  applyStyle(bq, el.style);
  const body = document.createElement('p');
  body.innerHTML = inlineMarkdown(el.content ?? '');
  bq.appendChild(body);
  if (el.cite) {
    const cite = document.createElement('div');
    cite.className = 'cite';
    cite.textContent = el.cite;
    bq.appendChild(cite);
  }
  return bq;
}

/* ── columns ── */
function renderColumns(el) {
  const count = Math.min(Math.max(parseInt(el.count, 10) || 2, 1), 4);
  const grid = document.createElement('div');
  grid.className = 'mag-columns';
  grid.style.gridTemplateColumns = `repeat(${count}, 1fr)`;
  grid.style.gap = el.gap ?? '24px';
  applyStyle(grid, el.style);

  for (const col of el.columns ?? []) {
    const cell = document.createElement('div');
    cell.className = 'mag-column-cell';
    for (const child of col.elements ?? []) cell.appendChild(renderElement(child));
    grid.appendChild(cell);
  }
  return grid;
}

/* ── video ── */
function renderVideo(el) {
  const wrap = document.createElement('figure');
  wrap.className = 'mag-media-wrap';
  applyStyle(wrap, el.style);
  const video = document.createElement('video');
  video.controls = true;
  video.loop = el.loop ?? false;
  video.autoplay = el.autoplay ?? false;
  if (el.width) video.style.width = el.width;
  if (el.src) resolveAssetURL(el.src).then((url) => { video.src = url; });
  wrap.appendChild(video);
  if (el.caption) wrap.appendChild(makeCaption(el.caption));
  return wrap;
}

/* ── audio ── */
function renderAudio(el) {
  const wrap = document.createElement('figure');
  wrap.className = 'mag-media-wrap';
  applyStyle(wrap, el.style);
  const audio = document.createElement('audio');
  audio.controls = true;
  if (el.src) resolveAssetURL(el.src).then((url) => { audio.src = url; });
  wrap.appendChild(audio);
  if (el.caption) wrap.appendChild(makeCaption(el.caption));
  return wrap;
}

/* ── annotation ── */
function renderAnnotation(el) {
  const div = document.createElement('div');
  div.className = 'mag-annotation';
  if (el.id) div.id = `ann-${el.id}`;
  applyStyle(div, el.style);
  div.innerHTML = '📎 ' + inlineMarkdown(el.content ?? '');
  return div;
}

/* ─────────────────────────────────────────────────────────────────────────
   Helpers
   ───────────────────────────────────────────────────────────────────────── */

function makeCaption(text) {
  const cap = document.createElement('figcaption');
  cap.className = 'mag-caption';
  cap.textContent = text;
  return cap;
}

async function resolveAssetURL(path) {
  if (!state.zip) return path;
  const file = state.zip.file(path);
  if (!file) return path;
  const blob = new Blob([await file.async('arraybuffer')]);
  return URL.createObjectURL(blob);
}

async function applyCustomFontsAsync(customFonts) {
  if (!state.zip || !customFonts?.length) return;
  const declarations = [];
  for (const f of customFonts) {
    if (!f.src) continue;
    const file = state.zip.file(f.src);
    if (!file) continue;
    const blob = new Blob([await file.async('arraybuffer')]);
    const url = URL.createObjectURL(blob);
    declarations.push(
      `@font-face{font-family:${JSON.stringify(f.family)};src:url(${url});` +
      `font-weight:${f.weight ?? 400};font-style:${f.style ?? 'normal'};}`
    );
  }
  if (!declarations.length) return;
  let el = document.getElementById('mag-custom-fonts');
  if (!el) { el = document.createElement('style'); el.id = 'mag-custom-fonts'; document.head.appendChild(el); }
  el.textContent = declarations.join('\n');
}

function blobURLFromZip(_path) {
  // Kept for compatibility; actual async loading done via applyCustomFontsAsync
  return null;
}

/** Apply a MAG style object as inline CSS to a DOM element. */
function applyStyle(el, style) {
  if (!style) return;
  const allowed = [
    'color','background','backgroundColor','fontSize','fontFamily','fontWeight',
    'fontStyle','textAlign','textDecoration','lineHeight','letterSpacing',
    'margin','marginTop','marginBottom','marginLeft','marginRight',
    'padding','paddingTop','paddingBottom','paddingLeft','paddingRight',
    'border','borderRadius','width','maxWidth','minWidth','height','opacity',
  ];
  for (const key of allowed) {
    if (style[key] !== undefined) el.style[key] = style[key];
  }
}

/** Very lightweight inline-Markdown parser → HTML string.
    Only handles: bold, italic, strikethrough, inline-code, links. */
function inlineMarkdown(text) {
  // Escape HTML first, then restore our safe replacements
  let s = text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    // links  [label](url)
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, (_, label, url) => {
      const safeUrl = url.replace(/"/g, '%22');
      return `<a href="${safeUrl}" target="_blank" rel="noopener noreferrer">${label}</a>`;
    })
    // bold **...**
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    // bold __...__
    .replace(/__([^_]+)__/g, '<strong>$1</strong>')
    // italic *...*
    .replace(/\*([^*]+)\*/g, '<em>$1</em>')
    // italic _..._
    .replace(/_([^_]+)_/g, '<em>$1</em>')
    // strikethrough ~~...~~
    .replace(/~~([^~]+)~~/g, '<del>$1</del>')
    // inline code `...`
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    // newlines
    .replace(/\\n/g, '<br>');
  return s;
}

/* ─────────────────────────────────────────────────────────────────────────
   UI controls
   ───────────────────────────────────────────────────────────────────────── */
function toggleDark() {
  state.darkMode = !state.darkMode;
  document.documentElement.dataset.dark = state.darkMode;
  $('btn-dark').title = state.darkMode ? 'Switch to Light Mode' : 'Switch to Dark Mode';
  if (state.theme) applyTheme(state.theme);
}

function toggleTOC() {
  state.tocOpen = !state.tocOpen;
  $('sidebar').classList.toggle('hidden', !state.tocOpen);
}

function setZoom(z) {
  state.zoom = Math.min(Math.max(z, 0.5), 2.0);
  $('pages-wrap').style.transform = `scale(${state.zoom})`;
  $('pages-wrap').style.transformOrigin = 'top center';
}

/* ─────────────────────────────────────────────────────────────────────────
   Three.js cleanup
   ───────────────────────────────────────────────────────────────────────── */
function cleanupThree() {
  for (const inst of state.threeInstances) {
    cancelAnimationFrame(inst.animId);
    inst.renderer.dispose();
  }
  state.threeInstances = [];
}

/* ─────────────────────────────────────────────────────────────────────────
   Loading / error UI
   ───────────────────────────────────────────────────────────────────────── */
function showLoading(msg) {
  const overlay = $('loading-overlay');
  overlay.querySelector('p').textContent = msg ?? 'Loading…';
  overlay.classList.remove('hidden');
}
function hideLoading() {
  $('loading-overlay').classList.add('hidden');
}
function showError(msg) {
  const bar = $('error-bar');
  bar.textContent = msg;
  bar.style.display = 'block';
  setTimeout(() => { bar.style.display = 'none'; }, 6000);
}

/* ─────────────────────────────────────────────────────────────────────────
   Expose public API
   ───────────────────────────────────────────────────────────────────────── */
window.magViewerInit = magViewerInit;
