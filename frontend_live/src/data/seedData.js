export const SAMPLE_ROAD_IMAGES = {
  pothole: '/src/assets/images/road_pothole_asphalt_1797353042620.jpg',
  alligator: '/src/assets/images/road_alligator_cracking_1797353043253.jpg',
  longitudinal: '/src/assets/images/road_longitudinal_crack_1797353043743.jpg',
  highwayFrame: '/src/assets/images/road_highway_frame_1797353045346.jpg',
};

export function classColorHex(code) {
  switch (code) {
    case 'D40':
      return '#DC2626';
    case 'D20':
      return '#EA580C';
    case 'D10':
      return '#D97706';
    case 'D00':
      return '#2563EB';
    case 'D43':
      return '#0D9488';
    case 'D44':
      return '#4F46E5';
    default:
      return '#475569';
  }
}

export function severityColorHex(severity) {
  switch (severity) {
    case 'High':
      return '#EA580C';
    case 'Medium':
      return '#D97706';
    case 'Low':
      return '#16A34A';
    default: return '#64748B';
  }
}
