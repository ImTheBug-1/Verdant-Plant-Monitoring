(() => {
 const buttons = [...document.querySelectorAll('[data-schema-tab]')];
 const select = $('#schema-object');
 const status = $('#schema-status');
 const output = $('#schema-output');
 const refresh = $('#schema-refresh');
 let active = 'data';
 let selected;
 let selectedColumn;
 let request;

 function element(tag, text) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  return node;
 }

 function table(headers, rows) {
  if (!rows.length) return element('p', 'Tidak ada metadata untuk ditampilkan.');
  const wrapper = element('div');
  wrapper.className = 'table-wrap';
  const grid = element('table');
  const head = grid.createTHead().insertRow();
  for (const name of headers) head.append(element('th', name));
  const body = grid.createTBody();
  for (const row of rows) {
   const cells = body.insertRow();
   for (const value of row) {
    const cell = cells.insertCell();
    if (value instanceof Node) cell.append(value);
    else cell.textContent = value ?? '—';
   }
  }
  wrapper.append(grid);
  return wrapper;
 }

 function openStructure(name, column) {
  selected = name;
  selectedColumn = column;
  activate('structure');
  $('#tab-structure').focus();
 }

 function relationTable(relations, current) {
  const rows = relations.map(relation => {
   const pairs = element('div');
   for (const pair of relation.column_pairs) {
    const row = element('div');
    for (const [name, column] of [[relation.source_table, pair.source], [relation.target_table, pair.target]]) {
     if (row.childNodes.length) row.append(' → ');
     const link = element('button', name + '.' + column);
     link.type = 'button';
     link.onclick = () => openStructure(name, column);
     row.append(link);
    }
    pairs.append(row);
   }
   const {parent_min, parent_max, child_min, child_max} = relation.cardinality;
   const range = (minimum, maximum) => `${minimum ?? '?'}..${maximum === 'unknown' ? '?' : maximum}`;
   const direction = relation.source_table === relation.target_table ? 'Self-reference'
    : relation.source_table === current ? 'Keluar' : relation.target_table === current ? 'Masuk' : 'FK';
   return [direction, relation.name, pairs, range(parent_min, parent_max),
    range(child_min, child_max), relation.on_delete, relation.on_update];
  });
  return table(['Arah', 'Constraint', 'Pasangan child → parent', 'Parent per child',
   'Child per parent', 'ON DELETE', 'ON UPDATE'], rows);
 }

 function renderDetail(data) {
  if (active === 'structure') {
   const grid = table(['#', 'Kolom', 'Tipe', 'Nullable', 'Default', 'Extra', 'Charset', 'Collation', 'Keys', 'Indeks'],
    data.columns.map(column => [
     column.ordinal, column.name, column.type, column.nullable ? 'Ya' : 'Tidak',
     column.default_kind === 'absent' ? '—' : column.default, column.extra || '—',
     column.charset, column.collation, column.keys.join(', ') || '—', column.indexes.join(', ') || '—',
    ]));
   output.append(grid);
   const index = data.columns.findIndex(column => column.name === selectedColumn);
   if (index >= 0) {
    const row = grid.querySelector('tbody').rows[index];
    row.classList.add('schema-selected');
    row.tabIndex = -1;
    row.focus();
   }
   selectedColumn = undefined;
   output.append(element('h3', 'Constraints'),
    table(['Nama', 'Tipe', 'Kolom'], data.constraints.map(item => [
     item.name, item.type, item.columns.join(', ') || '—',
    ])));
  } else if (active === 'relations') {
   output.append(relationTable(data.foreign_keys, data.name));
  } else if (active === 'indexes') {
   output.append(table(['Nama', 'Keunikan', 'Tipe', 'Kolom sesuai urutan'], data.indexes.map(index => [
    index.name, index.unique ? 'Unique' : 'Nonunique', index.type,
    index.columns.map(part => `${part.ordinal}. ${part.name ?? '—'}${part.prefix_length === null
     ? '' : ' (' + part.prefix_length + ')'}`).join(', '),
   ])));
  } else if (data.ddl) {
   const copy = element('button', 'Copy DDL');
   const code = element('pre', data.ddl);
   code.tabIndex = 0;
   copy.onclick = async () => {
    try {
     await navigator.clipboard.writeText(data.ddl);
     copy.textContent = 'DDL disalin';
    } catch {
     const range = document.createRange();
     range.selectNodeContents(code);
     window.getSelection().removeAllRanges();
     window.getSelection().addRange(range);
     code.focus();
     status.textContent = 'DDL dipilih. Gunakan Ctrl+C untuk menyalin.';
    }
   };
   output.append(copy, code);
  } else {
   output.append(element('p', data.ddl_error));
  }
 }

 async function load() {
  request?.abort();
  output.replaceChildren();
  if (active === 'data') return;
  const current = new AbortController();
  request = current;
  const options = {signal: current.signal, cache: 'no-store'};
  const get = async path => {
   const response = await fetch('/api/schema/' + path, options);
   const data = await response.json();
   if (!response.ok) {
    if (!current.signal.aborted && [401, 503].includes(response.status)) select.replaceChildren();
    throw new Error(data.error || 'Gagal membaca skema.');
   }
   return data;
  };
  status.textContent = 'Memuat metadata skema…';
  output.setAttribute('aria-busy', 'true');
  try {
   const erd = active === 'erd';
   const catalog = await get(erd ? 'erd' : 'tables');
   if (current.signal.aborted) return;
   select.replaceChildren(...catalog.tables.map(item =>
    new Option(item.name + (item.kind === 'view' ? ' (VIEW)' : ''), item.name)));
   if (!catalog.tables.some(item => item.name === selected)) selected = select.value;
   select.value = selected;
   const missing = catalog.unavailable.length ? ' · Tidak tersedia: ' + catalog.unavailable.join(', ') : '';
   let result = catalog;
   if (!catalog.tables.length) {
    output.append(element('p', 'Tidak ada objek skema yang tersedia.'));
   } else if (erd) {
    renderSchemaERD(output, catalog, openStructure);
    output.append(element('h3', 'Daftar relasi'), relationTable(catalog.foreign_keys));
   } else {
    result = await get('tables/' + encodeURIComponent(selected));
    if (current.signal.aborted) return;
    renderDetail(result);
   }
   status.textContent = 'Diperbarui ' + time(result.refreshed_at) + missing;
  } catch (error) {
   if (!current.signal.aborted) status.textContent = error.message;
  } finally {
   if (request === current) output.setAttribute('aria-busy', 'false');
  }
 }

 function activate(tab) {
  if (active === 'data') selected ??= $('#table').value;
  active = tab;
  for (const button of buttons) {
   const isActive = button.dataset.schemaTab === tab;
   button.setAttribute('aria-selected', String(isActive));
   button.tabIndex = isActive ? 0 : -1;
  }
  $('#explorer-data').hidden = tab !== 'data';
  $('#schema-content').hidden = tab === 'data';
  $('#schema-content').setAttribute('aria-labelledby', 'tab-' + tab);
  $('#schema-selector').hidden = tab === 'erd';
  const dataTable = $('#table');
  if (tab === 'data' && selected !== dataTable.value && [...dataTable.options].some(item => item.value === selected)) {
   dataTable.value = selected;
   dataTable.dispatchEvent(new Event('change'));
  }
  load();
 }
 for (const [index, button] of buttons.entries()) {
  button.onclick = () => activate(button.dataset.schemaTab);
  button.onkeydown = event => {
   const keys = {ArrowRight: (index + 1) % buttons.length,
    ArrowLeft: (index + buttons.length - 1) % buttons.length, Home: 0, End: buttons.length - 1};
   if (!(event.key in keys)) return;
   event.preventDefault();
   buttons[keys[event.key]].click();
   buttons[keys[event.key]].focus();
  };
 }
 $('#table').addEventListener('change', () => { selected = $('#table').value; });
 select.onchange = () => { selected = select.value; selectedColumn = undefined; load(); };
 refresh.onclick = load;
 document.addEventListener('workspace-session', event => {
  if (!event.detail) select.replaceChildren();
  load();
 });
 window.addEventListener('pageshow', event => { if (event.persisted) load(); });
})();
