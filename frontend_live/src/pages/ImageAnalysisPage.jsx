import { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  ChevronDown,
  ChevronUp,
  Crosshair,
  Download,
  Loader2,
  MapPin,
  ScanSearch,
  Upload,
} from 'lucide-react';
import { BeforeAfterCompare } from '../components/BeforeAfterCompare';
import { SeverityText } from '../components/SeverityText';
import { useRoadDamage } from '../context/RoadDamageContext';
import { SAMPLE_ROAD_IMAGES, classColorHex } from '../data/seedData';
import {
  analyzeImage,
  fetchImageInspections,
  getBrowserGpsCoordinate,
} from '../services/roadDamageService';

const SAMPLE_PRESETS = [
  {
    key: 'pothole',
    label: 'Pothole',
    filename: 'sample_pothole.jpg',
    roadName: 'Sample photo (location unknown)',
    url: SAMPLE_ROAD_IMAGES.pothole,
  },
  {
    key: 'alligator',
    label: 'Alligator Crack',
    filename: 'sample_alligator_crack.jpg',
    roadName: 'Sample photo (location unknown)',
    url: SAMPLE_ROAD_IMAGES.alligator,
  },
  {
    key: 'longitudinal',
    label: 'Long Crack',
    filename: 'holman_longitudinal_crack.jpg',
    roadName: 'Holman Rd NW',
    url: SAMPLE_ROAD_IMAGES.longitudinal,
  },
  {
    key: 'highway',
    label: 'Intersection',
    filename: 'ballard_arterial_frame.jpg',
    roadName: '15th Ave NW & Market St',
    url: SAMPLE_ROAD_IMAGES.highwayFrame,
  },
];

