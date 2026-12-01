import { resetMode, userPrefersMode } from 'mode-watcher'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { chooseTheme, loadTheme } from './theme.svelte.js'

const { getAppSettingsMock, saveAppSettingsMock, toastErrorMock } = vi.hoisted(
	() => ({
		getAppSettingsMock: vi.fn(),
		saveAppSettingsMock: vi.fn(),
		toastErrorMock: vi.fn(),
	})
)

vi.mock('#lib/api.js', () => ({
	getAppSettings: getAppSettingsMock,
	saveAppSettings: saveAppSettingsMock,
}))
vi.mock('svelte-sonner', () => ({ toast: { error: toastErrorMock } }))

beforeEach(() => {
	vi.clearAllMocks()
	saveAppSettingsMock.mockResolvedValue({})
})

afterEach(() => {
	resetMode()
	localStorage.clear()
})

describe('theme', () => {
	it('applies the saved theme', async () => {
		getAppSettingsMock.mockResolvedValue({ theme: 'dark' })

		await loadTheme()

		expect(userPrefersMode.current).toBe('dark')
	})

	it('keeps following the OS when no theme is saved', async () => {
		getAppSettingsMock.mockResolvedValue({ theme: null })

		await loadTheme()

		expect(userPrefersMode.current).toBe('system')
	})

	it('keeps the current theme when the saved one cannot be loaded', async () => {
		getAppSettingsMock.mockRejectedValue(new Error('Down'))

		await loadTheme()

		expect(userPrefersMode.current).toBe('system')
	})

	it('does not let a late load override a theme just chosen', async () => {
		let resolveLoad: (value: { theme: 'dark' }) => void = () => {}
		getAppSettingsMock.mockReturnValue(
			new Promise((resolve) => (resolveLoad = resolve))
		)

		const loading = loadTheme()
		chooseTheme('light')
		resolveLoad({ theme: 'dark' })
		await loading

		expect(userPrefersMode.current).toBe('light')
	})

	it('applies and saves a chosen theme', async () => {
		chooseTheme('dark')

		expect(userPrefersMode.current).toBe('dark')
		await vi.waitFor(() =>
			expect(saveAppSettingsMock).toHaveBeenCalledWith({ theme: 'dark' })
		)
	})

	it('reports a theme that could not be saved', async () => {
		saveAppSettingsMock.mockRejectedValue(new Error('Down'))

		chooseTheme('dark')

		await vi.waitFor(() =>
			expect(toastErrorMock).toHaveBeenCalledWith(
				'Could not save your theme',
				expect.anything()
			)
		)
		expect(userPrefersMode.current).toBe('dark')
	})
})
