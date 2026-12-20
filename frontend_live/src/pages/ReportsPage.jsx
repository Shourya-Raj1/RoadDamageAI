import { useEffect, useState } from 'react';
import {
  Download,
  FileJson,
  FilePlus2,
  FileSpreadsheet,
  Printer,
} from 'lucide-react';
import { SeverityText } from '../components/SeverityText';
import { useRoadDamage } from '../context/RoadDamageContext';
import { fetchReports, generateReport } from '../services/roadDamageService';

export function ReportsPage() {
  const { gpsMode, dataRevision, bumpDataRevision } = useRoadDamage();
  const [errorMsg, setErrorMsg] = useState(null);
  const [reports, setReports] = useState([]);
  const [activeReport, setActiveReport] = useState(null);

  const [title, setTitle] = useState('Weekly Arterial Distress Audit');
  const [corridor, setCorridor] = useState('All inspections');
  const [severityFilter, setSeverityFilter] = useState('All');
  const [notes, setNotes] = useState(
    'Experimental estimates from YOLO26s. GPS provenance is recorded; physical damage locations are not independently verified.'
  );
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    let active = true;
    async function load() {
      setErrorMsg(null);setReports([]);setActiveReport(null);
      const list = await fetchReports().catch(err=>{if(active)setErrorMsg(err.message);return [];});
      if (!active) return;
      setReports(list);
      if (list[0]) setActiveReport(list[0]);
    }
    void load();
    return () => {
      active = false;
    };
  }, [dataRevision, gpsMode]);

  const handleGenerate = async (e) => {
    e.preventDefault();
    setCreating(true);
    try {
      const created = await generateReport({
        title,
        corridor,
        gpsMode,
        severityFilter,
        notes,
      });
      setReports((prev) => [created, ...prev]);
      setActiveReport(created);
      bumpDataRevision();
    } catch (err){setErrorMsg(err.message);} finally {
      setCreating(false);
    }
  };

  const handleDownloadCsv = (report) => {
    const header = [
      'ID',
      'Inspection',
      'Class Code',
      'Damage Type',
      'Severity',
      'Severity Score',
      'Confidence',
      'Latitude',
      'Longitude',
      'GPS Mode',
      'Detected At',
    ].join(',');

    const rows = report.items.map((item) =>
      [
        item.id,
        `"${item.road_name.replace(/"/g, '""')}"`,
        item.primary_class,
        `"${item.class_name}"`,
        item.severity,
        item.severity_score,
        item.confidence,
        item.latitude,
        item.longitude,
        item.gps_mode,
        item.detected_at,
      ].join(',')
    );

    const csv = [header, ...rows].join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${report.id}_road_damage_report.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDownloadJson = (report) => {
    const blob = new Blob([JSON.stringify(report, null, 2)], {
      type: 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${report.id}_road_damage_report.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      {errorMsg && <p role="alert" className="rounded bg-red-50 text-red-700 p-3 text-sm">{errorMsg}</p>}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-slate-200 pb-5 no-print">
        <div>
          <h2 className="font-display text-2xl font-bold tracking-tight text-slate-900">
            Reports
          </h2>
          <p className="text-sm text-slate-600 mt-1">
            Create a simple summary report and download it as CSV, JSON, or PDF.
          </p>
        </div>

        {activeReport && (
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => handleDownloadCsv(activeReport)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-800 hover:bg-slate-50 cursor-pointer whitespace-nowrap"
            >
              <FileSpreadsheet className="h-3.5 w-3.5 text-slate-600" />
              <span>Export CSV</span>
            </button>
            <button
              type="button"
              onClick={() => handleDownloadJson(activeReport)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-800 hover:bg-slate-50 cursor-pointer whitespace-nowrap"
            >
              <FileJson className="h-3.5 w-3.5 text-slate-600" />
              <span>Export JSON</span>
            </button>
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800 cursor-pointer whitespace-nowrap"
            >
              <Printer className="h-3.5 w-3.5" />
              <span>Print / PDF</span>
            </button>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        <section className="xl:col-span-4 space-y-5 no-print">
          <form
            onSubmit={handleGenerate}
            className="rounded-xl border border-slate-200 bg-white p-5 space-y-4"
          >
            <h3 className="font-display text-sm font-semibold text-slate-900">
              Create New Report
            </h3>

            <div>
              <label htmlFor="report-title" className="block text-xs text-slate-600 mb-1">
                Report Title
              </label>
              <input
                id="report-title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                required
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="report-corridor" className="block text-xs text-slate-600 mb-1">
                Corridor / Jurisdiction
              </label>
              <input
                id="report-corridor"
                type="text"
                value={corridor}
                onChange={(e) => setCorridor(e.target.value)}
                required
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="report-severity" className="block text-xs text-slate-600 mb-1">
                Include Severity Scope
              </label>
              <select
                id="report-severity"
                value={severityFilter}
                onChange={(e) => setSeverityFilter(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              >
                <option value="All">All Severity Tiers</option>
                
                <option value="High">High Only</option>
                <option value="Medium">Medium Only</option>
                <option value="Low">Low Only</option>
              </select>
            </div>

            <div>
              <label htmlFor="report-notes" className="block text-xs text-slate-600 mb-1">
                Engineer Remarks
              </label>
              <textarea
                id="report-notes"
                rows={3}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={creating}
              className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-amber-500 px-4 py-2.5 text-sm font-semibold text-slate-950 hover:bg-amber-400 disabled:opacity-60 transition-colors cursor-pointer"
            >
              <FilePlus2 className="h-4 w-4" />
              <span>{creating ? 'Compiling Report...' : 'Generate Report'}</span>
            </button>
          </form>

          <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-800">
                Saved Reports
              </span>
              <span className="text-xs font-mono text-slate-500 tabular-nums">
                {reports.length}
              </span>
            </div>
            <div className="divide-y divide-slate-100 max-h-[340px] overflow-y-auto">
              {reports.map((rep) => {
                const selected = activeReport?.id === rep.id;
                return (
                  <button
                    key={rep.id}
                    type="button"
                    onClick={() => setActiveReport(rep)}
                    className={`w-full text-left px-4 py-3 transition-colors cursor-pointer ${
                      selected ? 'bg-amber-50/70' : 'hover:bg-slate-50'
                    }`}
                  >
                    <div className="text-sm font-medium text-slate-900 truncate">
                      {rep.title}
                    </div>
                    <div className="text-xs text-slate-500 mt-0.5 flex items-center justify-between">
                      <span className="truncate">{rep.corridor}</span>
                      <span className="font-mono tabular-nums shrink-0 ml-2">
                        {rep.total_damages} hits
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        </section>

        <section className="xl:col-span-8 rounded-xl border border-slate-200 bg-white p-6 sm:p-8 space-y-6">
          {activeReport ? (
            <>
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4 border-b border-slate-200 pb-5">
                <div>
                  <div className="text-xs font-mono text-slate-500">
                    {activeReport.id} · {activeReport.status} ·{' '}
                    {new Date(activeReport.generated_at).toLocaleDateString()}
                  </div>
                  <h3 className="font-display text-xl font-bold text-slate-900 mt-1">
                    {activeReport.title}
                  </h3>
                  <p className="text-sm text-slate-600 mt-0.5">
                    Report label: {activeReport.corridor} · GPS Source:{' '}
                    {activeReport.gps_mode === 'real' ? 'Real Device GPS' : 'Simulated GPS'}
                  </p>
                </div>

                <div className="no-print shrink-0">
                  <button
                    type="button"
                    onClick={() => handleDownloadCsv(activeReport)}
                    className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700 hover:text-slate-950 underline underline-offset-2 cursor-pointer"
                  >
                    <Download className="h-3.5 w-3.5" />
                    <span>Download CSV</span>
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 border-b border-slate-200 pb-5">
                <div>
                  <div className="text-xs text-slate-500">Inspections with matching detections</div>
                  <div className="font-display text-2xl font-bold text-slate-900 tabular-nums mt-1">
                    {activeReport.total_inspections}
                  </div>
                </div>
                <div>
                  <div className="text-xs text-slate-500">Total Damages</div>
                  <div className="font-display text-2xl font-bold text-slate-900 tabular-nums mt-1">
                    {activeReport.total_damages}
                  </div>
                </div>
                <div>
                  <div className="text-xs text-slate-500">High severity</div>
                  <div className="font-display text-2xl font-bold text-red-700 tabular-nums mt-1">
                    {activeReport.high_count}
                  </div>
                </div>
                <div>
                  <div className="text-xs text-slate-500">Mean Severity</div>
                  <div className="font-display text-2xl font-bold text-slate-900 tabular-nums mt-1">
                    {activeReport.avg_severity_score ?? '—'}/100
                  </div>
                </div>
              </div>

              <div>
                <h4 className="text-xs font-semibold text-slate-700 mb-1.5">
                  Inspection Notes
                </h4>
                <p className="text-sm text-slate-700 leading-relaxed">
                  {activeReport.notes}
                </p>
              </div>

              <div>
                <h4 className="text-xs font-semibold text-slate-700 mb-3">
                  Damage List
                </h4>
                <div className="overflow-x-auto border border-slate-200 rounded-lg">
                  <table className="w-full text-left border-collapse text-xs sm:text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 bg-slate-50 text-xs font-medium text-slate-500">
                        <th className="py-2.5 px-4">Street / Sector</th>
                        <th className="py-2.5 px-3">Class</th>
                        <th className="py-2.5 px-3">Coordinates</th>
                        <th className="py-2.5 px-3 text-right">Conf</th>
                        <th className="py-2.5 px-4 text-right">Severity</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {activeReport.items.map((item) => (
                        <tr key={item.id}>
                          <td className="py-2.5 px-4 font-medium text-slate-900">
                            {item.road_name}
                          </td>
                          <td className="py-2.5 px-3 text-slate-700">
                            <span className="font-mono text-xs">{item.primary_class}</span> ·{' '}
                            {item.class_name}
                          </td>
                          <td className="py-2.5 px-3 font-mono text-xs text-slate-500 tabular-nums">
                            {item.latitude?.toFixed(5) ?? '—'}, {item.longitude?.toFixed(5) ?? '—'}
                          </td>
                          <td className="py-2.5 px-3 text-right font-mono tabular-nums text-slate-700">
                            {Math.round(item.confidence * 100)}%
                          </td>
                          <td className="py-2.5 px-4 text-right">
                            <SeverityText
                              severity={item.severity}
                              score={item.severity_score}
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          ) : (
            <div className="py-16 text-center text-sm text-slate-500">
              Select or generate a report to preview its contents.
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
