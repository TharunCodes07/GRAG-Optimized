# MetaQA Chat Studio

A Next.js chat interface with FastAPI, grounded in this repository's MetaQA graph. Demo mode is a live conversation with an LLM and an interactive graph inspector. Research mode sends the same question to both retrieval pipelines and displays their generated answers side by side. Saved experiments remain available in a separate research tab.

The app opens at `/chat`; research has its own `/research` page. Navigation, new conversations, model settings and theme controls live in the collapsible shadcn sidebar, with no top navigation bar. Close it with the sidebar button or `Ctrl+B` / `Cmd+B`, and reopen it using the floating sidebar trigger. Research view selection also lives in the sidebar.

Chat initially fills the workspace. When retrieved evidence arrives, the graph panel slides in from the right; on mobile it opens as a sheet. Close the panel to reclaim the space. Click any earlier question or its **Explore graph** action to display that question's graph and facts again. Manually closing a panel does not make it reopen on each streaming update. The shared page layout retains conversations, session model keys and in-flight requests when navigating between Chat and Research; a full page reload still clears in-memory session state.

## Start

Studio has three services: the **Next.js frontend** on port 3000, the **FastAPI backend** on port 8000, and **Ollama** on port 11434 for local chat/embeddings. The launcher can start all three.

From the repository root, for the existing local setup:

```powershell
powershell -ExecutionPolicy Bypass -File .\Start-Studio.ps1 -StartOllama
```

Add `-Install` on the first launch to install Python and frontend dependencies. Install Ollama separately and pull the chat/embedding models below if they are missing. `-StartOllama` starts the standard local Ollama server only when it is not already reachable; omit it when using an independently managed or remote model server.

Open **http://127.0.0.1:3000/chat**. API docs: **http://127.0.0.1:8000/docs**. Stop old frontend/backend processes before relaunching. Restarting FastAPI loads prompt/config changes; send the question again to get a new answer. Previously generated answers are not rewritten.

Or manage the services in separate terminals (with dependencies already installed):

```powershell
# Terminal 1, only if Ollama is not already running
ollama serve
```

```powershell
# Terminal 2, repository root
python -m uvicorn src.web.app:app --host 127.0.0.1 --port 8000
```

```powershell
# Terminal 3, repository root
cd frontend
npm.cmd run dev
```

The launcher waits for FastAPI to become ready and saves backend startup logs in the repository's `logs/` directory. It stops the API it owns when the frontend exits; Ollama remains running. Use separate terminals to see API logs directly. `npm.cmd` avoids PowerShell's unsigned npm.ps1 restriction.

## Choose models

The composer has separate **provider** and **model** selectors. Open **Connections and settings** to refresh available models, supply a session API key, or enter an exact model ID.

- **Ollama:** discovers installed chat models with `/api/tags` and streams `/api/chat`. On this machine, `qwen3:4b-instruct` is installed. Start Ollama before sending messages. Install another model through Ollama, then refresh the list.
- **Groq:** discovers account-accessible models from its models endpoint and streams Chat Completions.
- **Gemini:** lists models that support `generateContent` and streams native `streamGenerateContent` responses.

Copy the repository root `.env.example` to `.env` for server-side configuration:

```dotenv
METAQA_OLLAMA_URL=http://127.0.0.1:11434
METAQA_LLM_MODEL=qwen3:4b-instruct
METAQA_OLLAMA_CONTEXT=8192
GROQ_API_KEY=
GEMINI_API_KEY=
METAQA_EMBEDDING_BACKEND=ollama
METAQA_EMBEDDING_URL=http://127.0.0.1:11434
METAQA_EMBEDDING_MODEL=nomic-embed-text
```

Restart FastAPI after editing `.env`. Keys entered in the UI live only in browser memory and are sent to the local API for the selected provider. They are excluded from jobs, polling responses and JSON exports. Provider keys are sent upstream in headers, never in URLs. Neither cloud provider is contacted for generation until selected for a message.

For a local setup:

```powershell
ollama serve
# In another terminal, if these are not installed:
ollama pull qwen3:4b-instruct
ollama pull nomic-embed-text
```

