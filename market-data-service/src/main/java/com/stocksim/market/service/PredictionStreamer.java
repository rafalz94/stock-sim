package com.stocksim.market.service;

import com.stocksim.market.dto.Prediction;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Service;

/**
 * Bridges ML Prediction Service → Frontend.
 * Consumes {@code market.predictions} produced by ml-prediction-service and
 * rebroadcasts each prediction over STOMP topic {@code /topic/predictions}.
 */
@Service
@RequiredArgsConstructor
@Slf4j
public class PredictionStreamer {

    private final SimpMessagingTemplate messagingTemplate;

    @KafkaListener(
            topics = "market.predictions",
            groupId = "market-predictions-ws-group",
            containerFactory = "predictionKafkaListenerContainerFactory"
    )
    public void consumePrediction(Prediction prediction) {
        messagingTemplate.convertAndSend("/topic/predictions", prediction);
        log.debug("Forwarded prediction {} {} ({}%)",
                prediction.getSymbol(),
                prediction.getSignal(),
                prediction.getPredictedChange() == null ? "?" : String.format("%.3f", prediction.getPredictedChange() * 100));
    }
}
