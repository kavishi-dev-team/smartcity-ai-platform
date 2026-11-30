pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    stages {
        stage('Checkout') {
            steps {
                echo 'Smart City project checked out from GitHub'
            }
        }

        stage('Check Project Files') {
            steps {
                sh '''
                    echo "Project root:"
                    ls -la

                    echo "Backend directory:"
                    ls -la backend

                    echo "Frontend directory:"
                    ls -la frontend
                '''
            }
        }

        stage('Python Availability') {
            steps {
                script {
                    if (sh(script: 'command -v python3 >/dev/null 2>&1', returnStatus: true) == 0) {
                        sh 'python3 --version'
                        sh 'python3 -m compileall -q backend'
                    } else {
                        echo 'Python 3 is unavailable. Compilation check skipped.'
                    }
                }
            }
        }

        stage('Pipeline Success') {
            steps {
                echo 'Smart City CI Pipeline execution completed!'
            }
        }
    }

    post {
        success {
            echo 'Smart City Pipeline: SUCCESS'
        }
        failure {
            echo 'Smart City Pipeline: FAILURE'
        }
    }
}
