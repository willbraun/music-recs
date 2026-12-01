import {
	getApiProfileId,
	getDiscoverSettings,
	saveDiscoverSettings,
	type DiscoverSettings,
} from '#lib/api.js'
import { toast } from 'svelte-sonner'

export const MIN_COUNT = 1
export const MAX_COUNT = 50
// Used until the profile saves settings: the API has no defaults of its own.
export const DEFAULT_COUNT = 4
export const DEFAULT_EXPLORATION = 50

function clamp(value: number, min: number, max: number): number {
	return Math.min(max, Math.max(min, Math.round(value)))
}

// The active profile's choices. They are saved to the API, so they survive restarting the app.
// A run takes the values when it starts, so editing during a run applies to the next one.
export const discoverSettings: DiscoverSettings = $state({
	count: DEFAULT_COUNT,
	exploration: DEFAULT_EXPLORATION,
})

export const discoverSettingsLoad: { isLoading: boolean } = $state({
	isLoading: false,
})

// Ignores a response that an edit, a newer load or a profile switch has outdated.
let loadGeneration = 0
// Saves run one after another so the last edit is the one that is kept.
let saveQueue: Promise<void> = Promise.resolve()

export async function loadDiscoverSettings() {
	const generation = ++loadGeneration
	discoverSettingsLoad.isLoading = true
	try {
		const stored = await getDiscoverSettings()
		if (generation !== loadGeneration) return
		if (stored.count !== null)
			discoverSettings.count = clamp(stored.count, MIN_COUNT, MAX_COUNT)
		if (stored.exploration !== null)
			discoverSettings.exploration = clamp(stored.exploration, 0, 100)
	} catch {
		// Discover still works with the values it has.
	} finally {
		if (generation === loadGeneration) discoverSettingsLoad.isLoading = false
	}
}

export function resetDiscoverSettings() {
	loadGeneration++
	discoverSettings.count = DEFAULT_COUNT
	discoverSettings.exploration = DEFAULT_EXPLORATION
	discoverSettingsLoad.isLoading = false
}

function persistDiscoverSettings() {
	loadGeneration++
	discoverSettingsLoad.isLoading = false
	const settings = { ...discoverSettings }
	const profileId = getApiProfileId()
	saveQueue = saveQueue
		.then(() => saveDiscoverSettings(settings, profileId))
		.then(
			() => {},
			() =>
				void toast.error('Could not save your settings', {
					id: 'discover-settings-error',
					duration: Infinity,
				})
		)
}

export function setDiscoverCount(count: number) {
	discoverSettings.count = clamp(count, MIN_COUNT, MAX_COUNT)
	persistDiscoverSettings()
}

export function setDiscoverExploration(exploration: number) {
	discoverSettings.exploration = clamp(exploration, 0, 100)
	persistDiscoverSettings()
}
