import { cleanup, render, screen } from '@testing-library/svelte'
import userEvent from '@testing-library/user-event'
import { resetMode, setMode, userPrefersMode } from 'mode-watcher'
import { afterEach, describe, expect, it, vi } from 'vitest'
import ThemeToggle from './ThemeToggle.svelte'

const { chooseThemeMock } = vi.hoisted(() => ({ chooseThemeMock: vi.fn() }))

vi.mock('#lib/profileSettings.svelte.js', () => ({
	chooseTheme: chooseThemeMock,
}))

afterEach(() => {
	cleanup()
	resetMode()
	localStorage.clear()
	vi.clearAllMocks()
})

describe('ThemeToggle', () => {
	it('follows the OS theme until one is chosen', () => {
		render(ThemeToggle)

		expect(userPrefersMode.current).toBe('system')
		expect(screen.getByRole('button', { name: 'Dark theme' })).toBeVisible()
	})

	it.each([
		['light', 'false', 'dark'],
		['dark', 'true', 'light'],
	] as const)(
		'shows the %s theme as pressed=%s and switches to %s',
		async (current, pressed, next) => {
			setMode(current)
			render(ThemeToggle)
			const toggle = screen.getByRole('button', { name: 'Dark theme' })
			expect(toggle).toHaveAttribute('aria-pressed', pressed)

			await userEvent.click(toggle)

			expect(chooseThemeMock).toHaveBeenCalledWith(next)
		}
	)
})
