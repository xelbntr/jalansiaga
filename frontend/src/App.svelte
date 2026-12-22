<script lang="ts">
  import Navbar from './lib/components/Navbar.svelte';
  import { router } from './lib/router.svelte';
  import DashboardPage from './routes/DashboardPage.svelte';
  import ReportDetailPage from './routes/ReportDetailPage.svelte';
  import ReportPage from './routes/ReportPage.svelte';
  import TrackPage from './routes/TrackPage.svelte';
</script>

<div class="flex min-h-screen flex-col bg-slate-50 text-slate-900">
  <Navbar />

  <main class="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
    {#if router.current.page === 'report'}
      <ReportPage />
    {:else if router.current.page === 'track'}
      <TrackPage initialCode={router.current.param} />
    {:else if router.current.page === 'dashboard'}
      <DashboardPage />
    {:else if router.current.page === 'report_detail'}
      <ReportDetailPage reportId={Number(router.current.param)} />
    {:else}
      <DashboardPage />
    {/if}
  </main>

  <footer class="border-t border-slate-200 bg-white py-4">
    <div class="mx-auto flex max-w-7xl flex-col items-center justify-between gap-2 px-4 text-xs text-slate-500 sm:flex-row sm:px-6 lg:px-8">
      <span>JalanSiaga · Sistem Deteksi Kerusakan Jalan &amp; Prioritas Pemeliharaan Preventif</span>
      <span>PBL Kecerdasan Buatan · Selaras SDG 9 (Infrastruktur Tangguh)</span>
    </div>
  </footer>
</div>
