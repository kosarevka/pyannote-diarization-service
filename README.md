# Pyannote Diarization Service

Self-hosted REST API for [pyannote/speaker-diarization-3.1](https://huggingface.co/pyannote/speaker-diarization-3.1) — identifies **who spoke when** in an audio file.

## Prerequisites

1. **Hugging Face token** — [create one here](https://huggingface.co/settings/tokens)
2. **Accept the model license** at https://huggingface.co/pyannote/speaker-diarization-3.1
3. **Docker** installed (or an AWS account for EC2 deployment)

---

## Quick Start (local Docker)

```bash
# Build
docker compose build

# Run (replace with your actual token)
HF_TOKEN=hf_xxxxx docker compose up

# Test
curl http://localhost:8000/health
```

> **Note:** First startup downloads model weights (~1–2 GB) and takes 1–2 minutes.

---

## API Reference

### `GET /health`

Returns `200 OK` when the model is loaded and ready.

```json
{"status": "ok", "model": "pyannote/speaker-diarization-3.1", "device": "cpu"}
```

### `POST /diarize`

Upload an audio file for speaker diarization.

**Parameters:**

| Parameter | Type | Location | Description |
|---|---|---|---|
| `file` | file | body (form) | Audio file (WAV, MP3, FLAC, OGG, M4A, WebM) |
| `num_speakers` | int | query | Exact number of speakers (optional) |
| `min_speakers` | int | query | Minimum speakers (optional) |
| `max_speakers` | int | query | Maximum speakers (optional) |

**Example:**

```bash
curl -X POST http://localhost:8000/diarize \
  -F "file=@meeting.wav" \
  -G -d "min_speakers=2" -d "max_speakers=5"
```

**Response:**

```json
{
  "filename": "meeting.wav",
  "num_segments": 12,
  "segments": [
    {"speaker": "SPEAKER_00", "start": 0.497, "end": 3.212},
    {"speaker": "SPEAKER_01", "start": 3.456, "end": 7.891},
    ...
  ]
}
```

---

## Deploy on AWS EC2

### 1. Launch an EC2 instance

| Setting | Recommended Value |
|---|---|
| **Instance type** | `c5.xlarge` (4 vCPU, 8 GB RAM) |
| **AMI** | Ubuntu 22.04 LTS |
| **Storage** | 30 GB gp3 |
| **Security group** | SSH (22) + TCP 8000 from your IP |

### 2. SSH in and run the setup script

```bash
ssh -i your-key.pem ubuntu@<EC2-PUBLIC-IP>

# Clone this repo (or scp it)
git clone https://github.com/YOUR_USERNAME/pyannote-diarization-service.git
cd pyannote-diarization-service

chmod +x deploy/setup-ec2.sh
./deploy/setup-ec2.sh hf_YOUR_TOKEN_HERE
```

### 3. Verify

```bash
curl http://<EC2-PUBLIC-IP>:8000/health
curl -X POST http://<EC2-PUBLIC-IP>:8000/diarize -F "file=@test.wav"
```

### Cost

- **On-demand:** ~$0.17/hr (~$122/month)
- **Tip:** Stop the instance when not in use, or use Spot Instances for ~70% savings

---

## Performance Notes

- **CPU mode** — Diarization runs at roughly 2–5× real-time (a 10-min file takes 2–5 min)
- To switch to GPU, use an `nvidia/cuda` Docker base image and a `g4dn.xlarge` EC2 instance
- Model weights are cached in a Docker volume, so restarts are fast after the first run

---

## Integration with MeetingTracker

Update your Go `diarizer` package to call this service instead of (or alongside) the OpenAI API:

```go
resp, err := http.Post(
    "http://<EC2-IP>:8000/diarize",
    multipartBody,  // multipart form with the audio file
)
```
