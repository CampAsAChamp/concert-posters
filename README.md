# concert-posters

Makes Plex posters for concerts that have no metadata, like the random
downloads in a `concerts/Untagged/` folder.

For each concert it writes, next to the video:

- **`poster.jpg`** (1000×1500): a cinematic poster with the artist's photo
  from Deezer (or the best frame from the video if there's no confident
  match), a dark gradient, and the artist, event and year set in large type.
- **`fanart.jpg`** (1920×1080): the best frame from the video, used as
  Plex's background art.

Plex picks these up when the library has **Use local assets** turned on.

## Naming

The folder name is the only input, and it is also what Plex shows:

```
Untagged/Artist - Event (Year)/Artist - Event (Year).mkv
```

- `Event` and `(Year)` are optional. `[Year]` works too.
- Dotted release names (`Artist.Live.2019.1080p.WEB-DL`) are cleaned up,
  but the artist lookup works best with the `Artist - Event (Year)` form.
- Loose files directly in the folder work too. Their art is written as
  `<name>.jpg` and `<name>-fanart.jpg`.
- If the artist photo is wrong or missing, rename the folder to the
  artist's exact name and run again with `--force`.

## Safety

- It never replaces a poster or fanart **you** put there. Files it makes are
  tagged in their JPEG comment, and `--force` only regenerates those.
- `--overwrite` replaces everything, including your own art.
- `--dry-run` shows what it would do without writing anything.
- Files are written to a temp name and then renamed, so Plex never sees a
  half-written image.

## Run it

### On a Mac, against the SMB share

Needs `ffmpeg` (`brew install ffmpeg`) and [uv](https://docs.astral.sh/uv/).
Change `/Volumes/media` to wherever the share mounts.

```bash
uv run --directory ~/Documents/personal_repos/concert-posters concert-posters /Volumes/media/concerts/Untagged
```

### On Windows, against the SMB share

In PowerShell, install ffmpeg and uv, then open a new terminal so the PATH updates:

```powershell
winget install Gyan.FFmpeg astral-sh.uv
```

```powershell
uv run --directory .\concert-posters concert-posters "\\truenas\media\concerts\Untagged" --dry-run
```

Change `\\truenas\media` to your share path or mapped drive (for example
`Z:\concerts\Untagged`), and drop `--dry-run` once the preview looks right.

### On Windows, in WSL

WSL doesn't mount network shares by itself. Mount it with the login Windows
already has (rerun after `wsl --shutdown` or a reboot):

```bash
sudo mkdir -p /mnt/media
sudo mount -t drvfs '\\truenas\media' /mnt/media
```

A mapped drive works too: `sudo mount -t drvfs Z: /mnt/z`.

Install the tools inside WSL, and clone the repo into your WSL home (`~/`), not
under `/mnt/c`:

```bash
sudo apt install ffmpeg fontconfig fonts-roboto-unhinted fonts-dejavu-core
curl -LsSf https://astral.sh/uv/install.sh | sh
```

```bash
uv run --directory ~/concert-posters concert-posters /mnt/media/concerts/Untagged --dry-run
```

WSL counts as Linux, so it uses the same Roboto fonts as Docker, not the
Windows ones.

### On TrueNAS, with Docker

Once CI has published the image:

```bash
sudo docker run --rm --user 568:568 \
  -v /mnt/pool/nick/media/concerts/Untagged:/concerts \
  ghcr.io/campasachamp/concert-posters:latest
```

`--user 568:568` is TrueNAS's `apps` user, so the new files have the same
owner as the rest of the media. Add any options after the image name, for
example `... concert-posters:latest --dry-run`.

### Then in Plex

Concerts library → **⋯ → Refresh All Metadata** (or refresh a single item) so
it loads the new posters.

## Options

| Option | Effect |
|---|---|
| `folder` | Folder to scan (default `$CONCERTS_DIR`, or `/concerts`) |
| `--dry-run` | Print what would be written; write nothing |
| `--force` | Regenerate art this tool made before; keep yours |
| `--overwrite` | Replace all existing art, including yours |
| `--offline` | Skip the Deezer lookup; posters use video frames only |
| `--no-fanart` | Only make posters |
| `--only TEXT` | Only items whose name contains `TEXT` |
| `--samples N` | How many frames to compare when picking the best (default 16) |

## Fonts

The tool picks the first font it finds:

- **Docker / Linux / WSL:** Roboto Condensed Bold for the artist and Roboto Medium for the
  rest (via fontconfig). Falls back to DejaVu Sans.
- **macOS:** DIN Condensed Bold and Avenir Next Medium.
- **Windows:** Bahnschrift Bold Condensed (the built-in variable font) and
  Segoe UI Semibold. Falls back to Impact and Arial.

To use your own, set `FONT_TITLE` / `FONT_TEXT` to a `.ttf`, `.otf` or `.ttc` path.

Names in scripts these fonts don't cover (for example Japanese) will show as
empty boxes unless you point `FONT_TITLE` / `FONT_TEXT` at a font that covers them.

## Privacy

With the artist lookup on, the artist name from each folder is sent to
Deezer's public search API (`api.deezer.com`). No key or account is used.
Pass `--offline` to keep everything local.

## Development

```bash
uv run --python 3.12 --with pytest --with ruff --with-editable . pytest -q
```

```bash
uv run --python 3.12 --with ruff ruff check src tests
```

Tests need `ffmpeg` on the PATH; the end-to-end tests are skipped without it.
On a corporate network, put the proxy CA at `docker/certs/zscaler-root-ca.pem`
(gitignored) before `docker build`.
