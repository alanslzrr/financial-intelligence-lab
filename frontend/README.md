# Financial Intelligence Lab — Frontend

Next.js 15 app (App Router) que consume el backend FastAPI del proyecto.
Dashboard para cartera, rebalanceo GA + CSP, sentimiento, predicción
LSTM, volatilidad visual y el endpoint del ablation.

## Requisitos

- Node.js 20+ y npm (o pnpm / yarn).
- Backend corriendo en `http://localhost:8000`. Ver `../backend/README.md`
  o `docker compose up backend` en la raíz del repo.

## Cómo correrlo

```bash
npm install
npm run dev
```

La app arranca en [http://localhost:3000](http://localhost:3000). El URL
del backend sale de `NEXT_PUBLIC_API_URL` (default
`http://localhost:8000`).

Otros scripts: `npm run build`, `npm run start`, `npm run lint`.

## Variables de entorno

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Crear un `frontend/.env.local` con ese valor si el backend corre en otro
host o puerto. La secciones del backend viven en `config/.env` del repo
(ver `config/README.md`).

## Páginas principales

Todas bajo `src/app/(dashboard)/` (protegidas por auth):

| Ruta | Qué muestra | Backend |
|------|-------------|---------|
| `/portfolios` | Listado y detalle de carteras | `/api/v1/portfolios` |
| `/operations` | Registro de compras/ventas | `/api/v1/operations` |
| `/market` | Catálogo de activos + precios | `/api/v1/market` |
| `/analysis` | Análisis narrativo por IA | `/api/v1/analysis` |
| `/sentiment` | FinBERT + Finnhub (cache-mostly) | `/api/v1/sentiment` |
| `/prediction` | Forecast LSTM 5 días | `/api/v1/prediction` |
| `/optimization` | GA + CP-SAT optimizer | `/api/v1/rebalancing/optimize` |
| `/rebalancing` | Plan de trades + Sharpe before/after | `/api/v1/rebalancing` |

### Páginas con endpoints huérfanos

- `/documents` — depende de `/api/v1/documents/*`, **eliminado** en la
  Fase 0 del plan de remediación (la rama OCR se abandonó en favor de la
  volatilidad visual CWT). La página queda para limpieza en una fase
  posterior. Evitar navegar hasta que se remueva.

## Endpoints sin UI todavía

- `GET /api/v1/ablation/results` — sirve los resultados bootstrap del
  notebook 05 (Sharpe por variante, IC, p-values contra B0/B1, V5).
  Pendiente exponerlo en una página nueva "Ablation" (fase 4 del plan).

## Stack

- Next.js 15 + React 19, App Router, Server Components donde aplica.
- TanStack Query para fetch.
- shadcn/ui + Tailwind.
- ESLint con la config Next.

## Estructura

```
src/
├── app/                  # rutas (App Router)
│   ├── (auth)/           # login, register
│   └── (dashboard)/      # páginas protegidas (ver tabla arriba)
├── components/           # UI reutilizable
├── hooks/                # TanStack Query hooks por dominio
├── lib/                  # cliente HTTP, helpers
└── types/                # tipos compartidos con el backend
```

## Notas

- El README original era la plantilla genérica de `create-next-app`. Este
  archivo se reescribió en la Fase 0 del plan de remediación (finding B6).
- Para ver la convención interna de AI-assisted edits, leer
  `frontend/AGENTS.md` y `frontend/CLAUDE.md`.
