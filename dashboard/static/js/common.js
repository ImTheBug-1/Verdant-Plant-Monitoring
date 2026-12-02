'use strict';
const $ = selector => document.querySelector(selector);
const ranges = {'24h': ['24 Jam', 24], '7d': ['7 Hari', 168], '30d': ['30 Hari', 720], all: ['Semua Data', Infinity]};
const format = value => new Intl.NumberFormat('id-ID', {maximumFractionDigits: 2}).format(value);
const time = value => new Date(value).toLocaleString('id-ID', {dateStyle: 'short', timeStyle: 'medium'});
const escapeHTML = value => String(value ?? '—').replace(/[&<>"']/g, char => ({
 '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
})[char]);
let monitoring;

function notify(message) { $('#notice').textContent = message; }

async function getJSON(url, signal) {
 const response = await fetch(url, {signal, cache: 'no-store'});
 const data = await response.json();
 if (!response.ok) throw new Error(data.error || 'Gagal memuat data.');
 return data;
}

function locations(data) {
 return [
  ...data.plants.map(plant => ({id: plant.id_tanaman, name: plant.nama_tanaman, type: 'Tanaman'})),
  ...data.tanks.map(tank => ({id: tank.id_tangki, name: tank.nama_tangki, type: 'Tangki'})),
  {id: '', name: 'Lingkungan', type: 'Lingkungan'}
 ].map(location => ({
  ...location,
  key: location.type + ':' + location.id,
  sensors: data.sensors.filter(sensor => sensor.jenis_lokasi === location.type &&
   (sensor.id_tanaman || sensor.id_tangki || '') === location.id)
 }));
}

function periodRows(rows, range) {
 if (!rows.length || range === 'all') return rows;
 const start = Date.parse(rows.at(-1).waktu) - ranges[range][1] * 3600000;
 return rows.filter(row => Date.parse(row.waktu) > start);
}

async function refreshPage(load) {
 $('#content').setAttribute('aria-busy', 'true');
 try {
  notify('');
  await load();
  $('#updated').textContent = 'Diperbarui ' + new Date().toLocaleTimeString('id-ID');
 } catch (error) {
  if (error.name !== 'AbortError') notify(error.message);
 } finally {
  $('#content').setAttribute('aria-busy', 'false');
 }
}

function initMonitoring(render) {
 const range = $('#range');
 range.innerHTML = Object.entries(ranges).map(([key, [label]]) => `<option value="${key}">${label}</option>`).join('');
 range.onchange = () => { if (monitoring) render(); };
 const refresh = async () => {
  $('#refresh').disabled = true;
  await refreshPage(async () => {
   monitoring = await getJSON('/api/monitoring');
   render();
  });
  $('#refresh').disabled = false;
 };
 $('#refresh').onclick = refresh;
 refresh();
}

const palette = ['#70d6a0', '#77bdff', '#ffbc69', '#d5a6ff', '#f48c9a', '#5ed5d4'];

const databaseChanges = typeof BroadcastChannel === 'function' ? new BroadcastChannel('verdant-database') : null;

function publishDatabaseChange() {
 databaseChanges?.postMessage('commit');
}

let refreshObserver;
function refreshFromCommit() {
 const button = $('#refresh');
 if (!button || refreshObserver) return;
 if (!button.disabled) {
  button.click();
  return;
 }
 refreshObserver = new MutationObserver(() => {
  if (button.disabled) return;
  refreshObserver.disconnect();
  refreshObserver = undefined;
  button.click();
 });
 refreshObserver.observe(button, {attributes: true, attributeFilter: ['disabled']});
}

databaseChanges?.addEventListener('message', event => {
 if (event.data === 'commit') refreshFromCommit();
});
window.addEventListener('pageshow', event => {
 if (event.persisted) refreshFromCommit();
});
