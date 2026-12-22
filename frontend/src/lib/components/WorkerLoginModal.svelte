<script lang="ts">
  import { isOfficerPage, router } from '../router.svelte';
  import { workerAuth } from '../stores/auth.svelte';

  let pin = $state('');
  let errorMsg = $state<string | null>(null);
  let pinInputEl = $state<HTMLInputElement | null>(null);

  $effect(() => {
    if (workerAuth.loginModalOpen) {
      pin = '';
      errorMsg = null;
      queueMicrotask(() => {
        pinInputEl?.focus();
      });
    } else {
      pin = '';
      errorMsg = null;
    }
  });

  function handleInput(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const digitsOnly = input.value.replace(/\D/g, '').slice(0, 4);
    pin = digitsOnly;
    if (input.value !== digitsOnly) {
      input.value = digitsOnly;
    }
    if (errorMsg) {
      errorMsg = null;
    }
  }

  function handleSubmit(event: SubmitEvent) {
    event.preventDefault();
    if (pin.length < 4) {
      errorMsg = 'PIN harus terdiri dari 4 digit angka.';
      pinInputEl?.focus();
      return;
    }

    const ok = workerAuth.verifyPin(pin);
    if (!ok) {
      errorMsg = 'PIN salah. Silakan coba lagi.';
      pin = '';
      if (pinInputEl) {
        pinInputEl.value = '';
        pinInputEl.focus();
      }
      return;
    }

    const target = workerAuth.redirectAfterLogin;
    workerAuth.redirectAfterLogin = null;
    if (target) {
      router.navigate(target);
    } else if (!isOfficerPage(router.current.page)) {
      router.navigate('/dashboard');
    }
  }

  function handleKeydown(event: KeyboardEvent) {
    if (event.key === 'Escape' && workerAuth.loginModalOpen) {
      workerAuth.closeLogin();
    }
  }
</script>

<svelte:window onkeydown={handleKeydown} />

{#if workerAuth.loginModalOpen}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div
    class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-[2px]"
    onclick={(e) => {
      if (e.target === e.currentTarget) {
        workerAuth.closeLogin();
      }
    }}
  >
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="worker-login-title"
      class="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-6 shadow-xl"
    >
      <div class="flex items-start justify-between gap-3">
        <div>
          <h2 id="worker-login-title" class="text-lg font-bold text-slate-900">
            Login Petugas
          </h2>
          <p class="mt-1 text-xs text-slate-500">
            Masukkan 4 digit PIN untuk mengakses Dashboard Petugas.
          </p>
        </div>
        <button
          type="button"
          onclick={() => workerAuth.closeLogin()}
          aria-label="Tutup dialog login"
          class="inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
        >
          <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      <form onsubmit={handleSubmit} class="mt-5 space-y-4">
        <label class="block">
          <span class="mb-1.5 block text-xs font-semibold text-slate-700">
            PIN Petugas (4 Digit Angka)
          </span>
          <input
            bind:this={pinInputEl}
            type="password"
            inputmode="numeric"
            pattern="[0-9]*"
            maxlength={4}
            autocomplete="off"
            value={pin}
            oninput={handleInput}
            placeholder="••••"
            aria-label="PIN 4 digit"
            class="w-full rounded-xl border border-slate-300 px-4 py-2.5 text-center font-mono text-xl tracking-[0.6em] text-slate-900 focus:border-amber-500 focus:outline-none"
          />
        </label>

        {#if errorMsg}
          <div class="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
            {errorMsg}
          </div>
        {/if}

        <div class="flex items-center gap-2.5 pt-1">
          <button
            type="button"
            onclick={() => workerAuth.closeLogin()}
            class="flex-1 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
          >
            Batal
          </button>
          <button
            type="submit"
            class="flex-1 rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-bold text-white transition hover:bg-slate-800"
          >
            Masuk
          </button>
        </div>
      </form>
    </div>
  </div>
{/if}
