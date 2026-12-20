import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Camera,
  FileText,
  Film,
  MapPin,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { SeverityText } from '../components/SeverityText';
import { useRoadDamage } from '../context/RoadDamageContext';
import { classColorHex } from '../data/seedData';
import {
  fetchAnalyticsSummary,
  fetchImageInspections,
  fetchMapPoints,
} from '../services/roadDamageService';

export function DashboardPage() {
  const navigate = useNavigate();
  const { dataRevision, gpsMode, backendHealth, setIsSettingsOpen } = useRoadDamage();
  const [errorMsg, setErrorMsg] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [recentImages, setRecentImages] = useState([]);
  const [mapPoints, setMapPoints] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true); setErrorMsg(null); setAnalytics(null);setRecentImages([]);setMapPoints([]);
      try {
        const [a, imgs, pts] = await Promise.all([
          fetchAnalyticsSummary(),
          fetchImageInspections(),
          fetchMapPoints(),
        ]);
        if (!active) return;
        setAnalytics(a);
        setRecentImages(imgs.slice(0, 4));
        setMapPoints(pts);
      } catch(err){if(active)setErrorMsg(err.message);} finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [dataRevision, gpsMode]);

  const priorityHotspots = [...mapPoints]
    .sort((a, b) => b.severity_score - a.severity_score)
    .slice(0, 5);

  return (
    <div className="space-y-6">
      {errorMsg && <p role="alert" className="rounded bg-red-50 text-red-700 p-3 text-sm">{errorMsg}</p>}
      <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 border-b border-slate-200 pb-5">
        <div>
          <h2 className="font-display text-2xl font-bold tracking-tight text-slate-900">
            Dashboard
          </h2>
          <p className="text-sm text-slate-600 mt-1">
            Upload a road photo or video to detect damage, check severity, and map locations.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => navigate('/image-analysis')}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <Camera className="h-4 w-4 text-slate-600" />
            <span>Analyze Image</span>
          </button>
          <button
            type="button"
            onClick={() => navigate('/video-analysis')}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <Film className="h-4 w-4 text-slate-600" />
            <span>Analyze Video</span>
          </button>
          <button
            type="button"
            onClick={() => navigate('/reports')}
            className="inline-flex items-center gap-2 rounded-lg bg-amber-500 px-3.5 py-2 text-sm font-semibold text-slate-950 hover:bg-amber-400 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <FileText className="h-4 w-4" />
            <span>Make Report</span>
          </button>
        </div>
      </div>

      <section aria-label="Key metrics" className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="text-xs font-medium text-slate-500">Total Damages</div>
          <div className="mt-2 flex items-baseline justify-between">
            <span className="font-display text-3xl font-bold text-slate-900 tabular-nums">
              {loading ? '—' : analytics?.total_damages ?? 0}
            </span>
            <span className="text-xs text-slate-500 tabular-nums">
              {analytics?.total_inspections ?? 0} checks
            </span>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="text-xs font-medium text-slate-500">High severity detections</div>
          <div className="mt-2 flex items-baseline justify-between">
            <span className="font-display text-3xl font-bold text-red-700 tabular-nums">
              {loading ? '—' : analytics?.high_hotspots ?? 0}
            </span>
            <Link
              to="/map"
              className="text-xs font-medium text-slate-700 hover:text-slate-900 underline underline-offset-2 whitespace-nowrap"
            >
              Show on map
            </Link>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="text-xs font-medium text-slate-500">Mean estimated severity</div>
          <div className="mt-2 flex items-baseline justify-between">
            <span className="font-display text-3xl font-bold text-slate-900 tabular-nums">
              {loading ? '—' : analytics?.mean_severity == null ? '—' : `${analytics.mean_severity}/100`}
            </span>
            <span className="text-xs text-slate-500 font-mono tabular-nums">
              {analytics?.avg_confidence != null ? `${Math.round(analytics.avg_confidence * 100)}% avg confidence` : '—'}
            </span>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="text-xs font-medium text-slate-500">Mean image inference time</div>
          <div className="mt-2 flex items-baseline justify-between">
            <span className="font-display text-3xl font-bold text-slate-900 tabular-nums font-mono">
              {loading ? '—' : analytics?.avg_inference_ms == null ? '—' : `${analytics.avg_inference_ms} ms`}
            </span>
            <button
              type="button"
              onClick={() => setIsSettingsOpen(true)}
              className="text-xs font-medium text-slate-600 hover:text-slate-900 underline underline-offset-2 cursor-pointer whitespace-nowrap"
            >
              {backendHealth.connected ? 'Backend On' : 'API Settings'}
            </button>
          </div>
        </div>
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
        <section className="lg:col-span-7 rounded-xl border border-slate-200 bg-white p-6 flex flex-col">
          <div className="flex items-center justify-between gap-4 mb-4">
            <div>
              <h3 className="font-display text-base font-semibold text-slate-900">
                Damage Types Found
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                How many of each road damage type were detected
              </p>
            </div>
            <Link
              to="/analytics"
              className="inline-flex items-center gap-1 text-xs font-medium text-slate-700 hover:text-slate-950 whitespace-nowrap"
            >
              <span>Full Analytics</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="flex-1 min-h-[260px] w-full">
            {analytics && (
              <ResponsiveContainer width="100%" height={260}>
                <BarChart
                  data={analytics.class_breakdown}
                  margin={{ top: 8, right: 12, left: -16, bottom: 8 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis
                    dataKey="code"
                    tick={{ fill: '#475569', fontSize: 12 }}
                    axisLine={{ stroke: '#cbd5e1' }}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fill: '#475569', fontSize: 12 }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    cursor={{ fill: '#f8fafc' }}
                    contentStyle={{
                      borderRadius: '8px',
                      border: '1px solid #e2e8f0',
                      fontSize: '12px',
                    }}
                    formatter={(value) => [`${value} detections`, 'Count']}
                    labelFormatter={(label) => {
                      const found = analytics.class_breakdown.find((c) => c.code === label);
                      return found ? `${found.code} · ${found.name}` : String(label);
                    }}
                  />
                  <Bar dataKey="count" radius={[6, 6, 0, 0]} maxBarSize={44}>
                    {analytics.class_breakdown.map((entry) => (
                      <Cell key={entry.code} fill={classColorHex(entry.code)} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </section>

        <section className="lg:col-span-5 rounded-xl border border-slate-200 bg-white p-6 flex flex-col">
          <div className="flex items-center justify-between gap-4 mb-4">
            <div>
              <h3 className="font-display text-base font-semibold text-slate-900">
                Highest severity mapped detections
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Highest-risk road spots · GPS: {gpsMode === 'real' ? 'Real Device' : 'Simulated'}
              </p>
            </div>
            <Link
              to="/map"
              className="inline-flex items-center gap-1 text-xs font-medium text-slate-700 hover:text-slate-950 whitespace-nowrap"
            >
              <MapPin className="h-3.5 w-3.5" />
              <span>Open Map</span>
            </Link>
          </div>

          <div className="divide-y divide-slate-100 flex-1">
            {priorityHotspots.map((point) => (
              <div
                key={point.id}
                className="py-3 first:pt-1 last:pb-0 flex items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <div className="text-sm font-medium text-slate-900 truncate">
                    {point.road_name}
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5 flex items-center gap-1.5 truncate">
                    <span className="font-mono text-slate-700">{point.primary_class}</span>
                    <span aria-hidden="true">·</span>
                    <span>{point.class_name}</span>
                    <span aria-hidden="true">·</span>
                    <span className="font-mono tabular-nums">
                      {point.latitude.toFixed(4)}, {point.longitude.toFixed(4)}
                    </span>
                  </div>
                </div>
                <div className="shrink-0 text-right">
                  <SeverityText severity={point.severity} score={point.severity_score} />
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white overflow-hidden">
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200">
          <div>
            <h3 className="font-display text-base font-semibold text-slate-900">
              Recent Road Photos
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Click Compare to see original vs detected damage
            </p>
          </div>
          <Link
            to="/image-analysis"
            className="text-xs font-medium text-slate-700 hover:text-slate-950 underline underline-offset-2 whitespace-nowrap"
          >
            New Image Check
          </Link>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50/70 text-xs font-medium text-slate-500">
                <th className="py-2.5 px-6">Photo</th>
                <th className="py-2.5 px-4">Location</th>
                <th className="py-2.5 px-4">Found</th>
                <th className="py-2.5 px-4">Severity</th>
                <th className="py-2.5 px-4 text-right">Speed</th>
                <th className="py-2.5 px-6 text-right">View</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {recentImages.map((item) => (
                <tr key={item.id} className="hover:bg-slate-50/80 transition-colors">
                  <td className="py-3 px-6">
                    <div className="flex items-center gap-3">
                      <img
                        src={item.image_url}
                        alt={item.filename}
                        referrerPolicy="no-referrer"
                        className="h-10 w-14 rounded object-cover border border-slate-200 bg-slate-100 shrink-0"
                      />
                      <div className="min-w-0">
                        <div className="font-medium text-slate-900 truncate max-w-[220px]">
                          {item.filename}
                        </div>
                        <div className="text-xs text-slate-500 font-mono">
                          {item.id} · {item.gps.mode === 'real' ? 'Real GPS' : 'Simulated GPS'}
                        </div>
                      </div>
                    </div>
                  </td>
                  <td className="py-3 px-4">
                    <div className="text-slate-800">{item.gps.road_name || 'Survey Sector'}</div>
                    <div className="text-xs font-mono text-slate-500 tabular-nums">
                      {item.gps.latitude?.toFixed(5) ?? '—'}, {item.gps.longitude?.toFixed(5) ?? '—'}
                    </div>
                  </td>
                  <td className="py-3 px-4 font-mono tabular-nums text-slate-800">
                    {item.detections.length}
                  </td>
                  <td className="py-3 px-4">
                    <SeverityText
                      severity={item.overall_severity}
                      score={item.severity_score}
                    />
                  </td>
                  <td className="py-3 px-4 text-right font-mono tabular-nums text-slate-600">
                    {item.inference_time_ms ?? '—'} ms
                  </td>
                  <td className="py-3 px-6 text-right">
                    <button
                      type="button"
                      onClick={() => navigate('/image-analysis', { state: { inspectionId: item.id } })}
                      className="text-xs font-medium text-slate-700 hover:text-slate-950 underline underline-offset-2 cursor-pointer whitespace-nowrap"
                    >
                      Compare
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
