# ThumbGen AI

Next.js and FastAPI thumbnail studio for channel analysis, design iteration and image generation.

![ThumbGen design workspace with a fictional channel brief and transcript](docs/design-brief.png)

## From transcript to thumbnail

Enter a channel, title and transcript in the design workspace. Reload to recover the saved brief. With a configured provider, submit the design and iterate on a generated thumbnail. The same backend is available through an MCP client.

<details><summary>View the studio landing page</summary>

![ThumbGen studio overview](docs/overview.png)

</details>

## Run locally

Node 22+ and Python 3.12+ with pip.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --port 8000
```

In a second terminal run npm --prefix frontend ci and npm --prefix frontend run dev. Open http://localhost:3000. The API exposes /api/health. Channel retrieval requires network access. Actual model or image generation requires credentials or an authenticated CLI for the provider you select. See [config.py](backend/config.py) and [generator.py](backend/generator.py).

## MCP tools

Register the virtual environment’s Python executable as a stdio server in your MCP client. Pass the absolute path to [mcp_server.py](mcp_server.py) as its argument and set the working directory to this checkout.

| Tool | Result |
| --- | --- |
| `analyze_channel_style` | Builds a profile from a channel’s thumbnail references. |
| `get_current_style_profile` | Returns the stored channel profile. |
| `generate_thumbnail` | Submits a thumbnail brief to the selected generation pipeline. |
| `iterate_generated_thumbnail` | Creates a revision of a previous generation. |
| `list_thumbnail_generations` | Reads local job history. |

The [Higgsfield adapter](backend/higgsfield_cli.py) prepares the provider CLI command for that route. A configured provider is required to generate an image. The MCP registration test starts the server, discovers its tools and reads the job list without a generation request.

## Source layout

[frontend/app/](frontend/app/) contains the Next.js analysis and generation screens. [backend/main.py](backend/main.py) exposes the FastAPI routes. [backend/pipeline.py](backend/pipeline.py) connects channel analysis, image generation and quality checks. Jobs and outputs are saved locally under data/.

## Verify

```sh
npm --prefix frontend run build
python -m unittest discover -s tests
```
