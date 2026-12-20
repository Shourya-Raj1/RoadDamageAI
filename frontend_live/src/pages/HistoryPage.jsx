import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Camera,
  Columns2,
  Film,
  MapPin,
  Search,
  Trash2,
} from 'lucide-react';
import { SeverityText } from '../components/SeverityText';
import { useRoadDamage } from '../context/RoadDamageContext';
import {
  deleteImageInspection,
  deleteVideoAnalysis,
  fetchImageInspections,
  fetchVideoAnalyses,
} from '../services/roadDamageService';

export function HistoryPage() {
  const navigate = useNavigate();
  const { gpsMode, dataRevision, bumpDataRevision } = useRoadDamage();

  const [errorMsg, setErrorMsg] = useState(null);
  const [images, setImages] = useState([]);
  const [videos, setVideos] = useState([]);
  const [loading, setLoading] = useState(true);
  const [typeFilter, setTypeFilter] = useState('all'); // 'all' | 'image' | 'video'
  const [severityFilter, setSeverityFilter] = useState('All');
  const [searchQuery, setSearchQuery] = useState('');
  const [deletingId, setDeletingId] = useState(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);setErrorMsg(null);setImages([]);setVideos([]);
      try {
        const [imgs, vids] = await Promise.all([
          fetchImageInspections(),
          fetchVideoAnalyses(),
        ]);
        if (!active) return;
        setImages(imgs);
        setVideos(vids);
      } catch(err){if(active)setErrorMsg(err.message);} finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [dataRevision, gpsMode]);

  const combinedItems = useMemo(() => {
    const imgEntries = images.map((item) => ({
      id: item.id,
      type: 'image',
      filename: item.filename,
      thumbnailUrl: item.image_url,
      roadName: item.gps?.road_name || 'Survey Road',
      latitude: item.gps?.latitude,
      longitude: item.gps?.longitude,
      gpsMode: item.gps?.mode || 'simulated',
      damageCount: item.detections?.length ?? 0,
      severity: item.overall_severity,
      severityScore: item.severity_score,
      createdAt: item.created_at,
      subtitle: `${item.inference_time_ms ?? '—'} ms`,
    }));

    const vidEntries = videos.map((item) => ({
      id: item.id,
      type: 'video',
      filename: item.filename,
      thumbnailUrl: item.frame_events?.[2]?.thumbnail_url || item.frame_events?.[0]?.thumbnail_url || '',
      roadName: item.frame_events?.[0]?.gps?.road_name || 'Video Route',
      latitude: item.frame_events?.[0]?.gps?.latitude,
      longitude: item.frame_events?.[0]?.gps?.longitude,
      gpsMode: item.gps_mode,
      damageCount: item.total_detections ?? 0,
      severity: item.peak_severity,
      severityScore: item.severity_score,
      createdAt: item.created_at,
      subtitle: `${item.duration_sec ?? '—'}s · ${item.processed_frames ?? '—'} frames`,
    }));

    return [...imgEntries, ...vidEntries].sort(
      (a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime()
    );
  }, [images, videos]);

  const filteredItems = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return combinedItems.filter((item) => {
      if (typeFilter !== 'all' && item.type !== typeFilter) return false;
      if (severityFilter !== 'All' && item.severity !== severityFilter) return false;
      if (
        q &&
        !item.filename.toLowerCase().includes(q) &&
        !item.roadName.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [combinedItems, typeFilter, severityFilter, searchQuery]);

  const handleOpenCompare = (item) => {
    if (item.type === 'image') {
      navigate('/image-analysis', { state: { inspectionId: item.id } });
    } else {
      navigate('/video-analysis', { state: { videoId: item.id } });
    }
  };

  const handleDelete = async (item) => {
    setDeletingId(item.id);
    try {
      if (item.type === 'image') {
        await deleteImageInspection(item.id);
        setImages((prev) => prev.filter((img) => img.id !== item.id));
      } else {
        await deleteVideoAnalysis(item.id);
        setVideos((prev) => prev.filter((vid) => vid.id !== item.id));
      }
      bumpDataRevision();
    } finally {
      setDeletingId(null);
    }
  };

  const severities = ['All', 'High', 'Medium', 'Low', 'Unknown', 'No detection'];

  return (
    <div className="space-y-6">
      {errorMsg && <p role="alert" className="rounded bg-red-50 text-red-700 p-3 text-sm">{errorMsg}</p>}
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-slate-200 pb-4">
        <div>
          <h2 className="font-display text-2xl font-bold tracking-tight text-slate-900">
            Saved History
          </h2>
          <p className="text-sm text-slate-600 mt-1">
            Browse all saved road photos and videos, and reopen comparisons. Saved records are read-only.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={() => navigate('/image-analysis')}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50 transition-colors cursor-pointer whitespace-nowrap"
          >
            <Camera className="h-4 w-4 text-slate-600" />
            <span>New Image</span>
          </button>
          <button
            type="button"
            onClick={() => navigate('/video-analysis')}
            className="inline-flex items-center gap-2 rounded-lg bg-amber-500 px-3.5 py-2 text-sm font-semibold text-slate-950 hover:bg-amber-400 transition-colors cursor-pointer whitespace-nowrap"
          >
            <Film className="h-4 w-4" />
            <span>New Video</span>
          </button>
        </div>
      </div>

      {/* Filters Bar */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-3.5">
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex items-center gap-1 rounded-lg bg-slate-100 p-1">
            {[
              { value: 'all', label: `All (${combinedItems.length})` },
              { value: 'image', label: `Images (${images.length})` },
              { value: 'video', label: `Videos (${videos.length})` },
            ].map((tab) => (
              <button
                key={tab.value}
                type="button"
                onClick={() => setTypeFilter(tab.value)}
                className={`rounded-md px-3 py-1 text-xs font-medium transition-colors cursor-pointer whitespace-nowrap ${
                  typeFilter === tab.value
                    ? 'bg-white text-slate-900 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="inline-flex items-center gap-1 rounded-lg bg-slate-100 p-1">
            {severities.map((sev) => (
              <button
                key={sev}
                type="button"
                onClick={() => setSeverityFilter(sev)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer whitespace-nowrap ${
                  severityFilter === sev
                    ? 'bg-white text-slate-900 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {sev}
              </button>
            ))}
          </div>
        </div>

        <div className="relative w-full lg:w-64">
          <Search
            className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2"
            aria-hidden="true"
          />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search filename or street..."
            className="w-full rounded-lg border border-slate-300 pl-8 pr-3 py-1.5 text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
          />
        </div>
      </div>

      {/* Saved Items Grid */}
      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
          {[1, 2, 3].map((n) => (
            <div key={n} className="h-72 rounded-xl border border-slate-200 bg-white animate-pulse" />
          ))}
        </div>
      ) : filteredItems.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-12 text-center">
          <Camera className="h-8 w-8 mx-auto text-slate-400 mb-2" />
          <h3 className="text-sm font-semibold text-slate-900">No saved items found</h3>
          <p className="text-xs text-slate-500 mt-1">
            {combinedItems.length === 0
              ? 'Analyze a road photo or video to save it here.'
              : 'Try clearing your search or changing the filter.'}
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
          {filteredItems.map((item) => (
            <article
              key={`${item.type}-${item.id}`}
              className="rounded-xl border border-slate-200 bg-white overflow-hidden flex flex-col"
            >
              <button
                type="button"
                onClick={() => handleOpenCompare(item)}
                className="relative block w-full aspect-[16/10] bg-slate-100 overflow-hidden cursor-pointer text-left"
              >
                {item.thumbnailUrl ? (
                  <img
                    src={item.thumbnailUrl}
                    alt={item.filename}
                    referrerPolicy="no-referrer"
                    className="w-full h-full object-cover hover:scale-[1.02] transition-transform duration-200"
                  />
                ) : (
                  <div className="w-full h-full flex items-center justify-center text-slate-400">
                    {item.type === 'video' ? <Film className="h-8 w-8" /> : <Camera className="h-8 w-8" />}
                  </div>
                )}
              </button>

              <div className="p-4 flex-1 flex flex-col justify-between gap-3">
                <div>
                  <div className="flex items-center justify-between gap-2 text-xs text-slate-500 mb-1">
                    <span className="inline-flex items-center gap-1 font-medium text-slate-700">
                      {item.type === 'video' ? (
                        <Film className="h-3.5 w-3.5" aria-hidden="true" />
                      ) : (
                        <Camera className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                      <span>{item.type === 'video' ? 'Video' : 'Image'}</span>
                    </span>
                    <span className="tabular-nums">
                      {new Date(item.createdAt).toLocaleDateString()}
                    </span>
                  </div>

                  <h3 className="font-display text-sm font-semibold text-slate-900 truncate">
                    {item.filename}
                  </h3>

                  <div className="mt-1 text-xs text-slate-500 truncate">
                    {item.roadName} · {item.gpsMode === 'real' ? 'Real GPS' : 'Simulated'}
                  </div>

                  {typeof item.latitude === 'number' && typeof item.longitude === 'number' && (
                    <div className="mt-0.5 text-[11px] font-mono text-slate-400 tabular-nums">
                      {item.latitude.toFixed(5)}, {item.longitude.toFixed(5)}
                    </div>
                  )}

                  <div className="mt-3 flex items-center justify-between text-xs border-t border-slate-100 pt-2.5">
                    <span className="text-slate-700 tabular-nums">
                      <strong className="font-semibold text-slate-900">{item.damageCount}</strong>{' '}
                      {item.damageCount === 1 ? 'damage' : 'damages'} · {item.subtitle}
                    </span>
                    <SeverityText severity={item.severity} score={item.severityScore} />
                  </div>
                </div>

                <div className="flex items-center justify-between gap-2 pt-1">
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => handleOpenCompare(item)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 transition-colors cursor-pointer whitespace-nowrap"
                    >
                      <Columns2 className="h-3.5 w-3.5" />
                      <span>Compare</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => navigate('/map')}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 transition-colors cursor-pointer whitespace-nowrap"
                    >
                      <MapPin className="h-3.5 w-3.5" />
                      <span>Map</span>
                    </button>
                  </div>


                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
