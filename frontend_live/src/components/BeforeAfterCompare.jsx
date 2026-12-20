import { useState, useEffect } from 'react';
import { Columns2, ImageOff, SlidersHorizontal } from 'lucide-react';
import { classColorHex } from '../data/seedData';

function AnnotatedFrame({
  imageUrl,
  alt,
  detections = [],
  showBoxes = false,
  selectedDetectionId = null,
  onSelectDetection,
  aspectClassName = 'aspect-[4/3]',
}) {
  const [hasError, setHasError] = useState(false);
  useEffect(()=>setHasError(false),[imageUrl]);

  if (hasError || !imageUrl) {
    return (
      <div
        className={`relative w-full ${aspectClassName} rounded-lg bg-slate-900 flex flex-col items-center justify-center text-slate-400 border border-slate-800`}
      >
        <ImageOff className="h-7 w-7 mb-2 text-slate-500" aria-hidden="true" />
        <p className="text-sm font-medium text-slate-300">Image unavailable</p>
      </div>
    );
  }

  return (
    <div
      className={`relative w-full ${aspectClassName} overflow-hidden rounded-lg bg-slate-950 border border-slate-200 select-none`}
    >
      <img
        src={imageUrl}
        alt={alt}
        referrerPolicy="no-referrer"
        onError={() => setHasError(true)}
        className="h-full w-full object-contain block"
      />

      {showBoxes &&
        detections.filter(det=>det.bbox).map((det) => {
          const left = `${Math.max(0, det.bbox.x1 * 100)}%`;
          const top = `${Math.max(0, det.bbox.y1 * 100)}%`;
          const width = `${Math.max(4, (det.bbox.x2 - det.bbox.x1) * 100)}%`;
          const height = `${Math.max(4, (det.bbox.y2 - det.bbox.y1) * 100)}%`;
          const color = classColorHex(det.class_code);
          const isSelected = selectedDetectionId === det.id;

          return (
            <button
              key={det.id}
              type="button"
              onClick={() => onSelectDetection?.(isSelected ? null : det.id)}
              title={`${det.class_name} (${Math.round(det.confidence * 100)}%)`}
              className="absolute text-left transition-opacity focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white cursor-pointer"
              style={{
                left,
                top,
                width,
                height,
                border: `${isSelected ? 3 : 2}px solid ${color}`,
                backgroundColor: isSelected ? `${color}30` : `${color}16`,
              }}
            >
              <span
                className="inline-flex items-center gap-1 px-1.5 py-0.5 text-[11px] font-medium text-white leading-none whitespace-nowrap"
                style={{ backgroundColor: color }}
              >
                <span>{det.class_name}</span>
                <span className="font-mono tabular-nums">{Math.round(det.confidence * 100)}%</span>
              </span>
            </button>
          );
        })}
    </div>
  );
}

/**
 * Shows Original vs After Analysis either side-by-side or with a draggable divider slider.
 */
