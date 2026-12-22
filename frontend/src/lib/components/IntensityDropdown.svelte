<script lang="ts">
  export interface DropdownOption {
    value: string;
    label: string;
    description?: string;
    triggerClass: string;
    optionClass: string;
    dotClass: string;
  }

  interface Props {
    label: string;
    value: string;
    options: DropdownOption[];
    onChange: (value: string) => void;
  }

  let { label, value, options, onChange }: Props = $props();

  let open = $state(false);
  let containerEl = $state<HTMLDivElement | null>(null);

  const selectedOption = $derived(
    options.find((opt) => opt.value === value) ?? options[0],
  );

  function selectOption(nextValue: string) {
    open = false;
    if (nextValue !== value) {
      onChange(nextValue);
    }
  }

  function handleWindowClick(event: MouseEvent) {
    if (!open || !containerEl) return;
    const target = event.target as Node | null;
    if (target && !containerEl.contains(target)) {
      open = false;
    }
  }

  function handleWindowKeydown(event: KeyboardEvent) {
    if (event.key === 'Escape' && open) {
      open = false;
    }
  }
</script>

<svelte:window onclick={handleWindowClick} onkeydown={handleWindowKeydown} />

<div class="relative" bind:this={containerEl}>
  <div class="mb-1.5 text-xs font-semibold text-slate-700">{label}</div>

  <button
    type="button"
    aria-haspopup="listbox"
    aria-expanded={open}
    onclick={() => (open = !open)}
    class="flex w-full items-center justify-between gap-2 rounded-xl border px-3.5 py-2.5 text-left text-sm font-semibold shadow-xs transition focus:outline-none focus:ring-2 focus:ring-amber-400/70 {selectedOption?.triggerClass ?? 'border-slate-300 bg-white text-slate-900'}"
  >
    <span class="flex min-w-0 items-center gap-2.5">
      <span class="h-2.5 w-2.5 shrink-0 rounded-full {selectedOption?.dotClass ?? 'bg-slate-400'}"></span>
      <span class="truncate">{selectedOption?.label ?? value}</span>
    </span>
    <svg
      class="h-4 w-4 shrink-0 opacity-75 transition-transform {open ? 'rotate-180' : ''}"
      fill="none"
      stroke="currentColor"
      stroke-width="2"
      viewBox="0 0 24 24"
    >
      <path stroke-linecap="round" stroke-linejoin="round" d="M19 9l-7 7-7-7" />
    </svg>
  </button>

  {#if open}
    <div
      role="listbox"
      aria-label={label}
      class="absolute left-0 right-0 z-30 mt-1.5 space-y-1 rounded-xl border border-slate-200 bg-white p-1.5 shadow-lg"
    >
      {#each options as opt (opt.value)}
        {@const active = opt.value === value}
        <button
          type="button"
          role="option"
          aria-selected={active}
          onclick={() => selectOption(opt.value)}
          class="flex w-full items-center justify-between gap-2 rounded-lg border px-3 py-2 text-left text-sm transition {opt.optionClass} {active
            ? 'ring-1 ring-slate-900/20'
            : ''}"
        >
          <span class="flex min-w-0 items-start gap-2.5">
            <span class="mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full {opt.dotClass}"></span>
            <span class="min-w-0">
              <span class="block font-semibold leading-snug">{opt.label}</span>
              {#if opt.description}
                <span class="block text-[11px] font-normal opacity-80">{opt.description}</span>
              {/if}
            </span>
          </span>
          {#if active}
            <svg
              class="h-4 w-4 shrink-0"
              fill="none"
              stroke="currentColor"
              stroke-width="2.5"
              viewBox="0 0 24 24"
            >
              <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" />
            </svg>
          {/if}
        </button>
      {/each}
    </div>
  {/if}
</div>
