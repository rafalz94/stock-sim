package com.stocksim.market.controller;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;

import com.stocksim.market.service.PriceGeneratorService;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class MarketDataControllerTest {

    @Mock
    private PriceGeneratorService priceGeneratorService;

    @InjectMocks
    private MarketDataController controller;

    @Test
    void getPricesReturnsCurrentPricesFromService() {
        Map<String, Double> expected = Map.of("AAPL", 185.50, "MSFT", 420.10);
        when(priceGeneratorService.getCurrentPrices()).thenReturn(expected);

        Map<String, Double> result = controller.getPrices();

        assertThat(result).containsExactlyInAnyOrderEntriesOf(expected);
    }
}
