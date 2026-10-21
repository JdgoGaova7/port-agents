// CI/CD for port-agents, on a Jenkins running on the machine with Docker, k3d and the GPU.
pipeline {
    agent any

    parameters {
        booleanParam(name: 'DEPLOY', defaultValue: true, description: 'build the images and deploy to the local k3d cluster')
        booleanParam(name: 'RUN_BENCHMARKS', defaultValue: false, description: 'HumanEval, planning and interface benchmarks (needs Ollama, hours)')
    }

    environment {
        PATH = "${env.HOME}/.local/bin:${env.HOME}/.local/opt/node/bin:${env.PATH}"
    }

    stages {
        stage('Install') {
            steps { sh 'uv sync' }
        }
        stage('Lint and unit tests') {
            steps {
                sh 'uv run ruff check src scripts tests'
                sh 'mkdir -p reports && uv run pytest -q --junitxml=reports/pytest.xml'
            }
            post {
                always { junit 'reports/pytest.xml' }
            }
        }
        stage('Web build') {
            steps {
                dir('web') { sh 'npm ci && npm run build' }
            }
        }
        stage('Helm lint') {
            steps { sh 'helm lint chart/port-agents' }
        }
        stage('Benchmarks') {
            when { expression { params.RUN_BENCHMARKS } }
            steps {
                sh './run.sh humaneval'
                sh './run.sh plans'
                sh './run.sh interface'
            }
        }
        stage('Quality gate') {
            steps { sh 'uv run scripts/quality_gate.py' }
        }
        stage('Deploy to k3d') {
            when { expression { params.DEPLOY } }
            steps { sh 'scripts/deploy_k3d.sh' }
        }
    }
}
