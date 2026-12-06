<script lang="ts">
	import type { ModelDownload, ModelDownloadState } from '#lib/api.js'
	import { findModelStatus } from '#lib/modelCache.svelte.js'
	import ExternalLinkIcon from '@lucide/svelte/icons/external-link'
	import DownloadProgress from './DownloadProgress.svelte'

	// Without a download, the panel is the pre-download state and shows the model's purpose.
	let {
		download,
		modelId,
		state = 'downloading',
	}: {
		download?: ModelDownload
		modelId?: string
		state?: ModelDownloadState
	} = $props()

	let id = $derived(modelId ?? download?.model ?? '')
	let model = $derived(findModelStatus(id))
	// A model the API does not list falls back to its id and its Hugging Face page.
	let name = $derived(model?.name ?? id)
	let url = $derived(model?.url ?? `https://huggingface.co/${id}`)
	let purpose = $derived(model?.purpose)
</script>

<section
	class="flex w-full flex-col gap-2 rounded-lg border bg-card p-4 text-left text-sm text-card-foreground"
	aria-label="Model download"
>
	<span class="flex min-w-0 items-center gap-1.5">
		<span class="truncate font-medium">{name}</span>
		<a
			class="shrink-0 rounded-sm text-muted-foreground outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring"
			href={url}
			target="_blank"
			rel="noopener noreferrer"
			aria-label="Open {name} on Hugging Face"
			title="Open on Hugging Face"
		>
			<ExternalLinkIcon class="size-4" />
		</a>
	</span>
	{#if download}
		<DownloadProgress {download} {state} {name} />
	{:else if purpose}
		<p class="text-muted-foreground">{purpose}</p>
	{/if}
</section>
