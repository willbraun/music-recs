<script lang="ts">
	import Link from '#lib/components/Link.svelte'
	import { getSystem, type SystemInfo } from '#lib/api.js'
	import { onMount, type Snippet } from 'svelte'

	// The API reports where it stores data, since the folder differs by platform.
	let system = $state<SystemInfo | null>(null)

	onMount(() => {
		getSystem()
			.then((info) => (system = info))
			.catch(() => (system = null))
	})

	const SERVICES: { name: string; detail: string | Snippet }[] = [
		{
			name: 'GitHub',
			detail: 'Checks for new releases of the app.',
		},
		{
			name: 'Hugging Face',
			detail: 'Downloads model files and checks their size.',
		},
		{
			name: 'MusicBrainz and Cover Art Archive',
			detail: 'Looks up artist, title, album details, and artwork.',
		},
		{
			name: 'YouTube',
			detail: youtubeDetail,
		},
		{
			name: 'YouTube embedded player',
			detail:
				"Loads Google's embedded YouTube player to play the song. Google may set cookies and collect data under its own privacy policy.",
		},
		{
			name: 'YouTube Music',
			detail: 'Searches for songs.',
		},
	]

	const STORED = [
		'Profiles: names and avatars.',
		'Taste profiles: the genres and artists you like and dislike.',
		'Songs: the songs analyzed for each profile, the verdict and confidence score, and the search query that found them.',
		'Settings.',
	]

	const codeStyle = 'rounded bg-muted px-1 py-0.5 font-mono'
</script>

{#snippet youtubeDetail()}
	Fetches short clips for analysis and loads thumbnails as cover art fallback.
	See the
	<Link href="https://www.youtube.com/static?template=terms" external>
		YouTube terms of service</Link
	>.
{/snippet}

<svelte:head>
	<title>Privacy</title>
</svelte:head>

<main class="mx-auto flex max-w-3xl flex-col gap-10 px-6 py-12">
	<div class="flex flex-col gap-2">
		<h1 class="text-3xl font-semibold tracking-tight">Privacy</h1>
		<p class="text-muted-foreground">
			Music Recs runs on this computer. It has no accounts, no analytics and no
			telemetry, and the project operates no server that receives your data.
		</p>
	</div>

	<section class="flex flex-col gap-3" aria-labelledby="stored-heading">
		<h2 id="stored-heading" class="text-xl font-semibold">
			Data stored on this computer
		</h2>
		<ul class="flex list-disc flex-col gap-1.5 pl-5 text-muted-foreground">
			{#each STORED as item (item)}
				<li>{item}</li>
			{/each}
		</ul>
		<p class="text-muted-foreground">
			All of it is kept in a local database file named <code class={codeStyle}
				>app.db</code
			>
			in the app's data folder{#if system}: <code
					class={codeStyle + ' break-all'}>{system.data_dir}</code
				>{/if}. Delete that file to remove it. Downloaded models are cached
			separately{#if system}
				{' '}in
				<code class={codeStyle + ' break-all'}>{system.models_dir}</code>{/if}
			and can be removed from the Models page.
		</p>
	</section>

	<section class="flex flex-col gap-3" aria-labelledby="audio-heading">
		<h2 id="audio-heading" class="text-xl font-semibold">Audio</h2>
		<p class="text-muted-foreground">
			A short clip of each candidate song is temporarily saved, analyzed by a
			model running on this computer, and deleted right after. Clips are never
			uploaded or kept, and no music is stored.
		</p>
	</section>

	<section class="flex flex-col gap-3" aria-labelledby="network-heading">
		<h2 id="network-heading" class="text-xl font-semibold">Network requests</h2>
		<p class="text-muted-foreground">
			These services receive requests from your computer, including your IP
			address. Each one handles that data under its own terms and privacy
			policy.
		</p>
		<div class="overflow-hidden rounded-lg border">
			<table class="w-full text-left text-sm">
				<thead class="border-b bg-muted/50">
					<tr>
						<th scope="col" class="w-48 p-4 font-medium sm:w-64">Service</th>
						<th scope="col" class="p-4 font-medium">How Music Recs uses it</th>
					</tr>
				</thead>
				<tbody class="divide-y">
					{#each SERVICES as service (service.name)}
						<tr class="align-top">
							<th scope="row" class="p-4 font-medium">{service.name}</th>
							<td class="p-4 text-muted-foreground"
								>{#if typeof service.detail === 'string'}{service.detail}{:else}{@render service.detail()}{/if}</td
							>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
		<p class="text-muted-foreground">
			Search queries are generated from your taste, so a query sent to YouTube
			Music can reflect what you like. Links to Apple Music, Spotify and Tidal
			open in your browser only when you choose them, and those services then
			apply their own policies. Read Google's
			<Link href="https://policies.google.com/privacy" external>
				privacy policy</Link
			>
			for the embedded player.
		</p>
	</section>

	<section class="flex flex-col gap-3" aria-labelledby="control-heading">
		<h2 id="control-heading" class="text-xl font-semibold">Your control</h2>
		<p class="text-muted-foreground">
			You can delete the local database, remove models from the Models page, and
			avoid contacting the embedded YouTube player by not playing songs.
		</p>
	</section>

	<section class="flex flex-col gap-3" aria-labelledby="changes-heading">
		<h2 id="changes-heading" class="text-xl font-semibold">
			Changes and contact
		</h2>
		<p class="text-muted-foreground">
			Changes to this page are published with new versions of the app. For
			questions, open an issue on
			<Link href="https://github.com/willbraun/music-recs/issues" external>
				GitHub</Link
			>.
		</p>
	</section>
</main>
