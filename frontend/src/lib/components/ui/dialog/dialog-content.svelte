<script lang="ts">
	import XIcon from '#lib/components/icons/X.svelte'
	import { Button } from '#lib/components/ui/button/index.js'
	import { cn, type WithoutChildrenOrChild } from '#lib/utils.js'
	import { Dialog as DialogPrimitive } from 'bits-ui'
	import type { ComponentProps, Snippet } from 'svelte'
	import DialogPortal from './dialog-portal.svelte'
	import * as Dialog from './index.js'

	let {
		ref = $bindable(null),
		class: className,
		portalProps,
		children,
		showCloseButton = true,
		overlayClass,
		wrapperClass,
		...restProps
	}: WithoutChildrenOrChild<DialogPrimitive.ContentProps> & {
		portalProps?: WithoutChildrenOrChild<ComponentProps<typeof DialogPortal>>
		children: Snippet
		showCloseButton?: boolean
		overlayClass?: string
		wrapperClass?: string
	} = $props()
</script>

<DialogPortal {...portalProps}>
	<Dialog.Overlay class={overlayClass} />
	<!-- Flex centering instead of translate: a translated, animated dialog can land on a different pixel when the animation ends in Safari. -->
	<div
		class={cn(
			'pointer-events-none fixed inset-0 z-50 grid place-items-center',
			wrapperClass
		)}
	>
		<DialogPrimitive.Content
			bind:ref
			data-slot="dialog-content"
			class={cn(
				'pointer-events-auto relative grid w-full max-w-[calc(100%-2rem)] gap-6 rounded-xl bg-popover p-6 text-sm text-popover-foreground ring-1 ring-foreground/10 duration-100 outline-none sm:max-w-md data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95 data-closed:animate-out data-closed:fade-out-0 data-closed:zoom-out-95',
				className
			)}
			{...restProps}
		>
			{@render children?.()}
			{#if showCloseButton}
				<DialogPrimitive.Close data-slot="dialog-close">
					{#snippet child({ props })}
						<Button
							variant="ghost"
							class="absolute top-4 right-4"
							size="icon-sm"
							{...props}
						>
							<XIcon />
							<span class="sr-only">Close</span>
						</Button>
					{/snippet}
				</DialogPrimitive.Close>
			{/if}
		</DialogPrimitive.Content>
	</div>
</DialogPortal>