export function ImageAnalysisPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const { gpsMode, bumpDataRevision, dataRevision } = useRoadDamage();
  const fileInputRef = useRef(null);

  const [history, setHistory] = useState([]);
  const [activeResult, setActiveResult] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [originalUrl, setOriginalUrl] = useState(SAMPLE_ROAD_IMAGES.pothole);
  const [samplePreset, setSamplePreset] = useState(SAMPLE_PRESETS[0]);
  const [roadName, setRoadName] = useState('Road image');
  const [latitude, setLatitude] = useState('');
  const [longitude, setLongitude] = useState('');

  const [showGpsDetails, setShowGpsDetails] = useState(true);
  const [selectedDetectionId, setSelectedDetectionId] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [gpsLoading, setGpsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);

  useEffect(() => {
    let active = true;
    async function loadHistory() {
      setActiveResult(null);setSelectedFile(null);setLatitude('');setLongitude('');setOriginalUrl(SAMPLE_ROAD_IMAGES.pothole);setSamplePreset(SAMPLE_PRESETS[0]);
      const items = await fetchImageInspections().catch(err => { if (active) setErrorMsg(err.message); return []; });
      if (!active) return;
      setHistory(items);
      const navState = location.state;
      const target =
        (navState?.inspectionId && items.find((i) => i.id === navState.inspectionId)) ||
        items[0] ||
        null;
      if (target) {
        setActiveResult(target);
        setOriginalUrl(target.image_url);
        setRoadName(target.gps.road_name || '');
        setLatitude('');
        setLongitude('');
      }
    }
    void loadHistory();
    return () => {
      active = false;
    };
  }, [location.state, gpsMode]);

  const handleFileSelected = (file) => {
    setSelectedFile(file);
    setLatitude(''); setLongitude('');
    setActiveResult(null);
    setSelectedDetectionId(null);
    setErrorMsg(null);
    setOriginalUrl(URL.createObjectURL(file));
  };

  const handleDrop = (e) => {
    e.preventDefault();
    const dropped = e.dataTransfer.files?.[0];
    if (dropped && dropped.type.startsWith('image/')) {
      handleFileSelected(dropped);
    }
  };

  const handleSelectPreset = (preset) => {
    setSelectedFile(null);
    setLatitude(''); setLongitude('');
    setSamplePreset(preset);
    setOriginalUrl(preset.url);
    setRoadName(preset.roadName);
    setActiveResult(null);
    setSelectedDetectionId(null);
    setErrorMsg(null);
  };

  const handleCaptureGps = async () => {
    setGpsLoading(true);
    try {
      const coord = await getBrowserGpsCoordinate(gpsMode, roadName || 'Survey Road');
      setLatitude(coord.latitude.toFixed(6));
      setLongitude(coord.longitude.toFixed(6));
      if (coord.road_name && gpsMode === 'real') {
        setRoadName(coord.road_name);
      }
    } catch(err) { setErrorMsg(err.message); } finally {
      setGpsLoading(false);
    }
  };

  const handleRunAnalysis = async () => {
    setAnalyzing(true);
    setErrorMsg(null);
    setSelectedDetectionId(null);
    try {
      const parsedLat = Number.parseFloat(latitude);
      const parsedLng = Number.parseFloat(longitude);
      if (gpsMode === 'real' && (!selectedFile || !Number.isFinite(parsedLat) || !Number.isFinite(parsedLng))) throw new Error('Real mode: upload a photo and enter the actual photo location, or capture GPS at the photo location.');
      const gpsCoord =
        Number.isFinite(parsedLat) && Number.isFinite(parsedLng)
          ? {
              latitude: parsedLat,
              longitude: parsedLng,
              road_name: roadName.trim() || 'Survey Road',
              mode: gpsMode,
              timestamp: new Date().toISOString(),
            }
          : await getBrowserGpsCoordinate(gpsMode, roadName);

      const res = await analyzeImage({
        file: selectedFile || undefined,
        sampleImageUrl: selectedFile ? undefined : originalUrl,
        sampleFilename: selectedFile ? undefined : (activeResult?.filename || samplePreset.filename),
        gpsMode,
        gpsCoordinate: gpsCoord,

      });

      setActiveResult(res);
      setOriginalUrl(res.image_url);
      setHistory((prev) => [res, ...prev.filter((p) => p.id !== res.id)].slice(0, 12));
      bumpDataRevision();
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? err.message
          : 'Could not analyze image. Check Backend Settings.'
      );
    } finally {
      setAnalyzing(false);
    }
  };

  const handleExportJson = () => {
    if (!activeResult) return;
    const blob = new Blob([JSON.stringify(activeResult, null, 2)], {
      type: 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${activeResult.id}_results.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const hasResultForCurrentImage = Boolean(
    activeResult &&
      (activeResult.image_url === originalUrl ||
        Boolean(selectedFile && activeResult.filename === selectedFile.name))
  );

  const displayedDetections = hasResultForCurrentImage ? activeResult.detections : [];

  return (
    <div className="space-y-6">
      {/* Simple Page Title */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-slate-200 pb-4">
        <div>
          <h2 className="font-display text-2xl font-bold tracking-tight text-slate-900">
            Image Analysis
          </h2>
          <p className="text-sm text-slate-600 mt-1">
            Upload a road photo and compare the original image with the detected damage.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={() => navigate('/map')}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <MapPin className="h-4 w-4 text-slate-600" />
            <span>Open GPS Map</span>
          </button>
          {hasResultForCurrentImage && (
            <button
              type="button"
              onClick={handleExportJson}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              <Download className="h-4 w-4 text-slate-600" />
              <span>Save Result (JSON)</span>
            </button>
          )}
        </div>
      </div>

      {/* Step 1: Simple Horizontal Control Bar */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-center">
          {/* Upload */}
          <div className="lg:col-span-4">
            <div
              onDragOver={(e) => e.preventDefault()}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className="flex items-center gap-3 rounded-lg border border-dashed border-slate-300 bg-slate-50/70 px-4 py-3 hover:border-slate-500 hover:bg-slate-50 transition-colors cursor-pointer"
            >
              <Upload className="h-5 w-5 text-slate-500 shrink-0" aria-hidden="true" />
              <div className="min-w-0">
                <div className="text-sm font-medium text-slate-800 truncate">
                  {selectedFile ? selectedFile.name : 'Upload road photo'}
                </div>
                <div className="text-xs text-slate-500">Click or drop JPG / PNG</div>
              </div>
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) handleFileSelected(file);
                }}
              />
            </div>
          </div>

          {/* Sample Buttons */}
          <div className="lg:col-span-5">
            <div className="text-xs font-medium text-slate-500 mb-1.5">
              Or choose a sample photo:
            </div>
            <div className="flex flex-wrap gap-1.5">
              {SAMPLE_PRESETS.map((preset) => {
                const active = !selectedFile && samplePreset.key === preset.key && originalUrl === preset.url;
                return (
                  <button
                    key={preset.key}
                    type="button"
                    onClick={() => handleSelectPreset(preset)}
                    className={`rounded-md border px-2.5 py-1.5 text-xs font-medium transition-colors cursor-pointer whitespace-nowrap ${
                      active
                        ? 'border-slate-900 bg-slate-900 text-white'
                        : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                    }`}
                  >
                    {preset.label}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Primary Action */}
          <div className="lg:col-span-3 flex lg:justify-end">
            <button
              type="button"
              onClick={handleRunAnalysis}
              disabled={analyzing}
              className="w-full lg:w-auto inline-flex items-center justify-center gap-2 rounded-lg bg-amber-500 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-amber-400 disabled:opacity-60 transition-colors cursor-pointer whitespace-nowrap"
            >
              {analyzing ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Analyzing...</span>
                </>
              ) : (
                <>
                  <ScanSearch className="h-4 w-4" />
                  <span>Analyze Image</span>
                </>
              )}
            </button>
          </div>
        </div>

        {/* Optional Simple Settings Row */}
        <div className="border-t border-slate-100 pt-3 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-4 text-xs">
            <span>Model-specific confidence thresholds · severity filter 25%</span>
            <span className="text-slate-300 hidden sm:inline">|</span>

            <div className="inline-flex items-center gap-1.5 text-slate-600">
              <MapPin className="h-3.5 w-3.5 text-slate-400" />
              <span>{roadName || 'Survey Road'}</span>
              <span className="text-slate-400">
                ({gpsMode === 'real' ? 'User-supplied GPS · unverified' : 'SIMULATED LOCATIONS ONLY'})
              </span>
            </div>
          </div>

          <button
            type="button"
            onClick={() => setShowGpsDetails((v) => !v)}
            className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 hover:text-slate-900 cursor-pointer whitespace-nowrap"
          >
            <span>{showGpsDetails ? 'Hide Location Options' : 'Edit Location'}</span>
            {showGpsDetails ? (
              <ChevronUp className="h-3.5 w-3.5" />
            ) : (
              <ChevronDown className="h-3.5 w-3.5" />
            )}
          </button>
        </div>

        {showGpsDetails && (
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 pt-1">
            <div className="sm:col-span-2">
              <label htmlFor="road-name-input" className="block text-xs text-slate-600 mb-1">
                Location label (display only)
              </label>
              <input
                id="road-name-input"
                type="text"
                value={roadName}
                onChange={(e) => setRoadName(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="lat-input" className="block text-xs text-slate-600 mb-1">
                Latitude
              </label>
              <input
                id="lat-input"
                type="text"
                value={latitude}
                onChange={(e) => setLatitude(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-mono tabular-nums text-slate-900 focus:border-slate-900 focus:outline-none"
              />
            </div>
            <div className="flex items-end gap-2">
              <div className="flex-1">
                <label htmlFor="lng-input" className="block text-xs text-slate-600 mb-1">
                  Longitude
                </label>
                <input
                  id="lng-input"
                  type="text"
                  value={longitude}
                  onChange={(e) => setLongitude(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-mono tabular-nums text-slate-900 focus:border-slate-900 focus:outline-none"
                />
              </div>
              <button
                type="button"
                onClick={handleCaptureGps}
                disabled={gpsLoading || gpsMode !== 'real'}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-50 cursor-pointer whitespace-nowrap"
              >
                <Crosshair className="h-3.5 w-3.5" />
                <span>{gpsLoading ? '...' : 'Get GPS'}</span>
              </button>
            </div>
          </div>
        )}

        {errorMsg && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {errorMsg}
          </div>
        )}
      </section>

      {/* Step 2: Main Original vs After Analysis Comparison */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div className="min-w-0">
            <h3 className="font-display text-base font-semibold text-slate-900">
              Original vs After Analysis
            </h3>
            <p className="text-xs text-slate-500 mt-0.5 truncate">
              {selectedFile
                ? selectedFile.name
                : hasResultForCurrentImage
                  ? activeResult.filename
                  : samplePreset.filename}
              {hasResultForCurrentImage && (
                <>
                  {' '}
                  · Found {activeResult.detections.length}{' '}
                  {activeResult.detections.length === 1 ? 'damage' : 'damages'} ·{' '}
                  {activeResult.inference_time_ms ?? '—'} ms
                </>
              )}
            </p>
          </div>
          {hasResultForCurrentImage && (
            <SeverityText
              severity={activeResult.overall_severity}
              score={activeResult.severity_score}
            />
          )}
        </div>

        <BeforeAfterCompare
          originalUrl={originalUrl}
          analyzedUrl={
            hasResultForCurrentImage
              ? activeResult.annotated_image_url || activeResult.image_url
              : undefined
          }
          alt={hasResultForCurrentImage ? activeResult.filename : 'Road photo'}
          detections={displayedDetections}
          selectedDetectionId={selectedDetectionId}
          onSelectDetection={setSelectedDetectionId}
          hasAnalysis={hasResultForCurrentImage}
          leftLabel="Original Image"
          rightLabel="After Analysis (AI Detected)"
          emptyRightText='Click "Analyze Image" above to detect damage and compare.'
          aspectClassName="aspect-[4/3]"
        />

        {/* Clear Findings List */}
        {hasResultForCurrentImage && (
          <div className="border-t border-slate-100 pt-4">
            <h4 className="text-sm font-semibold text-slate-900 mb-2">
              What the AI Found
            </h4>
            {displayedDetections.length === 0 ? (
              <p className="text-sm text-slate-600">
                No damage accepted by the configured detection and severity filters.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-xs font-medium text-slate-500">
                      <th className="py-2 pr-4">Damage Type</th>
                      <th className="py-2 px-3">Confidence</th>
                      <th className="py-2 pl-3 text-right">Severity</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {displayedDetections.map((det) => {
                      const isSelected = selectedDetectionId === det.id;
                      return (
                        <tr
                          key={det.id}
                          onClick={() =>
                            setSelectedDetectionId(isSelected ? null : det.id)
                          }
                          className={`cursor-pointer transition-colors ${
                            isSelected ? 'bg-amber-50/70' : 'hover:bg-slate-50'
                          }`}
                        >
                          <td className="py-2.5 pr-4">
                            <div className="flex items-center gap-2">
                              <span
                                className="h-2.5 w-2.5 rounded-sm shrink-0"
                                style={{ backgroundColor: classColorHex(det.class_code) }}
                                aria-hidden="true"
                              />
                              <span className="font-medium text-slate-900">
                                {det.class_name}
                              </span>
                              <span className="font-mono text-xs text-slate-400">
                                ({det.class_code})
                              </span>
                            </div>
                          </td>
                          <td className="py-2.5 px-3 font-mono tabular-nums text-slate-700">
                            {Math.round(det.confidence * 100)}%
                          </td>
                          <td className="py-2.5 pl-3 text-right">
                            <SeverityText
                              severity={det.severity}
                              score={det.severity_score}
                            />
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </section>

      {/* Recent Checked Photos */}
      {history.length > 0 && (
        <section className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between mb-3">
            <div className="text-xs font-semibold text-slate-700">
              Previous Photos
            </div>
            <button
              type="button"
              onClick={() => navigate('/history')}
              className="text-xs font-medium text-slate-600 hover:text-slate-900 underline underline-offset-2 cursor-pointer"
            >
              View all in History
            </button>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {history.slice(0, 4).map((item) => {
              const isCurrent = hasResultForCurrentImage && activeResult?.id === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    setActiveResult(item);
                    setOriginalUrl(item.image_url);
                    setSelectedFile(null);
                    setRoadName(item.gps.road_name || '');
                    setLatitude('');
                    setLongitude('');
                    setSelectedDetectionId(null);
                  }}
                  className={`text-left rounded-lg border p-2 transition-colors cursor-pointer ${
                    isCurrent
                      ? 'border-slate-900 bg-slate-50'
                      : 'border-slate-200 hover:border-slate-300'
                  }`}
                >
                  <img
                    src={item.image_url}
                    alt={item.filename}
                    referrerPolicy="no-referrer"
                    className="h-20 w-full rounded object-cover bg-slate-100"
                  />
                  <div className="mt-2 text-xs font-medium text-slate-900 truncate">
                    {item.filename}
                  </div>
                  <div className="mt-0.5 flex items-center justify-between text-[11px] text-slate-500">
                    <span className="tabular-nums">{item.detections.length} found</span>
                    <span>{item.overall_severity}</span>
                  </div>
                </button>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
