package com.stocksim.gateway.config;

import java.net.InetSocketAddress;
import org.springframework.cloud.gateway.filter.ratelimit.KeyResolver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import reactor.core.publisher.Mono;

/**
 * Configures Redis-backed rate limiting key resolution by client IP address
 * (mitigating OWASP API4:2023 Unrestricted Resource Consumption).
 */
@Configuration
public class RateLimiterConfig {

    @Bean
    public KeyResolver ipKeyResolver() {
        return exchange -> {
            String forwardedFor = exchange.getRequest().getHeaders().getFirst("X-Forwarded-For");
            if (forwardedFor != null && !forwardedFor.isBlank()) {
                String firstIp = forwardedFor.split(",")[0].trim();
                if (!firstIp.isEmpty()) {
                    return Mono.just(firstIp);
                }
            }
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
