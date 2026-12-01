import { cleanup, render, screen } from '@testing-library/svelte'
import userEvent from '@testing-library/user-event'
import { mode, resetMode, setMode, userPrefersMode } from 'mode-watcher'
import { afterEach, describe, expect, it, vi } from 'vitest'
import ThemeMenu from './ThemeMenu.svelte'

vi.mock('#lib/api.js', () => ({
	getAppSettings: vi.fn(),
	saveAppSettings: vi.fn().mockResolvedValue({}),
}))

afterEach(() => {
	cleanup()
	resetMode()
	localStorage.clear()
	document.body.style.pointerEvents = ''
})

describe('ThemeMenu', () => {
	it('follows the OS theme until one is chosen', () => {
		render(ThemeMenu)

		expect(userPrefersMode.current).toBe('system')
		expect(
			screen.getByRole('button', {
				name: `Theme, ${mode.current === 'dark' ? 'Dark' : 'Light'}`,
			})
		).toBeVisible()
	})

	it('offers only light and dark', async () => {
		render(ThemeMenu)

		await userEvent.click(screen.getByRole('button', { name: /^Theme/ }))

		expect(await screen.findByText('Light')).toBeInTheDocument()
		expect(screen.getByText('Dark')).toBeInTheDocument()
		expect(screen.queryByText('System')).toBeNull()
	})

	it.each([
		['Light', 'dark', 'light'],
		['Dark', 'light', 'dark'],
	])('switches to the %s theme', async (label, from, value) => {
		setMode(from as 'light' | 'dark')
		render(ThemeMenu)

		await userEvent.click(screen.getByRole('button', { name: /^Theme/ }))
		await userEvent.click(await screen.findByText(label))

		expect(userPrefersMode.current).toBe(value)
		expect(
			screen.getByRole('button', { name: `Theme, ${label}` })
		).toBeInTheDocument()
	})
})
