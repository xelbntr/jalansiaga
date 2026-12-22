import { ApiError, detectPreview, reverseGeocode } from '../api';
import type {
  DamageClass,
  DetectPreviewResponse,
  PriorityTier,
  ReportDetailOut,
  ReportStatus,
  ReportSummaryOut,
  ReportTrackOut,
  SeverityLevel,
  TrafficLevel,
} from '../types';

export const DEFAULT_LAT = -6.2246;
export const DEFAULT_LNG = 106.8087;

export type DashboardSortOption = 'priority_desc' | 'priority_asc' | 'newest' | 'oldest';
export type DashboardViewMode = 'table' | 'map';

class ReportPageState {
  selectedFile = $state.raw<File | null>(null);
  previewObjectUrl = $state<string | null>(null);
  previewLoading = $state(false);
  previewError = $state<string | null>(null);
  previewResult = $state<DetectPreviewResponse | null>(null);

  latitude = $state(DEFAULT_LAT);
  longitude = $state(DEFAULT_LNG);
  address = $state('');
  addressLoading = $state(false);
  trafficLevel = $state<TrafficLevel>('sedang');
  reporterName = $state('');

  submitting = $state(false);
  submitError = $state<string | null>(null);
  submittedReport = $state<ReportDetailOut | null>(null);
  copiedCode = $state(false);

  private geocodeTimer: number | null = null;
  private geocodeController: AbortController | null = null;
  private geocodeSeq = 0;
  private addressEditedSincePin = false;
  private hasGeocodedCurrentPin = false;
  private previewSeq = 0;

  formatFallbackAddress(lat: number, lng: number): string {
    return `Lokasi (${lat.toFixed(5)}, ${lng.toFixed(5)})`;
  }

  private cancelPendingGeocode(): void {
    if (this.geocodeTimer !== null) {
      window.clearTimeout(this.geocodeTimer);
      this.geocodeTimer = null;
    }
    if (this.geocodeController) {
      this.geocodeController.abort();
      this.geocodeController = null;
    }
  }

  scheduleReverseGeocode(lat: number, lng: number, delayMs = 150): void {
    this.cancelPendingGeocode();

    const seq = ++this.geocodeSeq;
    this.addressLoading = true;

    const runLookup = async () => {
      const controller = new AbortController();
      this.geocodeController = controller;
      try {
        const res = await reverseGeocode(lat, lng, controller.signal);
        if (seq === this.geocodeSeq && !this.addressEditedSincePin) {
          this.address = res.address || this.formatFallbackAddress(lat, lng);
          this.hasGeocodedCurrentPin = true;
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') {
          return;
        }
        if (seq === this.geocodeSeq && !this.addressEditedSincePin) {
          this.address = this.formatFallbackAddress(lat, lng);
          this.hasGeocodedCurrentPin = true;
        }
      } finally {
        if (seq === this.geocodeSeq) {
          this.addressLoading = false;
          if (this.geocodeController === controller) {
            this.geocodeController = null;
          }
        }
      }
    };

    if (delayMs <= 0) {
      void runLookup();
    } else {
      this.geocodeTimer = window.setTimeout(() => {
        this.geocodeTimer = null;
        void runLookup();
      }, delayMs);
    }
  }

  ensureInitialAddress(): void {
    if (
      this.selectedFile &&
      !this.address.trim() &&
      !this.addressEditedSincePin &&
      !this.hasGeocodedCurrentPin &&
      !this.addressLoading
    ) {
      this.scheduleReverseGeocode(this.latitude, this.longitude, 0);
    }
  }

  setMapPosition(lat: number, lng: number): void {
    this.latitude = lat;
    this.longitude = lng;
    this.addressEditedSincePin = false;
    this.hasGeocodedCurrentPin = false;
    this.scheduleReverseGeocode(lat, lng, 150);
  }

  setAddressManually(value: string): void {
    this.address = value;
    this.addressEditedSincePin = true;
  }

  setTrafficLevel(level: TrafficLevel): void {
    this.trafficLevel = level;
  }

