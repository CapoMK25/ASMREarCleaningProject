# ASMREarCleaningProject

I only like Ear Cleaning ASMR but I don't want to use YouTube (especially right now) for only that use case for obvious reasons. The goal is to rid us of YouTube altogether. Hence this project, the goal is to build an all-in-one-solution with the help of Kimi AI.

## Why this exists

YouTube in 2026 is not worth keeping installed for a single niche. The app economy is engineered to monetize frustration (paying users are declining, revenue per payer is rising), search is algorithmically buried, and the frontend alternatives (Invidious, Piped) are effectively dead or dying under YouTube's SABR/anti-bot changes. The only durable answer: **own the content locally/cloud-side and never depend on YouTube's UI, search, or survival again.**

This project is a personal, non-commercial tool. It is a downloader/indexer for content I already consume, so not a YouTube replacement product by any stretch of the imagination.

## Goals

- Zero YouTube usage for ear cleaning ASMR (the only category I've listened to since 2014).
- Searchable personal library (the feature YouTube's search actually provided).
- Access from any device without running a home server.
- Small, boring, well-composed codebase — glue code done right, not a platform.
- No videos, audio-only.

## Non-goals

- Rebuilding YouTube (no feeds, no comments, no algorithm, no recommendations).
- Public/multi-user service, monetization, branding.
- Video — this library is **audio-first** (`-x`, opus/m4a). Almost all ear cleaning ASMR is an audio experience.

## Architecture

Local-first, cloud-synced. The cloud layer exists for remote access and as a real backend/DevOps exercise — it is not required for day-one use.

![AWS architecture diagram](asmr-ear-cleaning/aws-architecture.png)

```javascript
            ┌─────────────────────────────┐
            │  Config (TOML)              │
            │  keywords, creators, prefs  │
            └──────────────┬──────────────┘
                           │
                ┌──────────▼──────────┐
                │  Ingestion CLI       │
                │  yt_dlp module       │
                │  ytsearch / channel  │
                │  audio-only extract  │
                └──────────┬──────────┘
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
      ┌───────────┐ ┌──────────┐ ┌───────────┐
      │ Local lib │ │ metadata │ │ S3 bucket │
      │ (folders) │ │ sidecars │ │ (synced)  │
      └─────┬─────┘ └────┬─────┘ └─────┬─────┘
            │            │             │
            ▼            ▼             ▼
      ┌─────────────────────────────────────┐
      │  Library API (FastAPI)              │
      │  search index (SQLite)              │
      │  presigned URL minting              │
      └─────────────────────────────────────┘
                           │
                    ┌──────▼──────┐
                    │ Phone/laptop │
                    │ any player   │
                    └─────────────┘

Event-driven ingestion (v2, optional):
SQS queue → Fargate Spot task (yt-dlp + ffmpeg container)
→ uploads to S3 → writes metadata. NOT Lambda:
runs exceed 15 min, ffmpeg layers are painful, memory limits
make it the wrong tool. Fargate Spot is the clean pattern.
```

## Tech choices

| Decision | Choice | Reason |
| --- | --- | --- |
| Downloader | `yt_dlp` Python module | Actively maintained; adapts to YouTube changes within days. Single fragility surface — pin minimum version, update weekly. |
| Storage (local) | Plain folders + JSON sidecars | Boring, portable, greppable. |
| Storage (cloud) | S3 + `aws s3 sync` | ~$0.023/GB; a few hundred ASMR tracks ≈ pocket change per month. |
| Metadata/index | SQLite (local), S3 object metadata (cloud) | DynamoDB only added if query practice is genuinely wanted. |
| API | FastAPI + presigned URLs | ~200 lines for private streaming/search. |
| Infra as code | **Terraform**, remote state in S3 + DynamoDB lock | Professional default, 10 min setup. **Terragrunt: deliberately excluded** — its value (DRY across many envs/accounts) does not exist at n=1 person, n=1 environment. |
| Batch compute | Fargate Spot (v2) | Right-sized for yt-dlp + ffmpeg batch runs; also the better repo pattern. |
| UI/playback | Any local player / Jellyfin | Don't reinvent: Jellyfin gives search, playlists, mobile apps for free. |

## Repo layout (planned)

```javascript
asmr-ear-cleaning/
├── README.md
├── pyproject.toml
├── config/
│   └── library.toml          # keywords, creators, quality prefs
├── asmrlib/
│   ├── fetch.py              # yt_dlp wrapper: search, channel, playlist
│   ├── library.py            # local folder layout + sidecar IO
│   ├── index.py              # SQLite metadata index + fuzzy search
│   └── cli.py                # Typer CLI: fetch, sync, search, queue
├── api/
│   └── main.py               # FastAPI: search + presigned URLs
├── infra/
│   ├── modules/
│   │   ├── s3/               # bucket, versioning, lifecycle
│   │   ├── iam/              # least-privilege policies
│   │   ├── sqs/              # ingestion queue (v2)
│   │   └── fargate/          # task def, spot capacity (v2)
│   └── live/
│       └── main.tf           # root, remote state backend
└── scripts/
    └── sync.sh               # aws s3 sync wrapper
```

## Core workflow

1. **Seed:** export existing liked/saved ASMR URLs; batch-fetch with the CLI.
2. **Fetch:** `asmr fetch "ytsearch10:asmr ear cleaning no talking"` — audio-only, metadata sidecars.
3. **Index:** titles, channels, dates land in SQLite; fuzzy-searchable.
4. **Sync:** `scripts/sync.sh` mirrors the library to S3.
5. **Play:** Jellyfin locally, or the FastAPI presigned-URL service remotely.

## Key design rules

- **Config over code:** keyword lists and creator lists live in `config/library.toml` — that is where the "hard to find" knowledge lives.
- **Idempotent ingestion:** every job is retryable; dedup on content ID.
- **Audio-first:** `-x --audio-format opus` by default. Massive space savings, right product.
- **Personal, non-commercial, unbranded:** public downloader repos attract DMCA attention; a personal tool does not.
- **Scope discipline:** the failure mode is "building a YouTube replacement." The success mode is "a few hundred lines that keep an ASMR library fresh."

## Roadmap

- **v0.1:** CLI + local library + SQLite index + Jellyfin playback. Weekend scope.
- **v0.2:** S3 sync + presigned-URL FastAPI service.
- **v0.3:** Terraform live/ + modules (S3, IAM, state backend).
- **v1.0 (optional):** SQS → Fargate Spot event-driven ingestion, subscribe-to-creator freshness checks.

## Legal & etiquette note

Personal archiving of content you consume is a gray area that varies by jurisdiction. This tool is for private, non-commercial use; nothing downloaded is redistributed, re-uploaded, or shared. The YouTube ToS angle is a risk the owner accepts knowingly for personal use — the project takes no position beyond that.