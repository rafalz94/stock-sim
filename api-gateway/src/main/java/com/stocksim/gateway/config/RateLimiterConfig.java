package com.stocksim.gateway.config;

import java.net.InetSocketAddress;
import org.springframework.cloud.gateway.filter.ratelimit.KeyResolver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import reactor.core.publisher.Mono;

/**
 * Configures Redis-backed rate limiting key resolution strictly by the TCP
 * peer remote address (mitigating OWASP API4:2023 Unrestricted Resource Consumption
 * and CWE-348 Use of Less Trusted Source by ignoring spoofable X-Forwarded-For
 * headers when not deployed behind a trusted reverse proxy).
 */
@Configuration
public class RateLimiterConfig {

    @Bean
    public KeyResolver ipKeyResolver() {
        return exchange -> {
            // Do not trust X-Forwarded-For directly (CWE-348): any client can spoof
            // the header to bypass IP-based rate limits when no trusted proxy strips it.
            InetSocketAddress remoteAddress = exchange.getRequest().getRemoteAddress();
            if (remoteAddress != null) {
                if (remoteAddress.getAddress() != null) {
                    return Mono.just(remoteAddress.getAddress().getHostAddress());
                }
                if (remoteAddress.getHostString() != null && !remoteAddress.getHostString().isBlank()) {
                    return Mono.just(remoteAddress.getHostString());
                }
            }
            return Mono.just("anonymous");
        };
    }
}