  async runPreview(file: File): Promise<void> {
    const seq = ++this.previewSeq;
    this.previewLoading = true;
    this.previewError = null;
    try {
      const result = await detectPreview(file, this.trafficLevel);
      if (seq === this.previewSeq) {
        this.previewResult = result;
      }
    } catch (err) {
      if (seq === this.previewSeq) {
        this.previewResult = null;
        this.previewError =
          err instanceof ApiError
            ? err.detail
            : 'Gagal menghubungi backend untuk deteksi AI.';
      }
    } finally {
      if (seq === this.previewSeq) {
        this.previewLoading = false;
      }
    }
  }

  setPhotoFile(file: File): void {
    if (this.previewObjectUrl) {
      URL.revokeObjectURL(this.previewObjectUrl);
    }
    this.selectedFile = file;
    this.previewObjectUrl = URL.createObjectURL(file);
    this.submittedReport = null;
    this.submitError = null;
    void this.runPreview(file);
    this.ensureInitialAddress();
  }

  resetAll(): void {
    this.cancelPendingGeocode();
    this.geocodeSeq += 1;
    this.previewSeq += 1;
    if (this.previewObjectUrl) {
      URL.revokeObjectURL(this.previewObjectUrl);
    }
    this.selectedFile = null;
    this.previewObjectUrl = null;
    this.previewResult = null;
    this.previewError = null;
    this.previewLoading = false;
    this.latitude = DEFAULT_LAT;
    this.longitude = DEFAULT_LNG;
    this.address = '';
    this.addressLoading = false;
    this.addressEditedSincePin = false;
    this.hasGeocodedCurrentPin = false;
    this.trafficLevel = 'sedang';
    this.reporterName = '';
    this.submitting = false;
    this.submitError = null;
    this.submittedReport = null;
    this.copiedCode = false;
  }
}

class TrackPageState {
  codeInput = $state('');
  loading = $state(false);
  errorMsg = $state<string | null>(null);
  report = $state<ReportTrackOut | null>(null);
  lastRouteCode: string | null = null;
  dirty = $state(false);

  markDirty(): void {
    this.dirty = true;
  }
}

class DashboardPageState {
  reports = $state<ReportSummaryOut[]>([]);
  hasLoaded = $state(false);
  dirty = $state(false);
  loading = $state(false);
  errorMsg = $state<string | null>(null);

  search = $state('');
  statusFilter = $state<string>('');
  damageClassFilter = $state<'' | DamageClass>('');
  trafficFilter = $state<'' | TrafficLevel>('');
  tierFilter = $state<'' | PriorityTier>('');
  sortOption = $state<DashboardSortOption>('priority_desc');
  viewMode = $state<DashboardViewMode>('table');
  filtersOpen = $state(false);
  selectedReportId = $state<number | null>(null);

  markDirty(): void {
    this.dirty = true;
  }
}

export class ReportDetailEntry {
  report = $state<ReportDetailOut | null>(null);
  loading = $state(true);
  errorMsg = $state<string | null>(null);

  severitySelection = $state<'auto' | SeverityLevel>('auto');
  trafficLevel = $state<TrafficLevel>('sedang');
  status = $state<ReportStatus>('pending_verification');
  nextInspectionDate = $state('');
  officerNotes = $state('');

  saving = $state(false);
  saveError = $state<string | null>(null);
  saveSuccess = $state<string | null>(null);

  syncFromReport(data: ReportDetailOut): void {
    this.severitySelection = (data.verified_severity as SeverityLevel | null) ?? 'auto';
    this.trafficLevel = (data.traffic_level as TrafficLevel) ?? 'sedang';
    this.status = (data.status as ReportStatus) ?? 'pending_verification';
    this.nextInspectionDate = data.next_inspection_date ?? '';
    this.officerNotes = data.officer_notes ?? '';
  }
}

class ReportDetailStateStore {
  entries: Record<number, ReportDetailEntry> = {};

  getOrCreate(id: number): ReportDetailEntry {
    if (!this.entries[id]) {
      this.entries[id] = new ReportDetailEntry();
    }
    return this.entries[id];
  }

  remove(id: number): void {
    delete this.entries[id];
  }
}

export const reportPageState = new ReportPageState();
export const trackPageState = new TrackPageState();
export const dashboardPageState = new DashboardPageState();
export const reportDetailState = new ReportDetailStateStore();
