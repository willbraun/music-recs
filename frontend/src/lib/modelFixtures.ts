import type { ModelStatus } from '#lib/api.js'

// Mirrors what the API reports for the Mac models, for tests.
export const QWEN_ID = 'Qwen/Qwen3-8B-MLX-4bit'
export const MOSS_ID = 'FractalSurfer/MOSS-Music-8B-Instruct-mlx-5bit'

const METADATA: Record<
	string,
	Pick<ModelStatus, 'name' | 'url' | 'purpose' | 'role' | 'quantization'>
> = {
	[QWEN_ID]: {
		name: 'Qwen3 8B (MLX 4-bit)',
		url: `https://huggingface.co/${QWEN_ID}`,
		purpose:
			'Translates your taste into search queries for artists to look up.',
		role: 'query',
		quantization: 'MLX 4-bit',
	},
	[MOSS_ID]: {
		name: 'MOSS Music 8B Instruct (MLX 5-bit)',
		url: `https://huggingface.co/${MOSS_ID}`,
		purpose:
			'Listens to a clip of each song and decides whether you would like it, with a confidence score.',
		role: 'analysis',
		quantization: 'MLX 5-bit',
	},
}

export function makeModelStatus(
	id: string,
	overrides: Partial<ModelStatus> = {}
): ModelStatus {
	return {
		id,
		...(METADATA[id] ?? {
			name: id,
			url: `https://huggingface.co/${id}`,
			purpose: `Purpose of ${id}`,
			role: 'query',
			quantization: 'Q4',
		}),
		downloaded: false,
		size_bytes: 1000,
		download: null,
		...overrides,
	}
}
