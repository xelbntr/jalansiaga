<script lang="ts">
  import L from 'leaflet';
  import { onDestroy, onMount } from 'svelte';

  interface Props {
    latitude: number;
    longitude: number;
    onChange: (lat: number, lng: number) => void;
  }

  let { latitude, longitude, onChange }: Props = $props();

  let mapContainer = $state<HTMLDivElement | null>(null);
  let map: L.Map | null = null;
  let marker: L.Marker | null = null;
  let resizeObserver: ResizeObserver | null = null;
  let tileError = $state(false);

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
      marker?.setLatLng([lat, lng]);
      onChange(lat, lng);
    });

    if (typeof ResizeObserver !== 'undefined') {
      resizeObserver = new ResizeObserver(() => {
        map?.invalidateSize();
      });
      resizeObserver.observe(mapContainer);
    }
  });

  $effect(() => {
    const lat = latitude;
    const lng = longitude;
    if (map && marker) {
      const cur = marker.getLatLng();
      if (Math.abs(cur.lat - lat) > 1e-6 || Math.abs(cur.lng - lng) > 1e-6) {
        marker.setLatLng([lat, lng]);
        map.panTo([lat, lng]);
      }
    }
  });

  onDestroy(() => {
    resizeObserver?.disconnect();
    resizeObserver = null;
    map?.remove();
    map = null;
    marker = null;
  });
</script>

<div class="space-y-3">
  <div class="flex flex-wrap items-center justify-between gap-2">
    <span class="text-xs font-medium text-slate-600">
      Klik peta atau seret pin untuk menentukan koordinat kerusakan
    </span>
  </div>

  {#if tileError}
    <div class="rounded-lg border border-slate-200 bg-slate-100 px-3 py-2 text-xs text-slate-700">
      Peta tile OpenStreetMap tidak dapat dimuat (mode offline). Koordinat pin tetap berfungsi normal.
    </div>
  {/if}

  <div
    bind:this={mapContainer}
    class="h-64 w-full overflow-hidden rounded-xl border border-slate-300 bg-slate-100"
  ></div>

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
