import type {
  DetectPreviewResponse,
  DetectionInput,
  HealthResponse,
  InspectionOut,
  PriorityConfigOut,
  PriorityConfigUpdate,
  PriorityConfigUpdateResponse,
  ReportDetailOut,
  ReportStatsOut,
  ReportSummaryOut,
  ReportTrackOut,
  ReportVerifyRequest,
  TrafficLevel,
} from './types';

export class ApiError extends Error {
  status: number;
  detail: string;
  body: unknown;

  constructor(status: number, detail: string, body: unknown = null) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
    this.body = body;
  }
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  const contentType = response.headers.get('content-type') || '';
  const isJson = contentType.includes('application/json');
  const payload = isJson ? await response.json() : await response.text();

  if (!response.ok) {
    const detail =
      typeof payload === 'object' && payload !== null && 'detail' in payload
        ? String((payload as { detail: unknown }).detail)
        : `HTTP ${response.status}`;
    throw new ApiError(response.status, detail, payload);
  }

  return payload as T;
}

export function uploadUrl(relativePath: string): string {
  const cleaned = relativePath.replace(/^\/+/, '');
  return `/uploads/${cleaned}`;
}

export function getHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/api/health');
}

export function detectPreview(
  imageFile: File,
  trafficLevel: TrafficLevel = 'sedang',
): Promise<DetectPreviewResponse> {
  const form = new FormData();
  form.append('image', imageFile);
  form.append('traffic_level', trafficLevel);
  return requestJson<DetectPreviewResponse>('/api/detect-preview', {
    method: 'POST',
    body: form,
  });
}

export interface CreateReportPayload {
  image: File;
  latitude: number;
  longitude: number;
  address: string;
  trafficLevel: TrafficLevel;
  reporterName?: string;
  detections?: DetectionInput[];
}

export function createReport(payload: CreateReportPayload): Promise<ReportDetailOut> {
  const form = new FormData();
  form.append('image', payload.image);
  form.append('latitude', String(payload.latitude));
  form.append('longitude', String(payload.longitude));
  form.append('address', payload.address);
  form.append('traffic_level', payload.trafficLevel);
  if (payload.reporterName && payload.reporterName.trim()) {
    form.append('reporter_name', payload.reporterName.trim());
  }
  if (payload.detections && payload.detections.length > 0) {
    form.append('detections_json', JSON.stringify(payload.detections));
  }
  return requestJson<ReportDetailOut>('/api/reports', {
    method: 'POST',
    body: form,
  });
}

export interface ListReportsParams {
  status?: string;
  damage_class?: string;
  traffic_level?: string;
  priority_tier?: string;
  search?: string;
  sort_by?: 'priority_score' | 'created_at';
  order?: 'asc' | 'desc';
}

export function listReports(params: ListReportsParams = {}): Promise<ReportSummaryOut[]> {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') {
      query.set(key, String(value));
    }
  }
  const qs = query.toString();
  return requestJson<ReportSummaryOut[]>(`/api/reports${qs ? `?${qs}` : ''}`);
}

export function getReportStats(): Promise<ReportStatsOut> {
  return requestJson<ReportStatsOut>('/api/reports/stats');
}

export function trackReport(code: string): Promise<ReportTrackOut> {
  return requestJson<ReportTrackOut>(
    `/api/reports/track/${encodeURIComponent(code.trim())}`,
  );
}

export function getReportDetail(reportId: number): Promise<ReportDetailOut> {
  return requestJson<ReportDetailOut>(`/api/reports/${reportId}`);
}

export function verifyReport(
  reportId: number,
  payload: ReportVerifyRequest,
): Promise<ReportDetailOut> {
  return requestJson<ReportDetailOut>(`/api/reports/${reportId}/verify`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export interface UpsertInspectionPayload {
  inspectionId?: number;
  scheduledDate?: string;
  completedDate?: string;
  conditionStatus?: string;
  inspectorName?: string;
  notes?: string;
  followupImage?: File;
}

export function upsertInspection(
  reportId: number,
  payload: UpsertInspectionPayload,
): Promise<InspectionOut> {
  const form = new FormData();
  if (payload.inspectionId !== undefined) {
    form.append('inspection_id', String(payload.inspectionId));
  }
  if (payload.scheduledDate) {
    form.append('scheduled_date', payload.scheduledDate);
  }
  if (payload.completedDate) {
    form.append('completed_date', payload.completedDate);
  }
  if (payload.conditionStatus) {
    form.append('condition_status', payload.conditionStatus);
  }
  if (payload.inspectorName) {
    form.append('inspector_name', payload.inspectorName);
  }
  if (payload.notes) {
    form.append('notes', payload.notes);
  }
  if (payload.followupImage) {
    form.append('followup_image', payload.followupImage);
  }
  return requestJson<InspectionOut>(`/api/reports/${reportId}/inspections`, {
    method: 'POST',
    body: form,
  });
}

export function listInspections(
  filter: 'all' | 'upcoming' | 'overdue' | 'completed' = 'all',
): Promise<InspectionOut[]> {
  return requestJson<InspectionOut[]>(`/api/inspections?filter=${filter}`);
}

export function getPrioritySettings(): Promise<PriorityConfigOut> {
  return requestJson<PriorityConfigOut>('/api/settings/priority');
}

export function updatePrioritySettings(
  payload: PriorityConfigUpdate,
): Promise<PriorityConfigUpdateResponse> {
  return requestJson<PriorityConfigUpdateResponse>('/api/settings/priority', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}
