import { beforeEach, describe, expect, it, vi } from 'vitest'

const { getYoutubeNoticeMock, acceptYoutubeNoticeMock } = vi.hoisted(() => ({
	getYoutubeNoticeMock: vi.fn(),
	acceptYoutubeNoticeMock: vi.fn(),
}))

vi.mock('#lib/api.js', () => ({
	getYoutubeNotice: getYoutubeNoticeMock,
	acceptYoutubeNotice: acceptYoutubeNoticeMock,
}))

import {
	acceptNotice,
	dismissNotice,
	loadYoutubeNotice,
	requireYoutubeNotice,
	youtubeNotice,
} from './youtubeNotice.svelte'

beforeEach(() => {
	vi.clearAllMocks()
	Object.assign(youtubeNotice, {
		status: 'loading',
		accepted: false,
		isDismissed: false,
		error: null,
	})
})

describe('youtubeNotice', () => {
	it('loads whether the notice was accepted', async () => {
		getYoutubeNoticeMock.mockResolvedValue({ accepted: true })

		await loadYoutubeNotice()

		expect(youtubeNotice).toMatchObject({ status: 'ready', accepted: true })
	})

	it('reports a failed load without treating the notice as accepted', async () => {
		getYoutubeNoticeMock.mockRejectedValue(new Error('offline'))

		await loadYoutubeNotice()

		expect(youtubeNotice).toMatchObject({ status: 'error', accepted: false })
		expect(requireYoutubeNotice()).toBe(true)
	})

	it('saves the acceptance', async () => {
		acceptYoutubeNoticeMock.mockResolvedValue(undefined)

		await acceptNotice()

		expect(youtubeNotice.accepted).toBe(true)
	})

	it('keeps the notice unaccepted and shows the error when saving fails', async () => {
		acceptYoutubeNoticeMock.mockRejectedValue(new Error('Request failed'))

		await acceptNotice()

		expect(youtubeNotice.accepted).toBe(false)
		expect(youtubeNotice.error).toBe('Request failed')
	})

	it('blocks a run and reopens a dismissed notice until it is accepted', () => {
		Object.assign(youtubeNotice, { status: 'ready' })
		dismissNotice()

		expect(requireYoutubeNotice()).toBe(false)
		expect(youtubeNotice.isDismissed).toBe(false)

		youtubeNotice.accepted = true
		expect(requireYoutubeNotice()).toBe(true)
	})
})