Changing the chat provider changes answer generation. **The GraphRAG baseline still requires its separately configured embedding server**, even when the LLM is Groq or Gemini. `METAQA_EMBEDDING_BACKEND=llama_cpp` is also supported; set its URL, usually port 11435. Optional `METAQA_DATA_ROOT` and `METAQA_VECTOR_INDEX` override the dataset and compatible vector-index locations. Index fingerprints use the existing corpus/model/config contract.

## Chat and research behavior

Demo chat uses optimized capsule retrieval, followed by the selected LLM. The conversation is retained in browser memory. For unbracketed or follow-up questions, the selected model first resolves a standalone question and seed entity. This shared preparation is displayed separately. The retriever receives no benchmark gold answer or hop/type annotation. You can use explicit `[entity brackets]` to skip rewriting.

Live research runs optimized GraphRAG and the dense + graph baseline sequentially with **the same selected provider, model and answer prompt**. Both answers stream into separate panels as they arrive. Each panel exposes retrieval latency, generation latency, first-token latency, provider token usage when available, and expandable graph/evidence/context/trace tabs. Current-run analytics compare the measured retrieval stages and footprint. Failed pipelines are shown independently; a successful result is retained.

Answer generation uses a closed-book MetaQA prompt: include every supported title (including shorts), answer all subquestions, and state when evidence is missing. It receives deduplicated retrieved facts without ranking scores. Past chat turns are used to resolve follow-up questions, but are not passed to answer generation as factual evidence. The exported result includes `generation_context`, while Trace identifies `answer_prompt_version`. These instructions reduce unsupported model commentary; they do not make an LLM infallible or recover facts that retrieval missed.

First graph construction can take a few minutes. It happens in a background job while the interface reports progress. Offline index construction is excluded from query timing. Stop cancels generation or queued work; an indexing step already executing finishes its current operation before observing cancellation. Queries are serialized because pipeline instrumentation and configuration are stateful. Server jobs and browser conversations do not survive process/page restarts.

## Network visualization

Graphs use D3 force simulation, rather than fixed hop columns. Nodes repel and links act as springs. Drag nodes, pan the background, scroll to zoom, fit the network, inspect neighbors, reheat physics or enter fullscreen. Motion can be paused and respects reduced-motion settings.

The live optimized view includes actual neighboring facts from selected capsules, capped at 85 nodes / 145 links. Bright links are retrieved answer evidence; faint links are surrounding capsule context. Extra visualization context is **not** appended to the LLM prompt or counted as rendered evidence. Saved views visualize only facts available in their saved records. No decorative entities or invented relationships are inserted.

## Saved research

The Saved results view contains 18 questions and six benchmark series across 1-, 2-, and 3-hop MetaQA. It works without model services. Freeform chat always uses live pipelines. Saved answers are either original saved model answers or explicitly labeled reconstructions from retrieved facts.

The 2-hop and 3-hop data are paired retrieval experiments. The 1-hop series come from independent experiments with different sample counts, and the UI flags that distinction. Saved context answer recall is a retrieval metric, not generated-answer accuracy. Saved timing excludes generation. CPU time in live results covers the API process only; external model-server compute is excluded. Memory, GPU time, energy and FLOPs were not recorded and are not fabricated.

Refresh the portable saved catalog from local reports:

```powershell
python scripts/export_studio_data.py
```

## Verify

```powershell
python -m pytest tests/test_web_prompts.py tests/test_web_api.py tests/test_web_providers.py -q
cd frontend
npm.cmd run typecheck
npm.cmd run build
```

HTTP adapter tests cover streaming contracts, model discovery, cancellation, provider errors and credential redaction without paid API calls. The UI uses local Geist fonts, owned shadcn/ui components built with Radix primitives, Tailwind, D3 Force, Recharts and safe GFM Markdown rendering. Next.js development/build scripts use Webpack because the installed Windows/Turbopack combination could not resolve the native Lightning CSS binding.

For an optional live local-model check of the Doodlebug/compound-question case and missing-evidence behavior:

```powershell
python scripts/verify_studio_prompt.py --model qwen3:4b-instruct
```

This uses actual MetaQA KB facts directly to isolate answer prompting from retrieval. It is a targeted generation regression, not a QA benchmark. Results are written to `tmp/studio-prompt-verification.json` with the prompt version and model ID.

Official provider references: [Ollama chat](https://docs.ollama.com/api/chat), [Groq OpenAI compatibility](https://console.groq.com/docs/openai), [Gemini content generation](https://ai.google.dev/api/generate-content).
