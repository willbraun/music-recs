import type { Song } from '#lib/api.js'
import { buildAppleMusicSearchUrl, buildTidalSearchUrl } from '#lib/links.js'
import { cleanup, render, screen } from '@testing-library/svelte'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const {
	playSongMock,
	togglePlaybackMock,
	toggleVideoSizeMock,
	stopPlayerMock,
} = vi.hoisted(() => ({
	stopPlayerMock: vi.fn(),
	playSongMock: vi.fn(),
	togglePlaybackMock: vi.fn(),
	toggleVideoSizeMock: vi.fn(),
}))

vi.mock('#lib/player.svelte.js', () => ({
	player: {
		current: null,
		queue: [],
		index: -1,
		status: 'idle',
		position: 0,
		duration: 0,
		volume: 80,
		muted: false,
		videoSize: 'small',
		error: null,
	},
	attachPlayerHost: vi.fn(),
	detachPlayerHost: vi.fn(),
	playSong: playSongMock,
	togglePlayback: togglePlaybackMock,
	toggleVideoSize: toggleVideoSizeMock,
	stopPlayer: stopPlayerMock,
	toggleMute: vi.fn(),
	setVolume: vi.fn(),
	seekTo: vi.fn(),
	playNext: vi.fn(),
	playPrevious: vi.fn(),
}))

import { player } from '#lib/player.svelte.js'
import VideoWindow from './VideoWindow.svelte'
import SongCard from './SongCard.svelte'

const song: Song = {
	video_id: 'abc',
	title: 'Test Song',
	artist: 'Test Artist',
	url: 'https://www.youtube.com/watch?v=abc',
	recommended: true,
	confidence: 0.87,
	query: null,
}

beforeEach(() => {
	Object.assign(player, {
		current: null,
		queue: [],
		index: -1,
		status: 'idle',
		position: 0,
		duration: 0,
		videoSize: 'small',
		error: null,
	})
	playSongMock.mockReset()
	togglePlaybackMock.mockReset()
	toggleVideoSizeMock.mockReset()
	stopPlayerMock.mockReset()
})

afterEach(cleanup)

describe('song card playback', () => {
	it('plays the song with its queue when the play button is clicked', async () => {
		render(SongCard, { song, queue: [song], origin: 'run' })

		await userEvent.click(
			screen.getByRole('button', { name: 'Play Test Song' })
		)

		expect(playSongMock).toHaveBeenCalledWith(song, [song], 'run')
	})

	it('toggles playback instead when the song is already current', async () => {
		Object.assign(player, { current: song, status: 'playing' })
		render(SongCard, { song })

		await userEvent.click(
			screen.getByRole('button', { name: 'Pause Test Song' })
		)

		expect(togglePlaybackMock).toHaveBeenCalled()
		expect(playSongMock).not.toHaveBeenCalled()
	})
})

describe('video window', () => {
	it('is a labelled group with the service menu', async () => {
		Object.assign(player, {
			current: song,
			queue: [song],
			index: 0,
			status: 'paused',
			duration: 190,
		})
		render(VideoWindow)

		expect(
			screen.getByRole('group', { name: 'Music player' })
		).toBeInTheDocument()
		await userEvent.click(
			screen.getByRole('button', { name: 'Open in a music service' })
		)
		// jsdom never positions the popover, so items have no accessible name.
		const findItem = (name: string) =>
			screen.getByText(name).closest('[role="menuitem"]')
		const youtubeLink = await screen.findByText('YouTube')
		expect(youtubeLink.closest('[role="menuitem"]')).toHaveAttribute(
			'href',
			song.url
		)
		expect(findItem('Apple Music')).toHaveAttribute(
			'href',
			buildAppleMusicSearchUrl(song)
		)
		const tidalLink = findItem('Tidal')
		expect(tidalLink).toHaveAttribute('href', buildTidalSearchUrl(song))
		expect(tidalLink).toHaveAttribute('target', '_blank')
		expect(tidalLink).toHaveAttribute('rel', 'noopener noreferrer')
	})

	it('offers previous, play and next controls', async () => {
		Object.assign(player, { current: song, queue: [song], index: 0 })
		render(VideoWindow)

		expect(screen.getByRole('button', { name: 'Previous song' })).toBeEnabled()
		expect(screen.getByRole('button', { name: 'Next song' })).toBeDisabled()
		await userEvent.click(screen.getByRole('button', { name: 'Play' }))
		expect(togglePlaybackMock).toHaveBeenCalled()
	})

	it('resizes the video and closes the player from the video window', async () => {
		Object.assign(player, { current: song, queue: [song], index: 0 })
		render(VideoWindow)

		await userEvent.click(screen.getByRole('button', { name: 'Larger video' }))
		await userEvent.click(screen.getByRole('button', { name: 'Close player' }))

		expect(toggleVideoSizeMock).toHaveBeenCalled()
		expect(stopPlayerMock).toHaveBeenCalled()
	})

	it('never covers the video with artwork', () => {
		Object.assign(player, { current: song, queue: [song], index: 0 })
		render(VideoWindow)

		const video = screen.getByTestId('player-video')
		expect(video.className).not.toContain('invisible')
		expect(video.querySelector('img')).toBeNull()
	})

	it('shows the error message for the current song', () => {
		Object.assign(player, {
			current: song,
			queue: [song],
			index: 0,
			status: 'error',
			error: "This video can't be played",
		})
		render(VideoWindow)

		expect(screen.getByText("This video can't be played")).toBeInTheDocument()
	})
})
