# Frontend

Interface of Financial Intelligence Lab, built with Next.js 16 (App Router) and React 19. It consumes the FastAPI backend and holds no business logic or vendor keys.

**Technologies:** TypeScript, TanStack Query, shadcn/ui, Tailwind CSS 4, Recharts, lightweight-charts, React Hook Form, Zod.

## Running

Node.js 20 or later is required, and the backend must be running; see [SETUP.md](../SETUP.md).

```bash
cp .env.example .env.local
npm ci
npm run dev
```

The interface opens at `http://localhost:3000`. `NEXT_PUBLIC_API_URL` in `.env.local` sets the address of the backend, `http://localhost:8000` by default.

| Command | Purpose |
|---|---|
| `npm run dev` | Development server |
| `npm run build`, `npm run start` | Production build and server |
| `npm run lint` | ESLint |
| `npx tsc --noEmit` | Type check |

CI runs the linter, the type checker and the build. There are no automated tests of the interface.

## Pages

`/login` and `/register` are public. The other pages require a session.

| Page | Content | API routes under `/api/v1` |
|---|---|---|
| `/` | Links to every section | None |
| `/portfolios`, `/portfolios/[portfolioId]` | Portfolios, positions and News Radar | `portfolios`, `portfolios/{id}/news-radar` |
| `/operations` | Purchases and sales | `operations` |
| `/market` | Asset search and prices | `market` |
| `/analysis` | Opportunity Scout | `opportunities` |
| `/sentiment` | Sentiment of recent news | `sentiment/{symbol}` |
| `/prediction` | Five-day forecast | `prediction/{symbol}` |
| `/optimization` | Optimised weights | `prediction/optimization/{portfolio_id}` |
| `/rebalancing` | Rebalancing plan, with or without explanations | `rebalancing/{portfolio_id}`, `rebalancing/{portfolio_id}/explain` |
| `/profile` | User data and password | `users/me` |

The routes `analysis`, `volatility`, `ablation` and `tasks` of the backend have no page.

## Structure

```text
src/
├── app/
│   ├── (auth)/          login and registration
│   └── (dashboard)/     pages that require a session
├── components/          components by domain; ui/ holds the shadcn/ui base
├── hooks/               queries and mutations by domain
├── lib/                 HTTP client, session, formatting and chart helpers
├── providers/           session and query providers
└── types/               types that mirror the API schemas
```
