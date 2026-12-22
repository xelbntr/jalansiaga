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
</div>
