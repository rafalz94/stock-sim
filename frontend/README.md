# StockSim Live — Frontend

Real-time market monitor and ML signal dashboard built with **Next.js 16** (App Router), **React 19**, **TypeScript**, **Tailwind CSS**, and **Recharts**.

## Features

- Live price ticker cards (`PriceCard`) with directional indicators and signal badges (`BUY` / `HOLD` / `SELL`).
- Interactive real-time line chart (`LivePriceChart`) displaying the last 60 market ticks alongside the dashed LSTM predicted price target.
- Independent STOMP over SockJS subscriptions (`/topic/prices` and `/topic/predictions`) routed through the API Gateway with automatic socket recreation on reconnect.
- Independent stream status indicators (`Live Feed`, `ML Signals`).

## Configuration

| Variable | Default | Description |
|---|---|---|
| `NEXT_PUBLIC_WS_URL` | `http://localhost:8080/ws` | API Gateway WebSocket/SockJS endpoint |

## Scripts

```bash
npm install
npm run dev      # Start development server on http://localhost:3000
npx tsc --noEmit # TypeScript static verification
npm run lint     # ESLint verification
npm run build    # Production build
```
