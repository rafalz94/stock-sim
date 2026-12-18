declare module 'sockjs-client' {
    export interface Options {
        server?: string;
        sessionId?: number | (() => string);
        transports?: string | string[];
        timeout?: number;
    }

    interface SockJSConstructor {
        prototype: WebSocket;
        new (url: string, _reserved?: unknown, options?: Options): WebSocket;
        (url: string, _reserved?: unknown, options?: Options): WebSocket;
    }

    const SockJS: SockJSConstructor;
    export default SockJS;
}
