<script lang="ts">
	const LINK_CLASS =
		'rounded-sm underline underline-offset-4 outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring'

	// Every request the app makes leaves this computer, so each is listed with what it sends.
	const SERVICES = [
		{
		name: 'YouTube Music and YouTube',
		detail:
			"Search queries and video IDs are used to find songs and download short clips for analysis. This type of downloading may be restricted by YouTube's Terms of Service.",
		},
		{
			name: 'YouTube embedded player',
			detail:
				'Loads Google scripts and plays the song when you open it. Google may set cookies and collect data under its own privacy policy.',
		},
		{
			name: 'MusicBrainz and Cover Art Archive',
			detail:
				'Artist, title and album names, to look up album details and artwork.',
		},
		{
			name: 'Hugging Face',
			detail:
				'Model downloads. Nothing about you is sent beyond the request itself.',
		},
		{
			name: 'GitHub',
			detail: 'A request for the latest release, to check for updates.',
		},
	]

	const STORED = [
		'Profiles: names and avatars.',
		'Taste profiles: the genres and artists you like and dislike.',
		'Songs: the songs analyzed for each profile, the verdict and confidence score, and the search query that found them.',
		'Settings.',
	]
</script>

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
			All of it is kept in a local database file named app.db in the app's data
			folder. Delete that file to remove it. Downloaded models are cached
			separately and can be removed from the Models page.
		</p>
	</section>

	<section class="flex flex-col gap-3" aria-labelledby="audio-heading">
		<h2 id="audio-heading" class="text-xl font-semibold">Audio</h2>
		<p class="text-muted-foreground">
			A short clip of each candidate song is saved to a temporary folder,
			analyzed by a model running on this computer, and deleted right after.
			Clips are never uploaded or kept, and no music is stored.
		</p>
	</section>

	<section class="flex flex-col gap-3" aria-labelledby="network-heading">
		<h2 id="network-heading" class="text-xl font-semibold">Network requests</h2>
		<p class="text-muted-foreground">
			These services receive requests from your computer, including your IP
			address. Each one handles that data under its own terms and privacy
			policy.
		</p>
		<dl class="flex flex-col divide-y rounded-lg border text-sm">
			{#each SERVICES as service (service.name)}
				<div class="flex flex-col gap-1 p-4 sm:flex-row sm:gap-6">
					<dt class="w-48 shrink-0 font-medium">{service.name}</dt>
					<dd class="text-muted-foreground">{service.detail}</dd>
				</div>
			{/each}
		</dl>
		<p class="text-muted-foreground">
			Search queries are generated from your taste, so a query sent to YouTube
			Music can reflect what you like. Links to Apple Music, Spotify and Tidal
			open in your browser only when you choose them, and those services then
			apply their own policies. Read Google's
			<a
				class={LINK_CLASS}
				href="https://policies.google.com/privacy"
				target="_blank"
				rel="noopener noreferrer"
			>
				privacy policy</a
			>
			for the embedded player.
		</p>
	</section>

	<section class="flex flex-col gap-3" aria-labelledby="control-heading">
		<h2 id="control-heading" class="text-xl font-semibold">Your control</h2>
		<p class="text-muted-foreground">
			You can delete the local database, remove models from the Models page, and
			avoid contacting YouTube's player by not opening songs. The app is not
			directed at children.
		</p>
	</section>

	<section class="flex flex-col gap-3" aria-labelledby="changes-heading">
		<h2 id="changes-heading" class="text-xl font-semibold">
			Changes and contact
		</h2>
		<p class="text-muted-foreground">
			Changes to this page are published with new versions of the app. For
			questions, open an issue on
			<a
				class={LINK_CLASS}
				href="https://github.com/willbraun/music-recs/issues"
				target="_blank"
				rel="noopener noreferrer"
			>
				GitHub</a
			>.
		</p>
	</section>
</main>
