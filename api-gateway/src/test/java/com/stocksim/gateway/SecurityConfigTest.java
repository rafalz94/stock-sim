package com.stocksim.gateway;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

import com.stocksim.gateway.config.SecurityConfig;
import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.ApplicationContext;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoder;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@TestPropertySource(properties = {
        "app.security.jwt-enabled=true",
        "eureka.client.enabled=false",
        "spring.cloud.discovery.enabled=false",
        "management.health.redis.enabled=false"
})
class SecurityConfigTest {

    @Autowired
    private ApplicationContext applicationContext;

    @MockBean
    private ReactiveJwtDecoder reactiveJwtDecoder;

    private WebTestClient webTestClient;

    @BeforeEach
    void setUp() {
        this.webTestClient = WebTestClient
                .bindToApplicationContext(applicationContext)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void unauthenticatedMarketApiRequestReturns401() {
        webTestClient.get()
                .uri("/api/market/test")
                .exchange()
                .expectStatus().isUnauthorized();
    }

    @Test
    void actuatorHealthIsPermittedWithoutAuthentication() {
        webTestClient.get()
                .uri("/actuator/health")
                .exchange()
                .expectStatus().value(status -> assertThat(status).isNotEqualTo(401));
    }

    @Test
    void authenticatedMarketApiRequestWithMockJwtIsNotRejectedWith401() {
        webTestClient.mutateWith(mockJwt().jwt(jwt -> jwt.subject("investor")))
                .get()
                .uri("/api/market/test")
                .exchange()
                .expectStatus().value(status -> assertThat(status).isNotEqualTo(401));
    }

    @Test
    void audienceValidatorAcceptsExpectedAudienceAndRejectsWrongOrMissingAudience() {
        OAuth2TokenValidator<Jwt> validator = SecurityConfig.audienceValidator("stocksim-frontend");
        Instant now = Instant.now();

        Jwt validJwt = Jwt.withTokenValue("token-valid")
                .header("alg", "RS256")
                .subject("investor")
                .audience(List.of("account", "stocksim-frontend"))
                .issuedAt(now)
                .expiresAt(now.plusSeconds(300))
                .build();

        Jwt wrongAudienceJwt = Jwt.withTokenValue("token-wrong-aud")
                .header("alg", "RS256")
                .subject("service-account-stocksim-backend")
                .audience(List.of("stocksim-backend"))
                .issuedAt(now)
                .expiresAt(now.plusSeconds(300))
                .build();

        Jwt missingAudienceJwt = Jwt.withTokenValue("token-missing-aud")
                .header("alg", "RS256")
                .subject("investor")
                .issuedAt(now)
                .expiresAt(now.plusSeconds(300))
                .build();

        OAuth2TokenValidatorResult validResult = validator.validate(validJwt);
        OAuth2TokenValidatorResult wrongResult = validator.validate(wrongAudienceJwt);
        OAuth2TokenValidatorResult missingResult = validator.validate(missingAudienceJwt);

        assertThat(validResult.hasErrors()).isFalse();
        assertThat(wrongResult.hasErrors()).isTrue();
        assertThat(missingResult.hasErrors()).isTrue();
    }
}
