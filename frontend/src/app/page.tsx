"use client";

import { useState } from "react";
import { useMarketData } from "@/hooks/useMarketData";
import { usePredictions } from "@/hooks/usePredictions";
import { PriceCard } from "@/components/PriceCard";
import { LivePriceChart } from "@/components/LivePriceChart";

export default function Home() {
  const { prices, prevPrices, priceHistory, isConnected } = useMarketData();
  const { predictions, isConnected: mlConnected } = usePredictions();
  const sortedSymbols = Object.keys(prices).sort();

  const [selectedSymbol, setSelectedSymbol] = useState<string | null>(null);
  const activeSymbol =
    selectedSymbol && prices[selectedSymbol]
      ? selectedSymbol
      : (sortedSymbols[0] ?? null);

  return (
    <main className="min-h-screen bg-slate-950 text-white p-8">
      {/* Header */}
      <div className="flex justify-between items-center mb-8">
        <div>
          <h1 className="text-3xl font-bold bg-gradient-to-r from-blue-400 to-cyan-400 bg-clip-text text-transparent">
            StockSim <span className="text-slate-500 font-light">Live</span>
          </h1>
          <p className="text-slate-400">Real-time Market Monitor · ML Signals</p>
        </div>
        <div className="flex items-center gap-4 text-sm">
          <Indicator label={isConnected ? 'Live Feed' : 'Disconnected'} active={isConnected} />
          <Indicator label={mlConnected ? 'ML Signals' : 'ML Offline'} active={mlConnected} />
        </div>
      </div>

      {/* Market Ticker Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        {sortedSymbols.length === 0 ? (
          [1, 2, 3, 4].map((i) => (
            <div key={i} className="h-24 bg-slate-900 rounded-xl animate-pulse" />
          ))
        ) : (
          sortedSymbols.map((symbol) => (
            <PriceCard
              key={symbol}
              symbol={symbol}
              price={prices[symbol].price}
              prevPrice={prevPrices[symbol]}
              prediction={predictions[symbol]}
              selected={symbol === activeSymbol}
              onSelect={() => setSelectedSymbol(symbol)}
            />
          ))
        )}
      </div>

      {/* Main Live Chart */}
      <div className="w-full">
        <LivePriceChart
          symbols={sortedSymbols}
          selectedSymbol={activeSymbol}
          onSelectSymbol={setSelectedSymbol}
          priceHistory={priceHistory}
          currentPrice={activeSymbol ? prices[activeSymbol]?.price : undefined}
          prediction={activeSymbol ? predictions[activeSymbol] : undefined}
          isConnected={isConnected}
        />
      </div>
    </main>
  );
}

const Indicator = ({ label, active }: { label: string; active: boolean }) => (
  <div className="flex items-center gap-2">
    <div className={`w-3 h-3 rounded-full ${active ? 'bg-green-500 animate-pulse' : 'bg-red-500'}`} />
    <span className="text-slate-400">{label}</span>
  </div>
);
