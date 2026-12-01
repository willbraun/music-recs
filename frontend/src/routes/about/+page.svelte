<script lang="ts">
	import { Button } from '#lib/components/ui/button/index.js'
	import { MODELS } from '#lib/models.js'
	import { checkForUpdates, RELEASES_URL, update } from '#lib/update.svelte.js'
	import ExternalLinkIcon from '@lucide/svelte/icons/external-link'
	import RefreshCwIcon from '@lucide/svelte/icons/refresh-cw'

	const LINK_CLASS =
		'rounded-sm underline underline-offset-4 outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring'

	const STEPS = [
		'Your taste profile describes the genres and artists you like and dislike.',
		'A language model turns that taste into search queries, unless you search for something yourself.',
		'The queries are searched on YouTube Music, and a short clip is taken from the middle of each studio song.',
		'An audio model listens to each clip and decides whether you would like it, with a confidence score.',
		'Songs you would like are recommended, and album artwork is looked up for each one.',
	]

	// Estimates from the model sizes, not measured minimums.
	const REQUIREMENTS = [
		{
			name: 'Disk Space',
			detail:
				'At least 12 GB free for the two models, which are stored in the Hugging Face cache.',
		},
		{
			name: 'Memory',
			detail:
				'16 GB or more of unified memory. The models load one at a time, so peak usage is around 9 GB while MOSS Music analyzes a clip, which covers its weights (about 8 GB) plus working memory for the audio. The rest is left for macOS and your other apps.',
		},
		{
			name: 'Processor',
			detail: 'Apple Silicon',
		},
		{
			name: 'Operating System',
			detail: 'macOS',
		},
		{
			name: 'Internet',
			detail:
				'Needed to download the models from Hugging Face, search and fetch audio from YouTube Music, look up artwork from MusicBrainz and the Cover Art Archive, and check GitHub for new releases.',
		},
	]
</script>

<svelte:head>
	<title>About</title>
</svelte:head>

<main class="mx-auto flex max-w-3xl flex-col gap-10 px-6 py-12">
	<div class="flex flex-col gap-2">
		<h1 class="text-3xl font-semibold tracking-tight">About</h1>
		<p class="text-muted-foreground">
			Music Recs finds music online, analyzes it with an audio model running on
			this computer, and recommends songs based on your musical taste. Your
			taste and the songs it analyzes are stored locally.
		</p>
		<p class="mt-4 text-muted-foreground">
			Version {__APP_VERSION__} · © 2026 Will Braun ·
			<a
				class={LINK_CLASS}
				href="/licenses/mit.txt"
				target="_blank"
				rel="noopener noreferrer"
			>
				MIT License</a
			>
			·
			<a
				class={LINK_CLASS}
				href="https://github.com/willbraun/music-recs"
				target="_blank"
				rel="noopener noreferrer"
			>
				GitHub</a
			>
		</p>
		<div class="flex flex-wrap items-center gap-3 text-sm">
			{#if update.latestVersion}
				<Button
					href={RELEASES_URL}
					target="_blank"
					rel="noopener noreferrer"
					size="sm"
				>
					Version {update.latestVersion} is available
					<ExternalLinkIcon aria-hidden="true" />
				</Button>
			{:else}
				<Button
					size="sm"
					disabled={update.status === 'checking'}
					onclick={() => checkForUpdates()}
				>
					{update.status === 'checking' ? 'Checking...' : 'Check for updates'}
					<RefreshCwIcon
						class={update.status === 'checking'
							? 'animate-spin motion-reduce:animate-none'
							: ''}
						aria-hidden="true"
					/>
				</Button>
				<p class="text-muted-foreground" role="status">
					{#if update.status === 'up-to-date'}
						You're up to date.
					{:else if update.status === 'error'}
						Could not check for updates: {update.error}
					{/if}
				</p>
			{/if}
		</div>
	</div>

	<section class="flex flex-col gap-3" aria-labelledby="how-heading">
		<h2 id="how-heading" class="text-xl font-semibold">How It Works</h2>
		<ol class="flex list-decimal flex-col gap-1.5 pl-5 text-muted-foreground">
			{#each STEPS as step (step)}
				<li>{step}</li>
			{/each}
		</ol>
	</section>

	<section class="flex flex-col gap-3" aria-labelledby="requirements-heading">
		<h2 id="requirements-heading" class="text-xl font-semibold">
			System Requirements
		</h2>
		<dl class="flex flex-col divide-y rounded-lg border text-sm">
			{#each REQUIREMENTS as requirement (requirement.name)}
				<div class="flex flex-col gap-1 p-4 sm:flex-row sm:gap-6">
					<dt class="w-36 shrink-0 font-medium">{requirement.name}</dt>
					<dd class="text-muted-foreground">{requirement.detail}</dd>
				</div>
			{/each}
		</dl>
	</section>

	<section class="flex flex-col gap-3" aria-labelledby="licenses-heading">
		<h2 id="licenses-heading" class="text-xl font-semibold">Model Licenses</h2>
		<p class="text-muted-foreground">
			This application supports {MODELS.map((model) => model.name).join(
				' and '
			)}, which are both licensed under the
			<a
				class={LINK_CLASS}
				href="/licenses/apache-2.0.txt"
				target="_blank"
				rel="noopener noreferrer"
			>
				Apache License 2.0</a
			>. The models are downloaded separately from their respective repositories
			and are not bundled with this application.
		</p>
		<ul class="flex list-disc flex-col gap-1.5 pl-5 text-muted-foreground">
			{#each MODELS as model (model.id)}
				<li>
					<a
						class={LINK_CLASS}
						href={model.url}
						target="_blank"
						rel="noopener noreferrer"
					>
						{model.name}
					</a>
				</li>
			{/each}
		</ul>
	</section>
</main>
