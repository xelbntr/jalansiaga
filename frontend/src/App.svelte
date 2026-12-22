<script lang="ts">
  import Navbar from './lib/components/Navbar.svelte';
  import WorkerLoginModal from './lib/components/WorkerLoginModal.svelte';
  import { isOfficerPage, router } from './lib/router.svelte';
  import { workerAuth } from './lib/stores/auth.svelte';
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
    {:else if isOfficerPage(router.current.page) && !workerAuth.isAuthenticated}
      <section class="mx-auto mt-10 max-w-md rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-xs">
        <div class="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-slate-500">
          <svg class="h-6 w-6" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <path
              stroke-linecap="round"
              stroke-linejoin="round"
              d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"
            />
          </svg>
        </div>
        <h1 class="mt-4 text-xl font-bold text-slate-900">Dashboard Petugas Terkunci</h1>
        <p class="mt-2 text-sm text-slate-600">
          Silakan masuk menggunakan 4 digit PIN petugas untuk melihat dan mengelola laporan kerusakan jalan.
        </p>
        <div class="mt-6 flex flex-col gap-2.5 sm:flex-row">
          <button
            type="button"
            onclick={() => router.navigate('/')}
            class="flex-1 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
          >
            Kembali ke Lapor Jalan
          </button>
          <button
            type="button"
            onclick={() => workerAuth.openLogin(router.current.pathname)}
            class="flex-1 rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-bold text-white transition hover:bg-slate-800"
          >
            Login Petugas
          </button>
        </div>
      </section>
    {:else if router.current.page === 'dashboard'}
      <DashboardPage />
    {:else if router.current.page === 'report_detail'}
      <ReportDetailPage reportId={Number(router.current.param)} />
    {:else}
      <ReportPage />
    {/if}
  </main>

  <WorkerLoginModal />
</div>
