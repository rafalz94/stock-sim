import { useEffect, useState } from 'react';
import { Client } from '@stomp/stompjs';
import SockJS from 'sockjs-client';

export type StockPrice = {
    symbol: string;
    price: number;
    timestamp: number;
};

export type PricePoint = {
    timestamp: number;
    time: string;
    price: number;
};

type MarketState = {
    prices: Record<string, StockPrice>;
    prevPrices: Record<string, number>;
    priceHistory: Record<string, PricePoint[]>;
};

const MAX_HISTORY_POINTS = 60;
const WS_URL = process.env.NEXT_PUBLIC_WS_URL ?? 'http://localhost:8080/ws';

export const useMarketData = () => {
    const [state, setState] = useState<MarketState>({
        prices: {},
        prevPrices: {},
        priceHistory: {},
    });
    const [isConnected, setIsConnected] = useState(false);

    useEffect(() => {
        // Connect to API Gateway -> Market Data Service
        const client = new Client({
            webSocketFactory: () => new SockJS(WS_URL),
            onConnect: () => {
                setIsConnected(true);

                client.subscribe('/topic/prices', (message) => {
                    if (message.body) {
                        const priceUpdate: StockPrice = JSON.parse(message.body);
                        const rawTs = priceUpdate.timestamp || Date.now();
                        const tsMs = rawTs < 1e12 ? rawTs * 1000 : rawTs;
                        const time = new Date(tsMs).toLocaleTimeString([], {
                            hour: '2-digit',
                            minute: '2-digit',
                            second: '2-digit',
                        });

                        setState((prev) => {
                            const existing = prev.prices[priceUpdate.symbol];
                            const nextPrevPrices =
                                existing !== undefined
                                    ? { ...prev.prevPrices, [priceUpdate.symbol]: existing.price }
                                    : prev.prevPrices;

                            const existingHistory = prev.priceHistory[priceUpdate.symbol] ?? [];
                            const nextHistory = [
                                ...existingHistory,
                                { timestamp: tsMs, time, price: priceUpdate.price },
                            ].slice(-MAX_HISTORY_POINTS);

                            return {
                                prices: {
                                    ...prev.prices,
                                    [priceUpdate.symbol]: priceUpdate,
                                },
                                prevPrices: nextPrevPrices,
                                priceHistory: {
                                    ...prev.priceHistory,
                                    [priceUpdate.symbol]: nextHistory,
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
        prices: state.prices,
        prevPrices: state.prevPrices,
        priceHistory: state.priceHistory,
        isConnected,
    };
};
