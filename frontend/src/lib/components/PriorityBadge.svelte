<script lang="ts">
  import { TIER_INFO, type PriorityTier } from '../types';

  interface Props {
    tier: PriorityTier | string;
    score?: number | null;
    size?: 'sm' | 'md';
  }

  let { tier, score = null, size = 'md' }: Props = $props();

  const meta = $derived(
    TIER_INFO[tier as PriorityTier] ?? TIER_INFO.rendah,
  );
</script>

<span
  class="inline-flex items-center gap-1.5 rounded-full border font-semibold {meta.badgeClass} {size === 'sm'
    ? 'px-2.5 py-0.5 text-xs'
    : 'px-3 py-1 text-xs sm:text-sm'}"
>
  <span class="h-2 w-2 rounded-full" style="background-color: {meta.dotColor}"></span>
  <span>{meta.labelId}</span>
  {#if typeof score === 'number' && Number.isFinite(score)}
    <span class="font-mono opacity-85">({score.toFixed(1)})</span>
  {/if}
</span>
