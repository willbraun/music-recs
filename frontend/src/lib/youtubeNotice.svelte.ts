import { acknowledgeYoutubeNotice, getYoutubeNotice } from '#lib/api.js'

// The notice is acknowledged once for the whole app, so it is kept in the API rather than per profile.
export const youtubeNotice: {
	status: 'loading' | 'ready' | 'error'
	isAcknowledged: boolean
} = $state({ status: 'loading', isAcknowledged: false })

let loading: Promise<void> | null = null

export function loadYoutubeNotice(): Promise<void> {
	loading ??= getYoutubeNotice().then(
		(notice) => {
			youtubeNotice.isAcknowledged = notice.acknowledged_at !== null
			youtubeNotice.status = 'ready'
		},
		() => {
			// Without an answer the notice is shown, and acknowledging it can retry.
			youtubeNotice.status = 'error'
			loading = null
		}
	)
	return loading
}

export async function acknowledgeNotice(): Promise<void> {
	await acknowledgeYoutubeNotice()
	youtubeNotice.isAcknowledged = true
	youtubeNotice.status = 'ready'
}
