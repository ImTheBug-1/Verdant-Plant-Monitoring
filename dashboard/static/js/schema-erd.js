function renderSchemaERD(container, catalog, openStructure) {
 const ns = 'http://www.w3.org/2000/svg';
 const svgElement = (tag, attributes = {}, text) => {
  const element = document.createElementNS(ns, tag);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (text !== undefined) element.textContent = text;
  return element;
 };
 const controls = document.createElement('div');
 controls.className = 'schema-erd-controls';
 const action = (label, handler) => {
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = label;
  button.onclick = handler;
  controls.append(button);
 };
 const search = document.createElement('input');
 search.type = 'search';
 search.placeholder = 'Cari tabel atau view';
 search.setAttribute('aria-label', search.placeholder);
 controls.append(search);
 const searchStatus = document.createElement('p');
 searchStatus.setAttribute('role', 'status');
 const svg = svgElement('svg', {
  class: 'schema-erd', role: 'group', 'aria-label': 'Diagram relasi database',
  'font-family': 'Segoe UI, sans-serif', 'font-size': 13,
 });
 const background = svgElement('rect', {fill: '#0c1511', 'data-background': ''});
 const edges = svgElement('g');
 const cards = svgElement('g');
 svg.append(background, edges, cards);
 const nodes = new Map();
 const cardWidth = Math.max(194, ...catalog.tables.flatMap(item =>
  [item.name.length, ...item.columns.filter(column => column.keys.some(key => key === 'PK' || key === 'FK'))
   .map(column => column.name.length + 7)]).map(length => length * 8 + 28));
 const layout = [];
 for (const [index, item] of catalog.tables.entries()) {
  const members = item.columns.filter(column => column.keys.some(key => key === 'PK' || key === 'FK'));
  const height = 60 + members.length * 21;
  const group = svgElement('g', {tabindex: 0, role: 'button', 'aria-label': 'Structure ' + item.name});
  const box = svgElement('rect', {width: cardWidth, height, rx: 9, fill: '#17281e', stroke: '#518166'});
  group.append(box, svgElement('text', {x: 14, y: 24, fill: '#e2ece6', 'font-weight': 600}, item.name),
   svgElement('text', {x: 14, y: 43, fill: '#a3c6b1', 'font-size': 11}, item.kind.toUpperCase()));
  for (const [offset, column] of members.entries()) {
   group.append(svgElement('text', {x: 14, y: 64 + offset * 21, fill: '#d2e9db'},
    column.keys.filter(key => key === 'PK' || key === 'FK').join('/') + '  ' + column.name));
  }
  group.onkeydown = event => {
   if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault();
    openStructure(item.name);
   }
  };
  const node = {name: item.name, group, box, height, index};
  cards.append(group);
  nodes.set(item.name, node);
  layout.push(node);
 }
 const rowHeight = Math.max(...layout.map(node => node.height)) + 145;
 const routes = new Map();
 const links = catalog.foreign_keys.map(relation => {
  const group = svgElement('g', {'pointer-events': 'none'});
  const path = svgElement('path', {fill: 'none', 'stroke-width': 1.6});
  const arrow = svgElement('path', {fill: 'none', 'stroke-width': 1.6});
  const label = svgElement('text', {
   'text-anchor': 'middle', 'font-size': 11, 'paint-order': 'stroke',
   stroke: '#0c1511', 'stroke-width': 5, 'stroke-linejoin': 'round',
  }, relation.name);
  const source = nodes.get(relation.source_table);
  const target = nodes.get(relation.target_table);
  const title = svgElement('title', {}, `${relation.name} · ${source.name} → ${target.name}`);
  const range = (min, max) => `${min ?? '?'}..${max === 'unknown' ? '?' : max}`;
  const {parent_min, parent_max, child_min, child_max} = relation.cardinality;
  const child = svgElement('text', {'font-size': 11}, range(child_min, child_max));
  const parent = svgElement('text', {'font-size': 11}, range(parent_min, parent_max));
  group.append(title, path, arrow, label, child, parent);
  edges.append(group);
  const key = [source.name, target.name].sort().join('/');
  const lane = routes.get(key) || 0;
  routes.set(key, lane + 1);
  return {source, target, group, path, arrow, label, child, parent, lane};
 });
 let view;
 let gesture;
 let hovered;
 let bounds;

 function position(node) {
  node.group.setAttribute('transform', `translate(${node.x} ${node.y})`);
 }

 function drawLinks() {
  const limits = layout.map(node => [node.x, node.y, node.x + cardWidth, node.y + node.height]);
  for (const link of links) {
   const {source, target, lane, path, arrow, label, child, parent} = link;
   const self = source === target;
   const side = self || target.x >= source.x ? 1 : -1;
   const offset = Math.min(source.height - 41, target.height - 41, lane * 10);
   const x1 = source.x + (side > 0 ? cardWidth : 0);
   const y1 = source.y + 35 + offset;
   const x2 = target.x + (side < 0 || self ? cardWidth : 0);
   const y2 = target.y + (self ? 15 : 28) + offset;
   const approach = self ? -1 : side;
   const reach = self ? 65 + lane * 24 : Math.max(40, Math.abs(x2 - x1) * 0.55) + lane * 22;
   const control1 = x1 + side * reach;
   const control2 = x2 - approach * reach;
   const left = Math.min(x1, x2);
   const right = Math.max(x1, x2);
   const crossesCard = !self && source.y === target.y && layout.some(node =>
    node !== source && node !== target && node.y === source.y && node.x > left && node.x < right);
   const laneY = Math.min(source.y, target.y) - 26 - lane * 19;
   const bend1 = x1 + side * 22;
   const bend2 = x2 - approach * 22;
   const curve = crossesCard
    ? `M ${x1} ${y1} Q ${bend1} ${y1} ${bend1} ${y1 - 16} V ${laneY} H ${bend2} V ${y2 - 16} Q ${bend2} ${y2} ${x2} ${y2}`
    : `M ${x1} ${y1} C ${control1} ${y1} ${control2} ${y2} ${x2} ${y2}`;
   path.setAttribute('d', curve);
   arrow.setAttribute('d', `M ${x2 - approach * 9} ${y2 - 4} L ${x2} ${y2} L ${x2 - approach * 9} ${y2 + 4}`);
   const labelX = crossesCard ? (x1 + x2) / 2 : (x1 + 3 * control1 + 3 * control2 + x2) / 8;
   const labelY = crossesCard ? laneY - 7 : (y1 + y2) / 2 - 7 + lane * 8;
   const halfLabel = label.textContent.length * 3;
   limits.push([Math.min(control1, control2, labelX - halfLabel), labelY - 12,
    Math.max(control1, control2, labelX + halfLabel), Math.max(y1, y2, labelY)]);
   child.setAttribute('text-anchor', side > 0 ? 'start' : 'end');
   parent.setAttribute('text-anchor', approach > 0 ? 'end' : 'start');
   for (const [text, x, y] of [[label, labelX, labelY],
    [child, x1 + side * 7, y1 + 14], [parent, x2 - approach * 11, y2 - 7]]) {
    text.setAttribute('x', x);
    text.setAttribute('y', y);
   }
  }
  const x = Math.min(...limits.map(box => box[0])) - 30;
  const y = Math.min(...limits.map(box => box[1])) - 30;
  bounds = {x, y, w: Math.max(...limits.map(box => box[2])) - x + 30,
   h: Math.max(...limits.map(box => box[3])) - y + 30};
 }

 function highlight() {
  const term = search.value.trim().toLowerCase();
  const matches = new Set(layout.filter(node => node.name.toLowerCase().includes(term)));
  searchStatus.textContent = term ? `${matches.size} objek ditemukan.` : '';
  for (const node of layout) {
   node.group.setAttribute('opacity', matches.has(node) ? 1 : 0.28);
   node.box.setAttribute('stroke', node === hovered || (term && matches.has(node)) ? '#9de9bd' : '#518166');
  }
  for (const {source, target, group, path, arrow, label, child, parent} of links) {
   const color = hovered && source === hovered ? '#9de9bd' : hovered && target === hovered ? '#83caff' : '#83a691';
   const visible = hovered ? source === hovered || target === hovered : matches.has(source) || matches.has(target);
   group.setAttribute('opacity', visible ? 1 : 0.22);
   for (const line of [path, arrow]) line.setAttribute('stroke', color);
   for (const text of [label, child, parent]) text.setAttribute('fill', color);
  }
 }

 function frame() {
  svg.setAttribute('viewBox', [view.x, view.y, view.w, view.h].join(' '));
  for (const [key, value] of Object.entries({x: view.x, y: view.y, width: view.w, height: view.h})) {
   background.setAttribute(key, value);
  }
 }

 function fit() {
  view = {...bounds};
  frame();
 }

 function reset() {
  for (const node of layout) {
   node.x = 28 + (node.index % 3) * (cardWidth + 230);
   node.y = 30 + Math.floor(node.index / 3) * rowHeight;
   position(node);
  }
  drawLinks();
  fit();
 }

 function point(event) {
  return new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
 }

 function zoom(factor, anchor = {x: view.x + view.w / 2, y: view.y + view.h / 2}) {
  if (view.w * factor < 150 || view.w * factor > bounds.w * 5) return;
  view = {x: anchor.x + (view.x - anchor.x) * factor, y: anchor.y + (view.y - anchor.y) * factor,
   w: view.w * factor, h: view.h * factor};
  frame();
 }

 function begin(event, node) {
  if (gesture || event.button !== 0) return;
  const inverse = svg.getScreenCTM().inverse();
  gesture = {id: event.pointerId, node, inverse, x: event.clientX, y: event.clientY,
   startX: node?.x ?? view.x, startY: node?.y ?? view.y, moved: false};
  svg.setPointerCapture(event.pointerId);
 }

 for (const node of layout) {
  node.group.onpointerdown = event => { event.stopPropagation(); begin(event, node); };
  node.group.onpointerenter = node.group.onfocus = () => { hovered = node; highlight(); };
  node.group.onpointerleave = node.group.onblur = () => { hovered = undefined; highlight(); };
 }
 svg.onpointerdown = event => begin(event);
 svg.onpointermove = event => {
  if (!gesture || gesture.id !== event.pointerId) return;
  const {node, startX, startY, inverse} = gesture;
  const dx = event.clientX - gesture.x;
  const dy = event.clientY - gesture.y;
  if (!gesture.moved && Math.hypot(dx, dy) < 4) return;
  gesture.moved = true;
  const x = inverse.a * dx + inverse.c * dy;
  const y = inverse.b * dx + inverse.d * dy;
  if (node) {
   node.x = startX + x;
   node.y = startY + y;
   position(node);
   drawLinks();
  } else {
   view.x = startX - x;
   view.y = startY - y;
   frame();
  }
 };
 svg.onpointerup = event => {
  if (gesture?.id !== event.pointerId) return;
  const {node, moved} = gesture;
  gesture = undefined;
  if (node && !moved) openStructure(node.name);
 };
 svg.onpointercancel = svg.onlostpointercapture = () => { gesture = undefined; };
 svg.addEventListener('wheel', event => {
  if (!event.ctrlKey && !event.metaKey) return;
  event.preventDefault();
  zoom(event.deltaY > 0 ? 1.18 : 0.85, point(event));
 }, {passive: false});
 search.oninput = highlight;

 function download(blob, extension) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = 'verdant-erd.' + extension;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
 }

 async function exportGraph(png) {
  const copy = svg.cloneNode(true);
  const {x, y, w, h} = bounds;
  const ratio = Math.min(2, 4096 / Math.max(w, h));
  const width = Math.ceil(w * ratio);
  const height = Math.ceil(h * ratio);
  copy.setAttribute('viewBox', [x, y, w, h].join(' '));
  copy.setAttribute('width', width);
  copy.setAttribute('height', height);
  copy.querySelector('[data-background]').replaceWith(svgElement('rect', {x, y, width: w, height: h, fill: '#0c1511'}));
  const blob = new Blob([new XMLSerializer().serializeToString(copy)], {type: 'image/svg+xml;charset=utf-8'});
  if (!png) { download(blob, 'svg'); return; }
  const url = URL.createObjectURL(blob);
  try {
   const image = new Image();
   image.src = url;
   await image.decode();
   const canvas = document.createElement('canvas');
   canvas.width = width;
   canvas.height = height;
   canvas.getContext('2d').drawImage(image, 0, 0);
   const raster = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
   if (!raster) throw new Error();
   download(raster, 'png');
  } catch {
   searchStatus.textContent = 'Ekspor PNG gagal. Pilih ekspor SVG.';
  } finally {
   URL.revokeObjectURL(url);
  }
 }

 action('Zoom +', () => zoom(0.83));
 action('Zoom −', () => zoom(1.2));
 action('Fit', fit);
 action('Reset layout', reset);
 action('Ekspor SVG', () => exportGraph(false));
 action('Ekspor PNG', () => exportGraph(true));
 const hint = document.createElement('p');
 hint.textContent = 'Geser bidang untuk pan atau seret tabel untuk memindahkannya. Hijau menunjukkan FK keluar dan biru FK masuk.';
 container.append(controls, searchStatus, svg, hint);
 reset();
 highlight();
}
