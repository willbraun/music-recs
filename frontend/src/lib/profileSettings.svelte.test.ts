import type { ProfileSettings } from '#lib/api.js'
import { mode, resetMode, setMode, userPrefersMode } from 'mode-watcher'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const {
	getProfileSettingsMock,
	saveProfileSettingsMock,
	getApiProfileIdMock,
	toastErrorMock,
} = vi.hoisted(() => ({
	getProfileSettingsMock: vi.fn(),
	saveProfileSettingsMock: vi.fn(),
	getApiProfileIdMock: vi.fn(),
	toastErrorMock: vi.fn(),
}))

vi.mock('#lib/api.js', () => ({
	getProfileSettings: getProfileSettingsMock,
	saveProfileSettings: saveProfileSettingsMock,
	getApiProfileId: getApiProfileIdMock,
}))
vi.mock('svelte-sonner', () => ({ toast: { error: toastErrorMock } }))

function storedSettings(
	overrides: Partial<ProfileSettings> = {}
): ProfileSettings {
	return { count: null, exploration: null, theme: null, ...overrides }
}

// Each test gets a fresh module, so edits and loads from one never leak into the next.
async function loadModule() {
	vi.resetModules()
	return import('./profileSettings.svelte.js')
}

beforeEach(() => {
	vi.useFakeTimers()
	vi.clearAllMocks()
	localStorage.clear()
	saveProfileSettingsMock.mockResolvedValue({})
	getApiProfileIdMock.mockReturnValue(3)
})

afterEach(() => {
	vi.useRealTimers()
	resetMode()
	localStorage.clear()
})

