<script lang="ts">
	import { Button } from '#lib/components/ui/button/index.js'
	import * as Dialog from '#lib/components/ui/dialog/index.js'
	import {
		acceptNotice,
		dismissNotice,
		YOUTUBE_NOTICE_TEXT,
		youtubeNotice,
	} from '#lib/youtubeNotice.svelte.js'

	const isOpen = $derived(
		youtubeNotice.status === 'ready' &&
			!youtubeNotice.accepted &&
			!youtubeNotice.isDismissed
	)
</script>

<Dialog.Root
	bind:open={
		() => isOpen,
		(next) => {
			if (!next) dismissNotice()
		}
	}
>
	<Dialog.Content showCloseButton={false}>
		<Dialog.Header>
			<Dialog.Title>Before you start</Dialog.Title>
			<Dialog.Description>{YOUTUBE_NOTICE_TEXT}</Dialog.Description>
		</Dialog.Header>
		{#if youtubeNotice.error}
			<p class="text-sm text-destructive" role="alert">
				{youtubeNotice.error}
			</p>
		{/if}
		<Dialog.Footer>
			<Button type="button" variant="outline" onclick={dismissNotice}>
				Not now
			</Button>
			<Button type="button" onclick={acceptNotice}>I understand</Button>
		</Dialog.Footer>
	</Dialog.Content>
</Dialog.Root>
