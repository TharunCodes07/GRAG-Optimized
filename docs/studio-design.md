# MetaQA Studio

Visual thesis: a cinematic graphite and porcelain workspace, with icy teal light, precise typography, and the retrieved graph as the dominant visual.

Content plan: a collapsible shadcn sidebar with navigation, settings and theme controls; separate Chat and Research routes; a real streaming LLM conversation and composer occupying the available viewport. Chat reveals its graph inspector only when evidence arrives or a previous question is selected. Live research compares both generated answers side by side; research view selection lives in the sidebar. Provider/model selectors sit in the composer; connections and keys stay in a dialog.

Interaction thesis: a restrained border beam identifies the composer; live answer text streams from the selected model; a spring transition introduces the evidence drawer, and selecting a question transitions to its associated graph. Closing the drawer remains respected throughout streaming updates. D3 physics expose organic topology with node repulsion, spring links, drag, pan, zoom and neighbor highlighting. Retrieved evidence is distinguished from actual surrounding capsule context. Motion can be paused and respects reduced-motion preferences.

The local interface uses Next.js App Router, Tailwind, shadcn/ui conventions with Radix primitives, Motion, Recharts, and react-markdown. FastAPI wraps existing pipelines in a serialized background worker. The saved replay is exported from real repository experiment records and includes provenance. Recorded CPU, energy, memory and FLOPs are unavailable, so the interface does not manufacture them.
