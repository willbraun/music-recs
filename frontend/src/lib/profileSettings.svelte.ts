import {
	getApiProfileId,
	getProfileSettings,
	saveProfileSettings,
	type DiscoverSettings,
	type Theme,
} from '#lib/api.js'
import { mode, resetMode, setMode } from 'mode-watcher'
import { toast } from 'svelte-sonner'

export const MIN_COUNT = 1
export const MAX_COUNT = 50
// Used until the profile saves settings: the API has no defaults of its own.
export const DEFAULT_COUNT = 4
export const DEFAULT_EXPLORATION = 50
// The slider fires on every step of a drag; the value is saved once it has been still this long.
export const EXPLORATION_SAVE_DELAY_MS = 500

function clamp(value: number, min: number, max: number): number {
	return Math.min(max, Math.max(min, Math.round(value)))
}

// The active profile's Discover choices. They are saved to the API, so they survive restarting the app.
// A run takes the values when it starts, so editing during a run applies to the next one.
export const discoverSettings: DiscoverSettings = $state({
	count: DEFAULT_COUNT,
	exploration: DEFAULT_EXPLORATION,
})

export const profileSettingsLoad: { isLoading: boolean } = $state({
	isLoading: false,
})

// The theme is the active profile's too, but mode-watcher holds it. Its localStorage copy cannot carry it across
// launches (the packaged app's port, and so its origin, changes); it only avoids a flash before the load.

// Ignores a response that a profile switch or a newer load has outdated.
let loadGeneration = 0
// Settings edited since the load began; the load keeps those edits instead of overwriting them.
let editedSinceLoad = { discover: false, theme: false }
// Saves run one after another so the last edit is the one that is kept.
let saveQueue: Promise<void> = Promise.resolve()

// A profile without a saved theme follows the OS.
export async function loadProfileSettings() {
	flushPendingExplorationSave()
	const generation = ++loadGeneration
	editedSinceLoad = { discover: false, theme: false }
	profileSettingsLoad.isLoading = true
	try {
		// A save made just before, such as a new profile's theme, must land before it is read back.
		await saveQueue
		const stored = await getProfileSettings()
		if (generation !== loadGeneration) return
		if (!editedSinceLoad.discover) {
			if (stored.count !== null)
				discoverSettings.count = clamp(stored.count, MIN_COUNT, MAX_COUNT)
			if (stored.exploration !== null)
				discoverSettings.exploration = clamp(stored.exploration, 0, 100)
		}
		if (!editedSinceLoad.theme) {
			if (stored.theme === null) resetMode()
			else setMode(stored.theme)
		}
	} catch {
		// Discover still works with the values it has, and the theme mode-watcher already has stays.
	} finally {
		if (generation === loadGeneration) profileSettingsLoad.isLoading = false
	}
}

export function resetProfileSettings() {
	flushPendingExplorationSave()
	loadGeneration++
	discoverSettings.count = DEFAULT_COUNT
	discoverSettings.exploration = DEFAULT_EXPLORATION
	profileSettingsLoad.isLoading = false
}

// The profile is captured now so a save queued before a profile switch still lands on its own profile.
function persistSettings(
	settings: Partial<DiscoverSettings & { theme: Theme }>,
	profileId: number | null = getApiProfileId()
) {
	saveQueue = saveQueue
		.then(() => saveProfileSettings(settings, profileId))
		.then(
			() => {},
			() =>
				void toast.error('Could not save your settings', {
					id: 'profile-settings-error',
					duration: Infinity,
				})
		)
}

function persistDiscoverSettings() {
	editedSinceLoad.discover = true
	persistSettings({ ...discoverSettings })
}

export function setDiscoverCount(count: number) {
	discoverSettings.count = clamp(count, MIN_COUNT, MAX_COUNT)
	persistDiscoverSettings()
}

// The settings and profile are captured on each edit so a save still lands on its own profile after a switch.
let pendingExplorationSave: {
	timer: ReturnType<typeof setTimeout>
	settings: DiscoverSettings
	profileId: number | null
} | null = null

function flushPendingExplorationSave() {
	if (!pendingExplorationSave) return
	const { timer, settings, profileId } = pendingExplorationSave
	clearTimeout(timer)
	pendingExplorationSave = null
	persistSettings(settings, profileId)
}

export function setDiscoverExploration(exploration: number) {
	discoverSettings.exploration = clamp(exploration, 0, 100)
	editedSinceLoad.discover = true
	if (pendingExplorationSave) clearTimeout(pendingExplorationSave.timer)
	pendingExplorationSave = {
		timer: setTimeout(flushPendingExplorationSave, EXPLORATION_SAVE_DELAY_MS),
		settings: { ...discoverSettings },
		profileId: getApiProfileId(),
	}
}

export function chooseTheme(theme: Theme) {
	editedSinceLoad.theme = true
	setMode(theme)
	persistSettings({ theme })
}

// A new profile starts with the theme showing now.
export function saveCurrentThemeForProfile(profileId: number) {
	if (mode.current) persistSettings({ theme: mode.current }, profileId)
}
