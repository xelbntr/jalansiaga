<script lang="ts">
  import L from 'leaflet';
  import { onDestroy, onMount } from 'svelte';
  import { PRESET_LOCATIONS } from '../types';

  interface Props {
    latitude: number;
    longitude: number;
    onChange: (lat: number, lng: number, suggestedAddress?: string) => void;
  }

  let { latitude, longitude, onChange }: Props = $props();

  let mapContainer = $state<HTMLDivElement | null>(null);
  let map: L.Map | null = null;
  let marker: L.Marker | null = null;
  let tileError = $state(false);
  let geoLoading = $state(false);
  let geoError = $state<string | null>(null);

  function createPinIcon(): L.DivIcon {
    return L.divIcon({
      className: 'jalansiaga-pin-wrapper',
      html: `<svg width="32" height="40" viewBox="0 0 32 40" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M16 0C7.163 0 0 7.163 0 16c0 11.2 16 24 16 24s16-12.8 16-24C32 7.163 24.837 0 16 0z" fill="#dc2626"/>
        <circle cx="16" cy="15" r="6" fill="#ffffff"/>
      </svg>`,
      iconSize: [32, 40],
      iconAnchor: [16, 40],
    });
  }

  onMount(() => {
    if (!mapContainer) return;

    map = L.map(mapContainer, {
      center: [latitude, longitude],
      zoom: 14,
    });

    const tiles = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    });
    tiles.on('tileerror', () => {
      tileError = true;
    });
    tiles.addTo(map);

    marker = L.marker([latitude, longitude], {
      icon: createPinIcon(),
      draggable: true,
    }).addTo(map);

    marker.on('dragend', () => {
      if (!marker) return;
      const pos = marker.getLatLng();
      onChange(Number(pos.lat.toFixed(6)), Number(pos.lng.toFixed(6)));
    });

    map.on('click', (ev: L.LeafletMouseEvent) => {
      const lat = Number(ev.latlng.lat.toFixed(6));
      const lng = Number(ev.latlng.lng.toFixed(6));
      onChange(lat, lng);
    });
  });

  $effect(() => {
    if (map && marker) {
      const cur = marker.getLatLng();
      if (Math.abs(cur.lat - latitude) > 1e-6 || Math.abs(cur.lng - longitude) > 1e-6) {
        marker.setLatLng([latitude, longitude]);
        map.panTo([latitude, longitude]);
      }
    }
  });

  onDestroy(() => {
    map?.remove();
    map = null;
    marker = null;
  });

  function useGeolocation() {
    geoError = null;
    if (!('geolocation' in navigator)) {
      console.error('Geolocation API is not supported by this browser.');
      geoError = 'Gagal membaca lokasi.';
      return;
    }
    geoLoading = true;
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        geoLoading = false;
        const lat = Number(pos.coords.latitude.toFixed(6));
        const lng = Number(pos.coords.longitude.toFixed(6));
        onChange(lat, lng);
        map?.setView([lat, lng], 16);
      },
      (err) => {
        geoLoading = false;
        console.error('Gagal membaca lokasi:', err);
        geoError = 'Gagal membaca lokasi.';
      },
      { enableHighAccuracy: true, timeout: 8000 },
    );
  }

  function applyPreset(preset: (typeof PRESET_LOCATIONS)[number]) {
    geoError = null;
    onChange(preset.latitude, preset.longitude, preset.address);
    map?.setView([preset.latitude, preset.longitude], 15);
  }
</script>

<div class="space-y-3">
  <div class="flex flex-wrap items-center justify-between gap-2">
    <span class="text-xs font-medium text-slate-600">
      Klik peta atau seret pin untuk menentukan koordinat kerusakan
    </span>
    <button
      type="button"
      onclick={useGeolocation}
      disabled={geoLoading}
      class="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-60"
    >
      {geoLoading ? 'Mencari GPS...' : 'Gunakan Lokasi Saya'}
    </button>
  </div>

  {#if geoError}
    <div class="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
      {geoError}
    </div>
  {/if}

  {#if tileError}
    <div class="rounded-lg border border-slate-200 bg-slate-100 px-3 py-2 text-xs text-slate-700">
      Peta tile OpenStreetMap tidak dapat dimuat (mode offline). Koordinat pin tetap berfungsi normal.
    </div>
  {/if}

  <div
    bind:this={mapContainer}
    class="h-64 w-full overflow-hidden rounded-xl border border-slate-300 bg-slate-100"
  ></div>

  <div class="flex flex-wrap items-center gap-1.5">
    <span class="text-xs font-medium text-slate-500">Lokasi cepat:</span>
    {#each PRESET_LOCATIONS as preset}
      <button
        type="button"
        onclick={() => applyPreset(preset)}
        class="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:border-amber-300 hover:bg-amber-50"
      >
        {preset.name}
      </button>
    {/each}
  </div>

  <div class="grid grid-cols-2 gap-3">
    <label class="block">
      <span class="mb-1 block text-xs font-medium text-slate-600">Latitude</span>
      <input
        type="number"
        step="0.000001"
        value={latitude}
        oninput={(e) => {
          const val = parseFloat((e.currentTarget as HTMLInputElement).value);
          if (!Number.isNaN(val)) onChange(val, longitude);
        }}
        class="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-mono text-xs text-slate-900 focus:border-amber-500 focus:outline-none"
      />
    </label>
    <label class="block">
      <span class="mb-1 block text-xs font-medium text-slate-600">Longitude</span>
      <input
        type="number"
        step="0.000001"
        value={longitude}
        oninput={(e) => {
          const val = parseFloat((e.currentTarget as HTMLInputElement).value);
          if (!Number.isNaN(val)) onChange(latitude, val);
        }}
        class="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-mono text-xs text-slate-900 focus:border-amber-500 focus:outline-none"
      />
    </label>
  </div>
</div>
