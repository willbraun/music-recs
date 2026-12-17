import { cleanup, render, screen, waitFor } from '@testing-library/svelte'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import YoutubeNoticeModal from './YoutubeNoticeModal.svelte'

const { acknowledgeNoticeMock, toastErrorMock } = vi.hoisted(() => ({
	acknowledgeNoticeMock: vi.fn(),
	toastErrorMock: vi.fn(),
}))

vi.mock('#lib/youtubeNotice.svelte.js', () => ({
	acknowledgeNotice: acknowledgeNoticeMock,
}))

vi.mock('svelte-sonner', () => ({ toast: { error: toastErrorMock } }))

const onContinueMock = vi.fn()

beforeEach(() => {
	acknowledgeNoticeMock.mockReset().mockResolvedValue(undefined)
	toastErrorMock.mockReset()
	onContinueMock.mockReset()
})

afterEach(cleanup)

function renderModal() {
	return render(YoutubeNoticeModal, {
		open: true,
		onContinue: onContinueMock,
	})
}

describe('YoutubeNoticeModal', () => {
	it('explains the notice and links to the YouTube terms', async () => {
		renderModal()

		expect(await screen.findByText('YouTube content notice')).toBeVisible()
		expect(
			screen.getByText(/temporarily downloads short audio clips/)
		).toBeVisible()
		const link = screen.getByRole('link', {
			name: 'View YouTube Terms of Service',
		})
		expect(link).toHaveAttribute(
			'href',
			'https://www.youtube.com/static?template=terms'
		)
		expect(link).toHaveAttribute('rel', 'noopener noreferrer')
	})

	it('focuses the checkbox when it opens', async () => {
		renderModal()

		await waitFor(() =>
			expect(screen.getByLabelText('I understand')).toHaveFocus()
		)
	})

	it('reaches the checkbox, link and both buttons with Tab', async () => {
		renderModal()
		await waitFor(() =>
			expect(screen.getByLabelText('I understand')).toHaveFocus()
		)

		await userEvent.tab({ shift: true })
		expect(
			screen.getByRole('link', { name: 'View YouTube Terms of Service' })
		).toHaveFocus()
		await userEvent.tab()
		expect(screen.getByLabelText('I understand')).toHaveFocus()
		await userEvent.tab()
		expect(screen.getByRole('button', { name: 'Cancel' })).toHaveFocus()
		await userEvent.tab()
		expect(screen.getByRole('button', { name: 'Continue' })).toHaveFocus()
	})

	it('ignores Continue until the box is checked', async () => {
		renderModal()
		const continueButton = await screen.findByRole('button', {
			name: 'Continue',
		})

		expect(continueButton).toHaveAttribute('aria-disabled', 'true')
		await userEvent.click(continueButton)
		expect(acknowledgeNoticeMock).not.toHaveBeenCalled()

		await userEvent.click(screen.getByLabelText('I understand'))
		expect(continueButton).toHaveAttribute('aria-disabled', 'false')
	})

	it('saves the acknowledgement, closes and continues', async () => {
		renderModal()
		await userEvent.click(await screen.findByLabelText('I understand'))
		await userEvent.click(screen.getByRole('button', { name: 'Continue' }))

		await waitFor(() => expect(onContinueMock).toHaveBeenCalledOnce())
		expect(acknowledgeNoticeMock).toHaveBeenCalledOnce()
		await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
	})

	it('stays open and does not continue when saving fails', async () => {
		acknowledgeNoticeMock.mockRejectedValue(new Error('down'))
		renderModal()
		await userEvent.click(await screen.findByLabelText('I understand'))
		await userEvent.click(screen.getByRole('button', { name: 'Continue' }))

		await waitFor(() => expect(toastErrorMock).toHaveBeenCalled())
		expect(onContinueMock).not.toHaveBeenCalled()
		expect(screen.getByRole('dialog')).toBeVisible()
	})

	it('closes on Cancel without saving or continuing', async () => {
		renderModal()
		await userEvent.click(await screen.findByRole('button', { name: 'Cancel' }))

		await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
		expect(acknowledgeNoticeMock).not.toHaveBeenCalled()
		expect(onContinueMock).not.toHaveBeenCalled()
	})
})
