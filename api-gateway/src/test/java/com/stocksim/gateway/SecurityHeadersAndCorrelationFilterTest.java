package com.stocksim.gateway;

import static org.assertj.core.api.Assertions.assertThat;

import com.stocksim.gateway.filter.CorrelationIdFilter;
import com.stocksim.gateway.filter.SecurityHeadersFilter;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

class SecurityHeadersAndCorrelationFilterTest {

    @Test
    void securityHeadersFilterAddsAllFourStandardHeadersOnResponseCommit() {
        SecurityHeadersFilter filter = new SecurityHeadersFilter();
        MockServerWebExchange exchange = MockServerWebExchange.from(
                MockServerHttpRequest.get("/api/market/prices").build());

        filter.filter(exchange, ex -> ex.getResponse().setComplete()).block();

        HttpHeaders headers = exchange.getResponse().getHeaders();
        assertThat(headers.getFirst("X-Content-Type-Options")).isEqualTo("nosniff");
        assertThat(headers.getFirst("X-Frame-Options")).isEqualTo("DENY");
        assertThat(headers.getFirst("Referrer-Policy")).isEqualTo("no-referrer");
        assertThat(headers.getFirst("Permissions-Policy"))
                .isEqualTo("geolocation=(), microphone=(), camera=()");
    }

    @Test
    void correlationIdFilterGeneratesUuidWhenHeaderMissing() {
        CorrelationIdFilter filter = new CorrelationIdFilter();
        MockServerWebExchange exchange = MockServerWebExchange.from(
                MockServerHttpRequest.get("/api/market/prices").build());
        AtomicReference<ServerWebExchange> downstreamExchange = new AtomicReference<>();

        filter.filter(exchange, ex -> {
            downstreamExchange.set(ex);
            return Mono.empty();
        }).block();

        String responseId = exchange.getResponse().getHeaders()
                .getFirst(CorrelationIdFilter.CORRELATION_ID_HEADER);
        String downstreamId = downstreamExchange.get().getRequest().getHeaders()
                .getFirst(CorrelationIdFilter.CORRELATION_ID_HEADER);

        assertThat(responseId).isNotBlank();
        assertThat(downstreamId).isEqualTo(responseId);
        assertThat(UUID.fromString(responseId)).isNotNull();
    }

    @Test
    void correlationIdFilterPropagatesExistingRequestId() {
        CorrelationIdFilter filter = new CorrelationIdFilter();
        String existingId = "req-audit-2026-001";
        MockServerWebExchange exchange = MockServerWebExchange.from(
                MockServerHttpRequest.get("/api/market/prices")
                        .header(CorrelationIdFilter.CORRELATION_ID_HEADER, existingId)
                        .build());
        AtomicReference<ServerWebExchange> downstreamExchange = new AtomicReference<>();

        filter.filter(exchange, ex -> {
            downstreamExchange.set(ex);
            return Mono.empty();
        }).block();

        assertThat(exchange.getResponse().getHeaders()
                .getFirst(CorrelationIdFilter.CORRELATION_ID_HEADER)).isEqualTo(existingId);
        assertThat(downstreamExchange.get().getRequest().getHeaders()
                .getFirst(CorrelationIdFilter.CORRELATION_ID_HEADER)).isEqualTo(existingId);
    }

    @Test
    void correlationIdFilterRejectsLogInjectionPayloadAndGeneratesUuid() {
        CorrelationIdFilter filter = new CorrelationIdFilter();
        String maliciousPayload = "x\\\",\"log.level\":\"FAKE";
        MockServerWebExchange exchange = MockServerWebExchange.from(
                MockServerHttpRequest.get("/api/market/prices")
                        .header(CorrelationIdFilter.CORRELATION_ID_HEADER, maliciousPayload)
                        .build());
        AtomicReference<ServerWebExchange> downstreamExchange = new AtomicReference<>();

        filter.filter(exchange, ex -> {
            downstreamExchange.set(ex);
            return Mono.empty();
        }).block();

        String responseId = exchange.getResponse().getHeaders()
                .getFirst(CorrelationIdFilter.CORRELATION_ID_HEADER);
        String downstreamId = downstreamExchange.get().getRequest().getHeaders()
                .getFirst(CorrelationIdFilter.CORRELATION_ID_HEADER);

        assertThat(responseId).isNotEqualTo(maliciousPayload);
        assertThat(downstreamId).isEqualTo(responseId);
        assertThat(UUID.fromString(responseId)).isNotNull();
    }
}
