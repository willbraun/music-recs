<script lang="ts">
	import { Button } from '#lib/components/ui/button/index.js'
	import { Checkbox } from '#lib/components/ui/checkbox/index.js'
	import * as Dialog from '#lib/components/ui/dialog/index.js'
	import { Label } from '#lib/components/ui/label/index.js'
	import { acknowledgeNotice } from '#lib/youtubeNotice.svelte.js'
	import { tick } from 'svelte'
	import { toast } from 'svelte-sonner'

	let {
		open = $bindable(false),
		onContinue,
	}: { open?: boolean; onContinue: () => void } = $props()

	let isChecked = $state(false)
	let isSaving = $state(false)
	let checkbox: HTMLButtonElement | null = $state(null)

	$effect(() => {
		if (!open) isChecked = false
	})

	async function continueAfterAcknowledging() {
		// aria-disabled keeps the button focusable, so the click is guarded here.
		if (!isChecked || isSaving) return
		isSaving = true
		try {
			await acknowledgeNotice()
		} catch {
			toast.error('Could not save your acknowledgement', {
				id: 'youtube-notice-error',
				duration: Infinity,
			})
			return
		} finally {
			isSaving = false
		}
		open = false
		onContinue()
	}
</script>

<Dialog.Root bind:open>
	<Dialog.Content
		onOpenAutoFocus={(event) => {
			// Focus the first control to act on, not the Terms link.
			event.preventDefault()
			void tick().then(() => checkbox?.focus())
		}}
	>
		<Dialog.Header>
			<Dialog.Title>YouTube content notice</Dialog.Title>
			<Dialog.Description>
				This app temporarily downloads short audio clips from YouTube for
				analysis.
			</Dialog.Description>
		</Dialog.Header>
		<p class="text-sm text-muted-foreground">
			YouTube's Terms of Service may restrict downloading or otherwise accessing
			YouTube content outside of features provided by YouTube. By continuing,
			you acknowledge that your use of this feature may be subject to those
			terms.
		</p>
		<a
			class="text-sm underline underline-offset-4"
			href="https://www.youtube.com/static?template=terms"
			target="_blank"
			rel="noopener noreferrer"
			tabindex={0}>View YouTube Terms of Service</a
		>
		<div class="flex items-center gap-2">
			<Checkbox
				bind:ref={checkbox}
				id="youtube-notice-understand"
				tabindex={0}
				bind:checked={isChecked}
			/>
			<Label for="youtube-notice-understand">I understand</Label>
		</div>
		<Dialog.Footer>
			<Dialog.Close>
				{#snippet child({ props })}
					<Button tabindex={0} variant="outline" {...props}>Cancel</Button>
				{/snippet}
			</Dialog.Close>
			<Button
				tabindex={0}
				type="button"
				aria-disabled={!isChecked || isSaving}
				class={!isChecked || isSaving ? 'opacity-50' : ''}
				onclick={continueAfterAcknowledging}
			>
				Continue
			</Button>
		</Dialog.Footer>
	</Dialog.Content>
</Dialog.Root>
