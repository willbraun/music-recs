import { acceptYoutubeNotice, getYoutubeNotice } from '#lib/api.js'

export const YOUTUBE_NOTICE_TEXT =
	"Music Recs downloads short audio clips from YouTube for analysis. YouTube's Terms of Service do not allow downloading content this way, so using this feature may violate them. Use it at your own risk and only if you accept that. The app is not affiliated with or endorsed by YouTube."

export type YoutubeNoticeStatus = 'loading' | 'ready' | 'error'

export const youtubeNotice = $state({
	status: 'loading' as YoutubeNoticeStatus,
	accepted: false,
	// "Not now" hides the dialog until a run is attempted or the app restarts.
	isDismissed: false,
	error: null as string | null,
})

export async function loadYoutubeNotice() {
	try {
		youtubeNotice.accepted = (await getYoutubeNotice()).accepted
		youtubeNotice.status = 'ready'
	} catch {
		// The API refuses runs until the notice is accepted, so a failed load cannot skip it.
		youtubeNotice.status = 'error'
	}
}

export async function acceptNotice() {
	youtubeNotice.error = null
	try {
		await acceptYoutubeNotice()
		youtubeNotice.accepted = true
	} catch (error) {
		youtubeNotice.error =
			error instanceof Error ? error.message : 'Could not save your choice'
	}
}

export function dismissNotice() {
	youtubeNotice.isDismissed = true
}

// False, and the dialog reopened, when a run must wait for the acknowledgement.
export function requireYoutubeNotice(): boolean {
	if (youtubeNotice.status !== 'ready' || youtubeNotice.accepted) return true
	youtubeNotice.isDismissed = false
	return false
}
