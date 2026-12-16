export type DamageClass = 'D00' | 'D10' | 'D20' | 'D40';
export type SeverityLevel = 'rendah' | 'sedang' | 'berat';
export type TrafficLevel = 'rendah' | 'sedang' | 'tinggi';
export type PriorityTier = 'kritis' | 'tinggi' | 'sedang' | 'rendah';
export type ReportStatus =
  | 'pending_verification'
  | 'verified'
  | 'scheduled'
  | 'in_progress'
  | 'resolved'
  | 'rejected';
export type ConditionStatus = 'membaik' | 'stabil' | 'memburuk';

export interface HealthResponse {
  status: string;
  configured_mode: string;
  active_engine: string;
  model_path: string;
  model_exists: boolean;
  fallback_reason: string | null;
  database_ok: boolean;
  report_count: number;
}

export interface DetectionInput {
  damage_class: DamageClass;
  confidence: number;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

export interface DetectionOut extends DetectionInput {
  id: number;
  report_id: number;
  source: 'ai' | 'officer' | string;
  status: 'active' | 'rejected' | string;
}

export interface PriorityBreakdownOut {
  score: number;
  tier: PriorityTier;
  severity_factor: number;
  traffic_factor: number;
  age_factor: number;
  days_elapsed: number;
  ai_severity: SeverityLevel;
  effective_severity: SeverityLevel;
}

export interface DetectPreviewResponse {
  engine: string;
  inference_ms: number;
  image_width: number;
  image_height: number;
  detections: DetectionInput[];
  suggested_severity: SeverityLevel;
  preview_priority_score: number;
  preview_priority_tier: PriorityTier;
}

export interface InspectionOut {
  id: number;
  report_id: number;
  scheduled_date: string;
  completed_date: string | null;
  condition_status: ConditionStatus | null;
  followup_image_path: string | null;
  inspector_name: string | null;
  notes: string | null;
  is_overdue: boolean;
  report_tracking_code: string | null;
  report_address: string | null;
  report_status: string | null;
  report_priority_tier: string | null;
  report_priority_score: number | null;
}

export interface ReportSummaryOut {
  id: number;
  tracking_code: string;
  reporter_name: string | null;
  image_path: string;
  image_width: number;
  image_height: number;
  latitude: number;
  longitude: number;
  address: string;
  traffic_level: TrafficLevel;
  status: ReportStatus;
  ai_severity: SeverityLevel;
  verified_severity: SeverityLevel | null;
  priority_score: number;
  priority_tier: PriorityTier;
  next_inspection_date: string | null;
  created_at: string;
  verified_at: string | null;
  resolved_at: string | null;
  detection_count: number;
  damage_classes: DamageClass[];
  days_elapsed: number;
}

export interface ReportDetailOut {
  id: number;
  tracking_code: string;
  reporter_name: string | null;
  image_path: string;
  image_width: number;
  image_height: number;
  latitude: number;
  longitude: number;
  address: string;
  traffic_level: TrafficLevel;
  status: ReportStatus;
  ai_severity: SeverityLevel;
  verified_severity: SeverityLevel | null;
  priority_score: number;
  priority_tier: PriorityTier;
  officer_notes: string | null;
  next_inspection_date: string | null;
  created_at: string;
  verified_at: string | null;
  resolved_at: string | null;
  detections: DetectionOut[];
  inspections: InspectionOut[];
  priority_breakdown: PriorityBreakdownOut;
}

export interface ReportTrackOut {
  tracking_code: string;
  reporter_name: string | null;
  image_path: string;
  image_width: number;
  image_height: number;
  latitude: number;
  longitude: number;
  address: string;
  traffic_level: TrafficLevel;
  status: ReportStatus;
  ai_severity: SeverityLevel;
  verified_severity: SeverityLevel | null;
  priority_score: number;
  priority_tier: PriorityTier;
  officer_notes: string | null;
  next_inspection_date: string | null;
  created_at: string;
  verified_at: string | null;
  resolved_at: string | null;
  detections: DetectionOut[];
  inspections: InspectionOut[];
}

export interface ReportStatsOut {
  total_reports: number;
  active_reports: number;
  critical_count: number;
  pending_verification_count: number;
  overdue_inspections_count: number;
  by_tier: Record<string, number>;
  by_damage_class: Record<string, number>;
  by_status: Record<string, number>;
}

export interface ReportVerifyRequest {
  verified_severity?: SeverityLevel | null;
  clear_verified_severity?: boolean;
  traffic_level?: TrafficLevel;
  status?: ReportStatus;
  officer_notes?: string | null;
  next_inspection_date?: string | null;
  rejected_detection_ids?: number[];
  restored_detection_ids?: number[];
  deleted_detection_ids?: number[];
  added_detections?: DetectionInput[];
}

export interface PriorityConfigOut {
  id: number;
  weight_severity: number;
  weight_traffic: number;
  weight_age: number;
  age_cap_days: number;
  updated_at: string;
}

export interface PriorityConfigUpdate {
  weight_severity: number;
  weight_traffic: number;
  weight_age: number;
  age_cap_days: number;
}

export interface PriorityConfigUpdateResponse {
  config: PriorityConfigOut;
  recalculated_count: number;
}

export const DAMAGE_CLASS_INFO: Record<
  DamageClass,
  {
    code: DamageClass;
    labelId: string;
    labelEn: string;
    color: string;
    bgClass: string;
    textClass: string;
    borderClass: string;
  }
> = {
  D40: {
    code: 'D40',
    labelId: 'Lubang Jalan',
    labelEn: 'Pothole',
    color: '#dc2626',
    bgClass: 'bg-red-50',
    textClass: 'text-red-700',
    borderClass: 'border-red-200',
  },
  D20: {
    code: 'D20',
    labelId: 'Retak Kulit Buaya',
    labelEn: 'Alligator Crack',
    color: '#ea580c',
    bgClass: 'bg-orange-50',
    textClass: 'text-orange-700',
    borderClass: 'border-orange-200',
  },
  D10: {
    code: 'D10',
    labelId: 'Retak Melintang',
    labelEn: 'Transverse Crack',
    color: '#ca8a04',
    bgClass: 'bg-amber-50',
    textClass: 'text-amber-700',
    borderClass: 'border-amber-200',
  },
  D00: {
    code: 'D00',
    labelId: 'Retak Memanjang',
    labelEn: 'Longitudinal Crack',
    color: '#2563eb',
    bgClass: 'bg-blue-50',
    textClass: 'text-blue-700',
    borderClass: 'border-blue-200',
  },
};

export const STATUS_INFO: Record<
  ReportStatus,
  { labelId: string; badgeClass: string; stepIndex: number }
> = {
  pending_verification: {
    labelId: 'Menunggu Verifikasi',
    badgeClass: 'bg-amber-100 text-amber-800 border-amber-200',
    stepIndex: 0,
  },
  verified: {
    labelId: 'Terverifikasi',
    badgeClass: 'bg-sky-100 text-sky-800 border-sky-200',
    stepIndex: 1,
  },
  scheduled: {
    labelId: 'Dijadwalkan',
    badgeClass: 'bg-indigo-100 text-indigo-800 border-indigo-200',
    stepIndex: 2,
  },
  in_progress: {
    labelId: 'Dalam Perbaikan',
    badgeClass: 'bg-purple-100 text-purple-800 border-purple-200',
    stepIndex: 3,
  },
  resolved: {
    labelId: 'Selesai',
    badgeClass: 'bg-emerald-100 text-emerald-800 border-emerald-200',
    stepIndex: 4,
  },
  rejected: {
    labelId: 'Ditolak',
    badgeClass: 'bg-slate-200 text-slate-700 border-slate-300',
    stepIndex: -1,
  },
};

export const SEVERITY_INFO: Record<
  SeverityLevel,
  { labelId: string; badgeClass: string }
> = {
  rendah: {
    labelId: 'Rendah',
    badgeClass: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  },
  sedang: {
    labelId: 'Sedang',
    badgeClass: 'bg-amber-50 text-amber-700 border-amber-200',
  },
  berat: {
    labelId: 'Berat',
    badgeClass: 'bg-red-50 text-red-700 border-red-200',
  },
};

export const TRAFFIC_INFO: Record<
  TrafficLevel,
  { labelId: string; description: string }
> = {
  rendah: {
    labelId: 'Rendah',
    description: 'Jalan lingkungan / perumahan',
  },
  sedang: {
    labelId: 'Sedang',
    description: 'Jalan kolektor / penghubung kecamatan',
  },
  tinggi: {
    labelId: 'Tinggi',
    description: 'Jalan arteri / protokol utama',
  },
};

export const TIER_INFO: Record<
  PriorityTier,
  { labelId: string; badgeClass: string; dotColor: string }
> = {
  kritis: {
    labelId: 'Kritis',
    badgeClass: 'bg-red-100 text-red-800 border-red-300',
    dotColor: '#dc2626',
  },
  tinggi: {
    labelId: 'Tinggi',
    badgeClass: 'bg-orange-100 text-orange-800 border-orange-300',
    dotColor: '#ea580c',
  },
  sedang: {
    labelId: 'Sedang',
    badgeClass: 'bg-amber-100 text-amber-800 border-amber-300',
    dotColor: '#eab308',
  },
  rendah: {
    labelId: 'Rendah',
    badgeClass: 'bg-emerald-100 text-emerald-800 border-emerald-300',
    dotColor: '#10b981',
  },
};

export const CONDITION_INFO: Record<
  ConditionStatus,
  { labelId: string; badgeClass: string }
> = {
  membaik: {
    labelId: 'Membaik',
    badgeClass: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  },
  stabil: {
    labelId: 'Stabil',
    badgeClass: 'bg-sky-100 text-sky-800 border-sky-200',
  },
  memburuk: {
    labelId: 'Memburuk',
    badgeClass: 'bg-red-100 text-red-800 border-red-200',
  },
};

export interface PresetLocation {
  name: string;
  address: string;
  latitude: number;
  longitude: number;
}

export const PRESET_LOCATIONS: PresetLocation[] = [
  {
    name: 'Sudirman, Jakarta',
    address: 'Jl. Jenderal Sudirman Km 4, Jakarta Selatan',
    latitude: -6.2246,
    longitude: 106.8087,
  },
  {
    name: 'BSD, Tangsel',
    address: 'Jl. Raya Serpong - BSD Sektor VII, Tangerang Selatan',
    latitude: -6.3016,
    longitude: 106.6524,
  },
  {
    name: 'Margonda, Depok',
    address: 'Jl. Margonda Raya No. 218, Depok',
    latitude: -6.3728,
    longitude: 106.8322,
  },
  {
    name: 'Pasteur, Bandung',
    address: 'Jl. Dr. Djunjunan (Pasteur) Km 2, Bandung',
    latitude: -6.8946,
    longitude: 107.5861,
  },
  {
    name: 'Ahmad Yani, Bekasi',
    address: 'Jl. Ahmad Yani No. 12, Bekasi Selatan',
    latitude: -6.2415,
    longitude: 106.9924,
  },
];
