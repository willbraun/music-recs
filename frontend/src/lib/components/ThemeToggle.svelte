<script lang="ts">
	import { Button } from '#lib/components/ui/button/index.js'
	import { chooseTheme } from '#lib/profileSettings.svelte.js'
	import MoonIcon from '@lucide/svelte/icons/moon'
	import SunIcon from '@lucide/svelte/icons/sun'
	import { mode } from 'mode-watcher'

	// Until a theme is chosen, mode-watcher resolves it from the OS setting.
	const isDark = $derived(mode.current === 'dark')
</script>

<Button
	type="button"
	variant="ghost"
	size="icon"
	aria-label="Dark theme"
	aria-pressed={isDark}
	title={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
	onclick={() => chooseTheme(isDark ? 'light' : 'dark')}
	tabindex={0}
>
	{#if isDark}
		<MoonIcon aria-hidden="true" />
	{:else}
		<SunIcon aria-hidden="true" />
	{/if}
</Button>
