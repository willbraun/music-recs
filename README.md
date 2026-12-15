<p align="center">
  <img src="docs/images/logo.svg" alt="Music Recs logo" width="120">
</p>

# Music Recs

Music Recs is a desktop app that recommends songs based on your musical taste. It finds music online and analyzes it with local audio models, so your taste and listening history stay on your device.

![Discover page with recommended songs](docs/images/discover.png)

## Requirements

|                          | macOS                                                                                     | Windows                                                                                                                                                          |
| ------------------------ | ----------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Operating system**     | macOS 14 or later                                                                         | Windows 10 or 11 (64-bit)                                                                                                                                        |
| **Processor / graphics** | Apple Silicon (M1 or newer). Intel Macs are not supported.                                | A Vulkan-capable GPU from NVIDIA, AMD or Intel. Without one, analysis is far too slow to use.                                                                    |
| **Memory**               | 16 GB or more of unified memory. Peak usage is around 9 GB while a song clip is analyzed. | 16 GB or more of RAM. Peak usage is around 11 GB while a song clip is analyzed. Layers that fit in graphics memory run on the GPU and the rest on the processor. |
| **Disk space**           | At least 12 GB free for the two models                                                    | At least 16 GB free for the two models                                                                                                                           |

- **Models:** stored in the Hugging Face cache.
- **Internet:** needed to download the models, search and fetch audio from YouTube Music, look up artwork from MusicBrainz and the Cover Art Archive, and check GitHub for new releases.

## Installation

Download the latest version from the [Releases page](https://github.com/willbraun/music-recs/releases/latest), under Assets.

**macOS**

1. Download **Music-Recs-X.Y.Z-macos-aarch64.dmg**.
2. Open the `.dmg` file and drag **Music Recs** into your Applications folder.
3. Open Music Recs. The first launch can take a while, because the app sets up its database and loads its audio libraries.

**Windows**

1. Download the Windows installer (`.exe`) and run it.
2. The installer is not code-signed yet, so Windows SmartScreen may warn you. Choose **More info**, then **Run anyway**.
3. Open Music Recs. The first launch can take a while.

## Models

Music Recs uses two models, which are downloaded from Hugging Face and run on your computer. They are not bundled with the app, and recommendations won't work until both are downloaded.

You can start the download from the **Models** page, or from the taste modal the first time you open the app. You can keep entering your taste while they download. Once downloaded, the models stay on disk until you remove them from the Models page.

- Qwen3 8B translates your musical taste into search queries: [MLX 4-bit](https://huggingface.co/Qwen/Qwen3-8B-MLX-4bit) on macOS, [GGUF Q4_K_M](https://huggingface.co/Qwen/Qwen3-8B-GGUF) on Windows.
- MOSS Music 8B Instruct listens to each song clip and decides whether you would like it: [MLX 5-bit](https://huggingface.co/FractalSurfer/MOSS-Music-8B-Instruct-mlx-5bit) on macOS, [GGUF q8_0](https://huggingface.co/scragnog/MOSS-Music-8B-Instruct-GGUF) on Windows.

![Models page](docs/images/models.png)

## How to use Music Recs

1. **Create a profile.** On first launch, pick an emoji and a name. Each profile has its own taste and recommendations, so several people can share the app. Switch profiles from the menu at the right of the header.
2. **Download the models** from the **Models** page or from the taste modal that appears on first launch. This can take a while.
3. **Enter your taste.** On first launch, the taste modal asks what music you like. Add genres and artists you like and don't like, and any other notes. You can change it later on the **Taste** page. You may enter your taste while the models download in the background.
4. **Find new music.** On the **Discover** page, choose how many songs to find (1 to 50) and set the exploration level, then press **Find new music**.
   - **Familiar** stays close to your taste. **Adventurous** looks for genres and artists adjacent to your taste that you may still like.
   - The app generates search queries from your taste, searches YouTube Music, takes a short clip from each candidate song, and uses the audio model to decide whether you would like it.
5. **Listen.** Recommended songs appear on the page. Play them one at a time, or use **Play All**.
6. **Open songs in your music service.** Each song has links to open it in YouTube, Apple Music, Spotify, or Tidal. The Apple Music, Spotify, and Tidal links open a web search for the song, so you can find and save it in those services.
7. **Come back later.** The **Songs** page lists the songs you've been recommended before. Run **Find new music** again whenever you want a fresh batch.

Your taste and the song recommendations are stored locally on your computer. Short audio clips are downloaded temporarily for analysis and then deleted. Songs are streamed through YouTube, so no music is saved on your computer.

## Building from source

See [BUILDING.md](BUILDING.md) for setup, building the desktop app (macOS and Windows), signing, and releasing.

## Contributing

Issues are welcome. For larger changes, please open an issue first to discuss it. This is a personal project, so I may not merge every pull request.

## License

Music Recs is released under the [MIT License](LICENSE). The two models are licensed separately under Apache 2.0 and are downloaded from Hugging Face, not bundled with the app.

The app searches YouTube Music and looks up artwork from MusicBrainz and the Cover Art Archive. Use of those services is subject to their own terms.

## Third-party services and responsibility

Music Recs is not affiliated with or endorsed by YouTube, Google, MusicBrainz, Hugging Face, or any other service it uses. It temporarily downloads short audio clips from YouTube for on-device analysis, which are deleted right after. YouTube's Terms of Service restrict downloading content this way, so this feature may violate them. The software is provided "as is", without warranty. See the in-app Privacy page for information about what is sent to each service.

Music Recs is built on open-source software, including [yt-dlp](https://github.com/yt-dlp/yt-dlp), [FFmpeg](https://ffmpeg.org), [FastAPI](https://fastapi.tiangolo.com), [SvelteKit](https://svelte.dev) and [Tauri](https://tauri.app).
