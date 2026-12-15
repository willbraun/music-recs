<script lang="ts">
	import type { Song } from '#lib/api.js'
	import AppleIcon from '#lib/components/icons/logos/Apple.svelte'
	import SpotifyIcon from '#lib/components/icons/logos/Spotify.svelte'
	import TidalIcon from '#lib/components/icons/logos/Tidal.svelte'
	import YouTubeIcon from '#lib/components/icons/logos/YouTube.svelte'
	import { buttonVariants } from '#lib/components/ui/button/index.js'
	import * as DropdownMenu from '#lib/components/ui/dropdown-menu/index.js'
	import {
		buildAppleMusicSearchUrl,
		buildSpotifySearchUrl,
		buildTidalSearchUrl,
	} from '#lib/links.js'
	import Ellipsis from '@lucide/svelte/icons/ellipsis'
	import { cn } from 'cn'

	let {
		song,
		label,
		align = 'start',
		class: className = '',
		triggerSize = 'icon',
	}: {
		song: Song
		label: string
		align?: 'start' | 'end'
		class?: string
		triggerSize?: 'icon' | 'icon-sm'
	} = $props()

	let links = $derived([
		{ name: 'YouTube', href: song.url, Icon: YouTubeIcon },
		{
			name: 'Apple Music',
			href: buildAppleMusicSearchUrl(song),
			Icon: AppleIcon,
		},
		{ name: 'Spotify', href: buildSpotifySearchUrl(song), Icon: SpotifyIcon },
		{ name: 'Tidal', href: buildTidalSearchUrl(song), Icon: TidalIcon },
	])
</script>

<DropdownMenu.Root>
	<DropdownMenu.Trigger
		class={cn(
			buttonVariants({ variant: 'ghost', size: triggerSize }),
			className
		)}
		aria-label={label}
		tabindex={0}
	>
		<Ellipsis aria-hidden="true" />
	</DropdownMenu.Trigger>
	<DropdownMenu.Content {align} class="w-42">
		{#each links as { name, href, Icon } (name)}
			<DropdownMenu.Item>
				{#snippet child({ props })}
					<a {...props} {href} target="_blank" rel="noopener noreferrer">
						<Icon class="size-5" />
						{name}
					</a>
				{/snippet}
			</DropdownMenu.Item>
		{/each}
	</DropdownMenu.Content>
</DropdownMenu.Root>
