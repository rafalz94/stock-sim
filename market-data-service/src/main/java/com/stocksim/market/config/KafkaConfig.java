package com.stocksim.market.config;

import com.stocksim.market.dto.Prediction;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.ConcurrentKafkaListenerContainerFactory;
import org.springframework.kafka.core.ConsumerFactory;
import org.springframework.kafka.core.DefaultKafkaConsumerFactory;
import org.springframework.kafka.support.serializer.JsonDeserializer;

import java.util.HashMap;
import java.util.Map;

/**
 * Dedicated container factory for {@code market.predictions}.
 * The Python ML service does not attach Spring's {@code __TypeId__} header to
 * Kafka records, so we cannot rely on the auto-configured JsonDeserializer.
 * This factory disables type-info headers and fixes the target type to {@link Prediction}.
 */
@Configuration
public class KafkaConfig {

    @Value("${spring.kafka.bootstrap-servers}")
    private String bootstrapServers;

    @Bean
    public ConsumerFactory<String, Prediction> predictionConsumerFactory() {
        JsonDeserializer<Prediction> deserializer = new JsonDeserializer<>(Prediction.class, false);
        deserializer.setUseTypeHeaders(false);
        deserializer.addTrustedPackages("com.stocksim.market.dto");

        Map<String, Object> props = new HashMap<>();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class);
        props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "latest");

        return new DefaultKafkaConsumerFactory<>(props, new StringDeserializer(), deserializer);
    }

    @Bean
    public ConcurrentKafkaListenerContainerFactory<String, Prediction> predictionKafkaListenerContainerFactory() {
        ConcurrentKafkaListenerContainerFactory<String, Prediction> factory =
                new ConcurrentKafkaListenerContainerFactory<>();
        factory.setConsumerFactory(predictionConsumerFactory());
        return factory;
    }
}
