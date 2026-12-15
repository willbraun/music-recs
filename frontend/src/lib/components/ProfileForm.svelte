<script lang="ts">
	import { ApiError, type Profile } from '#lib/api.js'
	import * as Alert from '#lib/components/ui/alert/index.js'
	import { Button } from '#lib/components/ui/button/index.js'
	import * as Dialog from '#lib/components/ui/dialog/index.js'
	import { Input } from '#lib/components/ui/input/index.js'
	import { Label } from '#lib/components/ui/label/index.js'
	import { cn } from '#lib/utils.js'
	import { toast } from 'svelte-sonner'
	import ProfileAvatar from './ProfileAvatar.svelte'

	const AVATAR_CHOICES = [
		'🎸',
		'🎹',
		'🎧',
		'🎤',
		'🥁',
		'🎷',
		'🎺',
		'🎻',
		'🦊',
		'🐼',
		'🐯',
		'🦄',
		'🐙',
		'🦉',
		'🐸',
		'🐧',
		'🐮',
		'🦁',
		'🐵',
		'🐶',
		'🍕',
		'🍪',
		'🌵',
		'🌈',
		'🔥',
		'🌙',
		'🚀',
		'👾',
		'🤖',
		'🏆',
	]
	const MAX_NAME_CHARS = 30
	// Mirrors the API's avatar rule: any letter, digit or whitespace makes it invalid.
	const AVATAR_FORBIDDEN_CHARS = /[\p{L}\p{N}\s]/u
	const graphemeSegmenter = new Intl.Segmenter()

	let {
		profile,
		submitLabel = 'Save',
		cancelHref,
		onsubmit,
		ondelete,
	}: {
		profile?: Profile
		submitLabel?: string
		cancelHref?: string
		onsubmit: (input: { name: string; avatar: string }) => Promise<void>
		ondelete?: () => Promise<void>
	} = $props()

	// Initial values only: the edit page remounts this form per profile.
	// svelte-ignore state_referenced_locally
	let name = $state(profile?.name ?? '')
	// svelte-ignore state_referenced_locally
	let avatar = $state(profile?.avatar ?? AVATAR_CHOICES[0])
	let isSaving = $state(false)
	let isDeleting = $state(false)
	let isConfirmingDelete = $state(false)
	let errorMessage: string | null = $state(null)

	const trimmedName = $derived(name.trim())
	const isAvatarValid = $derived(
		avatar.trim().length > 0 && !AVATAR_FORBIDDEN_CHARS.test(avatar)
	)
	const canSave = $derived(trimmedName.length > 0 && isAvatarValid && !isSaving)

	function splitGraphemes(text: string) {
		return Array.from(graphemeSegmenter.segment(text), ({ segment }) => segment)
	}

	// Blocks non-emoji text before it reaches the input, so it never flashes, and
	// keeps the avatar to one grapheme (a flag or ZWJ sequence is more than 2 UTF-16 units).
	function restrictAvatarInput(
		event: InputEvent & { currentTarget: HTMLInputElement }
	) {
		const text = event.data ?? event.dataTransfer?.getData('text/plain') ?? ''
		if (!text) return
		if (AVATAR_FORBIDDEN_CHARS.test(text)) return event.preventDefault()
		const input = event.currentTarget
		const next =
			input.value.slice(0, input.selectionStart ?? 0) +
			text +
			input.value.slice(input.selectionEnd ?? 0)
		if (splitGraphemes(next).length <= 1) return
		// A new emoji replaces the current one rather than being rejected.
		event.preventDefault()
		avatar = splitGraphemes(text).at(-1) ?? avatar
	}

	async function submitProfile(event: SubmitEvent) {
		event.preventDefault()
		if (!canSave) return
		isSaving = true
		errorMessage = null
		try {
			await onsubmit({ name: trimmedName, avatar: avatar.trim() })
		} catch (error) {
			const message =
				error instanceof Error ? error.message : 'Could not save the profile'
			// The API explains 422s, such as an avatar that is not an emoji.
			if (error instanceof ApiError && error.status === 422)
				errorMessage = message
			else toast.error(message, { duration: Infinity })
		} finally {
			isSaving = false
		}
	}

	async function confirmDelete() {
		if (!ondelete) return
		isDeleting = true
		try {
			await ondelete()
		} catch (error) {
			isConfirmingDelete = false
			toast.error(
				error instanceof Error ? error.message : 'Could not delete the profile',
				{ duration: Infinity }
			)
		} finally {
			isDeleting = false
		}
	}
