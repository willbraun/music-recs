import { cleanup, render, screen } from '@testing-library/svelte'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

const { acceptYoutubeNoticeMock } = vi.hoisted(() => ({
	acceptYoutubeNoticeMock: vi.fn(async () => {}),
}))

vi.mock('#lib/api.js', () => ({
	getYoutubeNotice: vi.fn(),
	acceptYoutubeNotice: acceptYoutubeNoticeMock,
}))

import { youtubeNotice } from '#lib/youtubeNotice.svelte.js'
import YoutubeNoticeDialog from './YoutubeNoticeDialog.svelte'

afterEach(() => {
	cleanup()
	Object.assign(youtubeNotice, {
		status: 'loading',
		accepted: false,
		isDismissed: false,
		error: null,
	})
	document.body.style.pointerEvents = ''
	vi.clearAllMocks()
})

describe('YoutubeNoticeDialog', () => {
	it('stays hidden while loading and once accepted', () => {
		const { unmount } = render(YoutubeNoticeDialog)
		expect(screen.queryByText('Before you start')).toBeNull()
		unmount()

		Object.assign(youtubeNotice, { status: 'ready', accepted: true })
		render(YoutubeNoticeDialog)
		expect(screen.queryByText('Before you start')).toBeNull()
	})

	it('warns about the YouTube terms until the user accepts', async () => {
		Object.assign(youtubeNotice, { status: 'ready' })
		render(YoutubeNoticeDialog)

		expect(
			await screen.findByText(/do not allow downloading content this way/)
		).toBeInTheDocument()
		await userEvent.click(screen.getByRole('button', { name: 'I understand' }))

		expect(acceptYoutubeNoticeMock).toHaveBeenCalledOnce()
		expect(youtubeNotice.accepted).toBe(true)
	})

	it('closes on Not now without accepting', async () => {
		Object.assign(youtubeNotice, { status: 'ready' })
		render(YoutubeNoticeDialog)

		await userEvent.click(
			await screen.findByRole('button', { name: 'Not now' })
		)

		expect(youtubeNotice.isDismissed).toBe(true)
		expect(youtubeNotice.accepted).toBe(false)
		expect(acceptYoutubeNoticeMock).not.toHaveBeenCalled()
	})
})
