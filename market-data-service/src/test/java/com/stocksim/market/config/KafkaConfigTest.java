package com.stocksim.market.config;

import com.stocksim.market.dto.Prediction;
import org.apache.kafka.common.header.internals.RecordHeaders;
import org.apache.kafka.common.serialization.Deserializer;
import org.junit.jupiter.api.Test;
import org.springframework.kafka.core.ConsumerFactory;
import org.springframework.test.util.ReflectionTestUtils;

import java.nio.charset.StandardCharsets;

import static org.assertj.core.api.Assertions.assertThat;

class KafkaConfigTest {

    @Test
    void predictionDeserializerWorksWithoutSpringTypeIdHeader() {
        KafkaConfig kafkaConfig = new KafkaConfig();
        ReflectionTestUtils.setField(kafkaConfig, "bootstrapServers", "localhost:9092");

        ConsumerFactory<String, Prediction> consumerFactory = kafkaConfig.predictionConsumerFactory();
        Deserializer<Prediction> deserializer = consumerFactory.getValueDeserializer();
        assertThat(deserializer).isNotNull();

        String pythonPayload = """
                {
                  "symbol": "AAPL",
                  "currentPrice": 185.25,
                  "predictedPrice": 186.40,
                  "predictedChange": 0.0062,
                  "signal": "BUY",
                  "confidence": 0.87,
                  "model": "lstm-v1",
                  "timestamp": 1734550000000,
                  "extraPythonField": "ignored"
                }
                """;

        // Empty RecordHeaders simulates a Python Kafka producer without Spring's __TypeId__ header.
        Prediction result = deserializer.deserialize(
                "market.predictions",
                new RecordHeaders(),
                pythonPayload.getBytes(StandardCharsets.UTF_8));

        assertThat(result).isNotNull();
        assertThat(result.getSymbol()).isEqualTo("AAPL");
        assertThat(result.getCurrentPrice()).isEqualTo(185.25);
        assertThat(result.getPredictedPrice()).isEqualTo(186.40);
        assertThat(result.getPredictedChange()).isEqualTo(0.0062);
        assertThat(result.getSignal()).isEqualTo("BUY");
        assertThat(result.getConfidence()).isEqualTo(0.87);
        assertThat(result.getModel()).isEqualTo("lstm-v1");
        assertThat(result.getTimestamp()).isEqualTo(1734550000000L);
    }
}
