<script lang="ts">
	import { Button } from '#lib/components/ui/button/index.js'
	import { Slider } from '#lib/components/ui/slider/index.js'
	import SongLinksMenu from '#lib/components/SongLinksMenu.svelte'
	import LoaderCircleIcon from '@lucide/svelte/icons/loader-circle'
	import PauseIcon from '@lucide/svelte/icons/pause'
	import PlayIcon from '@lucide/svelte/icons/play'
	import SkipBackIcon from '@lucide/svelte/icons/skip-back'
	import SkipForwardIcon from '@lucide/svelte/icons/skip-forward'
	import {
		attachPlayerHost,
		detachPlayerHost,
		player,
		playNext,
		playPrevious,
		togglePlayback,
		stopPlayer,
		toggleVideoSize,
		seekTo,
	} from '#lib/player.svelte.js'
	import GripIcon from '@lucide/svelte/icons/grip'
	import Maximize2Icon from '@lucide/svelte/icons/maximize-2'
	import Minimize2Icon from '@lucide/svelte/icons/minimize-2'
	import XIcon from '#lib/components/icons/X.svelte'
	import { onDestroy, onMount } from 'svelte'

	const POSITION_KEY = 'music-recs:video-position'
	const KEYBOARD_STEP = 16

	let hostElement: HTMLElement
	let windowElement: HTMLElement | undefined = $state()
	let offset = $state(readStoredOffset())
	let dragStart: {
		pointerX: number
		pointerY: number
		offset: { x: number; y: number }
	} | null = $state(null)

	let isLoading = $derived(player.status === 'loading')
	let isPlaying = $derived(player.status === 'playing')
	let hasNext = $derived(player.index < player.queue.length - 1)
	let subtitle = $derived(
		player.status === 'error' && player.error
			? player.error
			: (player.current?.artist ?? '')
	)

	let isLarge = $derived(player.videoSize === 'large')
	// The embed must stay at least 200x200, so the box never shrinks below that.
	let windowWidth = $derived(
		isLarge
			? 'min(640px, calc(100vw - 1rem))'
			: 'min(400px, calc(100vw - 1rem))'
	)
	let videoHeight = $derived(
		isLarge
			? 'max(200px, min(360px, calc((100vw - 1rem) * 9 / 16)))'
			: 'max(200px, min(225px, calc((100vw - 1rem) * 9 / 16)))'
	)

	let sliderValue = $state(0)
	let isScrubbing = $state(false)

	// Follow playback except while the user is dragging the slider.
	$effect(() => {
		const position = player.position
		if (!isScrubbing) sliderValue = position
	})

	function commitSeek(seconds: number) {
		seekTo(seconds)
		isScrubbing = false
	}

	function formatTime(totalSeconds: number): string {
		const seconds = Math.floor(totalSeconds)
		return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`
	}

	function readStoredOffset(): { x: number; y: number } {
		try {
			const stored = JSON.parse(localStorage.getItem(POSITION_KEY) ?? 'null')
			if (Number.isFinite(stored?.x) && Number.isFinite(stored?.y)) {
				return { x: stored.x, y: stored.y }
			}
		} catch {
			// A corrupt value falls back to the default position.
		}
		return { x: 0, y: 0 }
	}

	// Moves by the requested delta, limited so the whole window stays on screen.
	function moveOffset(
		from: { x: number; y: number },
		deltaX: number,
		deltaY: number
	) {
		if (!windowElement) return
		const rect = windowElement.getBoundingClientRect()
		const currentX = offset.x
		const currentY = offset.y
		const minX = -rect.left + currentX
		const maxX = window.innerWidth - rect.right + currentX
		const minY = -rect.top + currentY
		const maxY = window.innerHeight - rect.bottom + currentY
		offset = {
			x: Math.min(maxX, Math.max(minX, from.x + deltaX)),
			y: Math.min(maxY, Math.max(minY, from.y + deltaY)),
		}
	}

	function saveOffset() {
		localStorage.setItem(POSITION_KEY, JSON.stringify(offset))
	}

	function handlePointerDown(event: PointerEvent) {
		if (event.button !== 0) return
		;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
		dragStart = {
			pointerX: event.clientX,
			pointerY: event.clientY,
			offset: { ...offset },
		}
	}

	function handlePointerMove(event: PointerEvent) {
		if (!dragStart) return
		moveOffset(
			dragStart.offset,
			event.clientX - dragStart.pointerX,
			event.clientY - dragStart.pointerY
		)
	}

	function handlePointerEnd() {
		if (!dragStart) return
		dragStart = null
		saveOffset()
	}

	function handleHandleKeydown(event: KeyboardEvent) {
		const steps: Record<string, [number, number]> = {
			ArrowLeft: [-KEYBOARD_STEP, 0],
			ArrowRight: [KEYBOARD_STEP, 0],
			ArrowUp: [0, -KEYBOARD_STEP],
			ArrowDown: [0, KEYBOARD_STEP],
		}
		const step = steps[event.key]
		if (!step) return
		event.preventDefault()
		moveOffset(offset, step[0], step[1])
		saveOffset()
	}

	function handleResize() {
		moveOffset(offset, 0, 0)
	}

	onMount(() => attachPlayerHost(hostElement))
	onDestroy(detachPlayerHost)
</script>

<svelte:window onresize={handleResize} />

<div
	bind:this={windowElement}
	class="fixed right-2 bottom-2 z-50 overflow-hidden rounded-lg border bg-card text-card-foreground shadow-lg transition-[width] duration-300 motion-reduce:transition-none {player.current
		? ''
		: 'hidden'}"
	style="width: {windowWidth}; transform: translate({offset.x}px, {offset.y}px);"
	role="group"
	aria-label="Music player"
	data-testid="video-window"
>
	<p class="sr-only" aria-live="polite">
		{#if player.current}Now playing {player.current.title} by {player.current
				.artist}{/if}
	</p>
	<div class="flex h-11 items-center gap-1 pr-1 pl-2">
		<!-- svelte-ignore a11y_no_noninteractive_tabindex -->
		<div
			class="flex h-full min-w-0 flex-1 cursor-grab touch-none items-center gap-2 text-muted-foreground select-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none active:cursor-grabbing"
			role="button"
			tabindex="0"
			aria-label="Move video. Drag, or use the arrow keys"
			onpointerdown={handlePointerDown}
			onpointermove={handlePointerMove}
			onpointerup={handlePointerEnd}
			onpointercancel={handlePointerEnd}
			onkeydown={handleHandleKeydown}
			data-testid="video-handle"
		>
			<GripIcon class="size-4 shrink-0" aria-hidden="true" />
			{#if player.current}
				<div class="min-w-0 flex-1">
					<p
						class="truncate text-xs font-medium text-foreground"
						title={player.current.title}
					>
						{player.current.title}
					</p>
					<p class="truncate text-xs">{subtitle}</p>
				</div>
			{/if}
		</div>
		<Button
			tabindex={0}
			variant="ghost"
			size="icon-sm"
			class="shrink-0"
			aria-label={isLarge ? 'Smaller video' : 'Larger video'}
			onclick={toggleVideoSize}
		>
			{#if isLarge}<Minimize2Icon />{:else}<Maximize2Icon />{/if}
		</Button>
		<Button
			tabindex={0}
			variant="ghost"
			size="icon-sm"
			class="shrink-0"
			aria-label="Close player"
			onclick={stopPlayer}
		>
			<XIcon />
		</Button>
	</div>
	<div class="flex items-center gap-1 px-1 pb-1">
		<Button
			tabindex={0}
			variant="ghost"
			size="icon-sm"
			class="shrink-0"
			aria-label="Previous song"
			disabled={!player.current}
			onclick={playPrevious}
		>
			<SkipBackIcon />
		</Button>
		<Button
			tabindex={0}
			variant="ghost"
			size="icon-sm"
			class="shrink-0"
			aria-label={isLoading ? 'Loading' : isPlaying ? 'Pause' : 'Play'}
			disabled={!player.current || isLoading}
			onclick={togglePlayback}
		>
			{#if isLoading}
				<LoaderCircleIcon class="animate-spin motion-reduce:animate-none" />
			{:else if isPlaying}
				<PauseIcon />
			{:else}
				<PlayIcon />
			{/if}
		</Button>
		<Button
			tabindex={0}
			variant="ghost"
			size="icon-sm"
			class="shrink-0"
			aria-label="Next song"
			disabled={!player.current || !hasNext}
			onclick={playNext}
		>
			<SkipForwardIcon />
		</Button>
		<Slider
			type="single"
			class="mx-2 h-8 min-w-0 flex-1 cursor-pointer"
			min={0}
			max={Math.max(player.duration, 1)}
			step={1}
			bind:value={sliderValue}
			onpointerdown={() => (isScrubbing = true)}
			onValueCommit={commitSeek}
			disabled={!player.current || player.duration <= 0}
			aria-label="Seek"
			valueText={formatTime(player.position)}
		/>
		{#if player.current}
			{@const song = player.current}
			<div>
				<SongLinksMenu
					{song}
					label="Open in a music service"
					align="end"
					triggerSize="icon-sm"
				/>
			</div>
		{/if}
	</div>
	<div
		bind:this={hostElement}
		class="bg-black transition-[height] duration-300 motion-reduce:transition-none [&>iframe]:size-full {dragStart
			? '[&>iframe]:pointer-events-none'
			: ''}"
		style="height: {videoHeight};"
		data-testid="player-video"
	></div>
</div>
