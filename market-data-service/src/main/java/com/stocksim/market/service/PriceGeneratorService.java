package com.stocksim.market.service;

import com.stocksim.market.dto.StockPrice;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.ConcurrentHashMap;

@Service
@Slf4j
public class PriceGeneratorService {

    static final String FINNHUB_TOKEN_HEADER = "X-Finnhub-Token";
    private static final int CONNECT_TIMEOUT_MS = 5_000;
    private static final int READ_TIMEOUT_MS = 5_000;
    private static final int MAX_ATTEMPTS = 3;
    private static final long DEFAULT_INITIAL_BACKOFF_MS = 500L;

    private final KafkaTemplate<String, StockPrice> kafkaTemplate;
    private final RestTemplate restTemplate;
    private final long initialBackoffMs;
    private final Random random = new Random();

    @Value("${finnhub.token}")
    private String apiToken;

    @Value("${finnhub.api-url}")
    private String apiUrl;

    @Value("${finnhub.symbols}")
    private String[] symbols;

    private final Map<String, Double> stockPrices = new ConcurrentHashMap<>();

    @Autowired
    public PriceGeneratorService(KafkaTemplate<String, StockPrice> kafkaTemplate) {
        this(kafkaTemplate, createRestTemplate(), DEFAULT_INITIAL_BACKOFF_MS);
    }

    PriceGeneratorService(KafkaTemplate<String, StockPrice> kafkaTemplate,
                          RestTemplate restTemplate,
                          long initialBackoffMs) {
        this.kafkaTemplate = kafkaTemplate;
        this.restTemplate = restTemplate;
        this.initialBackoffMs = initialBackoffMs;
    }

    private static RestTemplate createRestTemplate() {
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(CONNECT_TIMEOUT_MS);
        factory.setReadTimeout(READ_TIMEOUT_MS);
        return new RestTemplate(factory);
    }

    /**
     * Fetches reference market prices from Finnhub every 10 seconds.
     * Uses the X-Finnhub-Token HTTP header and retries transient failures
     * with exponential backoff.
     */
    @Scheduled(fixedRate = 10000)
    public void fetchRealPrices() {
        for (String symbol : symbols) {
            fetchPriceWithRetry(symbol);
        }
    }

    @SuppressWarnings("rawtypes")
    private void fetchPriceWithRetry(String symbol) {
        String url = apiUrl + symbol;
        HttpHeaders headers = new HttpHeaders();
        if (apiToken != null && !apiToken.isBlank()) {
            headers.set(FINNHUB_TOKEN_HEADER, apiToken);
        }
        HttpEntity<Void> requestEntity = new HttpEntity<>(headers);

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try {
                ResponseEntity<Map> responseEntity =
                        restTemplate.exchange(url, HttpMethod.GET, requestEntity, Map.class);
                Map body = responseEntity.getBody();

                if (body != null && body.get("c") != null) {
                    double price = Double.parseDouble(body.get("c").toString());
                    if (Double.isFinite(price) && price > 0) {
                        stockPrices.put(symbol, price);
                        log.info("Fetched reference price for {}: {}", symbol, price);
                    } else {
                        log.warn("Ignored non-positive price for {}: {}", symbol, price);
                    }
                }
                return;
            } catch (Exception e) {
                if (attempt < MAX_ATTEMPTS) {
                    long backoffMs = initialBackoffMs * (1L << (attempt - 1));
                    log.warn("Attempt {}/{} failed to fetch price for {} ({}); retrying in {} ms",
                            attempt, MAX_ATTEMPTS, symbol, e.getMessage(), backoffMs);
                    if (backoffMs > 0) {
                        try {
                            Thread.sleep(backoffMs);
                        } catch (InterruptedException ie) {
                            Thread.currentThread().interrupt();
                            log.warn("Retry interrupted while fetching price for {}", symbol);
                            return;
                        }
                    }
                } else {
                    log.error("Failed to fetch price for {} after {} attempts: {}",
                            symbol, MAX_ATTEMPTS, e.getMessage());
                }
            }
        }
    }

    /**
     * Generates simulated micro-movements every 1 second based on the last known
     * reference price to maintain continuous streaming over Kafka and WebSockets.
     */
    @Scheduled(fixedRate = 1000)
    public void streamPrices() {
        stockPrices.forEach((symbol, currentPrice) -> {
            double changePercent = (random.nextDouble() - 0.5) * 0.004;
            double newPrice = currentPrice * (1 + changePercent);

            newPrice = BigDecimal.valueOf(newPrice)
                    .setScale(2, RoundingMode.HALF_UP)
                    .doubleValue();

            stockPrices.put(symbol, newPrice);

            StockPrice priceUpdate = new StockPrice(symbol, newPrice, System.currentTimeMillis());
            kafkaTemplate.send("market.prices", symbol, priceUpdate);
        });
    }

    /**
     * Returns an unmodifiable snapshot of the latest known stock prices.
     */
    public Map<String, Double> getCurrentPrices() {
        return Map.copyOf(stockPrices);
    }
}
