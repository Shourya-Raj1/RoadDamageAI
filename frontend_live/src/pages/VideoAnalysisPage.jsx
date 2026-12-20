import { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  Film,
  Loader2,
  MapPin,
  Pause,
  Play,
  Upload,
} from 'lucide-react';
import { BeforeAfterCompare } from '../components/BeforeAfterCompare';
import { SeverityText } from '../components/SeverityText';
import { useRoadDamage } from '../context/RoadDamageContext';
import { classColorHex } from '../data/seedData';
import { analyzeVideo, fetchVideoAnalyses } from '../services/roadDamageService';
import { DAMAGE_CLASS_LABELS } from '../types/roadDamage';

export function VideoAnalysisPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const { gpsMode, bumpDataRevision } = useRoadDamage();
  const fileInputRef = useRef(null);
  const originalVideoRef = useRef(null);
  const analyzedVideoRef = useRef(null);

  const [analyses, setAnalyses] = useState([]);
  const [activeVideo, setActiveVideo] = useState(null);
  const [selectedFrameIndex, setSelectedFrameIndex] = useState(0);
  const [uploadedFile, setUploadedFile] = useState(null);
  const [localVideoUrl, setLocalVideoUrl] = useState(null);
  const [isPlayingSynced, setIsPlayingSynced] = useState(false);
  const [frameSkip, setFrameSkip] = useState(2);
  const [gpsRecords, setGpsRecords] = useState([]);
  const [processing, setProcessing] = useState(false);
  const [progress, setProgress] = useState(0);
  const [errorMsg, setErrorMsg] = useState(null);
  const [compareTab, setCompareTab] = useState('frames'); // 'frames' | 'video'

  useEffect(() => {
    let active = true;
    async function load() {
      setActiveVideo(null);setUploadedFile(null);setLocalVideoUrl(null);setGpsRecords([]);
      const list = await fetchVideoAnalyses().catch(err => {if(active) setErrorMsg(err.message); return [];});
      if (!active) return;
      setAnalyses(list);
      const navState = location.state;
      const target =
        (navState?.videoId && list.find((v) => v.id === navState.videoId)) ||
        list[0] ||
        null;
      if (target) {
        setActiveVideo(target);
        setLocalVideoUrl(target.original_video_url);
        setCompareTab(target.annotated_video_url ? 'video' : 'frames');
        setSelectedFrameIndex(0);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [location.state, gpsMode]);

  const handleFileChange = (file) => {
    setUploadedFile(file);
    setActiveVideo(null); setGpsRecords([]);
    setErrorMsg(null);
    setIsPlayingSynced(false);
    if (localVideoUrl) URL.revokeObjectURL(localVideoUrl);
    setLocalVideoUrl(URL.createObjectURL(file));
    setCompareTab('video');
  };

  const handleRunVideoAnalysis = async () => {
    setProcessing(true);
    setProgress(5);
    setErrorMsg(null);
    try {
      const result = await analyzeVideo({
        file: uploadedFile || undefined,
        sampleName: uploadedFile ? undefined : 'corridor_dashcam_survey.mp4',
        gpsMode,
        frameSkip,
        gpsRecords,
        onProgress: (pct) => setProgress(pct),
      });
      setActiveVideo(result);
      setLocalVideoUrl(result.original_video_url);
      setCompareTab(result.annotated_video_url ? 'video' : 'frames');
      setAnalyses((prev) => [result, ...prev.filter((v) => v.id !== result.id)].slice(0, 10));
      setSelectedFrameIndex(0);
      bumpDataRevision();
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? err.message
          : 'Could not analyze video. Check Backend Settings.'
      );
    } finally {
      setProcessing(false);
    }
  };

  const handleToggleSyncedPlay = () => {
    const v1 = originalVideoRef.current;
    const v2 = analyzedVideoRef.current;
    if (!v1 || !v2) return;

    if (v1.paused) {
      v2.currentTime = v1.currentTime;
      void v1.play();
      void v2.play();
      setIsPlayingSynced(true);
    } else {
      v1.pause();
      v2.pause();
      setIsPlayingSynced(false);
    }
  };

  const handleJumpToTime = (sec) => {
    if (originalVideoRef.current) originalVideoRef.current.currentTime = Math.min(sec, originalVideoRef.current.duration || sec);
    if (analyzedVideoRef.current) analyzedVideoRef.current.currentTime = Math.min(sec, analyzedVideoRef.current.duration || sec);
  };

  const activeFrame = activeVideo?.frame_events[selectedFrameIndex] || null;
  const annotatedVideoUrl = activeVideo?.annotated_video_url;

  return (
    <div className="space-y-6">
      {/* Simple Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-slate-200 pb-4">
        <div>
          <h2 className="font-display text-2xl font-bold tracking-tight text-slate-900">
            Video Analysis
          </h2>
          <p className="text-sm text-slate-600 mt-1">
            Upload a road video and compare the original footage with the detected damage.
          </p>
        </div>

        <button
          type="button"
          onClick={() => navigate('/map')}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
        >
          <MapPin className="h-4 w-4 text-slate-600" />
          <span>Open GPS Map</span>
        </button>
      </div>

      {/* Simple Control Bar */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-center">
          <div className="lg:col-span-4">
            <div
              onClick={() => fileInputRef.current?.click()}
              className="flex items-center gap-3 rounded-lg border border-dashed border-slate-300 bg-slate-50/70 px-4 py-3 hover:border-slate-500 hover:bg-slate-50 transition-colors cursor-pointer"
            >
              <Upload className="h-5 w-5 text-slate-500 shrink-0" aria-hidden="true" />
              <div className="min-w-0">
                <div className="text-sm font-medium text-slate-800 truncate">
                  {uploadedFile ? uploadedFile.name : 'Upload road video'}
                </div>
                <div className="text-xs text-slate-500">MP4, MOV, or AVI</div>
              </div>
              <input
                ref={fileInputRef}
                type="file"
                accept="video/*"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) handleFileChange(f);
                }}
              />
            </div>
          </div>

          <div className="lg:col-span-3">
            <label htmlFor="frame-skip-select" className="block text-xs text-slate-500 mb-1">
              Sample frames per second
            </label>
            <select
              id="frame-skip-select"
              value={frameSkip}
              onChange={(e) => setFrameSkip(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
            >
              <option value={5}>5 FPS (detailed)</option>
              <option value={2}>2 FPS (balanced)</option>
              <option value={1}>1 FPS (fast)</option>
            </select>
          </div>

          <div className="lg:col-span-2 text-xs text-slate-600">Fixed model thresholds</div>
          {gpsMode === 'real' && <div className="lg:col-span-12 text-sm space-y-1"><label htmlFor="gps-json">Upload matching GPS JSON (timestamps in seconds from recording start)</label><input id="gps-json" type="file" accept=".json,application/json" className="block" onChange={async e => {try {const parsed=JSON.parse(await e.target.files[0].text());const points=Array.isArray(parsed)?parsed:parsed.gps_records;if(!Array.isArray(points)||!points.length)throw new Error('GPS JSON must contain gps_records array');setGpsRecords(points);setErrorMsg(null);}catch(err){setGpsRecords([]);setErrorMsg(err.message);}}}/><p>{gpsRecords.length} supplied GPS points · camera locations not independently verified</p></div>}
          <div className="lg:col-span-3 flex lg:justify-end">
            <button
              type="button"
              onClick={handleRunVideoAnalysis}
              disabled={processing || !uploadedFile || (gpsMode === 'real' && !gpsRecords.length)}
              className="w-full lg:w-auto inline-flex items-center justify-center gap-2 rounded-lg bg-amber-500 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-amber-400 disabled:opacity-60 transition-colors cursor-pointer whitespace-nowrap"
            >
              {processing ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>{progress < 100 ? `Uploading (${progress}%)` : 'Processing on backend…'}</span>
                </>
              ) : (
                <>
                  <Play className="h-4 w-4" />
                  <span>Analyze Video</span>
                </>
              )}
            </button>
          </div>
        </div>

        {processing && (
          <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
            <div
              className="h-full bg-amber-500 transition-all duration-200"
              style={{ width: `${progress}%` }}
            />
          </div>
        )}

        {errorMsg && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {errorMsg}
          </div>
        )}
      </section>

      {/* Main Comparison Viewer */}
      {activeVideo ? (
        <div className="space-y-5">
          {/* Quick Numbers */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Frames Checked</div>
              <div className="mt-1 font-display text-2xl font-bold text-slate-900 tabular-nums">
                {activeVideo.processed_frames ?? '—'}
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Damages Found</div>
              <div className="mt-1 font-display text-2xl font-bold text-slate-900 tabular-nums">
                {activeVideo.total_detections}
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Worst Damage</div>
              <div className="mt-1.5">
                <SeverityText
                  severity={activeVideo.peak_severity}
                  score={activeVideo.severity_score}
                />
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Video Length</div>
              <div className="mt-1 font-display text-2xl font-bold text-slate-900 tabular-nums">
                {activeVideo.duration_sec ?? '—'}s
              </div>
            </div>
          </div>

          {/* Original vs After Analysis Card */}
          <section className="rounded-xl border border-slate-200 bg-white p-5 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
              <div>
                <h3 className="font-display text-base font-semibold text-slate-900">
                  Original vs After Analysis
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  {activeVideo.filename}
                  {activeFrame ? ` · Moment: ${activeFrame.timestamp_sec.toFixed(1)}s (${activeFrame.gps.road_name})` : ''}
                </p>
              </div>

              {localVideoUrl && annotatedVideoUrl && (
                <div className="inline-flex items-center gap-1 rounded-lg bg-slate-100 p-1">
                  <button
                    type="button"
                    onClick={() => setCompareTab('video')}
                    className={`rounded-md px-3 py-1 text-xs font-medium transition-colors cursor-pointer ${
                      compareTab === 'video'
                        ? 'bg-white text-slate-900 shadow-sm'
                        : 'text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    Compare Video
                  </button>
                  <button
                    type="button"
                    onClick={() => setCompareTab('frames')}
                    className={`rounded-md px-3 py-1 text-xs font-medium transition-colors cursor-pointer ${
                      compareTab === 'frames'
                        ? 'bg-white text-slate-900 shadow-sm'
                        : 'text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    Compare Key Frames
                  </button>
                </div>
              )}
            </div>

            {compareTab === 'video' && localVideoUrl && annotatedVideoUrl ? (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-slate-500">
                    Both videos stay synced when you press Play Together.
                  </span>
                  <button
                    type="button"
                    onClick={handleToggleSyncedPlay}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800 cursor-pointer"
                  >
                    {isPlayingSynced ? (
                      <>
                        <Pause className="h-3.5 w-3.5" />
                        <span>Pause Both</span>
                      </>
                    ) : (
                      <>
                        <Play className="h-3.5 w-3.5" />
                        <span>Play Together</span>
                      </>
                    )}
                  </button>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-slate-800">Original Video</span>
                      <span className="text-slate-500">Unedited footage</span>
                    </div>
                    <div className="overflow-hidden rounded-lg border border-slate-200 bg-slate-950 aspect-video">
                      <video
                        ref={originalVideoRef}
                        src={localVideoUrl}
                        controls
                        muted
                        onPlay={() => {
                          if (analyzedVideoRef.current?.paused) {
                            analyzedVideoRef.current.currentTime = originalVideoRef.current.currentTime;
                            void analyzedVideoRef.current.play();
                            setIsPlayingSynced(true);
                          }
                        }}
                        onPause={() => {
                          analyzedVideoRef.current?.pause();
                          setIsPlayingSynced(false);
                        }}
                        className="w-full h-full object-contain"
                      />
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-slate-900">After Analysis Video</span>
                      <span className="text-amber-700 font-medium">
                        {activeVideo.annotated_video_url
                          ? 'AI annotated output'
                          : 'Detected damage overlay'}
                      </span>
                    </div>
                    <div className="relative overflow-hidden rounded-lg border border-slate-200 bg-slate-950 aspect-video">
                      <video
                        ref={analyzedVideoRef}
                        src={annotatedVideoUrl}
                        controls
                        muted
                        className="w-full h-full object-contain"
                      />
                      {!activeVideo.annotated_video_url && activeFrame && (
                        <div className="pointer-events-none absolute inset-0">
                          {activeFrame.detections.map((det) => {
                            const color = classColorHex(det.class_code);
                            return (
                              <div
                                key={det.id}
                                className="absolute"
                                style={{
                                  left: `${det.bbox.x1 * 100}%`,
                                  top: `${det.bbox.y1 * 100}%`,
                                  width: `${(det.bbox.x2 - det.bbox.x1) * 100}%`,
                                  height: `${(det.bbox.y2 - det.bbox.y1) * 100}%`,
                                  border: `2px solid ${color}`,
                                  backgroundColor: `${color}1a`,
                                }}
                              >
                                <span
                                  className="inline-block px-1.5 py-0.5 text-[11px] font-medium text-white leading-none"
                                  style={{ backgroundColor: color }}
                                >
                                  {det.class_name} {Math.round(det.confidence * 100)}%
                                </span>
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              activeFrame && (
                <BeforeAfterCompare
                  originalUrl={activeFrame.thumbnail_url || ''}
                  analyzedUrl={activeFrame.annotated_thumbnail_url || activeFrame.thumbnail_url || ''}
                  alt={`Video moment ${activeFrame.timestamp_sec.toFixed(1)}s`}
                  detections={activeFrame.detections}
                  hasAnalysis={true}
                  leftLabel="Original Frame"
                  rightLabel="After Analysis (AI Detected)"
                  aspectClassName="aspect-[16/10]"
                />
              )
            )}

            {/* Simple Moment Selector */}
            <div className="border-t border-slate-100 pt-4">
              {activeVideo.annotated_video_url && <a className="text-xs underline" href={activeVideo.annotated_download_url || activeVideo.annotated_video_url} download>Open / download original annotated MP4</a>}
              <div className="text-xs font-semibold text-slate-700 mb-2.5">
                Jump to a Detected Moment
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                {activeVideo.frame_events.map((fe, idx) => {
                  const selected = idx === selectedFrameIndex;
                  return (
                    <button
                      key={fe.frame_index}
                      type="button"
                      onClick={() => {
                        setSelectedFrameIndex(idx);
                        if (compareTab === 'video') {
                          handleJumpToTime(fe.timestamp_sec);
                        }
                      }}
                      className={`text-left rounded-lg border p-2 transition-colors cursor-pointer ${
                        selected
                          ? 'border-slate-900 bg-slate-50'
                          : 'border-slate-200 hover:border-slate-300'
                      }`}
                    >
                      {fe.thumbnail_url && (
                        <img
                          src={fe.thumbnail_url}
                          alt={`Moment at ${fe.timestamp_sec.toFixed(1)} seconds`}
                          referrerPolicy="no-referrer"
                          className="h-16 w-full rounded object-cover bg-slate-100"
                        />
                      )}
                      <div className="mt-1.5 flex items-center justify-between text-xs font-mono tabular-nums text-slate-900">
                        <span>{fe.timestamp_sec.toFixed(1)}s</span>
                        <span className="font-sans text-[11px] font-medium text-slate-600">
                          {fe.max_severity}
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          </section>

          {/* Simple Totals by Damage Type */}
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h4 className="text-sm font-semibold text-slate-900 mb-3">
              Damage Summary for This Video
            </h4>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
              {Object.entries(activeVideo.summary_by_class).map(([code, count]) => (
                <div
                  key={code}
                  className="rounded-lg border border-slate-200 px-3 py-2.5 bg-slate-50/50"
                >
                  <div className="flex items-center gap-1.5 text-xs font-medium text-slate-700">
                    <span
                      className="h-2.5 w-2.5 rounded-sm shrink-0"
                      style={{ backgroundColor: classColorHex(code) }}
                      aria-hidden="true"
                    />
                    <span className="truncate">{DAMAGE_CLASS_LABELS[code] || code}</span>
                  </div>
                  <div className="font-display text-xl font-bold text-slate-900 tabular-nums mt-1">
                    {count}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Previous Videos List */}
          {analyses.length > 1 && (
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="flex items-center justify-between mb-2.5">
                <div className="text-xs font-semibold text-slate-700">
                  Previous Videos
                </div>
                <button
                  type="button"
                  onClick={() => navigate('/history')}
                  className="text-xs font-medium text-slate-600 hover:text-slate-900 underline underline-offset-2 cursor-pointer"
                >
                  View all in History
                </button>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                {analyses.slice(0, 3).map((run) => {
                  const isSelected = activeVideo?.id === run.id;
                  return (
                    <button
                      key={run.id}
                      type="button"
                      onClick={() => {
                        setActiveVideo(run);
                        setUploadedFile(null); setLocalVideoUrl(run.original_video_url); setCompareTab(run.annotated_video_url ? 'video' : 'frames');
                        setSelectedFrameIndex(0);
                      }}
                      className={`text-left rounded-lg border px-3 py-2.5 transition-colors cursor-pointer ${
                        isSelected
                          ? 'border-slate-900 bg-slate-50'
                          : 'border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      <div className="text-xs font-medium text-slate-900 truncate">
                        {run.filename}
                      </div>
                      <div className="text-[11px] text-slate-500 mt-0.5 tabular-nums">
                        {run.total_detections} damages · {run.duration_sec ?? '—'}s · {run.peak_severity}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 bg-white p-12 text-center">
          <Film className="h-8 w-8 mx-auto text-slate-400 mb-2" />
          <div className="text-sm font-medium text-slate-900">
            No videos analyzed yet
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Upload a video above or click &ldquo;Run Sample Video&rdquo; to see the comparison.
          </p>
        </div>
      )}
    </div>
  );
}