describe('profile settings', () => {
	it('starts with the Discover defaults', async () => {
		const { discoverSettings } = await loadModule()

		expect(discoverSettings).toEqual({ count: 4, exploration: 50 })
	})

	describe('loading', () => {
		it('loads the Discover settings and the theme with one request', async () => {
			getProfileSettingsMock.mockResolvedValue(
				storedSettings({ count: 7, exploration: 80, theme: 'dark' })
			)
			const { discoverSettings, profileSettingsLoad, loadProfileSettings } =
				await loadModule()

			const loading = loadProfileSettings()
			expect(profileSettingsLoad.isLoading).toBe(true)
			await loading

			expect(discoverSettings).toEqual({ count: 7, exploration: 80 })
			expect(userPrefersMode.current).toBe('dark')
			expect(profileSettingsLoad.isLoading).toBe(false)
			expect(getProfileSettingsMock).toHaveBeenCalledOnce()
		})

		it('keeps the defaults and follows the OS when the profile has saved nothing', async () => {
			setMode('dark')
			getProfileSettingsMock.mockResolvedValue(storedSettings())
			const { discoverSettings, profileSettingsLoad, loadProfileSettings } =
				await loadModule()

			await loadProfileSettings()

			expect(discoverSettings).toEqual({ count: 4, exploration: 50 })
			expect(userPrefersMode.current).toBe('system')
			expect(profileSettingsLoad.isLoading).toBe(false)
		})

		it('keeps the current values when the settings cannot be loaded', async () => {
			setMode('dark')
			getProfileSettingsMock.mockRejectedValue(new Error('Down'))
			const { discoverSettings, profileSettingsLoad, loadProfileSettings } =
				await loadModule()

			await loadProfileSettings()

			expect(discoverSettings).toEqual({ count: 4, exploration: 50 })
			expect(userPrefersMode.current).toBe('dark')
			expect(profileSettingsLoad.isLoading).toBe(false)
		})

		it('reads the settings only after a pending save has landed', async () => {
			let finishSave: () => void = () => {}
			saveProfileSettingsMock.mockReturnValue(
				new Promise<void>((resolve) => (finishSave = resolve))
			)
			getProfileSettingsMock.mockResolvedValue(
				storedSettings({ theme: 'dark' })
			)
			setMode('dark')
			const { saveCurrentThemeForProfile, loadProfileSettings } =
				await loadModule()
			saveCurrentThemeForProfile(3)

			const loading = loadProfileSettings()
			await vi.waitFor(() => expect(saveProfileSettingsMock).toHaveBeenCalled())
			expect(getProfileSettingsMock).not.toHaveBeenCalled()
			finishSave()
			await loading

			expect(getProfileSettingsMock).toHaveBeenCalledOnce()
		})

		it('does not let a slow load overwrite a Discover edit made meanwhile, but still applies the theme', async () => {
			let resolveLoad: (value: ProfileSettings) => void = () => {}
			getProfileSettingsMock.mockReturnValue(
				new Promise((resolve) => (resolveLoad = resolve))
			)
			const { discoverSettings, loadProfileSettings, setDiscoverCount } =
				await loadModule()

			const loading = loadProfileSettings()
			await vi.waitFor(() => expect(getProfileSettingsMock).toHaveBeenCalled())
			setDiscoverCount(9)
			resolveLoad(storedSettings({ count: 2, exploration: 10, theme: 'dark' }))
			await loading

			expect(discoverSettings).toEqual({ count: 9, exploration: 50 })
			expect(userPrefersMode.current).toBe('dark')
		})

		it('does not let a slow load override a theme just chosen, but still applies the Discover settings', async () => {
			let resolveLoad: (value: ProfileSettings) => void = () => {}
			getProfileSettingsMock.mockReturnValue(
				new Promise((resolve) => (resolveLoad = resolve))
			)
			const { discoverSettings, loadProfileSettings, chooseTheme } =
				await loadModule()

			const loading = loadProfileSettings()
			await vi.waitFor(() => expect(getProfileSettingsMock).toHaveBeenCalled())
			chooseTheme('light')
			resolveLoad(storedSettings({ count: 2, exploration: 10, theme: 'dark' }))
			await loading

			expect(userPrefersMode.current).toBe('light')
			expect(discoverSettings).toEqual({ count: 2, exploration: 10 })
		})

		it('does not let an earlier load override a later one', async () => {
			const resolvers: ((value: ProfileSettings) => void)[] = []
			getProfileSettingsMock.mockImplementation(
				() => new Promise((resolve) => resolvers.push(resolve))
			)
			const { discoverSettings, loadProfileSettings } = await loadModule()

			const first = loadProfileSettings()
			await vi.waitFor(() => expect(resolvers).toHaveLength(1))
			const second = loadProfileSettings()
			await vi.waitFor(() => expect(resolvers).toHaveLength(2))
			resolvers[1](storedSettings({ count: 6, theme: 'light' }))
			resolvers[0](storedSettings({ count: 2, theme: 'dark' }))
			await Promise.all([first, second])

			expect(discoverSettings.count).toBe(6)
			expect(userPrefersMode.current).toBe('light')
		})
	})

	describe('saving', () => {
		it('saves clamped Discover values for the active profile, not to local storage', async () => {
			const {
				discoverSettings,
				setDiscoverCount,
				setDiscoverExploration,
				EXPLORATION_SAVE_DELAY_MS,
			} = await loadModule()

			setDiscoverCount(500)
			setDiscoverExploration(-5)

			expect(discoverSettings).toEqual({ count: 50, exploration: 0 })
			await vi.advanceTimersByTimeAsync(EXPLORATION_SAVE_DELAY_MS)
			await vi.waitFor(() =>
				expect(saveProfileSettingsMock).toHaveBeenCalledTimes(2)
			)
			expect(saveProfileSettingsMock).toHaveBeenNthCalledWith(
				1,
				{ count: 50, exploration: 50 },
				3
			)
			expect(saveProfileSettingsMock).toHaveBeenNthCalledWith(
				2,
				{ count: 50, exploration: 0 },
				3
			)
			// Only mode-watcher's own keys, which hold the theme.
			expect(
				Object.keys(localStorage).every((key) => key.startsWith('mode-watcher'))
			).toBe(true)
		})

		it('saves the exploration once, after it has stopped changing', async () => {
			const { setDiscoverExploration, EXPLORATION_SAVE_DELAY_MS } =
				await loadModule()

			setDiscoverExploration(60)
			await vi.advanceTimersByTimeAsync(EXPLORATION_SAVE_DELAY_MS - 1)
			setDiscoverExploration(70)
			await vi.advanceTimersByTimeAsync(EXPLORATION_SAVE_DELAY_MS - 1)
			expect(saveProfileSettingsMock).not.toHaveBeenCalled()
			await vi.advanceTimersByTimeAsync(1)

			expect(saveProfileSettingsMock).toHaveBeenCalledOnce()
			expect(saveProfileSettingsMock).toHaveBeenCalledWith(
				{ count: 4, exploration: 70 },
				3
			)
		})

		it('saves a waiting exploration for its own profile before the next load', async () => {
			getProfileSettingsMock.mockResolvedValue(storedSettings())
			const { setDiscoverExploration, loadProfileSettings } = await loadModule()

			setDiscoverExploration(80)
			getApiProfileIdMock.mockReturnValue(9)
			await loadProfileSettings()

			expect(saveProfileSettingsMock).toHaveBeenCalledOnce()
			expect(saveProfileSettingsMock).toHaveBeenCalledWith(
				{ count: 4, exploration: 80 },
				3
			)
		})

		it('applies a chosen theme and saves only it for the active profile', async () => {
			getApiProfileIdMock.mockReturnValue(7)
			const { chooseTheme } = await loadModule()

			chooseTheme('dark')

			expect(userPrefersMode.current).toBe('dark')
			await vi.waitFor(() =>
				expect(saveProfileSettingsMock).toHaveBeenCalledWith(
					{ theme: 'dark' },
					7
				)
			)
		})

		it('saves the theme showing now for a new profile', async () => {
			setMode('dark')
			const { saveCurrentThemeForProfile } = await loadModule()

			saveCurrentThemeForProfile(5)

			await vi.waitFor(() =>
				expect(saveProfileSettingsMock).toHaveBeenCalledWith(
					{ theme: 'dark' },
					5
				)
			)
			expect(mode.current).toBe('dark')
		})

		it('tells the user when saving fails and keeps the choice', async () => {
			saveProfileSettingsMock.mockRejectedValue(new Error('Down'))
			const { chooseTheme, setDiscoverCount, discoverSettings } =
				await loadModule()

			chooseTheme('dark')
			setDiscoverCount(5)

			await vi.waitFor(() =>
				expect(toastErrorMock).toHaveBeenCalledWith(
					'Could not save your settings',
					expect.anything()
				)
			)
			expect(userPrefersMode.current).toBe('dark')
			expect(discoverSettings.count).toBe(5)
		})
	})

	it('goes back to the Discover defaults when reset', async () => {
		const { discoverSettings, resetProfileSettings, setDiscoverCount } =
			await loadModule()
		setDiscoverCount(9)

		resetProfileSettings()

		expect(discoverSettings).toEqual({ count: 4, exploration: 50 })
	})
})
