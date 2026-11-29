FROM jenkins/jenkins:lts-jdk17

USER root

# Install Python 3, Docker CLI, Docker Compose plugin, and gosu for socket group mapping
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        gnupg \
        gosu \
        python3 \
        python3-pip \
        python3-venv \
    && install -m 0755 -d /etc/apt/keyrings \
    && curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc \
    && chmod a+r /etc/apt/keyrings/docker.asc \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian $(. /etc/os-release && echo \"$VERSION_CODENAME\") stable" \
        > /etc/apt/sources.list.d/docker.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends docker-ce-cli docker-compose-plugin \
    && rm -rf /var/lib/apt/lists/*

# Pre-install Jenkins Pipeline, Git, JCasC, JUnit & SSH Agent plugins
COPY deployment/jenkins/plugins.txt /usr/share/jenkins/ref/plugins.txt
RUN jenkins-plugin-cli --plugin-file /usr/share/jenkins/ref/plugins.txt

# Disable interactive setup wizard and enable Configuration-as-Code + Seed Job
ENV JAVA_OPTS="-Djenkins.install.runSetupWizard=false -Djava.awt.headless=true"
ENV CASC_JENKINS_CONFIG=/usr/share/jenkins/ref/casc_configs/casc.yaml

COPY deployment/jenkins/casc.yaml /usr/share/jenkins/ref/casc_configs/casc.yaml
COPY deployment/jenkins/seed-job.groovy /usr/share/jenkins/ref/init.groovy.d/seed-job.groovy
COPY deployment/jenkins/entrypoint.sh /usr/local/bin/smartcity-jenkins-entrypoint.sh
RUN sed -i 's/\r$//' /usr/local/bin/smartcity-jenkins-entrypoint.sh \
    && chmod +x /usr/local/bin/smartcity-jenkins-entrypoint.sh

EXPOSE 8080 50000

ENTRYPOINT ["/usr/local/bin/smartcity-jenkins-entrypoint.sh"]
