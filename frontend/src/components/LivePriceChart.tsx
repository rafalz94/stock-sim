"use client";

import React, { useMemo } from 'react';
import {
    ResponsiveContainer,
    LineChart,
    Line,
    XAxis,
    YAxis,
    Tooltip,
    CartesianGrid,
    ReferenceLine,
} from 'recharts';
import type { PricePoint } from '@/hooks/useMarketData';
import type { Prediction } from '@/hooks/usePredictions';
import { SignalBadge } from '@/components/PriceCard';

type LivePriceChartProps = {
    symbols: string[];
    selectedSymbol: string | null;
    onSelectSymbol: (symbol: string) => void;
    priceHistory: Record<string, PricePoint[]>;
    currentPrice?: number;
    prediction?: Prediction;
    isConnected: boolean;
};

export const LivePriceChart = ({
    symbols,
    selectedSymbol,
    onSelectSymbol,
    priceHistory,
    currentPrice,
    prediction,
    isConnected,
}: LivePriceChartProps) => {
    const data = useMemo(
        () => (selectedSymbol ? (priceHistory[selectedSymbol] ?? []) : []),
        [selectedSymbol, priceHistory],
    );

    const yDomain = useMemo<[number, number] | ['auto', 'auto']>(() => {
        if (data.length === 0) return ['auto', 'auto'];
        const values = data.map((point) => point.price);
        if (prediction !== undefined) {
            values.push(prediction.predictedPrice);
        }
        const minVal = Math.min(...values);
        const maxVal = Math.max(...values);
        const spread = maxVal - minVal;
        const padding = spread > 0 ? spread * 0.15 : Math.max(minVal * 0.005, 0.5);
        return [Number((minVal - padding).toFixed(2)), Number((maxVal + padding).toFixed(2))];
    }, [data, prediction]);

    return (
        <section className="bg-slate-900/60 rounded-2xl p-6 border border-slate-800 shadow-xl">
            {/* Top Bar: Selected Symbol Summary + Tabs */}
            <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between mb-6">
                <div>
                    <div className="flex items-center gap-3 flex-wrap">
                        <h2 className="text-xl font-bold text-slate-100">
                            {selectedSymbol ? `${selectedSymbol} Live Chart` : 'Live Market Visualization'}
                        </h2>
                        {prediction && <SignalBadge signal={prediction.signal} />}
                    </div>
                    <div className="flex items-center gap-4 mt-1 text-sm text-slate-400 flex-wrap">
                        {currentPrice !== undefined && (
                            <span>
                                Spot:{' '}
                                <span className="font-mono font-semibold text-white">
                                    ${currentPrice.toFixed(2)}
                                </span>
                            </span>
                        )}
                        {prediction && (
                            <span>
                                LSTM Target:{' '}
                                <span className="font-mono font-semibold text-purple-300">
                                    ${prediction.predictedPrice.toFixed(2)}
                                </span>
                                <span
                                    className={`ml-1.5 font-mono text-xs ${
                                        prediction.predictedChange >= 0 ? 'text-green-400' : 'text-red-400'
                                    }`}
                                >
                                    ({prediction.predictedChange >= 0 ? '+' : ''}
                                    {(prediction.predictedChange * 100).toFixed(3)}%)
                                </span>
                            </span>
                        )}
                        {data.length > 0 && (
                            <span className="text-xs text-slate-500">
                                Last {data.length} {data.length === 1 ? 'tick' : 'ticks'}
                            </span>
                        )}
                    </div>
                </div>

                {/* Symbol Selector Tabs */}
                {symbols.length > 0 && (
                    <div
                        role="tablist"
                        aria-label="Select stock symbol"
                        className="flex items-center gap-1.5 bg-slate-950/80 p-1 rounded-xl border border-slate-800 overflow-x-auto"
                    >
                        {symbols.map((symbol) => {
                            const active = symbol === selectedSymbol;
                            return (
                                <button
                                    key={symbol}
                                    type="button"
                                    role="tab"
                                    aria-selected={active}
                                    onClick={() => onSelectSymbol(symbol)}
                                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold tracking-wide transition-colors cursor-pointer ${
                                        active
                                            ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40'
                                            : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/70 border border-transparent'
                                    }`}
                                >
                                    {symbol}
                                </button>
                            );
                        })}
                    </div>
                )}
            </div>

            {/* Chart Body */}
            <div className="h-[460px] w-full">
                {!selectedSymbol || data.length === 0 ? (
                    <div className="h-full w-full rounded-xl bg-slate-950/50 border border-slate-800/80 flex flex-col items-center justify-center text-center px-6">
                        <div
                            className={`w-3 h-3 rounded-full mb-3 ${
                                isConnected ? 'bg-cyan-400 animate-pulse' : 'bg-slate-600'
                            }`}
                        />
                        <h3 className="text-lg font-semibold text-slate-300 mb-1">
                            {isConnected ? 'Warming up live feed...' : 'Waiting for market connection'}
                        </h3>
                        <p className="text-sm text-slate-500 max-w-md">
                            {isConnected
                                ? 'Listening to /topic/prices for incoming market ticks. The real-time chart will appear as soon as the first tick arrives.'
                                : 'Unable to reach the WebSocket gateway. Attempting to reconnect automatically.'}
                        </p>
                    </div>
                ) : (
                    <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={data} margin={{ top: 12, right: 24, left: 8, bottom: 8 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                            <XAxis
                                dataKey="time"
                                stroke="#64748b"
                                tick={{ fill: '#94a3b8', fontSize: 11 }}
                                tickMargin={8}
                                minTickGap={24}
                            />
                            <YAxis
                                domain={yDomain}
                                stroke="#64748b"
                                tick={{ fill: '#94a3b8', fontSize: 11 }}
                                tickFormatter={(value: number) => `$${value.toFixed(2)}`}
                                width={76}
                            />
                            <Tooltip
                                contentStyle={{
                                    backgroundColor: '#0f172a',
                                    borderColor: '#334155',
                                    borderRadius: '0.75rem',
                                    color: '#f8fafc',
                                    fontSize: '12px',
                                }}
                                labelStyle={{ color: '#94a3b8', marginBottom: '4px' }}
                                formatter={(value) => {
                                    const num = typeof value === 'number' ? value : Number(value);
                                    return Number.isFinite(num) ? [`$${num.toFixed(2)}`, 'Price'] : [String(value ?? ''), 'Price'];
                                }}
                            />
                            <Line
                                type="monotone"
                                dataKey="price"
                                name="Actual Price"
                                stroke="#38bdf8"
                                strokeWidth={2}
                                dot={false}
                                activeDot={{ r: 4, fill: '#38bdf8', stroke: '#0f172a', strokeWidth: 2 }}
                                isAnimationActive={false}
                            />
                            {prediction && (
                                <ReferenceLine
                                    y={prediction.predictedPrice}
                                    stroke="#a855f7"
                                    strokeDasharray="6 4"
                                    strokeWidth={1.5}
                                    label={{
                                        value: `LSTM $${prediction.predictedPrice.toFixed(2)}`,
                                        position: 'insideTopRight',
                                        fill: '#c084fc',
                                        fontSize: 12,
                                    }}
                                />
                            )}
                        </LineChart>
                    </ResponsiveContainer>
                )}
            </div>
        </section>
    );
};
