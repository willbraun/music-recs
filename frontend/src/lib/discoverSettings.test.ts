import { beforeEach, describe, expect, it, vi } from 'vitest'

const { getDiscoverSettingsMock, saveDiscoverSettingsMock, toastErrorMock } =
	vi.hoisted(() => ({
		getDiscoverSettingsMock: vi.fn(),
		saveDiscoverSettingsMock: vi.fn(),
		toastErrorMock: vi.fn(),
	}))

vi.mock('#lib/api.js', () => ({
	getApiProfileId: () => 3,
	getDiscoverSettings: getDiscoverSettingsMock,
	saveDiscoverSettings: saveDiscoverSettingsMock,
}))
vi.mock('svelte-sonner', () => ({ toast: { error: toastErrorMock } }))

async function loadModule() {
	vi.resetModules()
	return import('./discoverSettings.svelte.js')
}

beforeEach(() => {
	vi.clearAllMocks()
	localStorage.clear()
	saveDiscoverSettingsMock.mockResolvedValue({})
})

describe('discover settings', () => {
	it('starts with the defaults', async () => {
		const { discoverSettings } = await loadModule()

		expect(discoverSettings).toEqual({ count: 4, exploration: 50 })
	})

	it('loads the saved settings from the API', async () => {
		getDiscoverSettingsMock.mockResolvedValue({ count: 7, exploration: 80 })
		const { discoverSettings, discoverSettingsLoad, loadDiscoverSettings } =
			await loadModule()

		const loading = loadDiscoverSettings()
		expect(discoverSettingsLoad.isLoading).toBe(true)
		await loading

		expect(discoverSettings).toEqual({ count: 7, exploration: 80 })
		expect(discoverSettingsLoad.isLoading).toBe(false)
	})

	it('keeps the defaults when the profile has no saved settings', async () => {
		getDiscoverSettingsMock.mockResolvedValue({
			count: null,
			exploration: null,
		})
		const { discoverSettings, discoverSettingsLoad, loadDiscoverSettings } =
			await loadModule()

		await loadDiscoverSettings()

		expect(discoverSettings).toEqual({ count: 4, exploration: 50 })
		expect(discoverSettingsLoad.isLoading).toBe(false)
	})

	it('keeps the defaults when the settings cannot be loaded', async () => {
		getDiscoverSettingsMock.mockRejectedValue(new Error('Down'))
		const { discoverSettings, discoverSettingsLoad, loadDiscoverSettings } =
			await loadModule()

		await loadDiscoverSettings()

		expect(discoverSettings).toEqual({ count: 4, exploration: 50 })
		expect(discoverSettingsLoad.isLoading).toBe(false)
	})

	it('saves clamped values to the API for the active profile, not to local storage', async () => {
		const { discoverSettings, setDiscoverCount, setDiscoverExploration } =
			await loadModule()

		setDiscoverCount(500)
		setDiscoverExploration(-5)

		expect(discoverSettings).toEqual({ count: 50, exploration: 0 })
		await vi.waitFor(() =>
			expect(saveDiscoverSettingsMock).toHaveBeenCalledTimes(2)
		)
		expect(saveDiscoverSettingsMock).toHaveBeenNthCalledWith(
			1,
			{ count: 50, exploration: 50 },
			3
		)
		expect(saveDiscoverSettingsMock).toHaveBeenNthCalledWith(
			2,
			{ count: 50, exploration: 0 },
			3
		)
		expect(localStorage.length).toBe(0)
	})

	it('does not let a slow load overwrite an edit made meanwhile', async () => {
		let resolveLoad: (value: { count: number; exploration: number }) => void
		getDiscoverSettingsMock.mockReturnValue(
			new Promise((resolve) => (resolveLoad = resolve))
		)
		const { discoverSettings, loadDiscoverSettings, setDiscoverCount } =
			await loadModule()

		const loading = loadDiscoverSettings()
		setDiscoverCount(9)
		resolveLoad!({ count: 2, exploration: 10 })
		await loading

		expect(discoverSettings.count).toBe(9)
	})

	it('tells the user when saving fails', async () => {
		saveDiscoverSettingsMock.mockRejectedValue(new Error('Down'))
		const { setDiscoverCount } = await loadModule()

		setDiscoverCount(5)

		await vi.waitFor(() => expect(toastErrorMock).toHaveBeenCalled())
	})

	it('goes back to the defaults when reset', async () => {
		const { discoverSettings, resetDiscoverSettings, setDiscoverCount } =
			await loadModule()
		setDiscoverCount(9)

		resetDiscoverSettings()

		expect(discoverSettings).toEqual({ count: 4, exploration: 50 })
	})
})
