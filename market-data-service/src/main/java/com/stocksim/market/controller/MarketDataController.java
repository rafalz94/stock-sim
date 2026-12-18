package com.stocksim.market.controller;

import com.stocksim.market.service.PriceGeneratorService;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Exposes current reference/simulated market prices over REST.
 */
@RestController
@RequestMapping("/api/market")
public class MarketDataController {

    private final PriceGeneratorService priceGeneratorService;

    public MarketDataController(PriceGeneratorService priceGeneratorService) {
        this.priceGeneratorService = priceGeneratorService;
    }

    @GetMapping("/prices")
    public Map<String, Double> getPrices() {
        return priceGeneratorService.getCurrentPrices();
    }
}
