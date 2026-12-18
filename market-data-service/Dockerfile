# Stage 1: Build executable Spring Boot JAR
FROM maven:3.9-eclipse-temurin-21 AS builder
WORKDIR /build

COPY pom.xml .
COPY discovery-server/pom.xml discovery-server/pom.xml
COPY api-gateway/pom.xml api-gateway/pom.xml
COPY market-data-service/pom.xml market-data-service/pom.xml
COPY market-data-service/src market-data-service/src

RUN mvn -B -pl market-data-service -am -DskipTests package

# Stage 2: Minimal non-root runtime image
FROM eclipse-temurin:21-jre-alpine
RUN addgroup -S appgroup && adduser -S appuser -G appgroup

WORKDIR /app
COPY --from=builder --chown=appuser:appgroup /build/market-data-service/target/market-data-service-*.jar app.jar

USER appuser
EXPOSE 8081
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
