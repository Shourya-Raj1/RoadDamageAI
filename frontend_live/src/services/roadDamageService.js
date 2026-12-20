import { createApiClient, getStoredApiBaseUrl } from './apiClient';
const KEY = 'roaddamageai_live_gps_mode';
export const getGpsMode = () => localStorage.getItem(KEY) === 'real' ? 'real' : 'simulated';
export const syncGpsModeWithBackend = async (mode) => localStorage.setItem(KEY, mode);
const client = () => createApiClient();

function absoluteUrls(data) {
  if (Array.isArray(data)) return data.map(absoluteUrls);
  if (data && typeof data === 'object') {
    return Object.fromEntries(Object.entries(data).map(([key, value]) => [
      key, key.endsWith('_url') && typeof value === 'string' && value.startsWith('/')
        ? getStoredApiBaseUrl() + value : absoluteUrls(value)
    ]));
  }
  return data;
}
function message(err) {
  const detail = err.response?.data?.detail;
  return new Error(typeof detail === 'string' ? detail
    : Array.isArray(detail) ? detail.map(d => d.msg).join('; ')
    : err.message || 'Backend unavailable');
}
async function request(method, path, data, options = {}) {
  try {
    const res = await client().request({method, url: path, data, ...options});
    return absoluteUrls(res.data);
  } catch (err) { throw message(err); }
}
export async function checkBackendHealth() {
  const start = performance.now();
  try {
    const res = await request('get', '/api/health', undefined, {timeout: 5000});
    return {connected: res.status === 'healthy', model_name: res.model_name,
      database: res.database, latency_ms: Math.round(performance.now()-start),
      message: res.model_files_present ? 'FastAPI connected; model files present' : 'FastAPI connected; model files missing'};
  } catch (err) {
    return {connected: false, message: err.message};
  }
}
export async function getBrowserGpsCoordinate(mode) {
  if (mode !== 'real') return {latitude: 23.5204, longitude: 87.3119, mode: 'simulated', road_name: 'Simulated demo location'};
  if (!navigator.geolocation) throw new Error('Geolocation not available; enter genuine coordinates manually.');
  try {
    const pos = await new Promise((resolve,reject) => navigator.geolocation.getCurrentPosition(resolve,reject,{enableHighAccuracy:true,timeout:10000,maximumAge:0}));
    return {latitude:pos.coords.latitude,longitude:pos.coords.longitude,mode:'real',road_name:'Current device position (unverified)'};
  } catch { throw new Error('Unable to obtain device location. Do not use simulated coordinates in real mode.'); }
}
const get = path => request('get', path, undefined, {params:{gps_mode:getGpsMode()}});
export const fetchImageInspections = () => get('/api/inspections/images');
export const fetchVideoAnalyses = () => get('/api/inspections/videos');
export const fetchMapPoints = () => get('/api/map/damages');
export const fetchAnalyticsSummary = () => get('/api/analytics');
export const fetchReports = () => get('/api/reports');
export const generateReport = params => request('post','/api/reports/generate',params);
export async function analyzeImage({file, sampleImageUrl, sampleFilename, gpsMode, gpsCoordinate}) {
  if (!file) {
    if (gpsMode === 'real') throw new Error('Sample images may only use simulated GPS.');
    const response = await fetch(sampleImageUrl);
    if (!response.ok) throw new Error('Sample image unavailable');
    file = new File([await response.blob()], sampleFilename || 'sample.jpg', {type:'image/jpeg'});
  }
  const data = new FormData();
  data.append('file',file);
  data.append('gps_mode',gpsMode);
  if (gpsMode === 'real') {
    if (!gpsCoordinate || !Number.isFinite(gpsCoordinate.latitude) || !Number.isFinite(gpsCoordinate.longitude)) throw new Error('Enter genuine image coordinates.');
    data.append('latitude',String(gpsCoordinate.latitude)); data.append('longitude',String(gpsCoordinate.longitude));
  }
  return request('post','/api/analyze/image',data);
}
export async function analyzeVideo({file,gpsMode,frameSkip,gpsRecords,onProgress}) {
  if (!file) throw new Error('Choose a video file first.');
  const data = new FormData();
  data.append('file',file); data.append('gps_mode',gpsMode);
  data.append('sample_fps',String(frameSkip));
  data.append('gps_records',JSON.stringify(gpsMode === 'real' ? gpsRecords : []));
  const result = await request('post','/api/analyze/video',data,{
    onUploadProgress: (e) => { if(e.total) onProgress?.(Math.min(100,Math.round(e.loaded/e.total*100))); }
  });
  return result;
}
export async function deleteImageInspection() { throw new Error('History is read-only.'); }
export async function deleteVideoAnalysis() { throw new Error('History is read-only.'); }
export function resetPreviewWorkspace() {}
