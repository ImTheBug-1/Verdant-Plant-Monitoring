function metricCard(metric, rows, color) {
 const latest = rows.at(-1);
 const previous = rows.at(-2);
 const values = rows.map(row => row.nilai);
 const bounds = metric.batas_min == null ? '—' :
  `${format(metric.batas_min)}–${format(metric.batas_max)} ${escapeHTML(metric.satuan ?? '')}`;
 const outOfRange = latest && metric.batas_min != null &&
  (latest.nilai < metric.batas_min || latest.nilai > metric.batas_max);
 const trend = previous ? Math.sign(latest.nilai - previous.nilai) : 0;
 return `<section class="metric" style="--metric:${color}">
  <div class="metric-label"><span class="metric-dot"></span>${escapeHTML(metric.nama_parameter)}</div>
  <div class="latest">${latest ? format(latest.nilai) : '—'} <small>${escapeHTML(metric.satuan ?? '')}</small>
  ${previous ? `<span class="trend">${trend > 0 ? '↑' : trend < 0 ? '↓' : '→'}</span>` : ''}</div>
  <div class="stats">
   <span>MIN<strong>${latest ? format(values.reduce((a,b) => Math.min(a,b))) : '—'}</strong></span>
   <span>MAX<strong>${latest ? format(values.reduce((a,b) => Math.max(a,b))) : '—'}</strong></span>
   <span>AVG<strong>${latest ? format(values.reduce((a,b) => a+b, 0) / values.length) : '—'}</strong></span>
  </div>
  <small class="sample-time">${latest ? time(latest.waktu) : 'Belum ada pengukuran pada periode ini'}</small>
  <div><small>Batas: ${bounds}${outOfRange ? ' · Di luar batas' : ''}</small></div>
 </section>`;
}

function renderPage() {
 const grouped = new Map();
 for (const row of periodRows(monitoring.readings, $('#range').value)) {
  if (!grouped.has(row.id_parameter)) grouped.set(row.id_parameter, []);
  grouped.get(row.id_parameter).push(row);
 }
 $('#plant-count').textContent = `${monitoring.plants.length} tanaman`;
 $('#plants').innerHTML = locations(monitoring).map(location => `
  <article class="plant-card">
   <div class="plant-heading"><span class="plant-icon">♧</span><div>
    <div class="eyebrow">${location.type}</div><h2>${escapeHTML(location.name)}</h2>
   </div><span class="pill">${location.sensors.length} sensor</span></div>
   ${location.sensors.map(sensor => `
    <div class="card-footer">${escapeHTML(sensor.nama_sensor)}
    <span title="${sensor.waktu_status ? time(sensor.waktu_status) : ''}">${escapeHTML(sensor.status ?? 'Belum ada status')}</span></div>
    <div class="metrics">${monitoring.metrics.filter(metric => metric.id_sensor === sensor.id_sensor)
     .map((metric, index) => metricCard(metric, grouped.get(metric.id_parameter) || [], palette[index % palette.length])).join('')}</div>
   `).join('') || '<div class="card-footer">Belum ada sensor.</div>'}
  </article>`).join('');
}
initMonitoring(renderPage);
