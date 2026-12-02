let chart;
let selected = [];

function renderPage() {
 const location = $('#plant').value;
 const groups = locations(monitoring).filter(item => item.sensors.length);
 $('#plant').innerHTML = '<option value="">Semua lokasi</option>' + groups.map(item =>
  `<option value="${escapeHTML(item.key)}">${escapeHTML(item.name)}</option>`).join('');
 $('#plant').value = groups.some(item => item.key === location) ? location : '';
 const sensors = groups.filter(item => !$('#plant').value || item.key === $('#plant').value)
  .flatMap(item => item.sensors);
 const metrics = monitoring.metrics.filter(metric => sensors.some(sensor => sensor.id_sensor === metric.id_sensor));
 const rows = periodRows(monitoring.readings, $('#range').value);
 selected = selected.filter(id => metrics.some(metric => metric.id_parameter === id));
 if (!selected.length) {
  const measured = new Set(rows.map(row => row.id_parameter));
  const available = metrics.filter(metric => measured.has(metric.id_parameter));
  selected = (available.length ? available : metrics).slice(0, 2).map(metric => metric.id_parameter);
 }
 $('#selection-count').textContent = `(${selected.length}/5)`;
 $('#variable-options').innerHTML = metrics.map(metric =>
  `<label><input type="checkbox" value="${escapeHTML(metric.id_parameter)}" ${selected.includes(metric.id_parameter) ? 'checked' : ''}>
  ${escapeHTML(metric.nama_parameter)} ${escapeHTML(metric.satuan ?? '')}</label>`).join('');
 const datasets = selected.map((id, index) => {
  const metric = metrics.find(item => item.id_parameter === id);
  const samples = rows.filter(row => row.id_parameter === id);
  const min = samples.reduce((value, row) => Math.min(value, row.nilai), Infinity);
  const max = samples.reduce((value, row) => Math.max(value, row.nilai), -Infinity);
  return {
   label: metric.nama_parameter, unit: metric.satuan ?? '',
   data: samples.map(row => ({
    x: Date.parse(row.waktu), y: min === max ? 50 : (row.nilai - min) / (max - min) * 100, actual: row.nilai
   })),
   borderColor: palette[index], borderWidth: 2, pointRadius: samples.length === 1 ? 4 : 0,
   pointHitRadius: 8, tension: .25
  };
 });
 $('#chart-status').textContent = datasets.some(series => series.data.length) ? '' : 'Belum ada pengukuran untuk pilihan ini.';
 if (chart) chart.destroy();
 chart = new Chart($('#chart'), {
  type: 'line', data: {datasets}, options: {
   responsive: true, maintainAspectRatio: false, animation: false, interaction: {mode: 'nearest', intersect: false},
   plugins: {
    legend: {labels: {color: '#b2c4bc', usePointStyle: true, boxWidth: 8}},
    tooltip: {callbacks: {
     title: items => time(items[0].raw.x),
     label: item => `${item.dataset.label}: ${format(item.raw.actual)} ${item.dataset.unit}`
    }}
   },
   scales: {
    x: {type: 'linear', ticks: {color: '#879c91', maxTicksLimit: 6, callback: value => time(value)}, grid: {display: false}},
    y: {min: 0, max: 100, title: {display: true, text: 'Normalized per series (%)', color: '#879c91'},
     ticks: {color: '#879c91'}, grid: {color: '#24392f'}}
   }
  }
 });
}
$('#variable-options').onchange = event => {
 const input = event.target;
 if ((input.checked && selected.length === 5) || (!input.checked && selected.length === 1)) {
  input.checked = !input.checked;
  notify('Pilih 1 sampai 5 parameter.');
  return;
 }
 selected = [...$('#variable-options').querySelectorAll('input:checked')].map(item => item.value);
 notify('');
 renderPage();
};
$('#plant').onchange = () => { if (monitoring) renderPage(); };
$('#reset').onclick = () => {
 selected = [];
 $('#plant').value = '';
 $('#range').value = '24h';
 notify('');
 if (monitoring) renderPage();
};
initMonitoring(renderPage);
