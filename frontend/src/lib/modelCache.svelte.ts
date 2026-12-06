import {
	listModels,
	removeModel,
	startModelDownload,
	type ModelDownloadItem,
	type ModelList,
	type ModelStatus,
} from '#lib/api.js'
import { run } from '#lib/run.svelte.js'
import { toast } from 'svelte-sonner'

// Shared by the Models page and the Discover page so a download shows the same progress wherever it was started.
export type ModelCacheStatus = 'loading' | 'ready' | 'error'

export interface ModelCacheState {
	status: ModelCacheStatus
	items: ModelStatus[]
	busy: boolean
	error: string | null
	// Ids whose removal request is in flight.
	removing: string[]
}

const POLL_MS = 1000

export const modelCache: ModelCacheState = $state({
	status: 'loading',
	items: [],
	busy: false,
	error: null,
	removing: [],
})

export function isDownloadActive(item: ModelStatus | undefined): boolean {
	return (
		item?.download?.state === 'pending' ||
		item?.download?.state === 'downloading'
	)
}

export function findModelStatus(id: string): ModelStatus | undefined {
	return modelCache.items.find((item) => item.id === id)
}

// An id the API does not list falls back to the id itself.
export function getModelName(id: string): string {
	return findModelStatus(id)?.name ?? id
}

// The API lists models in a fixed order, so the cards and panels do not jump around.
export function getActiveDownloads(): ModelDownloadItem[] {
	return modelCache.items.flatMap(({ id, download }) =>
		download &&
		(download.state === 'pending' || download.state === 'downloading')
			? [{ ...download, model: id, state: download.state }]
			: []
	)
}

// Only meaningful once the list has loaded; an empty list would otherwise read as ready.
export function areModelsDownloaded(): boolean {
	return (
		modelCache.status === 'ready' &&
		modelCache.items.length > 0 &&
		modelCache.items.every((item) => item.downloaded)
	)
}

export function getMissingModels(): ModelStatus[] {
	return modelCache.items.filter((item) => !item.downloaded)
}

// Null when any missing model's size is unknown, so callers do not show a partial total.
export function getMissingModelsSize(): number | null {
	const missing = getMissingModels()
	if (missing.some((item) => item.size_bytes === null)) return null
	return missing.reduce((total, item) => total + (item.size_bytes ?? 0), 0)
}

function applyList(list: ModelList) {
	for (const item of list.items) {
		const before = modelCache.items.find((existing) => existing.id === item.id)
		if (isDownloadActive(before) && item.download?.state === 'failed')
			toast.error(`${item.name}: ${item.download.error ?? 'Download failed'}`, {
				duration: Infinity,
			})
	}
	modelCache.items = list.items
	modelCache.busy = list.busy
	modelCache.status = 'ready'
	modelCache.error = null
}

export async function loadModelCache() {
	if (modelCache.status === 'error') modelCache.status = 'loading'
	try {
		applyList(await listModels())
	} catch (error) {
		// A failed refresh keeps showing the last known state.
		if (modelCache.status === 'ready') return
		modelCache.error =
			error instanceof Error ? error.message : 'Could not load the models'
		modelCache.status = 'error'
	}
}

export async function downloadModel(id: string) {
	try {
		const item = await startModelDownload(id)
		const index = modelCache.items.findIndex((existing) => existing.id === id)
		if (index !== -1) modelCache.items[index] = item
	} catch (error) {
		toast.error(
			error instanceof Error ? error.message : 'Could not start the download',
			{ duration: Infinity }
		)
		void loadModelCache()
	}
}

export async function downloadMissingModels() {
	await Promise.all(
		getMissingModels()
			.filter((item) => !isDownloadActive(item))
			.map((item) => downloadModel(item.id))
	)
}

export async function removeModelFiles(id: string) {
	if (modelCache.removing.includes(id)) return
	modelCache.removing.push(id)
	// Read before the removal reloads the list.
	const name = getModelName(id)
	try {
		await removeModel(id)
		toast.success(`Removed ${name}`)
	} catch (error) {
		toast.error(
			error instanceof Error ? error.message : 'Could not remove the model',
			{ duration: Infinity }
		)
	} finally {
		modelCache.removing = modelCache.removing.filter((other) => other !== id)
		await loadModelCache()
	}
}

let watcherCount = 0
let timer: ReturnType<typeof setInterval> | undefined
let isRefreshing = false

// A run on the Discover page can start a download, but only when a model is missing.
function isChangePossible(): boolean {
	const isRunActive = run.phase === 'preparing' || run.phase === 'streaming'
	return (
		(isRunActive && !areModelsDownloaded()) ||
		modelCache.items.some(isDownloadActive)
	)
}

async function refreshWhileChanging() {
	if (isRefreshing || !isChangePossible()) return
	isRefreshing = true
	try {
		await loadModelCache()
	} finally {
		isRefreshing = false
	}
}

// Loads the models and keeps them fresh while a download may be running; call the result to stop.
export function watchModelCache(): () => void {
	void loadModelCache()
	watcherCount++
	if (watcherCount === 1) timer = setInterval(refreshWhileChanging, POLL_MS)
	return () => {
		watcherCount--
		if (watcherCount === 0) clearInterval(timer)
	}
}
