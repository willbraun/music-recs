import {
	cleanup,
	render,
	screen,
	waitFor,
	within,
} from '@testing-library/svelte'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const { checkForUpdatesMock, getSystemMock, watchModelCacheMock, modelCache } =
	vi.hoisted(() => ({
		checkForUpdatesMock: vi.fn(),
		getSystemMock: vi.fn(),
		watchModelCacheMock: vi.fn(),
		modelCache: { status: 'ready', items: [] as unknown[] },
	}))

vi.mock('#lib/update.svelte.js', async (importOriginal) => ({
	...(await importOriginal<typeof import('#lib/update.svelte.js')>()),
	checkForUpdates: checkForUpdatesMock,
}))
vi.mock('#lib/api.js', async (importOriginal) => ({
	...(await importOriginal<typeof import('#lib/api.js')>()),
	getSystem: getSystemMock,
}))
vi.mock('#lib/modelCache.svelte.js', async (importOriginal) => ({
	...(await importOriginal<typeof import('#lib/modelCache.svelte.js')>()),
	modelCache,
	watchModelCache: watchModelCacheMock,
}))

import { MOSS_ID, makeModelStatus, QWEN_ID } from '#lib/modelFixtures.js'
import { update } from '#lib/update.svelte.js'
import Page from './+page.svelte'

beforeEach(() => {
	getSystemMock.mockReset().mockResolvedValue({
		backend: 'mlx',
		requirements: [
			{ name: 'Disk space', detail: 'At least 12 GB free.' },
			{ name: 'Processor', detail: 'Apple Silicon' },
		],
	})
	watchModelCacheMock.mockReset().mockReturnValue(() => {})
	modelCache.items = [makeModelStatus(QWEN_ID), makeModelStatus(MOSS_ID)]
})

afterEach(() => {
	cleanup()
	Object.assign(update, { status: 'idle', latestVersion: null, error: null })
})

describe('about page', () => {
	it('describes what the app does and how it works', () => {
		render(Page)

		expect(
			screen.getByRole('heading', { name: 'About', level: 1 })
		).toBeInTheDocument()
		expect(
			screen.getByText(/recommends songs based on your musical taste/)
		).toBeInTheDocument()
		const steps = within(
			screen.getByRole('region', { name: 'How it works' })
		).getAllByRole('listitem')
		expect(steps.length).toBeGreaterThan(0)
	})

	it('shows the app version, copyright and license link', () => {
		render(Page)

		expect(screen.getByText(/Version \d+\.\d+\.\d+/)).toBeInTheDocument()
		expect(screen.getByText(/© 2026 Will Braun/)).toBeInTheDocument()
		expect(screen.getByRole('link', { name: 'MIT License' })).toHaveAttribute(
			'href',
			'/licenses/mit.txt'
		)
	})

	it('links to the privacy page', () => {
		render(Page)

		expect(screen.getByRole('link', { name: 'Privacy' })).toHaveAttribute(
			'href',
			'/privacy'
		)
	})

	it('lists third-party services and puts responsibility on the user', () => {
		render(Page)
		const section = screen.getByRole('region', { name: 'Third-party services' })

		expect(
			within(section).getByText(/not affiliated with or endorsed by any/)
		).toBeInTheDocument()
		expect(
			within(section).getByText(/do not allow downloading content this way/)
		).toBeInTheDocument()
		expect(
			within(section).getByText(/You are responsible for how you use this app/)
		).toBeInTheDocument()
		expect(
			within(section).getByRole('link', { name: 'MusicBrainz' })
		).toHaveAttribute('href', 'https://musicbrainz.org')
	})

	it('links to the author GitHub profile', () => {
		render(Page)

		const link = screen.getByRole('link', { name: 'GitHub' })
		expect(link).toHaveAttribute(
			'href',
			'https://github.com/willbraun/music-recs'
		)
		expect(link).toHaveAttribute('target', '_blank')
	})

	it('lists the system requirements the API reports', async () => {
		render(Page)
		const section = screen.getByRole('region', { name: 'System requirements' })

		expect(within(section).getByText('Loading requirements...')).toBeVisible()
		expect(await within(section).findByText('Disk space')).toBeInTheDocument()
		expect(
			within(section).getByText('At least 12 GB free.')
		).toBeInTheDocument()
		expect(within(section).getByText('Apple Silicon')).toBeInTheDocument()
	})

	it('shows an error when the requirements cannot be loaded', async () => {
		getSystemMock.mockRejectedValue(new Error('Request failed (500)'))
		render(Page)

		expect(await screen.findByRole('alert')).toHaveTextContent(
			'Request failed (500)'
		)
	})

	it('watches the models while mounted and stops on unmount', () => {
		const stopWatching = vi.fn()
		watchModelCacheMock.mockReturnValue(stopWatching)
		const { unmount } = render(Page)

		expect(watchModelCacheMock).toHaveBeenCalledOnce()
		unmount()
		expect(stopWatching).toHaveBeenCalledOnce()
	})

	it('lists the model licenses with repository and license links', async () => {
		render(Page)
		const section = screen.getByRole('region', { name: 'Model licenses' })
		await waitFor(() => expect(getSystemMock).toHaveBeenCalled())

		expect(
			within(section).getByText(/both licensed under the/)
		).toBeInTheDocument()
		expect(
			within(section).getByText(/not bundled with this application/)
		).toBeInTheDocument()
		expect(
			within(section).getByRole('link', { name: 'Qwen3 8B (MLX 4-bit)' })
		).toHaveAttribute('href', 'https://huggingface.co/Qwen/Qwen3-8B-MLX-4bit')
		expect(
			within(section).getByRole('link', {
				name: 'MOSS Music 8B Instruct (MLX 5-bit)',
			})
		).toHaveAttribute(
			'href',
			'https://huggingface.co/FractalSurfer/MOSS-Music-8B-Instruct-mlx-5bit'
		)
		expect(
			within(section).getByRole('link', { name: 'Apache License 2.0' })
		).toHaveAttribute('href', '/licenses/apache-2.0.txt')
	})

	it('checks for updates when the button is pressed', async () => {
		render(Page)
		await userEvent.click(
			screen.getByRole('button', { name: 'Check for updates' })
		)

		expect(checkForUpdatesMock).toHaveBeenCalledTimes(1)
	})

	it('disables the button while checking', () => {
		update.status = 'checking'
		render(Page)

		expect(screen.getByRole('button', { name: 'Checking...' })).toBeDisabled()
	})

	it('shows the result of an update check', () => {
		update.status = 'up-to-date'
		const { unmount } = render(Page)
		expect(screen.getByRole('status')).toHaveTextContent("You're up to date.")
		unmount()

		Object.assign(update, { status: 'error', error: 'offline' })
		render(Page)
		expect(screen.getByRole('status')).toHaveTextContent(
			'Could not check for updates: offline'
		)
	})

	it('replaces the check button with a link to the release when an update is available', () => {
		Object.assign(update, { status: 'available', latestVersion: '0.2.0' })
		render(Page)

		const link = screen.getByRole('link', {
			name: 'Version 0.2.0 is available',
		})
		expect(link).toHaveAttribute(
			'href',
			'https://github.com/willbraun/music-recs/releases/latest'
		)
		expect(link).toHaveAttribute('target', '_blank')
		expect(
			screen.queryByRole('button', { name: 'Check for updates' })
		).toBeNull()
	})
})
