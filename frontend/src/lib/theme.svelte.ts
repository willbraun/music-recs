import { getAppSettings, saveAppSettings, type AppSettings } from '#lib/api.js'
import { setMode } from 'mode-watcher'
import { toast } from 'svelte-sonner'

export type ThemeChoice = NonNullable<AppSettings['theme']>

// The choice is saved to the API for every profile. Its origin changes with the packaged app's port, so
// mode-watcher's localStorage copy cannot carry it across launches; it only avoids a flash before the load.
// Ignores a response that a choice made meanwhile has outdated.
let loadGeneration = 0
// Saves run one after another so the last choice is the one that is kept.
let saveQueue: Promise<void> = Promise.resolve()

export async function loadTheme() {
	const generation = ++loadGeneration
	try {
		const { theme } = await getAppSettings()
		if (generation === loadGeneration && theme !== null) setMode(theme)
	} catch {
		// The theme mode-watcher already has stays.
	}
}

export function chooseTheme(theme: ThemeChoice) {
	loadGeneration++
	setMode(theme)
	saveQueue = saveQueue
		.then(() => saveAppSettings({ theme }))
		.then(
			() => {},
			() =>
				void toast.error('Could not save your theme', {
					id: 'theme-error',
					duration: Infinity,
				})
		)
}
