let page = 1;
let sort = '';
let direction = 'desc';
let controller;
let searchTimer;

function tableMarkup({columns, rows}, sortable = false) {
 return `<thead><tr>${columns.map(key => `<th>${sortable ?
  `<button data-sort="${escapeHTML(key)}">${escapeHTML(key)} ${sort === key ? (direction === 'asc' ? '↑' : '↓') : '↕'}</button>`
  : escapeHTML(key)}</th>`).join('')}</tr></thead><tbody>${rows.length ?
  rows.map(row => `<tr>${columns.map(key => `<td>${escapeHTML(key === 'waktu' && row[key] ? time(row[key]) : row[key])}</td>`).join('')}</tr>`).join('')
  : `<tr><td colspan="${columns.length}">Tidak ada baris.</td></tr>`}</tbody>`;
}

function tableURL(params) {
 return '/api/tables/' + encodeURIComponent($('#table').value) + '?' + new URLSearchParams(params);
}

async function refreshExplorer() {
 controller?.abort();
 const request = new AbortController();
 controller = request;
 await refreshPage(async () => {
  const result = await getJSON(tableURL({
   page, sort, direction, size: $('#page-size').value, search: $('#search').value
  }), request.signal);
  if (controller !== request) return;
  page = result.page;
  $('#grid').innerHTML = tableMarkup(result, true);
  $('#row-count').textContent = `${result.total} baris · ${result.columns.length} kolom`;
  $('#page-number').textContent = `${page} / ${result.pages}`;
  $('#prev').disabled = page <= 1;
  $('#next').disabled = page >= result.pages;
 });
}

$('#table').onchange = () => { page = 1; sort = ''; direction = 'desc'; refreshExplorer(); };
$('#page-size').onchange = () => { page = 1; refreshExplorer(); };
$('#search').oninput = () => {
 clearTimeout(searchTimer);
 searchTimer = setTimeout(() => { page = 1; refreshExplorer(); }, 200);
};
$('#grid').onclick = event => {
 const button = event.target.closest('[data-sort]');
 if (!button) return;
 direction = sort === button.dataset.sort && direction === 'asc' ? 'desc' : 'asc';
 sort = button.dataset.sort;
 page = 1;
 refreshExplorer();
};
$('#prev').onclick = () => { page--; refreshExplorer(); };
$('#next').onclick = () => { page++; refreshExplorer(); };
$('#refresh').onclick = $('#table-refresh').onclick = refreshExplorer;

function resetResult() {
 $('#query-result').textContent = '';
 $('#query-status').textContent = 'Pilih Show Sample Result untuk melihat contoh baris dari tabel aktif.';
}
$('#run').onclick = () => {
 $('#query-status').textContent = 'Editor SQL dalam mode pratinjau. Gunakan Table Browser untuk membaca database.';
};
$('#clear').onclick = () => { $('#query').value = ''; resetResult(); };
$('#query-refresh').onclick = resetResult;
$('#sample').onclick = async () => {
 const table = $('#table').value;
 try {
  const result = await getJSON(tableURL({size: 10}));
  $('#query-result').innerHTML = '<table>' + tableMarkup(result) + '</table>';
  $('#query-status').textContent = `Contoh data dari ${table} · ${result.rows.length} baris`;
 } catch (error) {
  $('#query-status').textContent = error.message;
 }
};
refreshExplorer();
