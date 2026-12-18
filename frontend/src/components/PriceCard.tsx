import React from 'react';
import { ArrowUp, ArrowDown, Minus } from 'lucide-react';
import type { Prediction, Signal } from '@/hooks/usePredictions';

type PriceCardProps = {
    symbol: string;
    price: number;
    prevPrice?: number;
    prediction?: Prediction;
    selected?: boolean;
    onSelect?: () => void;
};

const SIGNAL_STYLES: Record<Signal, { bg: string; text: string; label: string }> = {
    BUY: { bg: 'bg-green-500/15 border-green-500/40', text: 'text-green-400', label: 'BUY' },
    SELL: { bg: 'bg-red-500/15 border-red-500/40', text: 'text-red-400', label: 'SELL' },
    HOLD: { bg: 'bg-slate-500/15 border-slate-500/40', text: 'text-slate-300', label: 'HOLD' },
};

export const PriceCard = ({
    symbol,
    price,
    prevPrice,
    prediction,
    selected = false,
    onSelect,
}: PriceCardProps) => {
    const isUp = prevPrice === undefined ? true : price >= prevPrice;

    return (
        <button
            type="button"
            onClick={onSelect}
            aria-pressed={selected}
            className={`w-full text-left p-4 rounded-xl border shadow-lg min-w-[200px] transition-colors cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 ${
                selected
                    ? 'bg-slate-800/95 border-cyan-500/70 ring-1 ring-cyan-500/30'
                    : 'bg-slate-800 border-slate-700 hover:border-slate-600'
            }`}
        >
            <div className="flex justify-between items-start">
                <div className="text-slate-400 text-sm font-medium">{symbol}</div>
                {prediction && <SignalBadge signal={prediction.signal} />}
            </div>

            <div className="flex items-center gap-2 mt-1">
                <span className="text-2xl font-bold text-white">${price.toFixed(2)}</span>
                {isUp ? <ArrowUp className="w-4 h-4 text-green-500" /> : <ArrowDown className="w-4 h-4 text-red-500" />}
            </div>

            {prediction && (
                <div className="mt-3 pt-3 border-t border-slate-700/60 text-xs space-y-1">
                    <div className="flex justify-between text-slate-400">
                        <span>Predicted</span>
                        <span className="font-mono text-slate-200">
                            ${prediction.predictedPrice.toFixed(2)}
                            <span className={`ml-2 ${prediction.predictedChange >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                                {prediction.predictedChange >= 0 ? '+' : ''}
                                {(prediction.predictedChange * 100).toFixed(3)}%
                            </span>
                        </span>
                    </div>
                    <div className="flex justify-between text-slate-500">
                        <span>Confidence</span>
                        <span className="font-mono">{(prediction.confidence * 100).toFixed(0)}%</span>
                    </div>
                    <div className="flex justify-between text-slate-600">
                        <span>Model</span>
                        <span className="font-mono">{prediction.model}</span>
                    </div>
                </div>
            )}
        </button>
    );
};

export const SignalBadge = ({ signal }: { signal: Signal }) => {
    const style = SIGNAL_STYLES[signal];
    const Icon = signal === 'BUY' ? ArrowUp : signal === 'SELL' ? ArrowDown : Minus;
    return (
        <span
            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-[11px] font-semibold tracking-wide ${style.bg} ${style.text}`}
        >
            <Icon className="w-3 h-3" />
            {style.label}
        </span>
    );
};
