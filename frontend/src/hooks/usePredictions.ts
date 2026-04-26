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

/**
 * Subscribes to STOMP topic /topic/predictions (fed from Kafka market.predictions
 * by market-data-service → PredictionStreamer).
 *
 * Opens its own SockJS connection to keep the hook independent of useMarketData.
 * Two connections to the same endpoint is negligible overhead for this scope and
 * avoids coupling the two concerns in a shared client.
 */
export const usePredictions = () => {
    const [predictions, setPredictions] = useState<Record<string, Prediction>>({});
    const [isConnected, setIsConnected] = useState(false);

    useEffect(() => {
        const socket = new SockJS('http://localhost:8080/ws');

        const client = new Client({
            webSocketFactory: () => socket,
            onConnect: () => {
                setIsConnected(true);

                client.subscribe('/topic/predictions', (message) => {
                    if (message.body) {
                        const prediction: Prediction = JSON.parse(message.body);
                        setPredictions((prev) => ({
                            ...prev,
                            [prediction.symbol]: prediction,
                        }));
                    }
                });
            },
            onDisconnect: () => setIsConnected(false),
        });

        client.activate();

        return () => {
            client.deactivate();
        };
    }, []);

    return { predictions, isConnected };
};
