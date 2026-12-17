import { cleanup, render, screen, within } from '@testing-library/svelte'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import Page from './+page.svelte'

const { getSystemMock } = vi.hoisted(() => ({ getSystemMock: vi.fn() }))
vi.mock('#lib/api.js', async (importOriginal) => ({
	...(await importOriginal<typeof import('#lib/api.js')>()),
	getSystem: getSystemMock,
}))

beforeEach(() => {
	getSystemMock.mockReset().mockResolvedValue({
		backend: 'mlx',
		requirements: [],
		data_dir: '/data/music-recs',
		models_dir: '/cache/models',
	})
})

afterEach(cleanup)

describe('privacy page', () => {
	it('states that data stays local and nothing is collected', () => {
		render(Page)

		expect(
			screen.getByRole('heading', { name: 'Privacy', level: 1 })
		).toBeInTheDocument()
		expect(screen.getByText(/no accounts, no analytics/)).toBeInTheDocument()
	})

	it('lists every service the app contacts', () => {
		render(Page)
		const section = screen.getByRole('region', { name: 'Network requests' })

		for (const name of [
			'YouTube',
			'YouTube Music',
			'YouTube embedded player',
			'MusicBrainz and Cover Art Archive',
			'Hugging Face',
			'GitHub',
		]) {
			expect(within(section).getByText(name)).toBeInTheDocument()
		}
	})

	it('shows where the API stores data and models', async () => {
		render(Page)

		expect(await screen.findByText('/data/music-recs')).toBeInTheDocument()
		expect(screen.getByText('/cache/models')).toBeInTheDocument()
	})

	it('explains that audio clips are temporary', () => {
		render(Page)
		const section = screen.getByRole('region', { name: 'Audio' })

		expect(within(section).getByText(/deleted right after/)).toBeInTheDocument()
	})

	it('links to the Google privacy policy in a new tab', () => {
		render(Page)

		const link = screen.getByRole('link', { name: 'privacy policy' })
		expect(link).toHaveAttribute('href', 'https://policies.google.com/privacy')
		expect(link).toHaveAttribute('target', '_blank')
	})
})
