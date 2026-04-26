package com.stocksim.market.dto;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

@Data
@AllArgsConstructor
@NoArgsConstructor
@JsonIgnoreProperties(ignoreUnknown = true)
public class Prediction {
    private String symbol;
    private Double currentPrice;
    private Double predictedPrice;
    private Double predictedChange;
    private String signal; // BUY | HOLD | SELL
    private Double confidence;
    private String model;
    private Long timestamp;
}