export function BeforeAfterCompare({
  originalUrl,
  analyzedUrl,
  alt = 'Road photo',
  detections = [],
  selectedDetectionId = null,
  onSelectDetection,
  hasAnalysis = false,
  leftLabel = 'Original',
  rightLabel = 'After Analysis',
  emptyRightText = 'Click Analyze to see detected damage boxes here.',
  aspectClassName = 'aspect-[4/3]',
}) {
  const [viewMode, setViewMode] = useState('side'); // 'side' | 'slider'
  const [sliderPos, setSliderPos] = useState(50);

  const rightImgUrl = analyzedUrl || originalUrl;
  const usesExternalAnnotatedImage = Boolean(analyzedUrl && analyzedUrl !== originalUrl);

  return (
    <div className="space-y-3">
      {/* Simple Mode Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-xs font-medium text-slate-500">
          {viewMode === 'side'
            ? 'Comparing original and analyzed view side by side'
            : 'Drag the slider left or right to compare'}
        </div>
        <div className="inline-flex items-center gap-1 rounded-lg bg-slate-100 p-1">
          <button
            type="button"
            onClick={() => setViewMode('side')}
            className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer whitespace-nowrap ${
              viewMode === 'side'
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Columns2 className="h-3.5 w-3.5" />
            <span>Side by Side</span>
          </button>
          <button
            type="button"
            onClick={() => setViewMode('slider')}
            disabled={!hasAnalysis}
            className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer whitespace-nowrap disabled:opacity-40 disabled:cursor-not-allowed ${
              viewMode === 'slider'
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            <span>Drag Slider</span>
          </button>
        </div>
      </div>

      {viewMode === 'side' ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-800">{leftLabel}</span>
              <span className="text-slate-500">No boxes</span>
            </div>
            <AnnotatedFrame
              imageUrl={originalUrl}
              alt={`${alt} - ${leftLabel}`}
              showBoxes={false}
              aspectClassName={aspectClassName}
            />
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-900">{rightLabel}</span>
              <span className="text-amber-700 font-medium tabular-nums">
                {hasAnalysis
                  ? `${detections.length} ${detections.length === 1 ? 'damage' : 'damages'} found`
                  : 'Waiting'}
              </span>
            </div>
            {hasAnalysis ? (
              <AnnotatedFrame
                imageUrl={rightImgUrl}
                alt={`${alt} - ${rightLabel}`}
                detections={usesExternalAnnotatedImage ? [] : detections}
                showBoxes={!usesExternalAnnotatedImage}
                selectedDetectionId={selectedDetectionId}
                onSelectDetection={onSelectDetection}
                aspectClassName={aspectClassName}
              />
            ) : (
              <div
                className={`w-full ${aspectClassName} rounded-lg border border-dashed border-slate-300 bg-slate-50 flex flex-col items-center justify-center px-6 text-center`}
              >
                <p className="text-sm font-medium text-slate-700">Not analyzed yet</p>
                <p className="text-xs text-slate-500 mt-1">{emptyRightText}</p>
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="space-y-2">
          <div
            className={`relative w-full ${aspectClassName} overflow-hidden rounded-lg bg-slate-950 border border-slate-200 select-none`}
          >
            {/* Full Background: After Analysis */}
            <img
              src={rightImgUrl}
              alt={`${alt} - ${rightLabel}`}
              referrerPolicy="no-referrer"
              className="absolute inset-0 h-full w-full object-contain block"
            />
            {!usesExternalAnnotatedImage &&
              detections.filter(det=>det.bbox).map((det) => {
                const left = `${Math.max(0, det.bbox.x1 * 100)}%`;
                const top = `${Math.max(0, det.bbox.y1 * 100)}%`;
                const width = `${Math.max(4, (det.bbox.x2 - det.bbox.x1) * 100)}%`;
                const height = `${Math.max(4, (det.bbox.y2 - det.bbox.y1) * 100)}%`;
                const color = classColorHex(det.class_code);
                return (
                  <div
                    key={det.id}
                    className="absolute pointer-events-none"
                    style={{
                      left,
                      top,
                      width,
                      height,
                      border: `2px solid ${color}`,
                      backgroundColor: `${color}16`,
                    }}
                  >
                    <span
                      className="inline-flex items-center gap-1 px-1.5 py-0.5 text-[11px] font-medium text-white leading-none whitespace-nowrap"
                      style={{ backgroundColor: color }}
                    >
                      <span>{det.class_name}</span>
                      <span className="font-mono tabular-nums">
                        {Math.round(det.confidence * 100)}%
                      </span>
                    </span>
                  </div>
                );
              })}

            {/* Clipped Foreground: Original */}
            <div
              className="absolute inset-0 overflow-hidden pointer-events-none"
              style={{ clipPath: `inset(0 ${100 - sliderPos}% 0 0)` }}
            >
              <img
                src={originalUrl}
                alt={`${alt} - ${leftLabel}`}
                referrerPolicy="no-referrer"
                className="h-full w-full object-contain block"
              />
            </div>

            {/* Corner Labels */}
            <div className="pointer-events-none absolute top-3 left-3 rounded bg-slate-900/80 px-2 py-1 text-xs font-medium text-white">
              {leftLabel}
            </div>
            <div className="pointer-events-none absolute top-3 right-3 rounded bg-amber-500 px-2 py-1 text-xs font-semibold text-slate-950">
              {rightLabel}
            </div>

            {/* Divider Line & Handle */}
            <div
              className="pointer-events-none absolute top-0 bottom-0 w-0.5 bg-white shadow"
              style={{ left: `${sliderPos}%` }}
            >
              <div className="absolute top-1/2 -translate-y-1/2 -translate-x-1/2 h-9 w-9 rounded-full bg-white text-slate-900 border border-slate-300 shadow-md flex items-center justify-center text-xs font-bold">
                ↔
              </div>
            </div>

            {/* Accessible Invisible Range Control */}
            <input
              type="range"
              min={0}
              max={100}
              value={sliderPos}
              onChange={(e) => setSliderPos(Number(e.target.value))}
              aria-label="Compare original and analyzed image"
              className="absolute inset-0 h-full w-full opacity-0 cursor-ew-resize"
            />
          </div>
        </div>
      )}
    </div>
  );
}
