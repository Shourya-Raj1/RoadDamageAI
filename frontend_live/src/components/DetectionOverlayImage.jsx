import { useState, useEffect } from 'react';
import { ImageOff } from 'lucide-react';
import { classColorHex } from '../data/seedData';

export function DetectionOverlayImage({
  imageUrl,
  alt,
  detections,
  selectedDetectionId,
  onSelectDetection,
  showBoxes = true,
  aspectClassName = 'aspect-[4/3]',
}) {
  const [hasError, setHasError] = useState(false);
  useEffect(()=>setHasError(false),[imageUrl]);

  if (hasError || !imageUrl) {
    return (
      <div
        className={`relative w-full ${aspectClassName} rounded-lg bg-slate-900 flex flex-col items-center justify-center text-slate-400 border border-slate-800`}
      >
        <ImageOff className="h-8 w-8 mb-2 text-slate-500" aria-hidden="true" />
        <p className="text-sm font-medium text-slate-300">Road frame unavailable</p>
        <p className="text-xs text-slate-500 mt-0.5">{alt}</p>
      </div>
    );
  }

  return (
    <div
      className={`relative w-full ${aspectClassName} overflow-hidden rounded-lg bg-slate-950 border border-slate-800 select-none`}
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
              title={`${det.class_code} ${det.class_name} (${Math.round(det.confidence * 100)}%)`}
              className="absolute text-left transition-opacity focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white cursor-pointer"
              style={{
                left,
                top,
                width,
                height,
                border: `${isSelected ? 3 : 2}px solid ${color}`,
                backgroundColor: isSelected ? `${color}26` : `${color}12`,
              }}
            >
              <span
                className="inline-flex items-center gap-1.5 px-1.5 py-0.5 text-[11px] font-mono font-medium text-white leading-none whitespace-nowrap"
                style={{ backgroundColor: color }}
              >
                <span>{det.class_code}</span>
                <span className="tabular-nums">{Math.round(det.confidence * 100)}%</span>
              </span>
            </button>
          );
        })}
    </div>
  );
}
