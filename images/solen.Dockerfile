FROM gradle:8.14.3-jdk17@sha256:ce50078d456e497bc86b76d386503e84aa45416d85069ad66bc072bf07566b25 AS tools
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
COPY --from=tools /opt/java/openjdk /opt/java/openjdk
COPY --from=tools /opt/gradle /opt/gradle
ENV JAVA_HOME=/opt/java/openjdk GRADLE_USER_HOME=/app/.gradle-home
ENV PATH="/opt/gradle/bin:/opt/java/openjdk/bin:${PATH}"
