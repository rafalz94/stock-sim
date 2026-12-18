package com.stocksim.market.service;

import com.stocksim.market.dto.StockPrice;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestTemplate;

import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PriceGeneratorServiceTest {

    private static final String API_URL = "https://finnhub.io/api/v1/quote?symbol=";
    private static final String TEST_TOKEN = "test-secret-finnhub-token";

    @Mock
    private KafkaTemplate<String, StockPrice> kafkaTemplate;

    @Mock
    private RestTemplate restTemplate;

    private PriceGeneratorService service;

    @BeforeEach
    void setUp() {
        service = new PriceGeneratorService(kafkaTemplate, restTemplate, 0L);
        ReflectionTestUtils.setField(service, "apiToken", TEST_TOKEN);
        ReflectionTestUtils.setField(service, "apiUrl", API_URL);
        ReflectionTestUtils.setField(service, "symbols", new String[]{"AAPL"});
    }

    @Test
    @SuppressWarnings({"rawtypes", "unchecked"})
    void fetchRealPricesSendsTokenInHeaderNotUrl() {
        when(restTemplate.exchange(
                eq(API_URL + "AAPL"),
                eq(HttpMethod.GET),
                any(HttpEntity.class),
                eq(Map.class)))
                .thenReturn(ResponseEntity.ok(Map.of("c", 185.50)));

        service.fetchRealPrices();

        ArgumentCaptor<String> urlCaptor = ArgumentCaptor.forClass(String.class);
        ArgumentCaptor<HttpEntity> entityCaptor = ArgumentCaptor.forClass(HttpEntity.class);
        verify(restTemplate).exchange(
                urlCaptor.capture(),
                eq(HttpMethod.GET),
                entityCaptor.capture(),
                eq(Map.class));

        assertThat(urlCaptor.getValue())
                .isEqualTo(API_URL + "AAPL")
                .doesNotContain("token=")
                .doesNotContain(TEST_TOKEN);

        assertThat(entityCaptor.getValue().getHeaders().getFirst(PriceGeneratorService.FINNHUB_TOKEN_HEADER))
                .isEqualTo(TEST_TOKEN);
    }

    @Test
    @SuppressWarnings("rawtypes")
    void fetchRealPricesIgnoresNonPositivePrices() {
        ReflectionTestUtils.setField(service, "symbols", new String[]{"AAPL", "MSFT"});

        when(restTemplate.exchange(
                eq(API_URL + "AAPL"),
                eq(HttpMethod.GET),
                any(HttpEntity.class),
                eq(Map.class)))
                .thenReturn(ResponseEntity.ok(Map.of("c", 0.0)));

        when(restTemplate.exchange(
                eq(API_URL + "MSFT"),
                eq(HttpMethod.GET),
                any(HttpEntity.class),
                eq(Map.class)))
                .thenReturn(ResponseEntity.ok(Map.of("c", -42.10)));

        service.fetchRealPrices();
        service.streamPrices();

        verify(kafkaTemplate, never()).send(any(), any(), any());
    }

    @Test
    @SuppressWarnings("rawtypes")
    void fetchRealPricesRetriesOnTransientFailure() {
        when(restTemplate.exchange(
                eq(API_URL + "AAPL"),
                eq(HttpMethod.GET),
                any(HttpEntity.class),
                eq(Map.class)))
                .thenThrow(new RestClientException("Temporary timeout"))
                .thenReturn(ResponseEntity.ok(Map.of("c", 200.00)));

        service.fetchRealPrices();
        service.streamPrices();

        verify(restTemplate, times(2)).exchange(
                eq(API_URL + "AAPL"),
                eq(HttpMethod.GET),
                any(HttpEntity.class),
                eq(Map.class));
        verify(kafkaTemplate, times(1)).send(eq("market.prices"), eq("AAPL"), any(StockPrice.class));
    }

    @Test
    @SuppressWarnings("rawtypes")
    void streamPricesPublishesStockPriceToMarketPricesTopic() {
        when(restTemplate.exchange(
                eq(API_URL + "AAPL"),
                eq(HttpMethod.GET),
                any(HttpEntity.class),
                eq(Map.class)))
                .thenReturn(ResponseEntity.ok(Map.of("c", 150.00)));

        service.fetchRealPrices();
        service.streamPrices();

        ArgumentCaptor<StockPrice> priceCaptor = ArgumentCaptor.forClass(StockPrice.class);
        verify(kafkaTemplate).send(eq("market.prices"), eq("AAPL"), priceCaptor.capture());

        StockPrice published = priceCaptor.getValue();
        assertThat(published.getSymbol()).isEqualTo("AAPL");
        assertThat(published.getPrice()).isBetween(149.00, 151.00);
        assertThat(published.getTimestamp()).isPositive();
    }

    @Test
    @SuppressWarnings("rawtypes")
    void getCurrentPricesReturnsUnmodifiableCopyOfLatestPrices() {
        when(restTemplate.exchange(
                eq(API_URL + "AAPL"),
                eq(HttpMethod.GET),
                any(HttpEntity.class),
                eq(Map.class)))
                .thenReturn(ResponseEntity.ok(Map.of("c", 192.45)));

        service.fetchRealPrices();

        Map<String, Double> snapshot = service.getCurrentPrices();
        assertThat(snapshot).containsEntry("AAPL", 192.45);
        org.assertj.core.api.Assertions.assertThatThrownBy(() -> snapshot.put("MSFT", 400.0))
                .isInstanceOf(UnsupportedOperationException.class);
    }
}
