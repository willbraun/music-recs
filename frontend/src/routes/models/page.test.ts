import type { ModelStatus } from '#lib/api.js'
import { MOSS_ID, makeModelStatus, QWEN_ID } from '#lib/modelFixtures.js'
import { cleanup, render, screen, within } from '@testing-library/svelte'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const {
	downloadModelMock,
	loadModelCacheMock,
	removeModelFilesMock,
	watchModelCacheMock,
	modelCache,
} = vi.hoisted(() => ({
	downloadModelMock: vi.fn(),
	loadModelCacheMock: vi.fn(),
	removeModelFilesMock: vi.fn(),
	watchModelCacheMock: vi.fn(),
	modelCache: {
		status: 'loading',
		items: [] as unknown[],
		busy: false,
		error: null as string | null,
		removing: [] as string[],
	},
}))

vi.mock('#lib/modelCache.svelte.js', async (importOriginal) => ({
	...(await importOriginal<typeof import('#lib/modelCache.svelte.js')>()),
	modelCache,
	downloadModel: downloadModelMock,
	loadModelCache: loadModelCacheMock,
	removeModelFiles: removeModelFilesMock,
	watchModelCache: watchModelCacheMock,
}))

import Page from './+page.svelte'

const QWEN = QWEN_ID
const MOSS = MOSS_ID

function makeStatus(
	id: string,
	overrides: Partial<ModelStatus> = {}
): ModelStatus {
	return makeModelStatus(id, { size_bytes: 1_000_000_000, ...overrides })
}

beforeEach(() => {
	downloadModelMock.mockReset()
	loadModelCacheMock.mockReset()
	removeModelFilesMock.mockReset()
	watchModelCacheMock.mockReset().mockReturnValue(() => {})
	modelCache.status = 'ready'
	modelCache.items = [makeStatus(QWEN, { downloaded: true }), makeStatus(MOSS)]
	modelCache.busy = false
	modelCache.error = null
	modelCache.removing = []
})

afterEach(cleanup)

describe('models page', () => {
	it('shows the heading and both models', () => {
		render(Page)

		expect(
			screen.getByRole('heading', { name: 'Models', level: 1 })
		).toBeInTheDocument()
		expect(
			screen.getByRole('heading', { name: 'Qwen3 8B (MLX 4-bit)' })
		).toBeInTheDocument()
		expect(
			screen.getByRole('heading', {
				name: 'MOSS Music 8B Instruct (MLX 5-bit)',
			})
		).toBeInTheDocument()
		expect(screen.getByText('Downloaded')).toBeInTheDocument()
		expect(screen.getByText('Not downloaded')).toBeInTheDocument()
	})

	it('watches the models while mounted and stops on unmount', () => {
		const stopWatching = vi.fn()
		watchModelCacheMock.mockReturnValue(stopWatching)
		const { unmount } = render(Page)

		expect(watchModelCacheMock).toHaveBeenCalledOnce()
		unmount()
		expect(stopWatching).toHaveBeenCalledOnce()
	})

	it('shows a loading state', () => {
		modelCache.status = 'loading'
		modelCache.items = []
		render(Page)

		expect(screen.getByLabelText('Loading models')).toHaveAttribute(
			'aria-busy',
			'true'
		)
		expect(screen.queryByRole('heading', { level: 2 })).not.toBeInTheDocument()
	})

	it('shows the error with Retry', async () => {
		modelCache.status = 'error'
		modelCache.error = 'Request failed (500)'
		render(Page)

		expect(screen.getByText('Request failed (500)')).toBeInTheDocument()
		await userEvent.click(screen.getByRole('button', { name: 'Retry' }))

		expect(loadModelCacheMock).toHaveBeenCalledOnce()
	})

	it('downloads the model whose button was clicked', async () => {
		render(Page)

		await userEvent.click(
			screen.getByRole('button', {
				name: 'Download MOSS Music 8B Instruct (MLX 5-bit)',
			})
		)

		expect(downloadModelMock).toHaveBeenCalledWith(MOSS)
	})

	it('removes the model after confirming', async () => {
		render(Page)
		await userEvent.click(
			screen.getByRole('button', { name: 'Remove Qwen3 8B (MLX 4-bit)' })
		)
		const dialog = await screen.findByRole('dialog')
		await userEvent.click(
			within(dialog).getByRole('button', { name: 'Remove' })
		)

		expect(removeModelFilesMock).toHaveBeenCalledWith(QWEN)
	})

	it('disables removal while the API is busy', () => {
		modelCache.busy = true
		render(Page)

		expect(
			screen.getByRole('button', { name: 'Remove Qwen3 8B (MLX 4-bit)' })
		).toBeDisabled()
		expect(
			screen.getByText('Available once the current run finishes.')
		).toBeInTheDocument()
	})

	it('names the download when one is in progress', () => {
		modelCache.busy = true
		modelCache.items = [
			makeStatus(QWEN, { downloaded: true }),
			makeStatus(MOSS, {
				download: {
					state: 'downloading',
					downloaded_bytes: 1,
					total_bytes: 2,
					error: null,
				} as ModelStatus['download'],
			}),
		]
		render(Page)

		expect(
			screen.getByText('Available once the current download finishes.')
		).toBeInTheDocument()
	})

	it('shows whatever models the API lists', () => {
		modelCache.items = [
			makeStatus('org/other', { name: 'Other model (GGUF q8_0)' }),
		]
		render(Page)

		expect(
			screen.getByRole('heading', { name: 'Other model (GGUF q8_0)' })
		).toBeInTheDocument()
		expect(screen.getAllByRole('heading', { level: 2 })).toHaveLength(1)
	})
})
