(() => {
 const editor = $('#query');
 const status = $('#query-status');
 const result = $('#query-result');
 const password = $('#workspace-password');
 const history = $('#workspace-history');
 const statements = [];
 let csrf;
 let authenticated = false;
 let busy = false;
 let pending;
 let timer;

 function controls() {
  for (const id of ['#run', '#clear', '#query-refresh', '#sample', '#workspace-history']) {
   $(id).disabled = busy || Boolean(pending) || !authenticated;
  }
  editor.readOnly = busy || Boolean(pending) || !authenticated;
  for (const id of ['#workspace-commit', '#workspace-rollback']) $(id).disabled = busy || !pending;
  $('#workspace-transaction').hidden = !pending;
  $('#workspace-login button').disabled = busy;
  $('#workspace-logout').disabled = busy;
 }

 async function call(path, payload) {
  const response = await fetch('/api/workspace/' + path, payload === undefined ? {cache: 'no-store'} : {
   method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf},
   body: JSON.stringify(payload), cache: 'no-store'
  });
  const data = await response.json();
  if (!response.ok) {
   if (response.status === 401 && path !== 'login') showSession({configured: true});
   throw new Error(data.error || 'Permintaan SQL gagal.');
  }
  return data;
 }

 function showSession(data) {
  csrf = data.csrf ?? csrf;
  authenticated = Boolean(data.authenticated);
  $('#workspace-login').hidden = !data.configured || authenticated;
  $('#workspace-logout').hidden = !authenticated;
  if (!authenticated) {
   statements.length = 0;
   history.replaceChildren(new Option('Riwayat sesi', ''));
   result.replaceChildren();
  }
  status.textContent = authenticated ? 'Siap menjalankan SQL.' :
   data.configured ? 'Login admin untuk menjalankan SQL.' : 'Setup required. Konfigurasi akun SQL Workspace di .env.';
  document.dispatchEvent(new CustomEvent('workspace-session', {detail: authenticated}));
 }

 async function action(work) {
  if (busy) return;
  busy = true;
  controls();
  result.setAttribute('aria-busy', 'true');
  try { await work(); }
  catch (error) { status.textContent = error.message; }
  finally {
   busy = false;
   result.setAttribute('aria-busy', 'false');
   controls();
  }
 }

 function remember(sql) {
  if (statements[0] === sql) return;
  statements.unshift(sql);
  if (statements.length > 15) statements.pop();
  history.replaceChildren(new Option('Riwayat sesi', ''), ...statements.map((text, index) =>
   new Option(text.replace(/\s+/g, ' ').slice(0, 72), String(index))));
 }

 function renderRows(data) {
  const table = document.createElement('table');
  const header = table.createTHead().insertRow();
  for (const name of data.columns) {
   const cell = document.createElement('th');
   cell.textContent = name;
   header.append(cell);
  }
  const body = table.createTBody();
  for (const row of data.rows) {
   const cells = body.insertRow();
   for (const value of row) cells.insertCell().textContent = value ?? 'NULL';
  }
  if (!data.rows.length) {
   const cell = body.insertRow().insertCell();
   cell.colSpan = data.columns.length;
   cell.textContent = 'Tidak ada baris.';
  }
  result.replaceChildren(table);
 }

 function run() {
  if (!authenticated || pending) return;
  action(async () => {
   const sql = editor.value;
   result.replaceChildren();
   status.textContent = 'Menjalankan SQL…';
   let data = await call('query', {sql});
   if (data.confirm) {
    const approved = window.confirm(`${data.kind} · Tabel ${data.target}\n\n${data.statement}\n\nQuery dapat mengubah data aktual. Jika lebih dari ${data.limit} baris terdampak, transaksi dibatalkan. Lanjutkan ke transaksi?`);
    if (!approved) { status.textContent = 'Eksekusi dibatalkan.'; return; }
    data = await call('query', {sql, token: data.token});
   }
   remember(sql);
   if (data.pending) {
    pending = data.token;
    status.textContent = `${data.affected} baris terpengaruh · ${data.duration_ms} ms · Belum tersimpan. Pilih Commit atau Rollback dalam ${data.timeout} detik.`;
    timer = setTimeout(() => {
     pending = undefined;
     status.textContent = 'Waktu transaksi habis. Perubahan dibatalkan.';
     controls();
    }, data.timeout * 1000);
    return;
   }
   renderRows(data);
   status.textContent = `${data.rows.length} baris · ${data.duration_ms} ms${data.truncated ? ' · Hasil dibatasi' : ''}`;
  });
 }

 function finish(transactionAction) {
  if (!pending) return;
  action(async () => {
   try {
    const data = await call('finish', {action: transactionAction, token: pending});
    status.textContent = data.committed ? 'Commit berhasil. Data sudah tersimpan.' : 'Rollback berhasil. Perubahan dibatalkan.';
    if (data.committed) {
     publishDatabaseChange();
     await refreshExplorer();
    }
   } finally {
    clearTimeout(timer);
    pending = undefined;
   }
  });
 }

 $('#workspace-login').onsubmit = event => {
  event.preventDefault();
  action(async () => {
   const value = password.value;
   password.value = '';
   showSession({...await call('login', {password: value}), configured: true});
  });
 };
 $('#workspace-logout').onclick = () => action(async () => {
  await call('logout', {});
  clearTimeout(timer);
  pending = undefined;
  editor.value = '';
  showSession(await call('session'));
 });
 $('#run').onclick = run;
 editor.onkeydown = event => {
  if (event.ctrlKey && event.key === 'Enter') { event.preventDefault(); run(); }
 };
 $('#workspace-commit').onclick = () => finish('commit');
 $('#workspace-rollback').onclick = () => finish('rollback');
 $('#clear').onclick = () => { editor.value = ''; result.replaceChildren(); status.textContent = 'Editor dikosongkan.'; };
 $('#query-refresh').onclick = run;
 $('#sample').onclick = () => action(async () => {
  const sql = 'SELECT * FROM `' + $('#table').value + '` LIMIT 10';
  const data = await call('query', {sql});
  renderRows(data);
  status.textContent = `Contoh data aktual · ${data.rows.length} baris · ${data.duration_ms} ms`;
 });
 history.onchange = () => {
  if (history.value !== '') editor.value = statements[Number(history.value)];
 };
 controls();
 action(async () => showSession(await call('session')));
})();
