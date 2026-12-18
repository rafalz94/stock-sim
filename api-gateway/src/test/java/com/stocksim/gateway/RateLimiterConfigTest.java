package com.stocksim.gateway;

import static org.assertj.core.api.Assertions.assertThat;

import com.stocksim.gateway.config.RateLimiterConfig;
import java.net.InetSocketAddress;
import org.junit.jupiter.api.Test;
import org.springframework.cloud.gateway.filter.ratelimit.KeyResolver;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;

class RateLimiterConfigTest {

    private final KeyResolver ipKeyResolver = new RateLimiterConfig().ipKeyResolver();

    @Test
    void ignoresSpoofedXForwardedForHeaderAndUsesRemoteAddress() {
        MockServerWebExchange exchange = MockServerWebExchange.from(
                MockServerHttpRequest.get("/api/market/prices")
                        .header("X-Forwarded-For", "203.0.113.42, 10.0.0.5")
                        .remoteAddress(new InetSocketAddress("198.51.100.7", 54321))
                        .build());

        String key = ipKeyResolver.resolve(exchange).block();
        assertThat(key).isEqualTo("198.51.100.7");
    }

    @Test
    void resolvesIpFromRemoteAddressWhenXForwardedForAbsent() {
        MockServerWebExchange exchange = MockServerWebExchange.from(
                MockServerHttpRequest.get("/api/market/prices")
                        .remoteAddress(new InetSocketAddress("198.51.100.7", 54321))
                        .build());

        String key = ipKeyResolver.resolve(exchange).block();
        assertThat(key).isEqualTo("198.51.100.7");
    }

    @Test
    void fallsBackToAnonymousWhenNoRemoteAddressEvenIfXForwardedForPresent() {
        MockServerWebExchange exchange = MockServerWebExchange.from(
                MockServerHttpRequest.get("/api/market/prices")
                        .header("X-Forwarded-For", "203.0.113.42")
                        .build());

        String key = ipKeyResolver.resolve(exchange).block();
        assertThat(key).isEqualTo("anonymous");
    }
}