</script>

<form class="flex flex-col gap-8" onsubmit={submitProfile}>
	<div class="flex items-center gap-6">
		<ProfileAvatar {avatar} class="size-24 shrink-0 text-6xl" />
		<div class="flex w-full flex-col gap-2">
			<Label for="profile-name" class="text-lg font-medium">Name</Label>
			<Input
				id="profile-name"
				bind:value={name}
				maxlength={MAX_NAME_CHARS}
				placeholder="Profile name"
				autocomplete="off"
				class="bg-card text-card-foreground"
			/>
		</div>
	</div>

	<fieldset class="flex flex-col gap-3">
		<legend class="mb-3 text-lg font-medium">Avatar</legend>
		<div class="flex flex-wrap gap-2" role="radiogroup" aria-label="Avatar">
			{#each AVATAR_CHOICES as choice}
				<button
					type="button"
					role="radio"
					aria-checked={avatar === choice}
					aria-label="Use {choice} as avatar"
					tabindex={0}
					class={cn(
						'flex size-11 cursor-pointer items-center justify-center rounded-md text-2xl outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring',
						avatar === choice && 'bg-muted ring-2 ring-primary'
					)}
					onclick={() => (avatar = choice)}>{choice}</button
				>
			{/each}
		</div>
		<div class="flex items-center gap-3">
			<Label for="profile-avatar" class="text-sm text-muted-foreground"
				>Or type your own emoji</Label
			>
			<Input
				id="profile-avatar"
				bind:value={avatar}
				class="w-24 bg-card text-center text-lg text-card-foreground"
				autocomplete="off"
				onbeforeinput={restrictAvatarInput}
			/>
		</div>
		{#if avatar.trim().length > 0 && !isAvatarValid}
			<p class="text-sm text-destructive" role="alert">
				The avatar must be an emoji, not letters or numbers.
			</p>
		{/if}
	</fieldset>

	{#if errorMessage}
		<Alert.Root variant="destructive">
			<Alert.Description>{errorMessage}</Alert.Description>
		</Alert.Root>
	{/if}

	<div class="flex items-center gap-3">
		{#if ondelete}
			<Button
				tabindex={0}
				type="button"
				variant="destructive"
				onclick={() => (isConfirmingDelete = true)}>Delete profile</Button
			>
		{/if}
		<div class="ml-auto flex items-center gap-3">
			{#if cancelHref}
				<Button href={cancelHref} variant="outline" tabindex={0}>Cancel</Button>
			{/if}
			<Button type="submit" disabled={!canSave} tabindex={0}
				>{submitLabel}</Button
			>
		</div>
	</div>
</form>

{#if ondelete}
	<Dialog.Root bind:open={isConfirmingDelete}>
		<Dialog.Content showCloseButton={false}>
			<Dialog.Header>
				<Dialog.Title>Delete {profile?.name}?</Dialog.Title>
				<Dialog.Description>
					This permanently removes the profile's taste and songs.
				</Dialog.Description>
			</Dialog.Header>
			<Dialog.Footer>
				<Button
					tabindex={0}
					type="button"
					variant="outline"
					onclick={() => (isConfirmingDelete = false)}>Cancel</Button
				>
				<Button
					tabindex={0}
					type="button"
					variant="destructive"
					disabled={isDeleting}
					onclick={confirmDelete}>Delete</Button
				>
			</Dialog.Footer>
		</Dialog.Content>
	</Dialog.Root>
{/if}
