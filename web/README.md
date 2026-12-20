# PayGuard AI Web client (Vercel)

Deploy this folder as a Next.js project on Vercel. Configure the reachable FastAPI origin with `NEXT_PUBLIC_API_URL`, or enter the API URL in the first-visit connection screen (stored in that browser's local storage).

Deploy the API from the repository root using `render.yaml` as a Render Blueprint. The free Render service uses ephemeral storage: SQLite data and trained model artifacts may be lost on restart or sleep. Configure persistent storage for longer-lived use and replace demo credentials/secrets before sharing publicly.
