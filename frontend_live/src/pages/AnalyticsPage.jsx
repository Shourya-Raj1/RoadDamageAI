import { useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { SeverityText } from '../components/SeverityText';
import { useRoadDamage } from '../context/RoadDamageContext';
import { classColorHex, severityColorHex } from '../data/seedData';
import { fetchAnalyticsSummary } from '../services/roadDamageService';

export function AnalyticsPage() {
  const { gpsMode, dataRevision } = useRoadDamage();
  const [errorMsg, setErrorMsg] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true); setErrorMsg(null); setAnalytics(null);
      try {
        const res = await fetchAnalyticsSummary();
        if (active) setAnalytics(res);
      } catch(err){if(active)setErrorMsg(err.message);} finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [dataRevision, gpsMode]);

  const conditionToSeverity = cond => cond;

  return (
    <div className="space-y-6">
      {errorMsg && <p role="alert" className="rounded bg-red-50 text-red-700 p-3 text-sm">{errorMsg}</p>}
      <div className="border-b border-slate-200 pb-5">
        <h2 className="font-display text-2xl font-bold tracking-tight text-slate-900">
          Analytics
        </h2>
        <p className="text-sm text-slate-600 mt-1">
          Simple charts showing daily road damage, severity levels, and damage types.
        </p>
      </div>

      {loading || !analytics ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="h-72 rounded-xl border border-slate-200 bg-white animate-pulse" />
          <div className="h-72 rounded-xl border border-slate-200 bg-white animate-pulse" />
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <section className="lg:col-span-8 rounded-xl border border-slate-200 bg-white p-6">
              <div className="mb-4">
                <h3 className="font-display text-base font-semibold text-slate-900">
                  Daily Damage Count
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Number of damages found each day vs average severity
                </p>
              </div>
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height={280}>
                  <AreaChart
                    data={analytics.timeline}
                    margin={{ top: 10, right: 12, left: -16, bottom: 4 }}
                  >
                    <defs>
                      <linearGradient id="damageFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#d97706" stopOpacity={0.25} />
                        <stop offset="95%" stopColor="#d97706" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis
                      dataKey="date"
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
                      contentStyle={{
                        borderRadius: '8px',
                        border: '1px solid #e2e8f0',
                        fontSize: '12px',
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="damages"
                      name="Total Damages"
                      stroke="#d97706"
                      strokeWidth={2}
                      fill="url(#damageFill)"
                    />
                    <Area
                      type="monotone"
                      dataKey="avg_severity"
                      name="Avg Severity Score"
                      stroke="#0f172a"
                      strokeWidth={2}
                      fill="transparent"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </section>

            <section className="lg:col-span-4 rounded-xl border border-slate-200 bg-white p-6 flex flex-col justify-between">
              <div>
                <h3 className="font-display text-base font-semibold text-slate-900">
                  Severity Breakdown
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  How serious the detected damages are
                </p>
              </div>

              <div className="h-52 w-full">
                <ResponsiveContainer width="100%" height={208}>
                  <PieChart>
                    <Pie
                      data={analytics.severity_breakdown}
                      dataKey="count"
                      nameKey="severity"
                      innerRadius={52}
                      outerRadius={78}
                      paddingAngle={3}
                    >
                      {analytics.severity_breakdown.map((entry) => (
                        <Cell
                          key={entry.severity}
                          fill={severityColorHex(entry.severity)}
                        />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{
                        borderRadius: '8px',
                        border: '1px solid #e2e8f0',
                        fontSize: '12px',
                      }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>

              <div className="space-y-2 border-t border-slate-100 pt-3">
                {analytics.severity_breakdown.map((row) => (
                  <div
                    key={row.severity}
                    className="flex items-center justify-between text-xs"
                  >
                    <SeverityText severity={row.severity} />
                    <span className="font-mono tabular-nums text-slate-700">
                      {row.count} ({row.percentage}%)
                    </span>
                  </div>
                ))}
              </div>
            </section>
          </div>

          <section className="rounded-xl border border-slate-200 bg-white p-6">
            <div className="mb-4">
              <h3 className="font-display text-base font-semibold text-slate-900">
                Damage by Type
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Total count and average severity for each type
              </p>
            </div>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height={256}>
                <BarChart
                  data={analytics.class_breakdown}
                  margin={{ top: 8, right: 16, left: -16, bottom: 4 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis
                    dataKey="name"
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
                    contentStyle={{
                      borderRadius: '8px',
                      border: '1px solid #e2e8f0',
                      fontSize: '12px',
                    }}
                  />
                  <Bar dataKey="count" name="Detections" radius={[6, 6, 0, 0]} maxBarSize={36}>
                    {analytics.class_breakdown.map((entry) => (
                      <Cell key={entry.code} fill={classColorHex(entry.code)} />
                    ))}
                  </Bar>
                  <Bar
                    dataKey="avg_severity"
                    name="Mean Severity"
                    fill="#94a3b8"
                    radius={[6, 6, 0, 0]}
                    maxBarSize={36}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200">
              <h3 className="font-display text-base font-semibold text-slate-900">
                Inspection Summary
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Estimated severity by saved inspection
              </p>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50/70 text-xs font-medium text-slate-500">
                    <th className="py-2.5 px-6">Inspection</th>
                    <th className="py-2.5 px-4 text-right">Media</th>
                    <th className="py-2.5 px-4 text-right">Damages</th>
                    <th className="py-2.5 px-4 text-right">Potholes</th>
                    <th className="py-2.5 px-4 text-right">Cracks</th>
                    <th className="py-2.5 px-4 text-right">Severity Score</th>
                    <th className="py-2.5 px-6 text-right">Rating</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-sm">
                  {analytics.corridors.map((c) => (
                    <tr key={c.corridor} className="hover:bg-slate-50/80 transition-colors">
                      <td className="py-3 px-6 font-medium text-slate-900">
                        {c.corridor}
                      </td>
                      <td className="py-3 px-4 text-right font-mono tabular-nums text-slate-700">
                        {c.segments_scanned}
                      </td>
                      <td className="py-3 px-4 text-right font-mono tabular-nums text-slate-900 font-medium">
                        {c.damage_count}
                      </td>
                      <td className="py-3 px-4 text-right font-mono tabular-nums text-slate-700">
                        {c.potholes}
                      </td>
                      <td className="py-3 px-4 text-right font-mono tabular-nums text-slate-700">
                        {c.cracks}
                      </td>
                      <td className="py-3 px-4 text-right font-mono tabular-nums text-slate-800">
                        {c.avg_severity_score ?? '—'}/100
                      </td>
                      <td className="py-3 px-6 text-right">
                        <SeverityText severity={conditionToSeverity(c.condition_label)} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
