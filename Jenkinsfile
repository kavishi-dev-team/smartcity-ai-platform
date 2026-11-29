pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '15'))
    }

    parameters {
        booleanParam(
            name: 'DEPLOY_TO_AWS',
            defaultValue: false,
            description: 'Deploy verified build to Production AWS EC2 (requires aws-ec2-ssh-key credential)'
        )
        string(
            name: 'AWS_HOST',
            defaultValue: '13.51.232.15',
            description: 'Target AWS EC2 Elastic IP or domain'
        )
    }

    environment {
        IMAGE_NAME = 'smartcity-backend'
        CI_VENV    = '/tmp/smartcity-jenkins-venv'
    }

    stages {
        stage('Checkout & Environment') {
            steps {
                checkout scm
                sh '''
                    echo "=== Smart City AI Platform CI/CD ==="
                    echo "Commit : $(git rev-parse --short HEAD)"
                    python3 --version
                    docker --version
                    docker compose version
                '''
            }
        }

        stage('Static & Monitoring Validation') {
            steps {
                sh '''
                    python3 -m compileall -q backend/app backend/tests
                    python3 -m json.tool monitoring/grafana/dashboards/smartcity_api_infrastructure.json > /dev/null
                    python3 -m json.tool monitoring/grafana/dashboards/smartcity_urban_operations.json > /dev/null
                    if [ ! -f .env.docker ]; then
                        cp .env.example .env.docker
                    fi
                    docker compose config > /dev/null
                    echo "Bytecode, Grafana dashboards, and Docker Compose config validated."
                '''
            }
        }

        stage('Backend Unit & Metrics Tests') {
            steps {
                sh '''
                    mkdir -p reports
                    if [ ! -d "${CI_VENV}" ]; then
                        python3 -m venv "${CI_VENV}"
                    fi
                    "${CI_VENV}/bin/pip" install --quiet --upgrade pip
                    "${CI_VENV}/bin/pip" install --quiet -r backend/requirements.txt

                    cd backend
                    DATABASE_URL="sqlite://" \
                    SECRET_KEY="jenkins-ci-secret-key-at-least-32-chars" \
                    DEBUG="false" \
                    PYTHONPATH=. \
                    "${CI_VENV}/bin/pytest" -v --junitxml=../reports/pytest-results.xml
                '''
            }
            post {
                always {
                    junit allowEmptyResults: false, testResults: 'reports/pytest-results.xml'
                }
            }
        }

        stage('Build Backend Docker Image') {
            steps {
                sh '''
                    docker build -f backend/Dockerfile \
                        -t "${IMAGE_NAME}:${BUILD_NUMBER}" \
                        -t "${IMAGE_NAME}:ci" .
                '''
            }
        }

        stage('Container & Prometheus Smoke Test') {
            steps {
                sh '''
                    docker run --rm \
                        -e DATABASE_URL="sqlite://" \
                        -e SECRET_KEY="jenkins-smoke-test-secret-key-32chars" \
                        "${IMAGE_NAME}:${BUILD_NUMBER}" \
                        python -c "
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
assert client.get('/health').status_code == 200
metrics_resp = client.get('/metrics')
assert metrics_resp.status_code == 200
assert 'smartcity_http_requests_total' in metrics_resp.text
print('Smoke test passed: FastAPI /health and Prometheus /metrics verified!')
"
                '''
            }
        }

        stage('Deploy to AWS EC2 (Production)') {
            when {
                expression { return params.DEPLOY_TO_AWS == true }
            }
            steps {
                sshagent(credentials: ['aws-ec2-ssh-key']) {
                    sh '''
                        ssh -o StrictHostKeyChecking=no ubuntu@"${AWS_HOST}" "
                            set -e
                            cd /opt/smartcity
                            git fetch origin main
                            git checkout main
                            git pull origin main
                            docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
                        "
                        curl --fail --silent --retry 10 --retry-delay 3 "http://${AWS_HOST}/health"
                    '''
                }
            }
        }
    }

    post {
        always {
            cleanWs(cleanWhenNotBuilt: false, deleteDirs: true, disableDeferredWipeout: true, notFailBuild: true)
        }
    }
}
