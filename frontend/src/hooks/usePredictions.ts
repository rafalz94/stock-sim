import { useEffect, useState } from 'react';
import { Client } from '@stomp/stompjs';
import SockJS from 'sockjs-client';

export type Signal = 'BUY' | 'HOLD' | 'SELL';

export type Prediction = {
    symbol: string;
    currentPrice: number;
    predictedPrice: number;
    predictedChange: number;
    signal: Signal;
    confidence: number;
    model: string;
    timestamp: number;
};

type PredictionState = {
    predictions: Record<string, Prediction>;
    predictionHistory: Record<string, Record<number, number>>;
};

const MAX_HISTORY_ENTRIES = 60;
const WS_URL = process.env.NEXT_PUBLIC_WS_URL ?? 'http://localhost:8080/ws';

/**
 * Subscribes to STOMP topic /topic/predictions (fed from Kafka market.predictions
 * by market-data-service -> PredictionStreamer).
 *
 * Opens its own SockJS connection to keep the hook independent of useMarketData.
 * Two connections to the same endpoint is negligible overhead for this scope and
 * avoids coupling the two concerns in a shared client.
 */
export const usePredictions = () => {
    const [state, setState] = useState<PredictionState>({
        predictions: {},
        predictionHistory: {},
    });
    const [isConnected, setIsConnected] = useState(false);

    useEffect(() => {
        const client = new Client({
            webSocketFactory: () => new SockJS(WS_URL),
            onConnect: () => {
                setIsConnected(true);

                client.subscribe('/topic/predictions', (message) => {
                    if (message.body) {
                        const prediction: Prediction = JSON.parse(message.body);
                        const rawTs = prediction.timestamp || Date.now();
                        const tsMs = rawTs < 1e12 ? rawTs * 1000 : rawTs;

                        setState((prev) => {
                            const existingMap = prev.predictionHistory[prediction.symbol] ?? {};
                            const entries = Object.entries({
                                ...existingMap,
                                [tsMs]: prediction.predictedPrice,
                            });
                            const trimmed =
                                entries.length > MAX_HISTORY_ENTRIES
                                    ? Object.fromEntries(entries.slice(-MAX_HISTORY_ENTRIES))
                                    : Object.fromEntries(entries);

                            return {
                                predictions: {
                                    ...prev.predictions,
                                    [prediction.symbol]: prediction,
                                },
                                predictionHistory: {
                                    ...prev.predictionHistory,
                                    [prediction.symbol]: trimmed,
                                },
                            };
                        });
                    }
                });
            },
            onDisconnect: () => setIsConnected(false),
            onWebSocketClose: () => setIsConnected(false),
            onStompError: () => setIsConnected(false),
        });

        client.activate();

        return () => {
            client.deactivate();
        };
    }, []);

    return {
        predictions: state.predictions,
        predictionHistory: state.predictionHistory,
        isConnected,
    };
};
