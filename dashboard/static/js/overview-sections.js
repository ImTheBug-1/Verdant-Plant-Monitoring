function metricCard(metric, rows, color) {
 const latest = rows.at(-1);
 const previous = rows.at(-2);
 const values = rows.map(row => row.nilai);
 const unit = escapeHTML(metric.satuan === 'C' ? '°C' : metric.satuan ?? '');
 const bounds = metric.batas_min == null ? '—' :
  `${format(metric.batas_min)}–${format(metric.batas_max)} ${unit}`;
 const outOfRange = latest && metric.batas_min != null &&
  (latest.nilai < metric.batas_min || latest.nilai > metric.batas_max);
 const trend = previous ? Math.sign(latest.nilai - previous.nilai) : 0;
 return `<section class="metric" style="--metric:${color}">
  <div class="metric-label"><span class="metric-dot"></span>${escapeHTML(metric.nama_parameter)}</div>
  <div class="latest">${latest ? format(latest.nilai) : '—'} <small>${unit}</small>
  ${previous ? `<span class="trend">${trend > 0 ? '↑' : trend < 0 ? '↓' : '→'}</span>` : ''}</div>
  <div class="stats">
   <span>MIN<strong>${latest ? format(values.reduce((a,b) => Math.min(a,b))) : '—'}</strong></span>
   <span>MAX<strong>${latest ? format(values.reduce((a,b) => Math.max(a,b))) : '—'}</strong></span>
   <span>AVG<strong>${latest ? format(values.reduce((a,b) => a+b, 0) / values.length) : '—'}</strong></span>
  </div>
  <small class="sample-time">${latest ? time(latest.waktu) : 'Belum ada pengukuran pada periode ini'}</small>
  <div><small>Batas: ${bounds}${outOfRange ? ' · <strong class="outside-bounds">Di luar batas</strong>' : ''}</small></div>
 </section>`;
}

function overviewGroups(data) {
 const plants = data.plants.map(plant => ({
  key: 'Tanaman:' + plant.id_tanaman, name: plant.nama_tanaman, sensors: []
 }));
 const tanks = data.tanks.map(tank => ({
  key: 'Tangki:' + tank.id_tangki, name: tank.nama_tangki, sensors: []
 }));
 const environment = {key: 'Lingkungan:', name: 'Lingkungan', sensors: []};
 const locationsByKey = new Map([...plants, ...tanks, environment].map(location => [location.key, location]));
 const unmapped = [];
 for (const sensor of data.sensors) {
  const id = {Tanaman: sensor.id_tanaman, Tangki: sensor.id_tangki, Lingkungan: ''}[sensor.jenis_lokasi];
  const location = locationsByKey.get(sensor.jenis_lokasi + ':' + id);
  if (location) location.sensors.push(sensor);
  else unmapped.push(sensor);
 }
 return {plants, tanks, environment, unmapped};
}

function sensorCard(sensor, metrics, grouped) {
 return `<section class="overview-sensor">
  <div class="card-footer"><h4>${escapeHTML(sensor.nama_sensor)}</h4>
   <span title="${sensor.waktu_status ? time(sensor.waktu_status) : ''}">${escapeHTML(sensor.status ?? 'Belum ada status')}</span>
  </div>
  ${metrics.length ? `<div class="metrics ${metrics.length === 1 ? 'single-metric' : ''}">${metrics
   .map((metric, index) => metricCard(metric, grouped.get(metric.id_parameter) || [], palette[index % palette.length]))
   .join('')}</div>` : '<p class="overview-state">Belum ada parameter.</p>'}
 </section>`;
}

function locationCard(location, metricsBySensor, grouped) {
 return `<article class="plant-card" data-location="${escapeHTML(location.key)}">
  <div class="plant-heading"><h3>${escapeHTML(location.name)}</h3>
   <span class="pill">${location.sensors.length} sensor</span>
  </div>
  ${location.sensors.length ? `<div class="overview-sensors">${location.sensors
   .map(sensor => sensorCard(sensor, metricsBySensor.get(sensor.id_sensor) || [], grouped))
   .join('')}</div>` : '<p class="overview-state">Belum ada sensor.</p>'}
 </article>`;
}

function renderPage() {
 const grouped = new Map();
 for (const row of periodRows(monitoring.readings, $('#range').value)) {
  if (!grouped.has(row.id_parameter)) grouped.set(row.id_parameter, []);
  grouped.get(row.id_parameter).push(row);
 }
 const metricsBySensor = new Map();
 for (const metric of monitoring.metrics) {
  if (!metricsBySensor.has(metric.id_sensor)) metricsBySensor.set(metric.id_sensor, []);
  metricsBySensor.get(metric.id_sensor).push(metric);
 }

 const {plants, tanks, environment, unmapped} = overviewGroups(monitoring);
 for (const [key, items, count, label] of [
  ['plants', plants, plants.length, 'tanaman'],
  ['tanks', tanks, tanks.length, 'tangki'],
  ['environment', environment.sensors.length ? [environment] : [], environment.sensors.length, 'sensor']
 ]) {
  const badge = $(`#${key}-count`);
  badge.textContent = `${count} ${label}`;
  badge.hidden = false;
  $(`#${key}`).innerHTML = items.length
   ? items.map(item => locationCard(item, metricsBySensor, grouped)).join('')
   : `<p class="overview-state">Belum ada ${key === 'environment' ? 'sensor lingkungan' : label}.</p>`;
 }
 $('#unmapped-sensors').hidden = !unmapped.length;
 $('#unmapped-list').innerHTML = unmapped.map(sensor => `<li>
  ${escapeHTML(sensor.jenis_lokasi)} · ${escapeHTML(sensor.id_sensor)}
  ${sensorCard(sensor, metricsBySensor.get(sensor.id_sensor) || [], grouped)}
 </li>`).join('');
}

const range = $('#range');
const refresh = $('#refresh');
range.innerHTML = Object.entries(ranges).map(([key, [label]]) => `<option value="${key}">${label}</option>`).join('');
range.onchange = () => { if (monitoring) renderPage(); };

async function refreshOverview() {
 if (refresh.disabled) return;
 refresh.disabled = true;
 await refreshPage(async () => {
  try {
   monitoring = await getJSON('/api/monitoring');
   renderPage();
  } catch (error) {
   if (!monitoring) {
    for (const grid of document.querySelectorAll('.overview-section .plant-grid')) {
     grid.innerHTML = '<p class="overview-state">Gagal memuat data.</p>';
    }
    $('#updated').textContent = 'Pembaruan gagal';
   }
   throw new Error(monitoring ? `Data terakhir tersimpan di tampilan. Refresh gagal: ${error.message}` : error.message);
  }
 });
 refresh.disabled = false;
}

refresh.onclick = refreshOverview;
refreshOverview();
