import { beforeEach, describe, expect, it, vi } from 'vitest'

const { getYoutubeNoticeMock, acknowledgeYoutubeNoticeMock } = vi.hoisted(
	() => ({
		getYoutubeNoticeMock: vi.fn(),
		acknowledgeYoutubeNoticeMock: vi.fn(),
	})
)

vi.mock('#lib/api.js', () => ({
	getYoutubeNotice: getYoutubeNoticeMock,
	acknowledgeYoutubeNotice: acknowledgeYoutubeNoticeMock,
}))

// The store memoizes its load, so each test starts from a fresh module.
async function importStore() {
	vi.resetModules()
	return import('./youtubeNotice.svelte.js')
}

beforeEach(() => {
	getYoutubeNoticeMock.mockReset().mockResolvedValue({ acknowledged_at: null })
	acknowledgeYoutubeNoticeMock
		.mockReset()
		.mockResolvedValue({ acknowledged_at: 'now' })
})

describe('youtubeNotice', () => {
	it('is loading and unacknowledged before the load finishes', async () => {
		const { youtubeNotice } = await importStore()

		expect(youtubeNotice).toEqual({ status: 'loading', isAcknowledged: false })
	})

	it.each([
		[null, false],
		['2026-12-17T00:00:00+00:00', true],
	])('loads acknowledged_at %s', async (acknowledgedAt, expected) => {
		getYoutubeNoticeMock.mockResolvedValue({ acknowledged_at: acknowledgedAt })
		const { loadYoutubeNotice, youtubeNotice } = await importStore()

		await loadYoutubeNotice()

		expect(youtubeNotice).toEqual({ status: 'ready', isAcknowledged: expected })
	})

	it('requests the notice once however often it is loaded', async () => {
		const { loadYoutubeNotice } = await importStore()

		await Promise.all([loadYoutubeNotice(), loadYoutubeNotice()])
		await loadYoutubeNotice()

		expect(getYoutubeNoticeMock).toHaveBeenCalledOnce()
	})

	it('reports an error, stays unacknowledged and retries on the next load', async () => {
		getYoutubeNoticeMock.mockRejectedValueOnce(new Error('down'))
		const { loadYoutubeNotice, youtubeNotice } = await importStore()

		await loadYoutubeNotice()
		expect(youtubeNotice).toEqual({ status: 'error', isAcknowledged: false })

		getYoutubeNoticeMock.mockResolvedValue({ acknowledged_at: 'now' })
		await loadYoutubeNotice()
		expect(youtubeNotice).toEqual({ status: 'ready', isAcknowledged: true })
	})

	it('acknowledges through the API', async () => {
		const { acknowledgeNotice, youtubeNotice } = await importStore()

		await acknowledgeNotice()

		expect(acknowledgeYoutubeNoticeMock).toHaveBeenCalledOnce()
		expect(youtubeNotice).toEqual({ status: 'ready', isAcknowledged: true })
	})

	it('stays unacknowledged and rejects when saving fails', async () => {
		acknowledgeYoutubeNoticeMock.mockRejectedValue(new Error('down'))
		const { acknowledgeNotice, youtubeNotice } = await importStore()

		await expect(acknowledgeNotice()).rejects.toThrow('down')
		expect(youtubeNotice.isAcknowledged).toBe(false)
	})
})
