<script lang="ts">
	import { buttonVariants } from '#lib/components/ui/button/index.js'
	import * as DropdownMenu from '#lib/components/ui/dropdown-menu/index.js'
	import MoonIcon from '@lucide/svelte/icons/moon'
	import SunIcon from '@lucide/svelte/icons/sun'
	import { chooseTheme, type ThemeChoice } from '#lib/theme.svelte.js'
	import { mode } from 'mode-watcher'

	const THEME_OPTIONS = [
		{ value: 'light', label: 'Light', icon: SunIcon },
		{ value: 'dark', label: 'Dark', icon: MoonIcon },
	] as const

	// Until a theme is chosen, mode-watcher resolves it from the OS setting.
	const current = $derived(
		THEME_OPTIONS.find((option) => option.value === mode.current) ??
			THEME_OPTIONS[0]
	)
	const CurrentIcon = $derived(current.icon)
</script>

<DropdownMenu.Root>
	<DropdownMenu.Trigger
		class={buttonVariants({ variant: 'ghost', size: 'icon' })}
		aria-label="Theme, {current.label}"
	>
		<CurrentIcon aria-hidden="true" />
	</DropdownMenu.Trigger>
	<DropdownMenu.Content align="end" class="w-40">
		<DropdownMenu.RadioGroup
			value={current.value}
			onValueChange={(value) => chooseTheme(value as ThemeChoice)}
		>
			{#each THEME_OPTIONS as option (option.value)}
				{@const OptionIcon = option.icon}
				<DropdownMenu.RadioItem value={option.value} class="py-2">
					<OptionIcon aria-hidden="true" />
					{option.label}
				</DropdownMenu.RadioItem>
			{/each}
		</DropdownMenu.RadioGroup>
	</DropdownMenu.Content>
</DropdownMenu.Root>
