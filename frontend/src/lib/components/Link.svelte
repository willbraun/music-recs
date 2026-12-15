<script lang="ts">
	import { cn } from '#lib/utils.js'
	import type { Snippet } from 'svelte'
	import type { HTMLAnchorAttributes } from 'svelte/elements'

	type Props = Omit<HTMLAnchorAttributes, 'children'> & {
		// Text links are underlined; icon links wrap a bare icon and need an aria-label.
		variant?: 'text' | 'icon'
		external?: boolean
		children: Snippet
	}

	let {
		variant = 'text',
		external = false,
		class: className,
		children,
		...rest
	}: Props = $props()

	const VARIANT_CLASS = {
		text: 'underline underline-offset-4 hover:text-foreground',
		icon: 'shrink-0 text-muted-foreground hover:text-foreground',
	}
</script>

<!-- Explicit tabindex keeps links in the tab order in the desktop webview. -->
<!-- svelte-ignore a11y_no_noninteractive_tabindex -->
<a
	tabindex={0}
	target={external ? '_blank' : undefined}
	rel={external ? 'noopener noreferrer' : undefined}
	class={cn(
		'rounded-sm outline-none focus-visible:ring-2 focus-visible:ring-ring',
		VARIANT_CLASS[variant],
		className
	)}
	{...rest}
>
	{@render children()}
</a>
