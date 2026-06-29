export AWS_DEFAULT_REGION=us-east-1

DEPLOY_ECR=411833189048.dkr.ecr.us-east-1.amazonaws.com
CLUSTER_NAME=sandbox-cluster
SERVICE_NAME=sandbox
BACKGROUND_WORKER_SERVICE_NAME=sandbox-worker-background
INTERACTIVE_WORKER_SERVICE_NAME=sandbox-worker-interactive
BEAT_SERVICE_NAME=sandbox-worker-beat

build-dev:
	docker build --platform linux/amd64 --provenance=false --target sandbox-dev -t sandbox-dev -f Dockerfile .

build-prod:
	docker build --platform linux/amd64 --provenance=false --target sandbox-prod -t sandbox -f Dockerfile .

build: build-prod

push-prod:
	aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin $(DEPLOY_ECR)
	docker tag sandbox:latest $(DEPLOY_ECR)/sandbox
	HTTPS_PROXY=http://http.docker.internal:3128 docker push $(DEPLOY_ECR)/sandbox

push: push-prod

deploy-app-prod:
	aws ecs update-service --cluster $(CLUSTER_NAME) --service $(SERVICE_NAME) --force-new-deployment

deploy-workers: deploy-worker-background deploy-worker-interactive deploy-worker-beat

deploy-worker-background:
	aws ecs update-service --cluster $(CLUSTER_NAME) --service $(BACKGROUND_WORKER_SERVICE_NAME) --force-new-deployment

deploy-worker-interactive:
	aws ecs update-service --cluster $(CLUSTER_NAME) --service $(INTERACTIVE_WORKER_SERVICE_NAME) --force-new-deployment

deploy-worker-beat:
	aws ecs update-service --cluster $(CLUSTER_NAME) --service $(BEAT_SERVICE_NAME) --force-new-deployment

deploy: deploy-all

deploy-all: deploy-app-prod deploy-workers

# Check deployment status
deploy-status:
	@echo "=== Service Status ==="
	@aws ecs describe-services --cluster $(CLUSTER_NAME) --services $(SERVICE_NAME) --query "services[0].{Status:status,RunningCount:runningCount,DesiredCount:desiredCount,PendingCount:pendingCount}" --output table
	@echo "\n=== Recent Events ==="
	@aws ecs describe-services --cluster $(CLUSTER_NAME) --services $(SERVICE_NAME) --query "services[0].events[0:3].[createdAt,message]" --output table

# Wait for deployment to complete (polls every 30 seconds)
deploy-wait:
	@echo "Waiting for deployment to complete..."
	@aws ecs wait services-stable --cluster $(CLUSTER_NAME) --services $(SERVICE_NAME)
	@echo "Deployment completed successfully!"

# Full deploy with verification
deploy-and-wait: deploy deploy-wait deploy-status

clean:
	rm -Rf build cache
	docker image rm sandbox-dev:latest || true
	docker image rm sandbox:latest || true

# Helper: get the first running task ID from the service.
TASK_ID=$(shell aws ecs list-tasks --cluster $(CLUSTER_NAME) --service-name $(SERVICE_NAME) --desired-status RUNNING --query "taskArns[0]" --output text)

# Open a bash shell on a running ECS container.
ecs-shell:
	@echo "Opening a bash shell on task $(TASK_ID)..."
	aws ecs execute-command \
		--cluster $(CLUSTER_NAME) \
		--task $(TASK_ID) \
		--container sandbox \
		--interactive \
		--command "/bin/bash"

# Access PostgreSQL database in Docker container
db-shell:
	docker compose exec db psql -U conversation_user -d ccc_sandbox

# Format everything (auto-fix)
format:
	cd backend && ruff check --fix .
	cd backend && ruff format .
	npx prettier --write frontend/
	./scripts/run-eslint.sh

# Lint everything (strict, no auto-fix)
lint:
	cd backend && ruff check .
	cd backend && mypy .
	npx prettier --check frontend/
	./scripts/run-eslint.sh

# Build frontend apps
build-frontend:
	cd frontend && npm run build:all

# Type check Python files
mypy:
	cd backend && mypy .

# Run backend tests
test:
	cd backend && python -m pytest

# Run pre-commit on staged files (for dev convenience)
precommit:
	pre-commit run --hook-stage pre-commit

# Install pre-commit and dev dependencies
install-dev:
	@echo "Installing Python development dependencies..."
	cd backend && python3 -m pip install -e .[dev]
	@echo "Setting up pre-commit hooks..."
	pre-commit install
	@echo "Installing frontend dependencies..."
	cd frontend && npm install
	@echo "Setup complete!"

setup-db:
	docker compose exec backend flask db upgrade
	docker compose exec backend flask init-db

.PHONY: format lint test mypy precommit install-dev install-precommit deploy-all deploy-workers deploy-worker-background deploy-worker-interactive deploy-worker-beat
